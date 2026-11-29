"""Etapa 8 (HIPOTESES.md, seção de 25/11/2026): R1 e R3. O método (painel.py) não muda.

R1. O pressuposto da camada 3 posto à prova: quatro tipos de anomalia que NÃO atingem recorte e controle
    na mesma proporção, nas seis unidades.
R3. O resto do país (UFs do conjunto fora de MG, RJ, PR e RS) como unidade independente, com a mesma
    injeção da etapa 7.

Uso: python scripts/revisao_injecao.py <raiz> <pasta de saída> <r1 | r3> [réplicas]
"""
import sys
import warnings

import numpy as np
import pandas as pd

import comum as c
import painel as p
import painel_injecao as inj

warnings.filterwarnings('ignore')
DUR = 4
# probabilidade de cada notificação continuar na base: (recorte, controle)
SOBREVIVE = {'queda real só no recorte': None,
             'queda só no controle': (1.0, 0.5),
             'perda desigual, recorte mais atingido': (0.5, 0.75),
             'perda desigual, controle mais atingido': (0.75, 0.5)}
TIPOS = list(SOBREVIVE)
ORDEM = inj.ORDEM_UNIDADES
QUATRO = ['31', '33', '41', '43']                                           # MG, RJ, PR e RS


def r1Unidade(u, cal, replicas, rng, wIni):
    T = u.T
    real = p.corrigir(u, cal)
    verdade = real['observada'].sum(axis=1)
    corReal = real['corrigida'].sum(axis=1)
    obsW, corW = p.semanal(verdade)[:u.W], p.semanal(corReal)[:u.W]
    _, _, falhaCob = inj.comparadores(u, u.n, u.nC, real['observada'])
    with np.errstate(divide='ignore', invalid='ignore'):
        ruim = (obsW / corW < 0.95) | (real['diasUteis'] < 7) | falhaCob         # semanas com falha real, como na etapa 7
    nBlocos = (u.W - wIni) // inj.BLOCO
    acum = {}

    def guardar(metodo, medida, tipo, valor):
        acum.setdefault((metodo, medida, tipo), []).append(float(valor))

    for _ in range(replicas):
        n, nC = u.n.copy(), u.nC.copy()
        k = min(6 * len(TIPOS), nBlocos - 1)
        blocos = rng.choice(nBlocos, k, replace=False)
        ordem = rng.permutation(np.repeat(np.arange(len(TIPOS)), 6))[:k]
        janelas, retirado = [], np.zeros(T)
        for b, j in zip(blocos, ordem):
            tipo = TIPOS[j]
            w0 = wIni + b * inj.BLOCO
            cand = [w for w in range(w0, w0 + inj.INICIO_BLOCO) if not ruim[max(0, w - 1):w + DUR + 2].any()]
            if not cand:
                continue
            w = int(rng.choice(cand))
            dias = np.arange(7 * w - 5, 7 * (w + DUR) - 5)
            if tipo == 'queda real só no recorte':
                linhas = np.flatnonzero((u.o >= dias[0]) & (u.o <= dias[-1]))      # pela data de OCORRÊNCIA
                novo = inj.thin(rng, n[linhas], 0.5)
                retirado += np.bincount(u.o[linhas], weights=n[linhas] - novo, minlength=T)
                n[linhas] = novo
            else:
                pRec, pCtrl = SOBREVIVE[tipo]
                for v in range(w, w + DUR):                                        # pela data de NOTIFICAÇÃO
                    a, z = inj.linhasDaSemana(u.s, v)
                    if pRec < 1:
                        n[a:z] = inj.thin(rng, n[a:z], pRec)
                    a, z = inj.linhasDaSemana(u.sC, v)
                    nC[a:z] = inj.thin(rng, nC[a:z], pCtrl)
            janelas.append((tipo, dias, w))
        alvo = verdade - retirado                                                  # o que a série corrigida deveria devolver
        obs = u.diaria(n).sum(axis=1)
        r = p.corrigir(u, cal, n, nC)
        cor = r['corrigida'].sum(axis=1)
        with np.errstate(divide='ignore', invalid='ignore'):
            compl = p.semanal(obs)[:u.W] / p.semanal(cor)[:u.W]
        for tipo, dias, w in janelas:
            v = alvo[dias].sum()
            if v <= 0:
                continue
            for metodo, x in (('sem correção', obs), ('três camadas', cor)):
                guardar(metodo, 'erro do total da janela', tipo, abs(x[dias].sum() - v) / v)
                guardar(metodo, 'viés do total da janela', tipo, (x[dias].sum() - v) / v)
            guardar('três camadas', 'semanas com episódio do controle', tipo, np.mean(r['cSemana'][w:w + DUR] < 1))
            guardar('três camadas', 'semanas com completude estimada < 0,9', tipo, np.mean(compl[w:w + DUR] < 0.9))
            base = corReal[dias].sum() - verdade[dias].sum()                       # correção que já existe sem a injeção
            if tipo == 'queda real só no recorte':
                tirado = retirado[dias].sum()
                guardar('três camadas', 'fração da queda reposta', tipo, (cor[dias].sum() - v) / tirado)
                guardar('três camadas', 'fração da queda reposta, descontada a correção sem injeção', tipo,
                        (cor[dias].sum() - v - base) / tirado)
                guardar('sem correção', 'queda injetada', tipo, tirado / verdade[dias].sum())
            if tipo == 'queda só no controle':
                guardar('três camadas', 'excesso', tipo, cor[dias].sum() / v - 1)
                guardar('três camadas', 'excesso, descontada a correção sem injeção', tipo, (cor[dias].sum() - base) / v - 1)
    linhas = []
    for (metodo, medida, tipo), v in acum.items():
        v = np.array(v, float)
        v = v[np.isfinite(v)]
        linhas.append({'unidade': u.nome, 'metodo': metodo, 'medida': medida, 'tipo': tipo, 'valor': v.mean(),
                       'erroPadrao': v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else np.nan, 'n': len(v)})
    return linhas


if __name__ == '__main__':
    root, out, qual = sys.argv[1], sys.argv[2], sys.argv[3]
    replicas = int(sys.argv[4]) if len(sys.argv) > 4 else 50
    pd.set_option('display.width', 250)
    pd.set_option('display.max_rows', 500)
    d = p.carregar(root, c.FIM_PRINCIPAL)
    calend = c.lerCalendario(root)
    if qual == 'r1':
        met = []
        for u in p.unidades(d, c.FIM_PRINCIPAL):
            rng = np.random.default_rng(20261125 + 10 + ORDEM.index(u.nome))
            cal = p.calibrar(u)
            wIni = int(np.searchsorted(u.fimSemana, p.AVAL_INI + pd.Timedelta(days=6)))
            met += r1Unidade(u, cal, replicas, rng, wIni)
            print(f'{u.nome}: {replicas} réplicas', flush=True)
        met = pd.DataFrame(met)
        met.to_csv(f'{out}/r1_pressuposto_controle.csv', index=False)
        for medida in met['medida'].unique():
            print(f'\n=== {medida} ===')
            t = met[met['medida'] == medida].pivot_table(index=['tipo', 'metodo'], columns='unidade', values='valor', sort=False)
            print(t[[x for x in ORDEM if x in t.columns]].round(3).to_string())
        print('\n=== erro-padrão das medidas registradas ===')
        t = met[met['medida'].isin(['fração da queda reposta', 'excesso'])].pivot_table(index=['medida'], columns='unidade', values='erroPadrao', sort=False)
        print(t[[x for x in ORDEM if x in t.columns]].round(3).to_string())
    else:
        ufs = [x for x in p.ufsDoConjunto(d) if x not in QUATRO]
        sub = d[d['uf'].isin(ufs)]
        u = p.Unidade('Resto do país', sub, c.FIM_PRINCIPAL, porUf=True)
        rec = sub[sub['rec'] & (sub['DT_OCORRENCIA'] <= c.FIM_PRINCIPAL)]
        print(f'Resto do país: {len(ufs)} UFs ({", ".join(ufs)}); {len(rec)} notificações no recorte em 2011-2024')
        cal = p.calibrar(u)
        wIni = int(np.searchsorted(u.fimSemana, p.AVAL_INI + pd.Timedelta(days=6)))
        real = p.corrigir(u, cal)
        k = np.arange(wIni, u.W)
        ctrlSem = np.bincount(u.semC[u.dentroC], weights=u.nC[u.dentroC], minlength=u.W)[k].mean()
        print(f'por semana em 2018-2024: recorte {p.semanal(real["observada"].sum(axis=1))[k].mean():.0f}, controle {ctrlSem:.0f}')
        print('calibração: ' + ', '.join(f'{a}={b:.4f}' for a, b in cal.items()))
        m, t = inj.rodarUnidade(u, cal, calend, replicas, np.random.default_rng(20261125), wIni)
        m, t = pd.DataFrame(m), pd.DataFrame(t)
        m.to_csv(f'{out}/r3_resto_do_pais_metricas.csv', index=False)
        t.to_csv(f'{out}/r3_resto_do_pais_tipagem.csv', index=False)
        for medida in m['medida'].unique():
            print(f'\n=== {medida} ===')
            print(m[m['medida'] == medida].pivot_table(index='metodo', columns='nivel', values='valor', sort=False).round(3).to_string())
        e = m[(m['medida'] == 'erro do total da janela') & (m['nivel'] == 'falhas visíveis')].set_index('metodo')
        dist = m[(m['medida'] == 'distorção em semanas normais') & (m['metodo'] == 'três camadas')]['valor'].iloc[0]
        ev = m[(m['medida'] == 'evento: corrigido / verdadeiro') & (m['metodo'] == 'três camadas') & (m['nivel'] == 'total')]['valor'].iloc[0]
        linha = {'unidade': u.nome, 'ufs': len(ufs), 'semCorrecao': e.loc['sem correção', 'valor'], 'porMunicipio': e.loc['casos por município notificante', 'valor'],
                 'coberturaImputacao': e.loc['regra de cobertura + imputação', 'valor'], 'tresCamadas': e.loc['três camadas', 'valor'],
                 'epSemCorrecao': e.loc['sem correção', 'erroPadrao'], 'epCoberturaImputacao': e.loc['regra de cobertura + imputação', 'erroPadrao'],
                 'epTresCamadas': e.loc['três camadas', 'erroPadrao'], 'janelas': int(e.loc['três camadas', 'n']), 'distorcaoNormal': dist, 'eventoRazao': ev}
        linha['P1'] = linha['tresCamadas'] <= 0.5 * linha['semCorrecao']
        linha['P2'] = dist <= 0.03
        linha['P3'] = linha['tresCamadas'] < min(linha['porMunicipio'], linha['coberturaImputacao'])
        pd.DataFrame([linha]).to_csv(f'{out}/r3_resto_do_pais_criterios.csv', index=False)
        print('\n=== o que P1 a P3 dariam (descritivo; não altera o veredito dos critérios congelados) ===')
        print(pd.Series(linha).to_string())
