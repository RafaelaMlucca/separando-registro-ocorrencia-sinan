"""Replicação pré-especificada em HIPOTESES.md (commits 6c57e50 e 75a8992)."""
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.seasonal import STL

warnings.filterwarnings('ignore')
root, out = sys.argv[1], sys.argv[2]
INICIO, FIM = pd.Timestamp('2011-01-01'), pd.Timestamp('2024-12-31')
DIAS = pd.date_range(INICIO, FIM)
SEMANAS = pd.date_range('2011-01-09', '2024-12-29', freq='W-SUN')
REPLIC = ['31', '33', '41', '43']
NOMES = {'35': 'SP', '31': 'MG', '33': 'RJ', '41': 'PR', '43': 'RS', 'pool': 'Brasil sem SP'}
JOGOS = pd.to_datetime(['2014-06-12', '2014-06-17', '2014-06-23', '2014-06-28', '2014-07-04', '2014-07-08', '2014-07-12',
                        '2018-06-17', '2018-06-22', '2018-06-27', '2018-07-02', '2018-07-06',
                        '2022-11-24', '2022-11-28', '2022-12-02', '2022-12-05', '2022-12-09'])
TERMOS = ['natal', 'anoNovo', 'carnaval', 'jogo', 'jogo1', 'outroFeriado']
cal = pd.read_csv(f'{root}/data/calendario.csv', parse_dates=['dia'])

# ---------------------------------------------------------------- dados
cols = ['DT_OCORRENCIA', 'DT_NOTIFICACAO', 'COD_MUNICIPIO_RESID', 'COD_MUNICIPIO_NOTIFIC', 'IDADE_ANOS',
        'AGRESSOR_PARCEIRO_INTIMO', 'AGRESSOR_FAMILIAR', 'DATAS_CONSISTENTES', 'AGRESSOR_SUSPEITA_ALCOOL']
d = pd.read_parquet(f'{root}/data/raw/sinan_violencia_mulher.parquet', columns=cols)
d['DT_OCORRENCIA'] = pd.to_datetime(d['DT_OCORRENCIA'])
d['DT_NOTIFICACAO'] = pd.to_datetime(d['DT_NOTIFICACAO'])
rec = (d['IDADE_ANOS'].ge(18).fillna(False)
       & (d['AGRESSOR_PARCEIRO_INTIMO'].eq(True) | d['AGRESSOR_FAMILIAR'].eq(True)).fillna(False)
       & d['DATAS_CONSISTENTES'].eq(True).fillna(False)
       & d['DT_OCORRENCIA'].between(INICIO, FIM))
d = d[rec.to_numpy(bool)].copy()
d['uf'] = d['COD_MUNICIPIO_RESID'].astype(str).str[:2]
d = d[d['uf'].str.fullmatch(r'\d\d')]
d['alc'] = d['AGRESSOR_SUSPEITA_ALCOOL'].map({'SIM': 'A', 'NAO': 'N'}).fillna('I')
d['semNotif'] = d['DT_NOTIFICACAO'].dt.to_period('W-SUN').dt.end_time.dt.normalize()

cont = d.groupby(['uf', 'DT_OCORRENCIA', 'alc']).size().unstack('alc', fill_value=0)
SER = {u: cont.loc[u].reindex(DIAS, fill_value=0).reindex(columns=['A', 'N', 'I'], fill_value=0)
       for u in sorted(d['uf'].unique())}


def falhas(sub):
    mun = sub.groupby('semNotif')['COD_MUNICIPIO_NOTIFIC'].nunique().reindex(SEMANAS, fill_value=0)
    ref = mun.shift(1).rolling(13, min_periods=8).median()
    sem = mun.index[(mun < 0.65 * ref).to_numpy()]
    dd = pd.DatetimeIndex(sorted({w - pd.Timedelta(days=k) for w in sem for k in range(7)})).intersection(DIAS)
    return sem, dd


FAL = {u: falhas(d[d['uf'] == u]) for u in SER}
qual = pd.DataFrame({u: {'casos': int(s.to_numpy().sum()), 'pctIgnorado': s['I'].sum() / s.to_numpy().sum(),
                         'semanasFalha': len(FAL[u][0])} for u, s in SER.items()}).T
qual['incluido'] = qual['pctIgnorado'] <= 0.40
incl = [u for u in SER if u != '35' and qual.loc[u, 'incluido']]
qual.to_csv(f'{out}/qualidade_por_uf.csv')
print(f'UFs: {len(SER)} | Brasil sem SP inclui {len(incl)} UFs; excluídas pela regra de qualidade: '
      f'{[u for u in SER if u != "35" and not qual.loc[u, "incluido"]]}')
print(qual.loc[['35'] + REPLIC].assign(pctIgnorado=lambda q: q['pctIgnorado'].astype(float).round(3)).rename(index=NOMES).to_string())

# conjunto Brasil sem SP: somas com os estados em falha retirados de cada dia, e offset
ym = DIAS.to_period('M')
Ap, Np, Ip = (sum(SER[u][c].where(~DIAS.isin(FAL[u][1]), 0) for u in incl) for c in 'ANI')
esperadoTotal = pd.Series(0.0, index=DIAS)
esperadoPresente = pd.Series(0.0, index=DIAS)
for u in incl:
    tot = SER[u].sum(axis=1)
    presente = ~DIAS.isin(FAL[u][1])
    m = tot[presente].groupby(ym[presente]).mean().reindex(ym.unique())
    m = m.fillna(tot[presente].mean())
    mu = pd.Series(m.reindex(ym).to_numpy(), index=DIAS)
    esperadoTotal += mu
    esperadoPresente += mu * presente
offsetPool = np.log(esperadoPresente / esperadoTotal)
print(f'Conjunto: fração média do volume esperado retirada por falhas = {1 - (esperadoPresente / esperadoTotal).mean():.3%}')


# ---------------------------------------------------------------- H1
def matriz(idx):
    ev = pd.DataFrame(index=idx)
    ev['natal'] = ((idx.month == 12) & (idx.day == 25)).astype(float)
    ev['anoNovo'] = ((idx.month == 1) & (idx.day == 1)).astype(float)
    ev['carnaval'] = idx.isin(cal.loc[cal['data'] == 'Carnaval', 'dia']).astype(float)
    ev['jogo'] = idx.isin(JOGOS).astype(float)
    ev['jogo1'] = idx.isin(JOGOS + pd.Timedelta(days=1)).astype(float)
    ev['outroFeriado'] = (idx.isin(cal['dia']) & (ev[['natal', 'anoNovo', 'carnaval']].sum(axis=1) == 0)).astype(float)
    fe = pd.get_dummies(pd.DataFrame({'dow': idx.dayofweek.astype(str), 'ym': idx.to_period('M').astype(str)}, index=idx),
                        drop_first=True, dtype=float)
    X = sm.add_constant(pd.concat([ev, fe], axis=1))
    return X.loc[:, (X.std() > 0) | (X.columns == 'const')]


def h1(unidade, A, N, I, retirar, offset=None):
    manter = ~DIAS.isin(retirar) & ((A + N) > 0).to_numpy()
    idx = DIAS[manter]
    X = matriz(idx)
    rb = sm.GLM(np.column_stack([A[idx], N[idx]]), X, family=sm.families.Binomial()).fit(cov_type='HAC', cov_kwds={'maxlags': 14})
    rp = {s: sm.GLM(y[idx], X, family=sm.families.Poisson(), offset=None if offset is None else offset[idx])
          .fit(cov_type='HAC', cov_kwds={'maxlags': 14}) for s, y in [('A', A), ('N', N), ('I', I)]}
    linhas = []
    for t in TERMOS:
        ci = rb.conf_int().loc[t]
        linha = {'unidade': NOMES.get(unidade, unidade), 'termo': t, 'odds': np.exp(rb.params[t]),
                 'oddsInf': np.exp(ci[0]), 'oddsSup': np.exp(ci[1]), 'p': rb.pvalues[t]}
        for s, r in rp.items():
            linha[f'efeito{s}'] = np.expm1(r.params[t]) * 100
            linha[f'efeito{s}Inf'], linha[f'efeito{s}Sup'] = np.expm1(r.conf_int().loc[t]) * 100
        linhas.append(linha)
    return linhas


h1linhas = []
for u in ['35'] + REPLIC:
    s = SER[u]
    h1linhas += h1(u, s['A'], s['N'], s['I'], FAL[u][1])
h1linhas += h1('pool', Ap, Np, Ip, pd.DatetimeIndex([]), offset=offsetPool)
H1 = pd.DataFrame(h1linhas)
H1.to_csv(f'{out}/h1.csv', index=False)
fmt = lambda r, s: f"{r[f'efeito{s}']:+.0f}% [{r[f'efeito{s}Inf']:+.0f}, {r[f'efeito{s}Sup']:+.0f}]"
H1['oddsIC'] = H1.apply(lambda r: f"{r['odds']:.2f} [{r['oddsInf']:.2f}, {r['oddsSup']:.2f}]", axis=1)
for s in 'ANI':
    H1[f'ef{s}'] = H1.apply(lambda r: fmt(r, s), axis=1)
print('\n=== H1: razão de chances de álcool [IC 95%] e efeito por série (Poisson) ===')
for t in TERMOS:
    print(f'\n-- {t}')
    print(H1[H1['termo'] == t][['unidade', 'oddsIC', 'p', 'efA', 'efN', 'efI']].round(4).to_string(index=False))
pool = H1[H1['unidade'] == 'Brasil sem SP'].set_index('termo')
est = H1[H1['unidade'].isin([NOMES[u] for u in REPLIC])]
crit = {}
for t in ['natal', 'jogo']:
    crit[t] = {'conjuntoICexclui1': bool(pool.loc[t, 'oddsInf'] > 1), 'estadosOdds>1': int((est[est['termo'] == t]['odds'] > 1).sum())}
h1ok = all(c['conjuntoICexclui1'] and c['estadosOdds>1'] >= 3 for c in crit.values())
print('\nCritério H1:', crit, '=> REPLICA' if h1ok else '=> NÃO REPLICA')


# ---------------------------------------------------------------- H2
def somasH2(s, fd):
    if len(fd) == 0:
        return None
    viz = pd.DatetimeIndex({x + pd.Timedelta(days=k) for x in fd for k in range(-35, 36)}).intersection(DIAS).difference(fd)
    F, V = s.loc[fd].sum(), s.loc[viz].sum()
    return {'Af': F['A'], 'Nf': F['N'], 'Tf': F.sum(), 'nf': len(fd), 'Av': V['A'], 'Nv': V['N'], 'Tv': V.sum(), 'nv': len(viz)}


def metricaH2(unidade, c, semanas):
    if c is None:
        return {'unidade': unidade, 'semanasFalha': 0, 'dLogOdds': np.nan, 'dLogVolume': np.nan, 'razao': np.nan, 'vale': False}
    dlo = np.log(c['Af'] / c['Nf']) - np.log(c['Av'] / c['Nv'])
    dlv = np.log(c['Tf'] / c['nf']) - np.log(c['Tv'] / c['nv'])
    return {'unidade': unidade, 'semanasFalha': semanas, 'pctAlcoolFalha': c['Af'] / (c['Af'] + c['Nf']),
            'pctAlcoolEmVolta': c['Av'] / (c['Av'] + c['Nv']), 'casosDiaFalha': c['Tf'] / c['nf'], 'casosDiaEmVolta': c['Tv'] / c['nv'],
            'dLogOdds': dlo, 'dLogVolume': dlv, 'razao': abs(dlo) / abs(dlv), 'vale': abs(dlo) < 0.5 * abs(dlv)}


h2linhas = [metricaH2(NOMES[u], somasH2(SER[u], FAL[u][1]), len(FAL[u][0])) for u in ['35'] + REPLIC]
somas = [somasH2(SER[u], FAL[u][1]) for u in incl]
somas = [c for c in somas if c is not None]
total = {k: sum(c[k] for c in somas) for k in somas[0]}
h2linhas.append(metricaH2('Brasil sem SP', total, int(sum(len(FAL[u][0]) for u in incl))))
H2 = pd.DataFrame(h2linhas)
H2.to_csv(f'{out}/h2.csv', index=False)
print('\n=== H2: falhas de registro x 5 semanas em volta ===')
print(H2.round(3).to_string(index=False))
h2ok = bool(H2.iloc[-1]['vale']) and int(H2[H2['unidade'].isin([NOMES[u] for u in REPLIC])]['vale'].sum()) >= 3
print('Critério H2:', '=> REPLICA' if h2ok else '=> NÃO REPLICA')


# ---------------------------------------------------------------- H3
def selecionar(score, k=30, exclusao=3):
    s = np.where(np.isfinite(score), score, -np.inf).astype(float)
    escolhidos = []
    for _ in range(k):
        i = int(np.argmax(s))
        if not np.isfinite(s[i]):
            break
        escolhidos.append(i)
        s[max(0, i - exclusao):i + exclusao + 1] = -np.inf
    return np.array(escolhidos)


def detectores(x):
    passado = pd.concat([x.shift(k) for k in [7, 14, 21, 28]], axis=1).median(axis=1)
    res = STL(x.to_numpy(), period=7, robust=True).fit().resid
    mad = np.median(np.abs(res - np.median(res)))
    return {'sazonalPassado': (x - passado).abs(), 'stl': pd.Series(np.abs(res) / mad, index=x.index)}


aval = DIAS[DIAS >= '2017-01-01']
B = np.array(sorted(set(cal.loc[cal['data'] != 'Confraternização Universal', 'dia']) | set(JOGOS)), dtype='datetime64[ns]')
distB = np.abs((aval.to_numpy()[:, None] - B[None, :]) / np.timedelta64(1, 'D')).min(axis=1)
anoNovo = np.asarray((aval.month == 1) & aval.day.isin([1, 2]))


def categorias(sel, fd):
    emFalha = aval.isin(fd)
    cat = np.where(emFalha, 'falha', np.where(anoNovo, 'anoNovo', np.where(distB <= 1, 'comportamento', 'outro')))
    return pd.Series(cat[sel]).value_counts(normalize=True).reindex(['falha', 'anoNovo', 'comportamento', 'outro'], fill_value=0.0)


rng = np.random.default_rng(0)
h3linhas, h3alertas, h3ok = [], [], {}
falhaPool = falhas(d[d['uf'].isin(incl)])
for unidade, s, fd, nsem in [('SP', SER['35'], FAL['35'][1], len(FAL['35'][0])),
                              ('Brasil sem SP', sum(SER[u] for u in incl), falhaPool[1], len(falhaPool[0]))]:
    tot = s.sum(axis=1)
    series = {'(a) log volume': np.log(tot.clip(lower=0.5)), '(b) log-odds álcool': np.log((s['A'] + 0.5) / (s['N'] + 0.5))}
    nulo = pd.DataFrame([categorias(selecionar(rng.random(len(aval))), fd) for _ in range(500)])
    p95falha, p95comp = nulo['falha'].quantile(0.95), nulo['comportamento'].quantile(0.95)
    fr = {}
    for nomeSerie, x in series.items():
        for det, score in detectores(x).items():
            sel = selecionar(score.reindex(aval).to_numpy())
            c = categorias(sel, fd)
            fr[(nomeSerie, det)] = c
            h3linhas.append({'unidade': unidade, 'semanasFalhaAval': int(sum(1 for w in (FAL['35'][0] if unidade == 'SP' else falhaPool[0]) if w >= pd.Timestamp('2017-01-01'))),
                             'serie': nomeSerie, 'detector': det, **c.round(3).to_dict(),
                             'nuloP95falha': round(p95falha, 3), 'nuloP95comportamento': round(p95comp, 3)})
            h3alertas += [{'unidade': unidade, 'serie': nomeSerie, 'detector': det, 'ordem': j + 1, 'dia': aval[i].date()} for j, i in enumerate(sel)]
    ok = {}
    for det in ['sazonalPassado', 'stl']:
        a, b = fr[('(a) log volume', det)], fr[('(b) log-odds álcool', det)]
        ok[det] = {'P1 falha(b)<falha(a) e <=p95': bool(b['falha'] < a['falha'] and b['falha'] <= p95falha),
                   'P2 comport(b)>comport(a)': bool(b['comportamento'] > a['comportamento'])}
    h3ok[unidade] = ok
H3 = pd.DataFrame(h3linhas)
H3.to_csv(f'{out}/h3.csv', index=False)
pd.DataFrame(h3alertas).to_csv(f'{out}/h3_alertas.csv', index=False)
print('\n=== H3: frações dos 30 alertas por categoria (2017-2024) ===')
print(H3.to_string(index=False))
for unidade, ok in h3ok.items():
    vale = all(all(v.values()) for v in ok.values())
    print(f'Critério H3 {unidade}:', ok, '=> VALE' if vale else '=> NÃO VALE')
