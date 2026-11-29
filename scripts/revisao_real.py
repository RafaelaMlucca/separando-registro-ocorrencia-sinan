"""Etapa 8 (HIPOTESES.md, seção de 25/11/2026): R2, R4 e R5. Descritivo; o método (painel.py) não muda.

R2. Distorção com todas as semanas: quanto a série muda nos dados reais, a partir de real_semanas.csv.
R4. Efeito da Copa em SP por edição (2014, 2018, novembro e dezembro de 2022), na série observada e na corrigida.
R5. Diagnóstico das falhas reais de SP: queda por grupo de município nos episódios de 2019 e de 2020, no
    recorte e no controle, e os municípios com maior déficit na camada 2.

Uso: python scripts/revisao_real.py <raiz> <pasta de saída>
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
pd.set_option('display.width', 250)
pd.set_option('display.max_rows', 300)

# ---------------------------------------------------------------- R2: distorção com todas as semanas
sem = pd.read_csv(f'{root}/resultados/painel/real_semanas.csv', parse_dates=['fimSemana'])
sem = sem[sem['fimSemana'] >= p.AVAL_INI].copy()
sem['mudanca'] = (sem['corrigido'] - sem['observado']).abs() / sem['observado']
r2 = []
for un, g in sem.groupby('unidade', sort=False):
    intacta = g['completude'] >= 0.9
    r2.append({'unidade': un, 'semanas': len(g), 'mudancaMediaTodas': g['mudanca'].mean(), 'mudancaMedianaTodas': g['mudanca'].median(),
               'semanasCompletude90ouMais': int(intacta.sum()), 'mudancaMediaCompletude90ouMais': g.loc[intacta, 'mudanca'].mean(),
               'fracaoAcimaDe1Pct': (g['mudanca'] > 0.01).mean(), 'fracaoAcimaDe5Pct': (g['mudanca'] > 0.05).mean(),
               'fracaoAcimaDe10Pct': (g['mudanca'] > 0.10).mean(),
               # acrescentado depois da primeira rodada: quanto do volume corrigido está nas semanas com completude < 0,9
               'fracaoDaCorrecaoNasSemanasAbaixoDe90': (g['corrigido'] - g['observado'])[~intacta].sum() / (g['corrigido'] - g['observado']).sum()})
r2 = pd.DataFrame(r2)
r2.to_csv(f'{out}/r2_mudanca_todas_as_semanas.csv', index=False)
print('=== R2: |corrigido - observado| / observado por semana, 2018-2024, dados reais ===')
print(r2.round(4).to_string(index=False))

# acrescentado depois da primeira rodada: quanto a camada 2 repõe em SP antes e durante o início da pandemia (o artigo
# comparava a queda com a do número de municípios notificantes, sem dizer o que o painel de municípios fazia no período)
sp = sem[sem['unidade'] == 'SP']
for rotulo, a_, b_ in [('30/12/2019 a 15/03/2020', '2020-01-05', '2020-03-15'), ('16/03 a 31/05/2020', '2020-03-22', '2020-05-31')]:
    g = sp[(sp['fimSemana'] >= a_) & (sp['fimSemana'] <= b_)]
    print(f'SP, semanas de {rotulo}: {len(g)} semanas; camada 2 repõe {g["municipios"].sum() / g["observado"].sum():.1%} do volume; '
          f'observado por semana {g["observado"].mean():.0f}; corrigido por semana {g["corrigido"].mean():.0f}')

# ---------------------------------------------------------------- dados de SP
d = p.carregar(root, c.FIM_PRINCIPAL)
calend = c.lerCalendario(root)
dias = pd.date_range(c.INICIO, c.FIM_PRINCIPAL)
u = p.unidades(d, c.FIM_PRINCIPAL, ['SP'])[0]
cal = p.calibrar(u)
full = p.corrigir(u, cal)
obsT, corT = full['observada'].sum(axis=1), full['corrigida'].sum(axis=1)

# ---------------------------------------------------------------- R4: Copa por edição
PERIODOS = [('2014-06-12', '2014-07-13'), ('2018-06-14', '2018-07-15'), ('2022-11-20', '2022-12-18')]
RESTO = 'copaVespera + copa1 + periodoCopa + anoNovo + natal + feriado + anoNovo1 + natal1 + feriado1 + C(dow) + C(ym)'
EDICOES = {'copa2014': [x for x in c.JOGOS if x.year == 2014], 'copa2018': [x for x in c.JOGOS if x.year == 2018],
           'copa2022nov': [x for x in c.JOGOS if x.year == 2022 and x.month == 11],
           'copa2022dez': [x for x in c.JOGOS if x.year == 2022 and x.month == 12]}


def montar(serie, diasJogo=c.JOGOS):
    df = pd.DataFrame({'casos': serie}, index=dias)
    df['copa'] = df.index.isin(diasJogo).astype(int)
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
    for nome, datas in EDICOES.items():
        df[nome] = df.index.isin(datas).astype(int)
    df['dow'] = df.index.dayofweek
    df['ym'] = df.index.to_period('M').astype(str)
    return df


def ajustar(base, termos):
    return smf.glm(f'casos ~ {" + ".join(termos)} + {RESTO}', data=base, family=sm.families.Poisson()).fit(cov_type='HAC', cov_kwds={'maxlags': 14})


SERIES = [('observada', obsT), ('corrigida', corT)]
semCopa22 = ~((dias.year == 2022) & (dias.month >= 11))
linhas = []
for modelo, ini, termos, filtro in [
        ('agregado, 2011-2024', '2011-01-01', ['copa'], None),
        ('por edição, 2011-2024', '2011-01-01', list(EDICOES), None),
        ('agregado, sem nov. e dez. de 2022', '2011-01-01', ['copa'], semCopa22),
        ('agregado, 2016-2024', '2016-01-01', ['copa'], None),
        ('por edição, 2016-2024', '2016-01-01', ['copa2018', 'copa2022nov', 'copa2022dez'], None)]:
    for nome, serie in SERIES:
        base = montar(serie)
        if filtro is not None:
            base = base[filtro]
        base = base.loc[ini:]
        aj = ajustar(base, termos)
        ic = aj.conf_int()
        for t in termos:
            linhas.append({'modelo': modelo, 'serie': nome, 'termo': t, 'jogos': int(base[t].sum()), 'dias': len(base),
                           'efeitoPct': np.expm1(aj.params[t]) * 100, 'icInf': np.expm1(ic.loc[t, 0]) * 100,
                           'icSup': np.expm1(ic.loc[t, 1]) * 100, 'p': aj.pvalues[t]})
copa = pd.DataFrame(linhas)
copa.to_csv(f'{out}/r4_copa_por_edicao.csv', index=False)
print('\n=== R4: efeito do dia de jogo sobre o total diário de SP (Poisson, HAC 14) ===')
larga = copa.pivot_table(index=['modelo', 'termo', 'jogos'], columns='serie', values=['efeitoPct', 'icInf', 'icSup'], sort=False)
larga[('diferenca', 'pontos')] = larga[('efeitoPct', 'corrigida')] - larga[('efeitoPct', 'observada')]
print(larga.round(1).to_string())

# Verificação feita DEPOIS de ver o resultado acima (não estava no plano): os efeitos de 2014 e de 2018 mudam com a
# correção porque véspera, dia seguinte e período da Copa são termos comuns às três edições? Abrindo esses termos
# por edição, cada Copa passa a ser comparada só com os seus próprios meses.
sep = []
for nome, serie in SERIES:
    base = montar(serie)
    termos = list(EDICOES)
    for ano in (2014, 2018, 2022):
        doAno = (base.index.year == ano).astype(int)
        for col in ('copaVespera', 'copa1', 'periodoCopa'):
            base[f'{col}{ano}'] = base[col] * doAno
            termos.append(f'{col}{ano}')
    aj = smf.glm(f'casos ~ {" + ".join(termos)} + anoNovo + natal + feriado + anoNovo1 + natal1 + feriado1 + C(dow) + C(ym)', data=base,
                 family=sm.families.Poisson()).fit(cov_type='HAC', cov_kwds={'maxlags': 14})
    ic = aj.conf_int()
    for t in termos:
        sep.append({'serie': nome, 'termo': t, 'efeitoPct': np.expm1(aj.params[t]) * 100, 'icInf': np.expm1(ic.loc[t, 0]) * 100,
                    'icSup': np.expm1(ic.loc[t, 1]) * 100})
sep = pd.DataFrame(sep)
sep.to_csv(f'{out}/r4_copa_termos_por_edicao.csv', index=False)
print('\n=== R4, verificação pós-hoc: todos os termos da Copa abertos por edição ===')
print(sep.pivot_table(index='termo', columns='serie', values=['efeitoPct', 'icInf', 'icSup'], sort=False).round(1).to_string())

# o que a correção muda em volta dos jogos de 2022 (casos por dia, observado e corrigido)
print('\nNovembro e dezembro de 2022, média diária por trecho (observada, corrigida):')
for a, b in [('2022-11-01', '2022-11-10'), ('2022-11-11', '2022-11-30'), ('2022-12-01', '2022-12-31')]:
    k = (dias >= a) & (dias <= b)
    print(f'  {a} a {b}: {obsT[k].mean():.1f}, {corT[k].mean():.1f}')
k = dias.isin(c.JOGOS)
print('dias de jogo, observada e corrigida:', [(str(x.date()), int(o), round(float(v), 1)) for x, o, v in zip(dias[k], obsT[k], corT[k])])
for ano in (2014, 2018, 2022):
    k = np.asarray(dias.year == ano)
    print(f'  {ano}: correção total do ano {corT[k].sum() / obsT[k].sum() - 1:+.2%}; nos meses da Copa: '
          + ', '.join(f'{m}: {corT[k & (dias.month == m)].sum() / obsT[k & (dias.month == m)].sum() - 1:+.2%}'
                      for m in ((6, 7) if ano != 2022 else (11, 12))))

# placebos (datas deslocadas em múltiplos de 364 dias), como em revisao_copa_pandemia.py, nas duas séries
plac = []
for nome, serie in SERIES:
    base = montar(serie)
    real = np.expm1(ajustar(base, ['copa']).params['copa']) * 100
    for kk in [x for x in range(-13, 14) if x != 0]:
        datas = c.JOGOS + pd.Timedelta(days=364 * kk)
        longe = np.abs((datas.to_numpy()[:, None] - c.JOGOS.to_numpy()[None, :]) / np.timedelta64(1, 'D')).min(axis=1) > 7
        datas = datas[(datas >= c.INICIO) & (datas <= c.FIM_PRINCIPAL) & longe]
        if len(datas) < 10:
            continue
        ajp = ajustar(base.assign(placebo=base.index.isin(datas).astype(int)), ['copa', 'placebo'])
        plac.append({'serie': nome, 'k': kk, 'datas': len(datas), 'placeboPct': np.expm1(ajp.params['placebo']) * 100,
                     'p': ajp.pvalues['placebo'], 'efeitoRealPct': real})
plac = pd.DataFrame(plac)
plac.to_csv(f'{out}/r4_copa_placebos.csv', index=False)
print('\n=== R4: placebos ===')
for nome, g in plac.groupby('serie', sort=False):
    real = g['efeitoRealPct'].iloc[0]
    maiores = int((g['placeboPct'] >= real).sum())
    print(f'{nome}: efeito real {real:+.1f}%; placebos com efeito >= real: {maiores} de {len(g)} (p por posição = {(maiores + 1) / (len(g) + 1):.3f}); '
          f'placebos com p < 0,05: {int((g["p"] < 0.05).sum())} de {len(g)}; maior placebo = {g["placeboPct"].max():+.1f}%')

# ---------------------------------------------------------------- R5: diagnóstico das falhas reais de SP
CAPITAL = '355030'
EPISODIOS = {'2019': ('2019-11-11', '2019-12-15'), '2020': ('2020-10-12', '2020-11-29')}
gap = full['lacuna']
dentroGap = np.zeros(len(u.n), bool)
dentroGap[u.dentro] = gap[u.s[u.dentro]]
dentroGapC = np.zeros(len(u.nC), bool)
dentroGapC[u.dentroC] = gap[u.sC[u.dentroC]]


def porSemanaMunicipio(sem_, mun, n, dentro):
    return np.bincount(sem_[dentro] * u.M + mun[dentro], weights=n[dentro], minlength=u.W * u.M).reshape(u.W, u.M)


R = porSemanaMunicipio(u.sem, u.mun, u.n, u.dentro)                          # recorte, por semana de notificação e município
K = porSemanaMunicipio(u.semC, u.munC, u.nC, u.dentroC)                      # controle
semanaDe = lambda dia: int(np.searchsorted(u.fimSemana, pd.Timestamp(dia)))  # semana (seg-dom) que contém o dia
ehCapital = np.asarray(u.municipios == CAPITAL)
diag, rng = [], np.random.default_rng(20261125)
for nome, (a, b) in EPISODIOS.items():
    w0, w1 = semanaDe(a), semanaDe(b)
    ref = np.arange(w0 - 13, w0)
    grande = (np.median((R + K)[ref], axis=0) >= 5) & ~ehCapital
    grupos = {'capital': ehCapital, 'demais com mediana de 5 ou mais por semana': grande, 'outros municípios': ~ehCapital & ~grande,
              'todos': np.ones(u.M, bool)}
    munRef = ((R + K)[ref] > 0).sum(axis=1)
    for w in range(w0, w1 + 1):
        for g, m in grupos.items():
            linha = {'episodio': nome, 'fimSemana': u.fimSemana[w].date(), 'grupo': g, 'municipios': int(m.sum())}
            for rot, X in (('recorte', R), ('controle', K)):
                base = np.median(X[ref][:, m].sum(axis=1))
                linha[f'{rot}Semana'] = X[w, m].sum()
                linha[f'{rot}Referencia'] = base
                linha[f'{rot}Razao'] = X[w, m].sum() / base
            diag.append(linha)
        # acréscimo ao plano (feito ao escrever o script, antes de ver qualquer saída): a queda no número de municípios
        # notificantes é a que se espera de uma perda geral? Afino cada semana de referência na razão da semana e conto.
        razao = (R + K)[w].sum() / np.median((R + K)[ref].sum(axis=1))
        sim = [(rng.binomial((R + K)[v].astype(np.int64), min(razao, 1.0)) > 0).sum() for v in ref for _ in range(40)]
        diag.append({'episodio': nome, 'fimSemana': u.fimSemana[w].date(), 'grupo': 'municípios notificantes', 'municipios': int(((R + K)[w] > 0).sum()),
                     'recorteReferencia': float(np.median(munRef)), 'recorteRazao': razao, 'controleSemana': float(np.mean(sim)),
                     'controleReferencia': float(np.quantile(sim, 0.05)), 'controleRazao': float(np.quantile(sim, 0.95))})
diag = pd.DataFrame(diag)
diag.to_csv(f'{out}/r5_sp_episodios.csv', index=False)
print('\n=== R5: razão entre a semana e a mediana das 13 semanas anteriores ao episódio (SP, por data de notificação) ===')
t = diag[diag['grupo'] != 'municípios notificantes']
print(t.pivot_table(index=['episodio', 'fimSemana'], columns='grupo', values=['recorteRazao', 'controleRazao'], sort=False).round(2).to_string())
print('\nFaixa das razões por episódio e grupo (mínimo e máximo entre as semanas):')
print(t.groupby(['episodio', 'grupo'], sort=False)[['recorteRazao', 'controleRazao']].agg(['min', 'max']).round(2).to_string())
print('\nMunicípios notificantes: observado na semana, mediana da referência, e o que uma perda geral na razão da semana daria (média, p5, p95):')
t = diag[diag['grupo'] == 'municípios notificantes']
print(t[['episodio', 'fimSemana', 'municipios', 'recorteReferencia', 'recorteRazao', 'controleSemana', 'controleReferencia', 'controleRazao']]
      .rename(columns={'municipios': 'observado', 'recorteReferencia': 'referencia', 'recorteRazao': 'razaoDoVolume', 'controleSemana': 'simMedia',
                       'controleReferencia': 'simP5', 'controleRazao': 'simP95'}).round(2).to_string(index=False))

# acrescentado depois da primeira rodada: a série corrigida nas semanas dos episódios, contra as 13 semanas anteriores
# (por semana de OCORRÊNCIA, como na série de interesse)
obsW, corW = p.semanal(obsT)[:u.W], p.semanal(corT)[:u.W]
linhas = []
for nome, (a, b) in EPISODIOS.items():
    w0, w1 = semanaDe(a), semanaDe(b)
    base = np.median(obsW[w0 - 13:w0])
    for w in range(w0, w1 + 1):
        linhas.append({'episodio': nome, 'fimSemana': u.fimSemana[w].date(), 'observado': obsW[w], 'corrigido': corW[w], 'referencia': base,
                       'observadoRazao': obsW[w] / base, 'corrigidoRazao': corW[w] / base, 'completudeControle': full['cSemana'][w],
                       'fatorMunicipios': full['painel']['fator'][w]})
epi = pd.DataFrame(linhas)
epi.to_csv(f'{out}/r5_sp_episodios_corrigido.csv', index=False)
print('\n=== R5: série corrigida nas semanas dos episódios (por semana de ocorrência; referência = mediana das 13 semanas anteriores) ===')
print(epi.round(2).to_string(index=False))
print(epi.groupby('episodio')[['observadoRazao', 'corrigidoRazao']].agg(['min', 'max', 'mean']).round(2).to_string())

# acrescentado depois da primeira rodada: o nível corrigido de 2019 ficou acima das 13 semanas anteriores. Quanto disso é
# sazonal? As mesmas semanas do ano em 2018, 2021, 2023 e 2024 (anos sem falha nem lacuna nessas semanas ou na referência).
comp = p.semanal(obsT)[:u.W] / p.semanal(corT)[:u.W]
linhas = []
for nome, (a, b) in EPISODIOS.items():
    w0, w1 = semanaDe(a), semanaDe(b)
    for ano in (2018, 2021, 2023, 2024):
        desloc = 52 * (ano - int(nome)) + (1 if ano >= 2021 and int(nome) <= 2020 else 0)   # 2020 tem 53 semanas
        v0, v1 = w0 + desloc, w1 + desloc
        if v1 >= u.W:
            continue
        base = np.median(obsW[v0 - 13:v0])
        linhas.append({'episodio': nome, 'anoDeComparacao': ano, 'primeiraSemana': u.fimSemana[v0].date(), 'ultimaSemana': u.fimSemana[v1].date(),
                       'razaoMedia': obsW[v0:v1 + 1].mean() / base, 'razaoMin': obsW[v0:v1 + 1].min() / base, 'razaoMax': obsW[v0:v1 + 1].max() / base,
                       'menorCompletudeNasSemanasENaReferencia': comp[v0 - 13:v1 + 1].min()})
saz = pd.DataFrame(linhas)
saz.to_csv(f'{out}/r5_sp_episodios_sazonalidade.csv', index=False)
print('\n=== R5: as mesmas semanas do ano em anos sem falha (observado ÷ mediana das 13 semanas anteriores) ===')
print(saz.round(3).to_string(index=False))
print(saz.groupby('episodio')['razaoMedia'].agg(['mean', 'min', 'max']).round(3).to_string())

# camada 2: municípios com maior déficit somado em 2018-2024
res = full['painel']
O = u.painel(np.where(dentroGap, 0.0, u.n), np.where(dentroGapC, 0.0, u.nC))
k = np.asarray(u.fimSemana >= p.AVAL_INI)
baixo = res['baixo'] & k[:, None]
defMun = np.where(baixo, np.maximum(res['mu'] - O, 0.0), 0.0)
totalPorMun = defMun.sum(axis=0)
topo = np.argsort(totalPorMun)[::-1][:5]
linhas = []
for m in topo:
    marc = np.flatnonzero(baixo[:, m])
    # maior sequência de semanas seguidas em baixa
    cortes = np.flatnonzero(np.diff(marc) > 1)
    ini, fim_ = np.r_[0, cortes + 1], np.r_[cortes, len(marc) - 1]
    j = int(np.argmax(fim_ - ini))
    linhas.append({'municipio': u.municipios[m], 'semanasEmBaixa': len(marc), 'primeira': u.fimSemana[marc[0]].date(), 'ultima': u.fimSemana[marc[-1]].date(),
                   'maiorSequencia': int(fim_[j] - ini[j] + 1), 'inicioDaMaiorSequencia': u.fimSemana[marc[ini[j]]].date(),
                   'esperadoMediana': np.median(res['mu'][marc, m]), 'esperadoP25': np.quantile(res['mu'][marc, m], 0.25), 'esperadoP75': np.quantile(res['mu'][marc, m], 0.75),
                   'observadoMediana': np.median(O[marc, m]), 'observadoP25': np.quantile(O[marc, m], 0.25), 'observadoP75': np.quantile(O[marc, m], 0.75),
                   'semanasComZeroEm2018a2024': int((O[k, m] == 0).sum()), 'maiorSemanaEm2018a2024': O[k, m].max(),
                   'deficitSomado': totalPorMun[m], 'fracaoDoDeficitDaCamada2': totalPorMun[m] / totalPorMun.sum()})
top = pd.DataFrame(linhas)
top.to_csv(f'{out}/r5_sp_municipios_camada2.csv', index=False)
print('\n=== R5: os cinco municípios com maior déficit na camada 2 (SP, 2018-2024; notificações de adultas por semana, nas semanas em baixa) ===')
print(top.round(2).to_string(index=False))
individual = baixo & (res['mu'] >= p.PAR['muMin'])                          # aproximação do teste individual (esperado >= 5)
print(f'semanas com algum município em baixa: {int(baixo.any(axis=1).sum())} de {int(k.sum())}; '
      f'município-semanas em baixa com esperado >= 5: {int(individual.sum())}, de {int(individual.any(axis=0).sum())} municípios; '
      f'semanas em que o grupo dos pequenos foi marcado: {int((baixo & ~individual).any(axis=1).sum())}; '
      f'déficit dos testados sozinhos: {defMun[individual].sum() / defMun.sum():.0%} do total; '
      f'os cinco maiores somam {totalPorMun[topo].sum() / totalPorMun.sum():.0%} do déficit')
