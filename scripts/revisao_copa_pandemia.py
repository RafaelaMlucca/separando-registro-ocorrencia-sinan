"""Conferência de números do artigo que não saíam de nenhum script (HIPOTESES.md, seção de 23/11/2026).

1. Copa (SP): o modelo do notebook 05, com e sem os dias em semana de falha de registro, e a posição do
   efeito do dia de jogo entre os placebos (datas deslocadas em múltiplos de 364 dias). Compara a regra de
   cobertura (a do artigo) com a regra antiga do notebook 01, pela queda de casos.
2. Pandemia (SP): municípios notificantes por semana antes e durante 16/03 a 31/05/2020.

Uso: python scripts/revisao_copa_pandemia.py <raiz do repositório> <pasta de saída>
"""
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

import comum as c

warnings.filterwarnings('ignore')
root, out = sys.argv[1], sys.argv[2]
dias = pd.date_range(c.INICIO, c.FIM_PRINCIPAL)
d = c.carregar(root, c.FIM_PRINCIPAL)
cal = c.lerCalendario(root)
sp = d[d['uf'] == '35']
total = sp.groupby('DT_OCORRENCIA').size().reindex(dias, fill_value=0)
semFalha, diasFalha = c.falhas(sp, dias)
PERIODOS = [('2014-06-12', '2014-07-13'), ('2018-06-14', '2018-07-15'), ('2022-11-20', '2022-12-18')]
FORMULA = 'casos ~ copaVespera + copa + copa1 + periodoCopa + anoNovo + natal + feriado + anoNovo1 + natal1 + feriado1 + C(dow) + C(ym)'
TERMOS = ['copaVespera', 'copa', 'copa1', 'periodoCopa']


def montar(diasJogo):
    df = pd.DataFrame({'casos': total})
    df['copa'] = df.index.isin(diasJogo).astype(int)
    df['copaVespera'] = df['copa'].shift(-1, fill_value=0)
    df['copa1'] = df['copa'].shift(1, fill_value=0)
    df['periodoCopa'] = 0
    for a, b in PERIODOS:
        df.loc[a:b, 'periodoCopa'] = 1
    df['periodoCopa'] = df['periodoCopa'] * (1 - df[['copa', 'copaVespera', 'copa1']].max(axis=1))
    df['anoNovo'] = ((df.index.month == 1) & (df.index.day == 1)).astype(int)
    df['natal'] = ((df.index.month == 12) & (df.index.day == 25)).astype(int)
    df['feriado'] = (df.index.isin(cal['dia']) & (df['anoNovo'] == 0) & (df['natal'] == 0)).astype(int)
    for col in ['anoNovo', 'natal', 'feriado']:
        df[f'{col}1'] = df[col].shift(1, fill_value=0)
    df['dow'] = df.index.dayofweek
    df['ym'] = df.index.to_period('M').astype(str)
    return df


def ajustar(dados, formula=FORMULA):
    return smf.poisson(formula, data=dados).fit(disp=False, cov_type='HAC', cov_kwds={'maxlags': 14})


# regra antiga do notebook 01, pela queda de casos (circular; só para comparar com a regra de cobertura)
semanal = total.resample('W-SUN').sum().loc['2011-01-09':]
quedaCasos = semanal.index[(semanal < 0.65 * semanal.shift(1).rolling(13, min_periods=8).median()).to_numpy()]
quedaCasos = quedaCasos[quedaCasos <= c.FIM_PRINCIPAL]  # a última semana de 2024 está truncada
diasQueda = pd.DatetimeIndex(sorted({w - pd.Timedelta(days=k) for w in quedaCasos for k in range(7)})).intersection(dias)

linhas, placebos = [], []
for amostra, retirar in [('todos os dias', pd.DatetimeIndex([])), ('sem semanas de falha (cobertura)', diasFalha),
                         ('sem semanas de queda de casos (regra antiga)', diasQueda)]:
    base = montar(c.JOGOS).drop(retirar)
    aj = ajustar(base)
    ic = aj.conf_int()
    for t in TERMOS:
        linhas.append({'amostra': amostra, 'dias': len(base), 'termo': t, 'efeitoPct': np.expm1(aj.params[t]) * 100,
                       'icInf': np.expm1(ic.loc[t, 0]) * 100, 'icSup': np.expm1(ic.loc[t, 1]) * 100, 'p': aj.pvalues[t]})
    real = np.expm1(aj.params['copa']) * 100
    for k in [k for k in range(-13, 14) if k != 0]:
        datas = c.JOGOS + pd.Timedelta(days=364 * k)
        longe = np.abs((datas.to_numpy()[:, None] - c.JOGOS.to_numpy()[None, :]) / np.timedelta64(1, 'D')).min(axis=1) > 7
        datas = datas[(datas >= c.INICIO) & (datas <= c.FIM_PRINCIPAL) & longe]
        if len(datas) < 10:
            continue
        ajp = ajustar(base.assign(placebo=base.index.isin(datas).astype(int)), FORMULA + ' + placebo')
        placebos.append({'amostra': amostra, 'k': k, 'datas': len(datas), 'placeboPct': np.expm1(ajp.params['placebo']) * 100,
                         'p': ajp.pvalues['placebo'], 'efeitoRealPct': real})
copa = pd.DataFrame(linhas)
copa.to_csv(f'{out}/copa_sem_falhas.csv', index=False)
plac = pd.DataFrame(placebos)
plac.to_csv(f'{out}/copa_sem_falhas_placebos.csv', index=False)
pd.set_option('display.width', 200)
print(f'Semanas de falha em SP pela cobertura: {len(semFalha)} ({len(diasFalha)} dias); pela queda de casos: {len(quedaCasos)}')
print('Semanas só na regra de casos:', [str(w.date()) for w in quedaCasos.difference(semFalha)])
print('Semanas só na regra de cobertura:', [str(w.date()) for w in semFalha.difference(quedaCasos)])
print('\n=== Copa (SP): efeito sobre o total de notificações, Poisson com HAC 14 ===')
print(copa.round(3).to_string(index=False))
print('\n=== placebos ===')
for amostra, g in plac.groupby('amostra', sort=False):
    real = g['efeitoRealPct'].iloc[0]
    maiores = int((g['placeboPct'] >= real).sum())
    print(f'{amostra}: efeito real {real:+.1f}%; placebos com efeito >= real: {maiores} de {len(g)} '
          f'(p por posição = {(maiores + 1) / (len(g) + 1):.3f}); placebos com p < 0,05: {int((g["p"] < 0.05).sum())} de {len(g)}; '
          f'maior |placebo| = {g["placeboPct"].abs().max():.1f}%')

# ---------------------------------------------------------------- pandemia: cobertura
mun = sp.groupby('semNotif')['COD_MUNICIPIO_NOTIFIC'].nunique()
antes, durante = mun.loc['2020-01-05':'2020-03-15'], mun.loc['2020-03-22':'2020-05-31']
casosSem = total.resample('W-SUN').sum()
cob = pd.DataFrame([{'periodo': 'semanas de 30/12/2019 a 15/03/2020', 'semanas': len(antes), 'municipiosNotificantesMedia': antes.mean(),
                     'casosPorSemana': casosSem.loc['2020-01-05':'2020-03-15'].mean()},
                    {'periodo': 'semanas de 16/03 a 31/05/2020', 'semanas': len(durante), 'municipiosNotificantesMedia': durante.mean(),
                     'casosPorSemana': casosSem.loc['2020-03-22':'2020-05-31'].mean()}])
cob.to_csv(f'{out}/pandemia_municipios.csv', index=False)
print('\n=== Pandemia (SP): municípios notificantes por semana ===')
print(cob.round(1).to_string(index=False))
print(f'variação dos municípios notificantes: {durante.mean() / antes.mean() - 1:+.1%}')
print(f'observado de 16/03 a 31/05/2020: {int(total.loc["2020-03-16":"2020-05-31"].sum())} notificações')
