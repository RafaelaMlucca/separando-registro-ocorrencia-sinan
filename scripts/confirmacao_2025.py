"""Confirmação em 2025 do escore binomial de composição (HIPOTESES.md, commit 67743ed).

Uso: python scripts/confirmacao_2025.py <raiz do repositório> <pasta de saída>
"""
import sys
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL

warnings.filterwarnings('ignore')
root, out = sys.argv[1], sys.argv[2]
INICIO, FIM = pd.Timestamp('2011-01-01'), pd.Timestamp('2025-09-28')
DIAS = pd.date_range(INICIO, FIM)
SEMANAS = pd.date_range('2011-01-09', FIM, freq='W-SUN')
AVAL = pd.date_range('2025-01-01', FIM)
ATRASO = pd.date_range('2025-09-01', FIM)
K = 10
CONFIRMATORIAS = ['SP', 'Brasil sem SP']
UNIDADES = {'35': 'SP', '31': 'MG', '33': 'RJ', '41': 'PR', '43': 'RS'}
cal = pd.read_csv(f'{root}/data/calendario.csv', parse_dates=['dia'])

# ---------------------------------------------------------------- dados (mesmo recorte, agora até 28/09/2025)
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


# regra de qualidade com o mesmo período da replicação (2011-2024), para manter o mesmo conjunto
ign = {u: s.loc[:'2024-12-31', 'I'].sum() / s.loc[:'2024-12-31'].to_numpy().sum() for u, s in SER.items()}
incl = [u for u in SER if u != '35' and ign[u] <= 0.40]
unidades = [(nome, SER[u], *diasFalha(d[d['uf'] == u])) for u, nome in UNIDADES.items()]
unidades.append(('Brasil sem SP', sum(SER[u] for u in incl), *diasFalha(d[d['uf'].isin(incl)])))


# ---------------------------------------------------------------- escores (iguais aos da análise exploratória)
def zBinomial(A, N, defasagens):
    n = A + N
    aRef = sum(A.shift(k) for k in defasagens)
    nRef = sum(n.shift(k) for k in defasagens)
    p = aRef / nRef
    z = (A - n * p) / np.sqrt(n * p * (1 - p) * (1 + n / nRef))
    return z.where((n > 0) & (p > 0) & (p < 1))


def escores(s):
    x = np.log(s.sum(axis=1).clip(lower=0.5))
    passado = pd.concat([x.shift(k) for k in [7, 14, 21, 28]], axis=1).median(axis=1)
    res = STL(x.to_numpy(), period=7, robust=True).fit().resid
    mad = np.median(np.abs(res - np.median(res)))
    return {'causal': {'volume': (x - passado).abs(), 'composicao': zBinomial(s['A'], s['N'], [7, 14, 21, 28]).abs()},
            'retrospectivo': {'volume': pd.Series(np.abs(res) / mad, index=x.index),
                              'composicao': zBinomial(s['A'], s['N'], [-28, -21, -14, -7, 7, 14, 21, 28]).abs()}}


# ---------------------------------------------------------------- avaliação
def selecionar(score, k=K, exclusao=3):
    s = np.where(np.isfinite(score), score, -np.inf).astype(float)
    escolhidos = []
    for _ in range(k):
        i = int(np.argmax(s))
        if not np.isfinite(s[i]):
            break
        escolhidos.append(i)
        s[max(0, i - exclusao):i + exclusao + 1] = -np.inf
    return np.array(escolhidos)


B = np.array(sorted(set(cal.loc[cal['data'] != 'Confraternização Universal', 'dia'])), dtype='datetime64[ns]')
distB = np.abs((AVAL.to_numpy()[:, None] - B[None, :]) / np.timedelta64(1, 'D')).min(axis=1)
anoNovo = np.asarray((AVAL.month == 1) & AVAL.day.isin([1, 2]))
CATS = ['falha', 'atraso', 'anoNovo', 'comportamento', 'outro']


def categorias(sel, fd):
    cat = np.where(AVAL.isin(fd), 'falha', np.where(AVAL.isin(ATRASO), 'atraso',
                   np.where(anoNovo, 'anoNovo', np.where(distB <= 1, 'comportamento', 'outro'))))
    return pd.Series(cat[sel]).value_counts(normalize=True).reindex(CATS, fill_value=0.0)


print('Datas de comportamento no período:', sorted({str(pd.Timestamp(b).date()) for b in B if AVAL[0] <= b <= AVAL[-1]}))
rng = np.random.default_rng(0)
linhas, alertas, veredito = [], [], {}
for nome, s, semanas, fd in unidades:
    nulo = pd.DataFrame([categorias(selecionar(rng.random(len(AVAL))), fd) for _ in range(500)])
    p95comp = nulo['comportamento'].quantile(0.95)
    ignorado = {a: s.loc[str(a), 'I'].sum() / s.loc[str(a)].to_numpy().sum() for a in (2024, 2025)}
    ok = {}
    for par, dets in escores(s).items():
        fr = {}
        for serie, score in dets.items():
            sel = selecionar(score.reindex(AVAL).to_numpy())
            fr[serie] = categorias(sel, fd)
            alertas += [{'unidade': nome, 'par': par, 'serie': serie, 'ordem': j + 1, 'dia': AVAL[i].date()} for j, i in enumerate(sel)]
            linhas.append({'unidade': nome, 'par': par, 'serie': serie, 'semanasFalha2025': int((semanas >= AVAL[0]).sum()),
                           'casosClassificadosDia2025': round(float((s['A'] + s['N']).loc[AVAL].mean()), 1),
                           'pctIgnorado2024': round(ignorado[2024], 3), 'pctIgnorado2025': round(ignorado[2025], 3),
                           **fr[serie].round(2).to_dict(), 'nuloP95comportamento': round(p95comp, 2)})
        regVol = fr['volume']['falha'] + fr['volume']['atraso']
        regComp = fr['composicao']['falha'] + fr['composicao']['atraso']
        c1 = 'não testável' if regVol == 0 else bool(regComp < regVol)
        c2 = bool(fr['composicao']['comportamento'] > fr['volume']['comportamento'] and fr['composicao']['comportamento'] > p95comp)
        ok[par] = {'C1': c1, 'C2': c2}
    veredito[nome] = ok

tab = pd.DataFrame(linhas)
tab.to_csv(f'{out}/confirmacao_2025.csv', index=False)
pd.DataFrame(alertas).to_csv(f'{out}/confirmacao_2025_alertas.csv', index=False)
pd.set_option('display.width', 250)
for nome in tab['unidade'].unique():
    t = tab[tab['unidade'] == nome]
    r = t.iloc[0]
    tipo = 'CONFIRMATÓRIA' if nome in CONFIRMATORIAS else 'descritiva'
    print(f"\n=== {nome} ({tipo}) | {r['casosClassificadosDia2025']} casos classificados/dia | {r['semanasFalha2025']} semanas de falha em 2025 "
          f"| ignorado 2024 {r['pctIgnorado2024']} -> 2025 {r['pctIgnorado2025']} | acaso p95 comportamento {r['nuloP95comportamento']}")
    print(t[['par', 'serie'] + CATS].to_string(index=False))
    print('   critérios:', veredito[nome])

confirma = {u: all((v['C1'] is True or v['C1'] == 'não testável') and v['C2'] for v in veredito[u].values()) for u in CONFIRMATORIAS}
n = sum(confirma.values())
print('\nConfirma por unidade:', confirma, '=>', {2: 'CONFIRMADO', 1: 'PARCIAL', 0: 'NÃO CONFIRMADO'}[n])
