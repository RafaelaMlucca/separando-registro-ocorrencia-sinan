"""Avaliação com anomalias injetadas (HIPOTESES.md, seção de 23/11/2026). Exploratório.

Injeta, na série real de cada unidade, eventos ligados ao álcool (casos a mais só na série A) e falhas de
registro (notificações de municípios apagadas nos microdados), e mede o que cada escore marca.

Uso: python scripts/injecao.py <raiz do repositório> <pasta de saída> [réplicas]
"""
import sys
import warnings

import numpy as np
import pandas as pd

import comum as c

warnings.filterwarnings('ignore')
root, out = sys.argv[1], sys.argv[2]
REPLICAS = int(sys.argv[3]) if len(sys.argv) > 3 else 50
DELTAS = [0.25, 0.5, 1.0, 2.0]
BLOCO, INICIO_BLOCO, N_BLOCOS = 63, 28, 18
TIPOS_INJ = [('evento', dl) for dl in DELTAS for _ in range(3)] + [('falha', 'espalhada')] * 3 + [('falha', 'concentrada')] * 3
ESCORES = ['volume: baseline causal', 'volume: STL', 'log-odds: baseline causal', 'z original', 'z limpo',
           'z original (mediana)', 'z limpo (mediana)', 'z+ limpo']

dias = pd.date_range(c.INICIO, c.FIM_PRINCIPAL)
T = len(dias)
d = c.carregar(root, c.FIM_PRINCIPAL)
cal = c.lerCalendario(root)
unidades = c.montarUnidades(d, dias)
ini = dias.get_loc(c.AVAL_INICIO)
janela = np.arange(ini, T)
posOrig, selOrig = c.referencia(T)


def microdados(sub, porUf):
    """Contagens por (semana de notificação, fonte, dia de ocorrência, classe), em vetores ordenados pela semana."""
    g = sub.groupby(['semNotif', 'COD_MUNICIPIO_NOTIFIC', 'uf', 'DT_OCORRENCIA', 'alc']).size().reset_index(name='n')
    g = g.sort_values('semNotif', kind='stable').reset_index(drop=True)
    return {'sem': g['semNotif'].to_numpy(), 'mun': pd.factorize(g['COD_MUNICIPIO_NOTIFIC'])[0],
            'fonte': pd.factorize(g['uf' if porUf else 'COD_MUNICIPIO_NOTIFIC'])[0], 'dia': dias.get_indexer(g['DT_OCORRENCIA']),
            'alc': g['alc'].map({'A': 0, 'N': 1, 'I': 2}).to_numpy(), 'n': g['n'].to_numpy(float)}


def apagar(M, mic, fimSemana, tipo, rng):
    """Apaga de M as notificações da semana que termina em fimSemana, conforme o tipo de falha."""
    a, b = np.searchsorted(mic['sem'], [np.datetime64(fimSemana), np.datetime64(fimSemana + pd.Timedelta(days=1))])
    linhas = np.arange(a, b)
    if tipo == 'espalhada':
        muns = np.unique(mic['mun'][linhas])
        fora = muns[rng.random(len(muns)) < 0.5]
        linhas = linhas[np.isin(mic['mun'][linhas], fora)]
    else:
        a0 = np.searchsorted(mic['sem'], np.datetime64(fimSemana - pd.Timedelta(weeks=13)))
        peso = np.bincount(mic['fonte'][a0:a], weights=mic['n'][a0:a])
        linhas = linhas[mic['fonte'][linhas] == int(np.argmax(peso))] if len(peso) else linhas[:0]
    np.subtract.at(M, (mic['dia'][linhas], mic['alc'][linhas]), mic['n'][linhas])


def calcular(M, pos, sel):
    A, N = M[:, 0], M[:, 1]
    tot = M.sum(axis=1)
    x = np.log(np.clip(tot, 0.5, None))
    lo = np.log((A + 0.5) / (N + 0.5))
    zl = c.zComposicao(A, N, pos, sel)
    e = {'volume: baseline causal': np.abs(c.desvioMediana(x, posOrig, selOrig, minRef=4)),
         'volume: STL': c.stlEscore(x),
         'log-odds: baseline causal': np.abs(c.desvioMediana(lo, posOrig, selOrig, minRef=4)),
         'z original': np.abs(c.zComposicao(A, N, posOrig, selOrig, minRef=4)),
         'z limpo': np.abs(zl),
         'z original (mediana)': np.abs(c.zComposicao(A, N, posOrig, selOrig, 'mediana', minRef=4)),
         'z limpo (mediana)': np.abs(c.zComposicao(A, N, pos, sel, 'mediana')),
         'z+ limpo': zl}
    tipo = c.tipar(c.padronizar(zl), c.padronizar(c.desvioMediana(np.log(tot + 0.5), pos, sel)))
    return e, tipo


def acima(score, onde, limiar):
    return float(np.mean(np.nan_to_num(score[onde], nan=-np.inf) > limiar)) if len(onde) else np.nan


metricas, tipagem, tamanhos = [], [], []
for iu, (nome, s, semFalha, fd, sub) in enumerate(unidades):
    rng = np.random.default_rng(20261123 + iu)
    base = s[['A', 'N', 'I']].to_numpy(float)
    mic = microdados(sub, porUf=(nome == 'Brasil sem SP'))
    C = c.contaminados(dias, cal, fd)
    emFalhaReal = np.asarray(dias.isin(fd))
    pos, sel = c.referencia(T, C)
    mediaA = np.where(selOrig, base[:, 0][posOrig], np.nan).mean(axis=1)
    acum = {}

    def guardar(escore, medida, nivel, valor):
        acum.setdefault((escore, medida, nivel), []).append(valor)

    contTipo = {}
    for r in range(REPLICAS):
        M = base.copy()
        blocos = rng.choice((T - ini) // BLOCO, N_BLOCOS, replace=False)
        ordem = rng.permutation(len(TIPOS_INJ))
        eventos, falhasInj = {dl: [] for dl in DELTAS}, {'espalhada': [], 'concentrada': []}
        for b, j in zip(blocos, ordem):
            classe, nivel = TIPOS_INJ[j]
            t0 = ini + b * BLOCO
            if classe == 'evento':
                cand = [t for t in range(t0, t0 + INICIO_BLOCO) if not C[t] and mediaA[t] > 0]
                if not cand:
                    continue
                t = int(rng.choice(cand))
                M[t, 0] += rng.poisson(nivel * mediaA[t])
                eventos[nivel].append(t)
            else:
                cand = [t for t in range(t0, t0 + INICIO_BLOCO) if dias[t].dayofweek == 0 and not emFalhaReal[t:t + 7].any()]
                if not cand:
                    continue
                t = int(rng.choice(cand))
                antes = M[t:t + 7].sum(axis=0)
                apagar(M, mic, dias[t + 6], nivel, rng)
                depois = M[t:t + 7].sum(axis=0)
                tamanhos.append({'unidade': nome, 'falha': nivel, 'fracaoVolumeRetirada': 1 - depois.sum() / antes.sum(),
                                 'dLogOdds': np.log((depois[0] + 0.5) / (depois[1] + 0.5)) - np.log((antes[0] + 0.5) / (antes[1] + 0.5))})
                falhasInj[nivel].append(t)

        diasEvento = {dl: np.array(v, dtype=int) for dl, v in eventos.items()}
        diasFalhaInj = {k: np.array([t + i for t in v for i in range(7) if not C[t + i]], dtype=int) for k, v in falhasInj.items()}
        injetados = np.concatenate(list(diasEvento.values()) + list(diasFalhaInj.values()))
        sombra = np.zeros(T, bool)  # dia injetado e os 28 dias seguintes
        for t in injetados:
            sombra[t:t + 29] = True
        normais = janela[~C[janela] & ~sombra[janela]]

        def eco(origem):
            e = np.array([t + 7 * k for t in origem for k in (1, 2, 3, 4) if t + 7 * k < T], dtype=int)
            return e[~C[e]] if len(e) else e

        ecos = {'evento δ=2': eco(diasEvento[2.0]), 'falha espalhada': eco(diasFalhaInj['espalhada']),
                'falha concentrada': eco(diasFalhaInj['concentrada'])}

        esc, tipo = calcular(M, pos, sel)
        for nomeEsc in ESCORES:
            sc = esc[nomeEsc]
            neg = sc[normais]
            neg = neg[np.isfinite(neg)]
            limiar = np.quantile(neg, 0.99)
            for dl, onde in diasEvento.items():
                guardar(nomeEsc, 'recall de eventos', f'δ={dl:g}', acima(sc, onde, limiar))
                for t in onde:
                    if np.isfinite(sc[t]):
                        guardar(nomeEsc, 'AUC', f'δ={dl:g}', float(np.mean(neg < sc[t]) + 0.5 * np.mean(neg == sc[t])))
            for k, onde in diasFalhaInj.items():
                guardar(nomeEsc, 'alerta em falhas', k, acima(sc, onde, limiar))
            for k, onde in ecos.items():
                guardar(nomeEsc, 'eco', k, acima(sc, onde, limiar))

        # eco do z limpo quando as datas injetadas são conhecidas (entram em C)
        posK, selK = c.referencia(T, C | np.isin(np.arange(T), injetados))
        zk = np.abs(c.zComposicao(M[:, 0], M[:, 1], posK, selK))
        neg = zk[normais]
        limiar = np.quantile(neg[np.isfinite(neg)], 0.99)
        for k, onde in ecos.items():
            guardar('z limpo (datas conhecidas)', 'eco', k, acima(zk, onde, limiar))

        grupos = {**{f'evento δ={dl:g}': v for dl, v in diasEvento.items()},
                  **{f'falha {k}': v for k, v in diasFalhaInj.items()}, 'normal': normais}
        for g, onde in grupos.items():
            for tp, n in zip(*np.unique(tipo[onde], return_counts=True)):
                contTipo[(g, tp)] = contTipo.get((g, tp), 0) + int(n)

    for (escore, medida, nivel), v in acum.items():
        v = np.array(v, float)
        v = v[np.isfinite(v)]
        metricas.append({'unidade': nome, 'classificadosDia': round(float(base[janela, :2].sum(axis=1).mean()), 1), 'escore': escore,
                         'medida': medida, 'nivel': nivel, 'valor': v.mean(), 'erroPadrao': v.std(ddof=1) / np.sqrt(len(v)), 'n': len(v)})
    for (g, tp), n in contTipo.items():
        tipagem.append({'unidade': nome, 'grupo': g, 'tipo': tp, 'dias': n})
    print(f'{nome}: {REPLICAS} réplicas', flush=True)

met = pd.DataFrame(metricas)
met.to_csv(f'{out}/injecao_metricas.csv', index=False)
tip = pd.DataFrame(tipagem)
tip['fracao'] = tip['dias'] / tip.groupby(['unidade', 'grupo'])['dias'].transform('sum')
tip.to_csv(f'{out}/injecao_tipagem.csv', index=False)
tam = pd.DataFrame(tamanhos).groupby(['unidade', 'falha'], sort=False).agg(
    semanas=('dLogOdds', 'size'), fracaoVolumeRetirada=('fracaoVolumeRetirada', 'mean'),
    dLogOddsMedia=('dLogOdds', 'mean'), dLogOddsAbsMedia=('dLogOdds', lambda v: v.abs().mean())).reset_index()
tam.to_csv(f'{out}/injecao_falhas.csv', index=False)

pd.set_option('display.width', 250)
ordemU = [u[0] for u in unidades]
for medida in ['recall de eventos', 'AUC', 'alerta em falhas', 'eco']:
    print(f'\n=== {medida} (limiar: 1% de falso alarme nos dias normais) ===')
    t = met[met['medida'] == medida].pivot_table(index=['escore', 'nivel'], columns='unidade', values='valor', sort=False)[ordemU]
    print(t.round(3).to_string())
print('\n=== tamanho das falhas injetadas ===')
print(tam.round(3).to_string(index=False))
print('\n=== tipagem: fração dos dias de cada grupo por tipo atribuído ===')
print(tip.pivot_table(index=['unidade', 'grupo'], columns='tipo', values='fracao', fill_value=0, sort=False).round(3).to_string())
