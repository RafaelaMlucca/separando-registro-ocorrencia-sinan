"""Desenvolvimento em SP (HIPOTESES.md, seção de 24/11/2026): variantes de parâmetros na injeção.

Tudo o que foi tentado em SP fica no log. Uso: python scripts/painel_desenvolvimento.py <raiz> <saída> [réplicas]
"""
import sys
import warnings

import numpy as np
import pandas as pd

import comum as c
import painel as p
import painel_injecao as inj

warnings.filterwarnings('ignore')
root, out = sys.argv[1], sys.argv[2]
replicas = int(sys.argv[3]) if len(sys.argv) > 3 else 20
VARIANTES = {
    'base': {},
    'quantil inicial 0,65': {'quantilInicial': 0.65},
    'quantil inicial 0,75': {'quantilInicial': 0.75},
    'alfa do painel 1e-4': {'alfa': 1e-4},
    'alfa do painel 1e-2': {'alfa': 1e-2},
    'esperado mínimo 10': {'muMin': 10.0},
    'janela de 13 semanas': {'janela': 13},
    'janela de 52 semanas': {'janela': 52},
    'controle: alfa 1e-2': {'alfaControle': 1e-2},
    'controle: cMax 0,75': {'cMax': 0.75},
    'controle: 13 semanas de referência': {'refControle': 13},
    'combinação abaixo de 0,3': {'pMin': 0.3},
    'combinação abaixo de 0,7': {'pMin': 0.7},
}
d = p.carregar(root, c.FIM_PRINCIPAL)
calend = c.lerCalendario(root)
u = p.unidades(d, c.FIM_PRINCIPAL, ['SP'])[0]
wIni = int(np.searchsorted(u.fimSemana, p.AVAL_INI + pd.Timedelta(days=6)))
linhas = []
base = dict(p.PAR)
for nome, mud in VARIANTES.items():
    p.PAR.clear()
    p.PAR.update({**base, **mud})
    cal = p.calibrar(u)
    met, _ = inj.rodarUnidade(u, cal, calend, replicas, np.random.default_rng(20261124), wIni)
    m = pd.DataFrame(met)
    m = m[m['metodo'] == 'três camadas']
    linha = {'variante': nome}
    for _, r in m[m['medida'] == 'erro do total da janela'].iterrows():
        linha[r['nivel']] = r['valor']
    linha['distorção normal'] = m.loc[m['medida'] == 'distorção em semanas normais', 'valor'].iloc[0]
    linha['viés normal'] = m.loc[m['medida'] == 'viés em semanas normais', 'valor'].iloc[0]
    linha['detecção em normais'] = m.loc[(m['medida'] == 'semana detectada') & (m['nivel'] == 'normal'), 'valor'].iloc[0]
    linhas.append(linha)
    print(nome, flush=True)
p.PAR.clear()
p.PAR.update(base)
t = pd.DataFrame(linhas).set_index('variante')
t.to_csv(f'{out}/desenvolvimento_sp.csv')
pd.set_option('display.width', 250)
print(f'\nErro relativo do total da janela (três camadas), SP, {replicas} réplicas por variante, mesma semente')
print(t.round(3).to_string())
