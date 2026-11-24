"""Avaliação da série corrigida com anomalias injetadas (HIPOTESES.md, seção de 24/11/2026).

Injeta falhas de registro (em todas as notificações de mulheres adultas da unidade: recorte e controle) e
eventos ligados ao álcool (só no recorte) nos microdados reais, corrige, e compara com a série real de antes
da injeção, por data de ocorrência.

Uso: python scripts/painel_injecao.py <raiz> <pasta de saída> <unidades separadas por vírgula | todas> [réplicas] [2024 | 2025]
"""
import sys
import warnings

import numpy as np
import pandas as pd

import comum as c
import painel as p

warnings.filterwarnings('ignore')
BLOCO, INICIO_BLOCO = 9, 4                       # semanas por bloco; a anomalia começa numa das 4 primeiras
TIPOS = ['espalhada', 'concentrada', 'parcial', 'espalhada de 4 semanas', 'geral', 'geral de 4 semanas', 'lacuna de datas', 'evento']
VISIVEIS = TIPOS[:7]                             # falhas que alguma camada pode ver
DURACAO = {'espalhada de 4 semanas': 4, 'geral de 4 semanas': 4}
METODOS = ['sem correção', 'casos por município notificante', 'regra de cobertura + imputação', 'três camadas',
           'só lacunas', 'lacunas + municípios', 'lacunas + controle', 'três camadas, sem combinação']
CAMADAS = {'três camadas': p.CAMADAS, 'só lacunas': ('lacunas',), 'lacunas + municípios': ('lacunas', 'municipios'),
           'lacunas + controle': ('lacunas', 'controle'), 'três camadas, sem combinação': p.CAMADAS}
ORDEM_UNIDADES = ['SP', 'MG', 'RJ', 'PR', 'RS', 'Brasil sem SP']


def linhasDaSemana(s, w):
    """Intervalo de linhas (ordenadas por data de notificação) da semana w."""
    return np.searchsorted(s, [7 * w - 5, 7 * w + 2])


def thin(rng, v, prob):
    return rng.binomial(v.astype(np.int64), prob).astype(float)


def injetarFalha(u, n, nC, tipo, w, rng, diaIni=None):
    """Aplica a falha em n (recorte) e nC (controle). Devolve os dias de ocorrência da janela afetada."""
    dur = DURACAO.get(tipo, 1)
    if tipo == 'lacuna de datas':
        a, b = np.searchsorted(u.s, [diaIni, diaIni + 10])
        n[a:b] = 0.0
        a, b = np.searchsorted(u.sC, [diaIni, diaIni + 10])
        nC[a:b] = 0.0
        return np.arange(diaIni, diaIni + 10)
    fora = None
    if tipo in ('espalhada de 4 semanas', 'concentrada'):
        a, _ = linhasDaSemana(u.s, w - 13)
        b, _ = linhasDaSemana(u.s, w)
        aC, _ = linhasDaSemana(u.sC, w - 13)
        bC, _ = linhasDaSemana(u.sC, w)
        if tipo == 'concentrada':
            peso = np.bincount(u.fonte[u.mun[a:b]], weights=n[a:b], minlength=u.M) + np.bincount(u.fonte[u.munC[aC:bC]], weights=nC[aC:bC], minlength=u.M)
            fora = u.fonte == int(np.argmax(peso))
        else:
            ativos = np.zeros(u.M, bool)
            ativos[u.mun[a:b]] = True
            ativos[u.munC[aC:bC]] = True
            fora = ativos & (rng.random(u.M) < 0.5)
    for v in range(w, w + dur):
        for s, mun, vet in ((u.s, u.mun, n), (u.sC, u.munC, nC)):
            a, b = linhasDaSemana(s, v)
            if tipo == 'espalhada' and vet is n:
                ativos = np.zeros(u.M, bool)
                ativos[u.mun[a:b]] = True
                aC, bC = linhasDaSemana(u.sC, v)
                ativos[u.munC[aC:bC]] = True
                fora = ativos & (rng.random(u.M) < 0.5)
            if tipo == 'parcial' and vet is n:
                fora = rng.random(u.M) < 0.5
            if tipo in ('espalhada', 'concentrada', 'espalhada de 4 semanas'):
                vet[a:b][fora[mun[a:b]]] = 0.0
            elif tipo == 'parcial':
                k = fora[mun[a:b]]
                vet[a:b][k] = thin(rng, vet[a:b][k], 0.5)
            elif tipo == 'geral':
                vet[a:b] = thin(rng, vet[a:b], 0.7)
            elif tipo == 'geral de 4 semanas':
                vet[a:b] = thin(rng, vet[a:b], 0.5)
    return np.arange(7 * w - 5, 7 * (w + dur) - 5)


def comparadores(u, n, nC, obs):
    """(1) casos por município notificante e (2) regra de cobertura + imputação, na série diária total."""
    k, kC = u.dentro & (n > 0), u.dentroC & (nC > 0)
    pres = np.zeros((u.W, u.M), bool)
    pres[u.sem[k], u.mun[k]] = True
    pres[u.semC[kC], u.munC[kC]] = True
    nMun = pd.Series(pres.sum(axis=1).astype(float))
    ref = nMun.shift(1).rolling(13, min_periods=8).median().to_numpy()
    nMun = nMun.to_numpy()
    semDia = np.minimum((np.arange(u.T) + 5) // 7, u.W - 1)
    tot = obs.sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        fatorSem = np.where(np.isfinite(ref) & (nMun > 0), ref / nMun, 1.0)
    porMun = tot * fatorSem[semDia]
    falha = np.isfinite(ref) & (nMun < 0.65 * ref)
    imput = tot.copy()
    diaFalha = falha[semDia]
    for t in np.flatnonzero(diaFalha):
        refs = [imput[t - 7 * j] for j in range(1, 13) if t - 7 * j >= 0 and not diaFalha[t - 7 * j]][:4]
        if refs:
            imput[t] = np.median(refs)
    return porMun, imput, falha


def rodarUnidade(u, cal, calend, replicas, rng, wIni):
    T = u.T
    real = p.corrigir(u, cal)
    verdade = real['observada']
    totV = verdade.sum(axis=1)
    semDia = np.minimum((np.arange(T) + 5) // 7, u.W - 1)
    obsW, corW = p.semanal(totV)[:u.W], p.semanal(real['corrigida'].sum(axis=1))[:u.W]
    _, _, falhaCob = comparadores(u, u.n, u.nC, verdade)
    with np.errstate(divide='ignore', invalid='ignore'):
        ruim = (obsW / corW < 0.95) | (real['diasUteis'] < 7) | falhaCob         # semanas com falha real: fora da avaliação
    nBlocos = (u.W - wIni) // BLOCO
    C = c.contaminados(u.dias, calend, pd.DatetimeIndex([]))
    pos, sel = c.referencia(T, C)
    posO, selO = c.referencia(T)
    mediaA = np.where(selO, verdade[:, 0][posO], np.nan).mean(axis=1)
    acum, contTipo = {}, {}

    def guardar(*chave_valor):
        *chave, valor = chave_valor
        acum.setdefault(tuple(chave), []).append(valor)

    for _ in range(replicas):
        n, nC = u.n.copy(), u.nC.copy()
        k = min(3 * len(TIPOS), nBlocos - 1)                                    # em 2025 há só 3 blocos: 2 com anomalia, 1 normal
        blocos = rng.choice(nBlocos, k, replace=False)
        ordem = rng.permutation(np.repeat(np.arange(len(TIPOS)), 3))[:k]
        janelas, extra = [], np.zeros((T, 3))
        injetado = np.zeros(nBlocos, bool)
        for b, j in zip(blocos, ordem):
            tipo = TIPOS[j]
            w0 = wIni + b * BLOCO
            dur = DURACAO.get(tipo, 1)
            cand = [w for w in range(w0, w0 + INICIO_BLOCO) if not ruim[max(0, w - 1):w + dur + 2].any()]
            if not cand:
                continue
            w = int(rng.choice(cand))
            injetado[b] = True
            if tipo == 'evento':
                dias = [t for t in range(7 * w - 5, 7 * w + 2) if not C[t] and mediaA[t] > 0]
                linhas = np.array([], dtype=int)
                if dias:
                    t = int(rng.choice(dias))
                    linhas = np.flatnonzero((u.o == t) & (u.alc == 0) & (n > 0))
                if len(linhas) == 0:
                    injetado[b] = False
                    continue
                mais = rng.multinomial(rng.poisson(mediaA[t]), n[linhas] / n[linhas].sum())
                n[linhas] += mais
                extra[t, 0] += mais.sum()
                janelas.append((tipo, np.array([t]), w, 1))
            else:
                dia0 = int(7 * w - 5 + rng.integers(0, 7)) if tipo == 'lacuna de datas' else None
                janelas.append((tipo, injetarFalha(u, n, nC, tipo, w, rng, dia0), w, 2 if tipo == 'lacuna de datas' else dur))
        alvo = verdade + extra                                                  # o que a série corrigida deveria devolver
        totA = alvo.sum(axis=1)
        obs = u.diaria(n)
        saidas = {'sem correção': obs.sum(axis=1)}
        saidas['casos por município notificante'], saidas['regra de cobertura + imputação'], falhaCobInj = comparadores(u, n, nC, obs)
        res3 = None
        for nome, camadas in CAMADAS.items():
            r = p.corrigir(u, cal, n, nC, camadas=camadas, combinar=(nome != 'três camadas, sem combinação'))
            saidas[nome] = r['corrigida'].sum(axis=1)
            if nome == 'três camadas':
                res3 = r
        # semanas normais: blocos sem anomalia, fora das falhas reais
        normal = np.zeros(u.W, bool)
        for b in np.flatnonzero(~injetado):
            normal[wIni + b * BLOCO:wIni + (b + 1) * BLOCO] = True
        normal &= ~ruim
        alvoW = p.semanal(totA)[:u.W]
        compl = {}
        for nome, x in saidas.items():
            xW = p.semanal(x)[:u.W]
            guardar(nome, 'distorção em semanas normais', 'todas', float(np.mean(np.abs(xW[normal] - alvoW[normal]) / alvoW[normal])))
            guardar(nome, 'viés em semanas normais', 'todas', float(np.mean((xW[normal] - alvoW[normal]) / alvoW[normal])))
            with np.errstate(divide='ignore', invalid='ignore'):
                compl[nome] = p.semanal(saidas['sem correção'])[:u.W] / xW
            for tipo, dias, w, dur in janelas:
                v = totA[dias].sum()
                if v <= 0:
                    continue
                guardar(nome, 'erro do total da janela', tipo, float(abs(x[dias].sum() - v) / v))
                guardar(nome, 'erro diário', tipo, float(np.abs(x[dias] - totA[dias]).sum() / v))
                guardar(nome, 'viés do total da janela', tipo, float((x[dias].sum() - v) / v))
        # detecção de semana de falha: completude estimada < 0,9 (três camadas) e regra de cobertura
        for tipo, dias, w, dur in janelas:
            if tipo == 'evento':
                continue
            guardar('três camadas', 'semana detectada', tipo, float(np.mean(compl['três camadas'][w:w + dur] < 0.9)))
            guardar('regra de cobertura + imputação', 'semana detectada', tipo, float(np.mean(falhaCobInj[w:w + dur])))
            guardar('sem correção', 'perda injetada', tipo, float(1 - saidas['sem correção'][dias].sum() / totA[dias].sum()))
        guardar('três camadas', 'semana detectada', 'normal', float(np.mean(compl['três camadas'][normal] < 0.9)))
        guardar('regra de cobertura + imputação', 'semana detectada', 'normal', float(np.mean(falhaCobInj[normal])))
        # tipagem volume x composição, na série sem correção e na corrigida
        for nome, M in (('sem correção', obs), ('três camadas', res3['corrigida'])):
            zl = c.zComposicao(M[:, 0], M[:, 1], pos, sel)
            tp = c.tipar(c.padronizar(zl), c.padronizar(c.desvioMediana(np.log(M.sum(axis=1) + 0.5), pos, sel)))
            diasNormais = np.flatnonzero(normal[semDia] & ~C)
            grupos = {'normal': diasNormais}
            for tipo, dias, w, dur in janelas:
                grupos.setdefault(tipo, []).extend(d for d in dias if not C[d])
            for g, dd in grupos.items():
                for t_, k in zip(*np.unique(tp[np.asarray(dd, dtype=int)], return_counts=True)):
                    contTipo[(nome, g, t_)] = contTipo.get((nome, g, t_), 0) + int(k)
            for tipo, dias, w, dur in janelas:
                if tipo == 'evento':
                    guardar(nome, 'evento: corrigido / verdadeiro', 'total', float(M[dias].sum() / alvo[dias].sum()))
                    guardar(nome, 'evento: corrigido / verdadeiro', 'com álcool', float(M[dias, 0].sum() / max(alvo[dias, 0].sum(), 1)))
    metricas = []
    for (metodo, medida, nivel), v in acum.items():
        v = np.array(v, float)
        v = v[np.isfinite(v)]
        metricas.append({'unidade': u.nome, 'metodo': metodo, 'medida': medida, 'nivel': nivel, 'valor': v.mean(),
                         'erroPadrao': v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else np.nan, 'n': len(v)})
    # o conjunto das falhas visíveis, para os critérios P1 e P3
    for metodo in METODOS:
        v = np.concatenate([acum.get((metodo, 'erro do total da janela', t), []) for t in VISIVEIS])
        if len(v):
            metricas.append({'unidade': u.nome, 'metodo': metodo, 'medida': 'erro do total da janela', 'nivel': 'falhas visíveis',
                             'valor': v.mean(), 'erroPadrao': v.std(ddof=1) / np.sqrt(len(v)), 'n': len(v)})
    tipagem = [{'unidade': u.nome, 'serie': s_, 'grupo': g, 'tipo': t_, 'dias': k} for (s_, g, t_), k in contTipo.items()]
    return metricas, tipagem


if __name__ == '__main__':
    root, out, quais = sys.argv[1], sys.argv[2], sys.argv[3]
    replicas = int(sys.argv[4]) if len(sys.argv) > 4 else 50
    ano = sys.argv[5] if len(sys.argv) > 5 else '2024'
    fim = c.FIM_PRINCIPAL if ano == '2024' else pd.Timestamp('2025-08-31')
    avalIni = p.AVAL_INI if ano == '2024' else pd.Timestamp('2025-01-01')
    nomes = ORDEM_UNIDADES if quais == 'todas' else quais.split(',')
    d = p.carregar(root, fim)
    calend = c.lerCalendario(root)
    met, tip = [], []
    for u in p.unidades(d, fim, nomes):
        rng = np.random.default_rng(20261124 + ORDEM_UNIDADES.index(u.nome) + (1000 if ano != '2024' else 0))
        cal = p.calibrar(u)
        wIni = int(np.searchsorted(u.fimSemana, avalIni + pd.Timedelta(days=6)))
        m, t = rodarUnidade(u, cal, calend, replicas, rng, wIni)
        met += m
        tip += t
        print(f'{u.nome}: {replicas} réplicas; calibração ' + ', '.join(f'{k}={v:.4f}' for k, v in cal.items()), flush=True)
    met, tip = pd.DataFrame(met), pd.DataFrame(tip)
    tip['fracao'] = tip['dias'] / tip.groupby(['unidade', 'serie', 'grupo'])['dias'].transform('sum')
    sufixo = '' if ano == '2024' else '_2025'
    rotulo = '_' + '_'.join(n.replace(' ', '') for n in nomes) if quais != 'todas' else ''
    met.to_csv(f'{out}/injecao_metricas{rotulo}{sufixo}.csv', index=False)
    tip.to_csv(f'{out}/injecao_tipagem{rotulo}{sufixo}.csv', index=False)
    pd.set_option('display.width', 250)
    pd.set_option('display.max_rows', 500)
    for medida in met['medida'].unique():
        print(f'\n=== {medida} ===')
        t = met[met['medida'] == medida].pivot_table(index=['metodo', 'nivel'], columns='unidade', values='valor', sort=False)
        print(t[[n for n in ORDEM_UNIDADES if n in t.columns]].round(3).to_string())
    print('\n=== tipagem: fração dos dias de cada grupo por tipo atribuído ===')
    print(tip.pivot_table(index=['unidade', 'serie', 'grupo'], columns='tipo', values='fracao', fill_value=0, sort=False).round(3).to_string())
