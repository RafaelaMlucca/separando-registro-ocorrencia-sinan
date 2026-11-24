"""Escore corrigido nos dados reais (HIPOTESES.md, seção de 23/11/2026). Exploratório e pós-hoc.

1. 2017-2024: categoria dos 30 primeiros alertas, como na análise exploratória.
2. 2025: os 10 primeiros alertas e os critérios C1 e C2, como "o que teria acontecido". Não é confirmação.
3. Eco de janeiro: z nos dias 8, 15, 22 e 29/01, cuja referência original inclui o Natal e o Ano Novo.
4. Tipagem volume x composição dos dias reais de 2017-2024.

Uso: python scripts/escore_corrigido.py <raiz do repositório> <pasta de saída>
"""
import sys
import warnings

import numpy as np
import pandas as pd

import comum as c

warnings.filterwarnings('ignore')
root, out = sys.argv[1], sys.argv[2]
cal = c.lerCalendario(root)
pd.set_option('display.width', 250)


def escores(s, C):
    """Escores com sinal (composição e volume limpo) e sem sinal (volume como na H3), na série inteira."""
    T = len(s)
    A, N = s['A'].to_numpy(float), s['N'].to_numpy(float)
    tot = s.sum(axis=1).to_numpy(float)
    x = np.log(np.clip(tot, 0.5, None))
    orig, origRetro = c.referencia(T), c.referencia(T, lados=('passado', 'futuro'))
    limpa, limpaRetro = c.referencia(T, C), c.referencia(T, C, lados=('passado', 'futuro'))
    return {'volume: baseline causal': np.abs(c.desvioMediana(x, *orig, minRef=4)),
            'volume: STL': c.stlEscore(x),
            'z original': c.zComposicao(A, N, *orig, minRef=4),
            'z limpo': c.zComposicao(A, N, *limpa),
            'z original (mediana)': c.zComposicao(A, N, *orig, 'mediana', minRef=4),
            'z limpo (mediana)': c.zComposicao(A, N, *limpa, 'mediana'),
            'z original retrospectivo': c.zComposicao(A, N, *origRetro, minRef=8),
            'z limpo retrospectivo': c.zComposicao(A, N, *limpaRetro),
            'volume limpo (com sinal)': c.desvioMediana(np.log(tot + 0.5), *limpa)}


COMPOSICAO = ['z original', 'z limpo', 'z original (mediana)', 'z limpo (mediana)', 'z original retrospectivo', 'z limpo retrospectivo']

# ---------------------------------------------------------------- 1 e 4: 2017-2024
dias = pd.date_range(c.INICIO, c.FIM_PRINCIPAL)
d = c.carregar(root, c.FIM_PRINCIPAL)
aval = dias[dias >= c.AVAL_INICIO]
ia = dias.get_indexer(aval)
CATS = ['falha', 'anoNovo', 'comportamento', 'outro']
rng = np.random.default_rng(0)
linhas, tipagem, limiarFixo = [], [], []
for nome, s, semanas, fd, _ in c.montarUnidades(d, dias):
    cat = c.categorizador(aval, cal, fd)
    nulo = pd.DataFrame([c.fracoes(cat, c.selecionar(rng.random(len(aval)), 30), CATS) for _ in range(500)])
    e = escores(s, c.contaminados(dias, cal, fd))
    lista = {k: e[k] for k in ['volume: baseline causal', 'volume: STL']}
    lista.update({f'{k} |z|': np.abs(e[k]) for k in COMPOSICAO})
    lista['z limpo z+'] = e['z limpo']
    for det, sc in lista.items():
        fr = c.fracoes(cat, c.selecionar(sc[ia], 30), CATS)
        linhas.append({'unidade': nome, 'casosClassificadosDia': round(float((s['A'] + s['N']).loc[aval].mean()), 1), 'detector': det,
                       **fr.round(3).to_dict(), 'nuloP95falha': round(nulo['falha'].quantile(0.95), 3),
                       'nuloP95comportamento': round(nulo['comportamento'].quantile(0.95), 3)})
    # tipagem dos dias reais
    zC = c.padronizar(e['z limpo'])
    tipo = c.tipar(zC, c.padronizar(e['volume limpo (com sinal)']))[ia]
    limiarFixo += [{'periodo': '2017-2024', 'unidade': nome, 'dia': aval[i].date(), 'categoria': cat[i], 'tipo': tipo[i], 'zPadronizado': round(float(zC[ia][i]), 2)}
                   for i in np.flatnonzero(~np.isin(tipo, ['normal', 'sem escore']))]
    carnaval = aval.isin(cal.loc[cal['data'] == 'Carnaval', 'dia'])
    natal = (aval.month == 12) & (aval.day == 25)
    dia1 = (aval.month == 1) & (aval.day == 1)
    jogo, jogo1 = aval.isin(c.JOGOS), aval.isin(c.JOGOS + pd.Timedelta(days=1))
    grupo = np.select([aval.isin(fd), natal, dia1, carnaval, jogo, jogo1, aval.isin(cal['dia'])],
                      ['falha de registro', 'Natal', '1º de janeiro', 'Carnaval', 'jogo do Brasil', 'dia seguinte ao jogo',
                       'demais datas do calendário'], default='demais dias')
    t = pd.crosstab(grupo, tipo)
    for g in t.index:
        for tp in t.columns:
            tipagem.append({'unidade': nome, 'grupo': g, 'tipo': tp, 'dias': int(t.loc[g, tp]), 'fracao': t.loc[g, tp] / t.loc[g].sum()})
tab = pd.DataFrame(linhas)
tab.to_csv(f'{out}/corrigido_2017_2024.csv', index=False)
tip = pd.DataFrame(tipagem)
tip.to_csv(f'{out}/tipagem_real.csv', index=False)
print('=== 2017-2024: fração dos 30 primeiros alertas por categoria ===')
for nome in tab['unidade'].unique():
    t = tab[tab['unidade'] == nome]
    print(f"\n-- {nome} | {t['casosClassificadosDia'].iloc[0]} classificados/dia | acaso p95: falha {t['nuloP95falha'].iloc[0]}, "
          f"comportamento {t['nuloP95comportamento'].iloc[0]}")
    print(t[['detector'] + CATS].to_string(index=False))
print('\n=== tipagem dos dias reais de 2017-2024 (fração por tipo) ===')
ordem = ['falha de registro', 'Natal', '1º de janeiro', 'Carnaval', 'jogo do Brasil', 'dia seguinte ao jogo', 'demais datas do calendário', 'demais dias']
for nome in ['SP', 'Brasil sem SP']:
    t = tip[tip['unidade'] == nome]
    p = t.pivot_table(index='grupo', columns='tipo', values='fracao', fill_value=0).reindex(ordem)
    p.insert(0, 'dias', t.groupby('grupo')['dias'].sum().reindex(ordem))
    print(f'\n-- {nome}')
    print(p.round(3).to_string())

# ---------------------------------------------------------------- 2 e 3: 2025
dias = pd.date_range(c.INICIO, c.FIM_2025)
d = c.carregar(root, c.FIM_2025)
aval = pd.date_range('2025-01-01', c.FIM_2025)
ia = dias.get_indexer(aval)
atraso = pd.date_range('2025-09-01', c.FIM_2025)
CATS25 = ['falha', 'atraso', 'anoNovo', 'comportamento', 'outro']
PARES = {'causal': ('volume: baseline causal', ['z original', 'z limpo', 'z original (mediana)', 'z limpo (mediana)']),
         'retrospectivo': ('volume: STL', ['z original retrospectivo', 'z limpo retrospectivo'])}
janeiro = dias[(dias.month == 1) & dias.day.isin([8, 15, 22, 29]) & (dias.year >= 2017)]
ij = dias.get_indexer(janeiro)
rng = np.random.default_rng(0)
linhas, alertas, eco = [], [], []
for nome, s, semanas, fd, _ in c.montarUnidades(d, dias):
    cat = c.categorizador(aval, cal, fd, comJogos=False, atraso=atraso)
    nulo = pd.DataFrame([c.fracoes(cat, c.selecionar(rng.random(len(aval)), 10), CATS25) for _ in range(500)])
    p95 = nulo['comportamento'].quantile(0.95)
    e = escores(s, c.contaminados(dias, cal, fd))
    for par, (vol, comps) in PARES.items():
        selV = c.selecionar(e[vol][ia], 10)
        frV = c.fracoes(cat, selV, CATS25)
        linhas.append({'unidade': nome, 'par': par, 'escore': vol, **frV.round(2).to_dict(), 'nuloP95comportamento': round(p95, 2), 'C1': '', 'C2': ''})
        for comp in comps:
            sel = c.selecionar(np.abs(e[comp])[ia], 10)
            fr = c.fracoes(cat, sel, CATS25)
            regV, regC = frV['falha'] + frV['atraso'], fr['falha'] + fr['atraso']
            c1 = 'não testável' if regV == 0 else str(bool(regC < regV))
            c2 = bool(fr['comportamento'] > frV['comportamento'] and fr['comportamento'] > p95)
            linhas.append({'unidade': nome, 'par': par, 'escore': comp, **fr.round(2).to_dict(), 'nuloP95comportamento': round(p95, 2), 'C1': c1, 'C2': str(c2)})
            alertas += [{'unidade': nome, 'escore': comp, 'ordem': j + 1, 'dia': aval[i].date(), 'categoria': cat[i], 'z': round(float(e[comp][ia][i]), 2)}
                        for j, i in enumerate(sel)]
    zC = c.padronizar(e['z limpo'])
    tipo = c.tipar(zC, c.padronizar(e['volume limpo (com sinal)']))[ia]
    limiarFixo += [{'periodo': '2025', 'unidade': nome, 'dia': aval[i].date(), 'categoria': cat[i], 'tipo': tipo[i], 'zPadronizado': round(float(zC[ia][i]), 2)}
                   for i in np.flatnonzero(~np.isin(tipo, ['normal', 'sem escore']))]
    for k in ['z original', 'z limpo']:
        z = e[k][ij]
        eco.append({'unidade': nome, 'escore': k, 'dias': int(np.isfinite(z).sum()), 'zMedio': np.nanmean(z), 'zMinimo': np.nanmin(z),
                    'fracaoAbaixoDeMenos2': float(np.mean(z < -2)), 'zMedio2025': np.nanmean(e[k][dias.get_indexer(janeiro[janeiro.year == 2025])])})
tab25 = pd.DataFrame(linhas)
tab25.to_csv(f'{out}/corrigido_2025.csv', index=False)
pd.DataFrame(alertas).to_csv(f'{out}/corrigido_2025_alertas.csv', index=False)
ecoTab = pd.DataFrame(eco)
ecoTab.to_csv(f'{out}/eco_janeiro.csv', index=False)
print('\n\n=== 2025 (pós-hoc, NÃO é confirmação): fração dos 10 primeiros alertas por categoria ===')
for nome in tab25['unidade'].unique():
    t = tab25[tab25['unidade'] == nome]
    print(f"\n-- {nome} | acaso p95 comportamento {t['nuloP95comportamento'].iloc[0]}")
    print(t[['par', 'escore'] + CATS25 + ['C1', 'C2']].to_string(index=False))
for variante in [('z limpo', 'z limpo retrospectivo'), ('z original', 'z original retrospectivo')]:
    ok = {}
    for u in ['SP', 'Brasil sem SP']:
        t = tab25[(tab25['unidade'] == u) & tab25['escore'].isin(variante)]
        ok[u] = bool((t['C2'] == 'True').all() and t['C1'].isin(['True', 'não testável']).all())
    print(f'\n{variante[0]}: valeria por unidade {ok} => ' + {2: 'os dois', 1: 'parcial', 0: 'nenhum'}[sum(ok.values())])
print('\n=== eco de janeiro: z nos dias 8, 15, 22 e 29/01 de 2017 a 2025 ===')
print(ecoTab.round(2).to_string(index=False))

# ---------------------------------------------------------------- acréscimo: alertas com limiar fixo (z* >= 3)
lf = pd.DataFrame(limiarFixo)
lf.to_csv(f'{out}/limiar_fixo_dias.csv', index=False)
print('\n=== limiar fixo: dias por tipo e categoria (acréscimo, descritivo) ===')
for nome in ['SP', 'Brasil sem SP']:
    t = lf[lf['unidade'] == nome]
    print(f'\n-- {nome}')
    print(pd.crosstab([t['periodo'], t['tipo']], t['categoria']).to_string())
    t25 = t[(t['periodo'] == '2025')]
    print('   2025:', ', '.join(f"{r.dia} ({r.tipo}; {r.categoria}; z*={r.zPadronizado:+.1f})" for r in t25.itertuples()))
