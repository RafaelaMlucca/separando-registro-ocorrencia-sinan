"""Série corrigida nos dados reais (HIPOTESES.md, seção de 24/11/2026). Descritivo.

1. Série corrigida de cada unidade, semana a semana, com a parte de cada camada.
2. Composição de álcool nas semanas que o método marca como falha (H2 com detecção independente).
3. Tipagem volume x composição antes e depois da correção (volume corrigido, composição observada).
4. Copa (SP): efeito do dia de jogo na série crua, sem as semanas de falha e na série corrigida.
5. Pandemia (SP): o que cada controle diz de 16/03 a 31/05/2020.
6. Previsão semanal com histórico cru e corrigido.

Uso: python scripts/painel_real.py <raiz> <pasta de saída> [unidades separadas por vírgula | todas]
"""
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

import comum as c
import painel as p

warnings.filterwarnings('ignore')
root, out = sys.argv[1], sys.argv[2]
quais = sys.argv[3] if len(sys.argv) > 3 else 'todas'
ORDEM = ['SP', 'MG', 'RJ', 'PR', 'RS', 'Brasil sem SP']
nomes = ORDEM if quais == 'todas' else quais.split(',')
pd.set_option('display.width', 250)
pd.set_option('display.max_rows', 300)
d = p.carregar(root, c.FIM_PRINCIPAL)
calend = c.lerCalendario(root)
d0 = c.carregar(root, c.FIM_PRINCIPAL)
dias = pd.date_range(c.INICIO, c.FIM_PRINCIPAL)
T = len(dias)
semDia = (np.arange(T) + 5) // 7
aval = np.asarray(dias >= p.AVAL_INI)
CONT = c.contaminados(dias, calend, pd.DatetimeIndex([]))
pos, sel = c.referencia(T, CONT)

semanas, resumo, h2, tipos = [], [], [], []
guardado = {}
for u in p.unidades(d, c.FIM_PRINCIPAL, nomes):
    cal = p.calibrar(u)
    r = {nome: p.corrigir(u, cal, camadas=cam) for nome, cam in
         [('lacunas', ('lacunas',)), ('lacunas+municipios', ('lacunas', 'municipios')), ('tudo', p.CAMADAS)]}
    full = r['tudo']
    obs, cor = full['observada'], full['corrigida']
    obsW = p.semanal(obs.sum(axis=1))[:u.W]
    partes = {k: p.semanal(v['corrigida'].sum(axis=1))[:u.W] for k, v in r.items()}
    sub0 = d0[d0['uf'] == '35'] if u.nome == 'SP' else (d0[d0['uf'] == {v: k for k, v in c.UNIDADES.items()}[u.nome]] if u.nome != 'Brasil sem SP' else d0[d0['uf'].isin(p.ufsDoConjunto(d))])
    semCob, diasCob = c.falhas(sub0, dias)
    t = pd.DataFrame({'unidade': u.nome, 'fimSemana': u.fimSemana, 'observado': obsW, 'corrigido': partes['tudo'],
                      'lacunas': partes['lacunas'] - obsW, 'municipios': partes['lacunas+municipios'] - partes['lacunas'],
                      'controle': partes['tudo'] - partes['lacunas+municipios'], 'diasDeLacuna': 7 - full['diasUteis'],
                      'completudeControle': full['cSemana'], 'razaoControle': full['razaoControle'],
                      'municipiosEmBaixa': full['painel']['baixo'].sum(axis=1), 'regraDeCobertura': u.fimSemana.isin(semCob)})
    t['completude'] = t['observado'] / t['corrigido']
    semanas.append(t)
    k = np.asarray(u.fimSemana >= p.AVAL_INI)
    tk = t[k]
    marc = tk['completude'] < 0.9
    resumo.append({'unidade': u.nome, 'semanas': int(k.sum()), 'diasDeLacuna': int(full['lacuna'][7 * np.flatnonzero(k)[0] - 5:].sum()),
                   'semanasControle': int((tk['completudeControle'] < 1).sum()), 'semanasMunicipiosAcimaDe1Pct': int((tk['municipios'] > 0.01 * tk['observado']).sum()),
                   'semanasCompletudeAbaixo90': int(marc.sum()), 'semanasRegraCobertura': int(tk['regraDeCobertura'].sum()),
                   'marcadasPelasDuas': int((marc & tk['regraDeCobertura']).sum()),
                   'correcaoPct': 100 * (tk['corrigido'].sum() / tk['observado'].sum() - 1),
                   'pctLacunas': 100 * tk['lacunas'].sum() / tk['observado'].sum(), 'pctMunicipios': 100 * tk['municipios'].sum() / tk['observado'].sum(),
                   'pctControle': 100 * tk['controle'].sum() / tk['observado'].sum(), **{f'cal_{a}': b for a, b in cal.items()}})
    pd.DataFrame({'dia': dias, 'A_observado': obs[:, 0], 'N_observado': obs[:, 1], 'I_observado': obs[:, 2],
                  'A_corrigido': cor[:, 0].round(2), 'N_corrigido': cor[:, 1].round(2), 'I_corrigido': cor[:, 2].round(2)}
                 ).to_csv(f'{out}/serie_corrigida_{u.nome.replace(" ", "_")}.csv', index=False)
    # --- composição nas semanas marcadas pelo método (independente da regra de cobertura), 2018-2024
    for rotulo, mascara in [('lacunas', (t['diasDeLacuna'] > 0).to_numpy() & k), ('controle', (t['completudeControle'] < 1).to_numpy() & k),
                            ('qualquer camada, completude < 0,9', (t['completude'] < 0.9).to_numpy() & k)]:
        fd = np.flatnonzero(mascara[np.minimum(semDia, u.W - 1)] & aval)
        if len(fd) == 0:
            h2.append({'unidade': u.nome, 'semanasMarcadas': rotulo, 'semanas': 0})
            continue
        viz = np.zeros(T, bool)
        for x in fd:
            viz[max(0, x - 35):x + 36] = True
        ruim = (t['completude'] < 0.9).to_numpy()[np.minimum(semDia, u.W - 1)]
        viz &= ~ruim
        F, V = obs[fd].sum(axis=0), obs[viz].sum(axis=0)
        dlo = np.log(F[0] / F[1]) - np.log(V[0] / V[1])
        dlv = np.log(F.sum() / len(fd)) - np.log(V.sum() / viz.sum())
        h2.append({'unidade': u.nome, 'semanasMarcadas': rotulo, 'semanas': int(mascara.sum()), 'pctAlcoolFalha': F[0] / (F[0] + F[1]),
                   'pctAlcoolEmVolta': V[0] / (V[0] + V[1]), 'dLogOdds': dlo, 'dLogVolume': dlv, 'razao': abs(dlo) / abs(dlv)})
    # --- tipagem antes e depois da correção, 2018-2024
    ruimDia = (t['completude'] < 0.9).to_numpy()[np.minimum(semDia, u.W - 1)]
    # a composição vem sempre da série observada: a falha quase não a altera, e os pesos da correção
    # aumentariam as contagens sem aumentar a informação, inflando o escore. Só o volume muda com a correção.
    zl = c.padronizar(c.zComposicao(obs[:, 0], obs[:, 1], pos, sel))
    for serie, M in (('observada', obs), ('corrigida', cor)):
        tp = c.tipar(zl, c.padronizar(c.desvioMediana(np.log(M.sum(axis=1) + 0.5), pos, sel)))
        festivo = np.asarray(dias.isin(calend['dia'])) | np.asarray(dias.isin(c.JOGOS))
        for grupo, m in [('semana marcada (completude < 0,9)', ruimDia & aval), ('data do calendário ou jogo', festivo & aval & ~ruimDia),
                         ('demais dias', aval & ~ruimDia & ~festivo)]:
            cont = pd.Series(tp[m]).value_counts()
            for tipo in c.TIPOS:
                tipos.append({'unidade': u.nome, 'serie': serie, 'grupo': grupo, 'tipo': tipo, 'dias': int(cont.get(tipo, 0)), 'totalDias': int(m.sum())})
    guardado[u.nome] = (u, full, t)
    print(f'{u.nome}: feito', flush=True)

semanas = pd.concat(semanas)
semanas.to_csv(f'{out}/real_semanas.csv', index=False)
resumo = pd.DataFrame(resumo)
resumo.to_csv(f'{out}/real_resumo.csv', index=False)
h2 = pd.DataFrame(h2)
h2.to_csv(f'{out}/real_composicao_nas_falhas.csv', index=False)
tipos = pd.DataFrame(tipos)
tipos.to_csv(f'{out}/real_tipagem.csv', index=False)
print('\n=== o que cada camada marcou e corrigiu, 2018-2024 ===')
print(resumo.round(4).T.to_string())
print('\n=== composição de álcool nas semanas marcadas (série observada; em volta = 5 semanas de cada lado, sem semanas marcadas) ===')
print(h2.round(3).to_string(index=False))
print('\n=== tipagem dos dias de 2018-2024, antes e depois da correção ===')
print(tipos.pivot_table(index=['unidade', 'grupo', 'serie'], columns='tipo', values='dias', sort=False)[c.TIPOS].to_string())

if 'SP' not in guardado:
    sys.exit()
u, full, t = guardado['SP']
print('\n=== SP: semanas com completude < 0,9 em 2018-2024 ===')
print(t[(t['completude'] < 0.9) & (t['fimSemana'] >= p.AVAL_INI)].drop(columns='unidade').round(2).to_string(index=False))

# ---------------------------------------------------------------- Copa (SP)
PERIODOS = [('2014-06-12', '2014-07-13'), ('2018-06-14', '2018-07-15'), ('2022-11-20', '2022-12-18')]
FORMULA = 'casos ~ copaVespera + copa + copa1 + periodoCopa + anoNovo + natal + feriado + anoNovo1 + natal1 + feriado1 + C(dow) + C(ym)'


def montar(serie):
    df = pd.DataFrame({'casos': serie}, index=dias)
    df['copa'] = df.index.isin(c.JOGOS).astype(int)
    df['copaVespera'] = df['copa'].shift(-1, fill_value=0)
    df['copa1'] = df['copa'].shift(1, fill_value=0)
    df['periodoCopa'] = 0
    for a, b in PERIODOS:
        df.loc[a:b, 'periodoCopa'] = 1
    df['periodoCopa'] = df['periodoCopa'] * (1 - df[['copa', 'copaVespera', 'copa1']].max(axis=1))
    df['anoNovo'] = ((df.index.month == 1) & (df.index.day == 1)).astype(int)
    df['natal'] = ((df.index.month == 12) & (df.index.day == 25)).astype(int)
    df['feriado'] = (df.index.isin(calend['dia']) & (df['anoNovo'] == 0) & (df['natal'] == 0)).astype(int)
    for col in ['anoNovo', 'natal', 'feriado']:
        df[f'{col}1'] = df[col].shift(1, fill_value=0)
    df['dow'] = df.index.dayofweek
    df['ym'] = df.index.to_period('M').astype(str)
    return df


obsT, corT = full['observada'].sum(axis=1), full['corrigida'].sum(axis=1)
_, diasCob = c.falhas(d0[d0['uf'] == '35'], dias)
linhas = []
for periodo, ini in [('2011-2024', '2011-01-01'), ('2016-2024 (data de ocorrência própria)', '2016-01-01')]:
    for amostra, serie, retirar in [('série observada, todos os dias', obsT, pd.DatetimeIndex([])),
                                    ('série observada, sem as semanas de falha (regra de cobertura)', obsT, diasCob),
                                    ('série corrigida, todos os dias', corT, pd.DatetimeIndex([]))]:
        base = montar(serie).drop(retirar).loc[ini:]
        aj = smf.glm(FORMULA, data=base, family=sm.families.Poisson()).fit(cov_type='HAC', cov_kwds={'maxlags': 14})
        ic = aj.conf_int()
        for termo in ['copaVespera', 'copa', 'copa1']:
            linhas.append({'periodo': periodo, 'amostra': amostra, 'dias': len(base), 'jogos': int(base['copa'].sum()), 'termo': termo,
                           'efeitoPct': np.expm1(aj.params[termo]) * 100, 'icInf': np.expm1(ic.loc[termo, 0]) * 100,
                           'icSup': np.expm1(ic.loc[termo, 1]) * 100, 'p': aj.pvalues[termo]})
copa = pd.DataFrame(linhas)
copa.to_csv(f'{out}/real_copa.csv', index=False)
print('\n=== Copa (SP): efeito sobre o total diário, Poisson com erros HAC (14) ===')
print(copa.round(3).to_string(index=False))
jog22 = [x for x in c.JOGOS if x.year == 2022]
print('Jogos de 2022 e distância da lacuna de 1 a 10/11/2022:', [(str(x.date()), (x - pd.Timestamp('2022-11-10')).days) for x in jog22])

# ---------------------------------------------------------------- pandemia (SP)
k = (t['fimSemana'] >= '2020-01-05') & (t['fimSemana'] <= '2020-06-28')
pan = t.loc[k, ['fimSemana', 'observado', 'corrigido', 'razaoControle', 'completudeControle', 'municipios']].copy()
A, N = p.semanal(full['observada'][:, 0])[:u.W], p.semanal(full['observada'][:, 1])[:u.W]
pan['pctAlcool'] = (A / (A + N))[k.to_numpy()]
pan.to_csv(f'{out}/real_pandemia.csv', index=False)
antes = (t['fimSemana'] >= '2020-01-05') & (t['fimSemana'] <= '2020-03-15')
durante = (t['fimSemana'] >= '2020-03-22') & (t['fimSemana'] <= '2020-05-31')
X = full['controle']
print('\n=== Pandemia (SP), semanas de 16/03 a 31/05/2020 contra 30/12/2019 a 15/03/2020 ===')
print(f"recorte: {t.loc[durante, 'observado'].mean() / t.loc[antes, 'observado'].mean() - 1:+.1%}; "
      f"controle: {X[durante.to_numpy()].mean() / X[antes.to_numpy()].mean() - 1:+.1%}; "
      f"série corrigida: {t.loc[durante, 'corrigido'].mean() / t.loc[antes, 'corrigido'].mean() - 1:+.1%}")
print(f"% com álcool entre os classificados: antes {A[antes.to_numpy()].sum() / (A + N)[antes.to_numpy()].sum():.3f}, "
      f"durante {A[durante.to_numpy()].sum() / (A + N)[durante.to_numpy()].sum():.3f}")
print(f"semanas do período marcadas pelo controle: {int((t.loc[durante, 'completudeControle'] < 1).sum())} de {int(durante.sum())} "
      f"(episódio com mais de {p.PAR['duracaoMax']} semanas é tratado como mudança de nível)")

# ---------------------------------------------------------------- previsão semanal com histórico cru e corrigido
obsW, corW = t['observado'].to_numpy(), t['corrigido'].to_numpy()
compl = t['completude'].to_numpy()
w0 = int(np.searchsorted(u.fimSemana, p.AVAL_INI))
prev = []
for modelo in ['mediana das 4 últimas semanas', 'alisamento exponencial simples']:
    for w in range(w0, u.W - 4):
        for nome, hist in (('histórico observado', obsW), ('histórico corrigido', corW)):
            y = hist[w - 104:w]
            if modelo.startswith('mediana'):
                f = float(np.median(y[-4:]))
            else:
                f = float(sm.tsa.SimpleExpSmoothing(y, initialization_method='estimated').fit().forecast(1)[0])
            for h in range(1, 5):
                alvo = w + h - 1
                if compl[alvo] >= 0.98:                                   # alvo sem falha: observado = corrigido
                    prev.append({'modelo': modelo, 'historico': nome, 'h': h, 'origem': w, 'erroAbsRel': abs(f - obsW[alvo]) / obsW[alvo],
                                 'falhaNoHistorico': bool((compl[w - 8:w] < 0.9).any())})
prev = pd.DataFrame(prev)
tab = prev.groupby(['modelo', 'falhaNoHistorico', 'h', 'historico'])['erroAbsRel'].agg(['mean', 'size']).reset_index()
tab.to_csv(f'{out}/real_previsao.csv', index=False)
print('\n=== Previsão do total semanal (SP, 2018-2024): erro absoluto relativo médio, alvos sem falha ===')
print(tab.pivot_table(index=['modelo', 'falhaNoHistorico', 'h'], columns='historico', values='mean').round(3).to_string())
print(tab.pivot_table(index=['modelo', 'falhaNoHistorico', 'h'], columns='historico', values='size').iloc[::4].to_string())
