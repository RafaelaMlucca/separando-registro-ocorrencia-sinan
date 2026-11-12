"""Análise exploratória pós-replicação (HIPOTESES.md, commit 51a7ea1): escore binomial de composição.

Uso: python scripts/exploratoria_zscore.py <raiz do repositório> <pasta de saída>
"""
import sys
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL

warnings.filterwarnings('ignore')
root, out = sys.argv[1], sys.argv[2]
INICIO, FIM = pd.Timestamp('2011-01-01'), pd.Timestamp('2024-12-31')
DIAS = pd.date_range(INICIO, FIM)
SEMANAS = pd.date_range('2011-01-09', '2024-12-29', freq='W-SUN')
UNIDADES = {'35': 'SP', '31': 'MG', '33': 'RJ', '41': 'PR', '43': 'RS'}
JOGOS = pd.to_datetime(['2014-06-12', '2014-06-17', '2014-06-23', '2014-06-28', '2014-07-04', '2014-07-08', '2014-07-12',
                        '2018-06-17', '2018-06-22', '2018-06-27', '2018-07-02', '2018-07-06',
                        '2022-11-24', '2022-11-28', '2022-12-02', '2022-12-05', '2022-12-09'])
cal = pd.read_csv(f'{root}/data/calendario.csv', parse_dates=['dia'])

# ---------------------------------------------------------------- dados (mesmo recorte de replicacao_alcool.py)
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


def diasFalha(sub):
    mun = sub.groupby('semNotif')['COD_MUNICIPIO_NOTIFIC'].nunique().reindex(SEMANAS, fill_value=0)
    ref = mun.shift(1).rolling(13, min_periods=8).median()
    sem = mun.index[(mun < 0.65 * ref).to_numpy()]
    return sem, pd.DatetimeIndex(sorted({w - pd.Timedelta(days=k) for w in sem for k in range(7)})).intersection(DIAS)


ign = {u: s['I'].sum() / s.to_numpy().sum() for u, s in SER.items()}
incl = [u for u in SER if u != '35' and ign[u] <= 0.40]
unidades = [(nome, SER[u], *diasFalha(d[d['uf'] == u])) for u, nome in UNIDADES.items()]
unidades.append(('Brasil sem SP', sum(SER[u] for u in incl), *diasFalha(d[d['uf'].isin(incl)])))


# ---------------------------------------------------------------- escores
def zBinomial(A, N, defasagens):
    n = A + N
    aRef = sum(A.shift(k) for k in defasagens)
    nRef = sum(n.shift(k) for k in defasagens)
    p = aRef / nRef
    z = (A - n * p) / np.sqrt(n * p * (1 - p) * (1 + n / nRef))
    return z.where((n > 0) & (p > 0) & (p < 1))


def volume(x):
    passado = pd.concat([x.shift(k) for k in [7, 14, 21, 28]], axis=1).median(axis=1)
    res = STL(x.to_numpy(), period=7, robust=True).fit().resid
    mad = np.median(np.abs(res - np.median(res)))
    return {'volume: baseline causal': (x - passado).abs(), 'volume: STL': pd.Series(np.abs(res) / mad, index=x.index)}


CAUSAL = [7, 14, 21, 28]
CENTRADO = [-28, -21, -14, -7, 7, 14, 21, 28]


def escores(s):
    zc, zr = zBinomial(s['A'], s['N'], CAUSAL), zBinomial(s['A'], s['N'], CENTRADO)
    return {**volume(np.log(s.sum(axis=1).clip(lower=0.5))),
            'composição: |z| causal': zc.abs(), 'composição: |z| retrospectivo': zr.abs(),
            'composição: z+ causal': zc, 'composição: z+ retrospectivo': zr}


# ---------------------------------------------------------------- avaliação (igual à H3)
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


aval = DIAS[DIAS >= '2017-01-01']
B = np.array(sorted(set(cal.loc[cal['data'] != 'Confraternização Universal', 'dia']) | set(JOGOS)), dtype='datetime64[ns]')
distB = np.abs((aval.to_numpy()[:, None] - B[None, :]) / np.timedelta64(1, 'D')).min(axis=1)
anoNovo = np.asarray((aval.month == 1) & aval.day.isin([1, 2]))


def categorias(sel, fd):
    cat = np.where(aval.isin(fd), 'falha', np.where(anoNovo, 'anoNovo', np.where(distB <= 1, 'comportamento', 'outro')))
    return pd.Series(cat[sel]).value_counts(normalize=True).reindex(['falha', 'anoNovo', 'comportamento', 'outro'], fill_value=0.0)


rng = np.random.default_rng(0)
linhas = []
for nome, s, semanas, fd in unidades:
    nulo = pd.DataFrame([categorias(selecionar(rng.random(len(aval))), fd) for _ in range(500)])
    for det, score in escores(s).items():
        c = categorias(selecionar(score.reindex(aval).to_numpy()), fd)
        linhas.append({'unidade': nome, 'casosClassificadosDia': round(float((s['A'] + s['N']).loc[aval].mean()), 1),
                       'semanasFalhaAval': int((semanas >= aval[0]).sum()), 'detector': det, **c.round(3).to_dict(),
                       'nuloP95falha': round(nulo['falha'].quantile(0.95), 3),
                       'nuloP95comportamento': round(nulo['comportamento'].quantile(0.95), 3)})
tab = pd.DataFrame(linhas)
tab.to_csv(f'{out}/exploratoria_zscore.csv', index=False)
pd.set_option('display.width', 250)
for nome in tab['unidade'].unique():
    t = tab[tab['unidade'] == nome]
    print(f"\n=== {nome} | {t['casosClassificadosDia'].iloc[0]} casos classificados/dia | {t['semanasFalhaAval'].iloc[0]} semanas de falha em 2017-24 "
          f"| acaso p95: falha {t['nuloP95falha'].iloc[0]}, comportamento {t['nuloP95comportamento'].iloc[0]}")
    print(t[['detector', 'falha', 'anoNovo', 'comportamento', 'outro']].to_string(index=False))
