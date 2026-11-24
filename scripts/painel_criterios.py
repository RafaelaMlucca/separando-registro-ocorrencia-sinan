"""Critérios P1 a P3 da série corrigida (HIPOTESES.md, seção de 24/11/2026), a partir das tabelas da injeção.

P1: erro das três camadas nas falhas visíveis <= metade do erro sem correção.
P2: distorção média nas semanas normais <= 3%.
P3: erro das três camadas nas falhas visíveis menor que o de cada comparador.
Cada critério vale se valer em pelo menos 3 dos 4 estados e também no conjunto (em 2025: em SP e no conjunto).

Uso: python scripts/painel_criterios.py <pasta com injecao_metricas_*.csv>
"""
import glob
import sys

import pandas as pd

pasta = sys.argv[1]
pd.set_option('display.width', 250)
ESTADOS, CONJUNTO = ['MG', 'RJ', 'PR', 'RS'], 'Brasil sem SP'
saida = []
for rotulo, arquivos in [('2018-2024', [f for f in sorted(glob.glob(f'{pasta}/injecao_metricas_*.csv')) if '2025' not in f]),
                         ('2025', sorted(glob.glob(f'{pasta}/injecao_metricas_*_2025.csv')))]:
    if not arquivos:
        continue
    m = pd.concat([pd.read_csv(f) for f in arquivos])
    erro = m[(m['medida'] == 'erro do total da janela') & (m['nivel'] == 'falhas visíveis')].pivot(index='unidade', columns='metodo', values='valor')
    dist = m[(m['medida'] == 'distorção em semanas normais') & (m['metodo'] == 'três camadas')].set_index('unidade')['valor']
    ev = m[(m['medida'] == 'evento: corrigido / verdadeiro') & (m['metodo'] == 'três camadas') & (m['nivel'] == 'total')].set_index('unidade')['valor']
    t = pd.DataFrame({'semCorrecao': erro['sem correção'], 'porMunicipio': erro['casos por município notificante'],
                      'coberturaImputacao': erro['regra de cobertura + imputação'], 'tresCamadas': erro['três camadas'],
                      'distorcaoNormal': dist, 'eventoRazao': ev})
    t['P1'] = t['tresCamadas'] <= 0.5 * t['semCorrecao']
    t['P2'] = t['distorcaoNormal'] <= 0.03
    t['P3'] = (t['tresCamadas'] < t['porMunicipio']) & (t['tresCamadas'] < t['coberturaImputacao'])
    t = t.reindex([u for u in ['SP'] + ESTADOS + [CONJUNTO] if u in t.index])
    t.insert(0, 'periodo', rotulo)
    saida.append(t.reset_index())
    print(f'\n=== {rotulo}: erro médio do total da janela nas falhas visíveis, distorção e critérios ===')
    print(t.drop(columns='periodo').round(3).to_string())
    for crit in ['P1', 'P2', 'P3']:
        if rotulo == '2018-2024':
            est = [u for u in ESTADOS if u in t.index]
            vale = int(t.loc[est, crit].sum()) >= 3 and CONJUNTO in t.index and bool(t.loc[CONJUNTO, crit])
            print(f'{crit}: vale em {int(t.loc[est, crit].sum())} de {len(est)} estados; no conjunto: {bool(t.loc[CONJUNTO, crit]) if CONJUNTO in t.index else "?"}'
                  f' => {"VALE" if vale else "NÃO VALE"}')
        else:
            quem = [u for u in ['SP', CONJUNTO] if u in t.index]
            print(f'{crit}: ' + ', '.join(f'{u}: {bool(t.loc[u, crit])}' for u in quem) + f' => {"VALE" if len(quem) == 2 and t.loc[quem, crit].all() else "NÃO VALE (ou incompleto)"}')
if saida:
    pd.concat(saida).to_csv(f'{pasta}/criterios.csv', index=False)
