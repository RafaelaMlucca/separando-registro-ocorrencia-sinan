"""Figuras 2 e 3 do artigo, a partir das tabelas em resultados/replicacao.

Uso: python scripts/figuras_artigo.py <raiz do repositório> <pasta de saída>
"""
import sys

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from matplotlib.ticker import NullLocator

root, out = sys.argv[1], sys.argv[2]
rep = f'{root}/resultados/replicacao'
AZUL, CINZA, VERMELHO = '#2a78d6', '#9a9991', '#d03b3b'
TEXTO, TEXTO2, GRADE = '#0b0b0b', '#52514e', '#e4e3de'
plt.rcParams.update({'font.size': 9, 'font.family': 'sans-serif', 'axes.edgecolor': GRADE, 'xtick.color': TEXTO2,
                     'ytick.color': TEXTO, 'pdf.fonttype': 42})


def virgula(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


# ---------------------------------------------------------------- Figura 2: razões de chances da H1
h1 = pd.read_csv(f'{rep}/h1.csv').set_index(['unidade', 'termo'])
posicao = {'SP': 6.1, 'MG': 4.9, 'RJ': 3.9, 'PR': 2.9, 'RS': 1.9, 'Brasil sem SP': 0.6}
fig, eixos = plt.subplots(1, 2, figsize=(5.6, 2.8), sharey=True, gridspec_kw={'wspace': 0.12})
for ax, (termo, nome) in zip(eixos, [('natal', 'Natal'), ('jogo', 'Dia de jogo do Brasil na Copa')]):
    ax.axvline(1, color=TEXTO2, lw=0.8, ls=(0, (3, 2)), zorder=1)
    for unidade, y in posicao.items():
        r = h1.loc[(unidade, termo)]
        conjunto = unidade == 'Brasil sem SP'
        cor = AZUL if conjunto else CINZA
        ax.plot([r['oddsInf'], r['oddsSup']], [y, y], color=cor, lw=1.6, solid_capstyle='round', zorder=2)
        ax.plot(r['odds'], y, marker='D' if conjunto else 'o', ms=6 if conjunto else 5, color=cor, mec='white', mew=0.8, zorder=3)
        ax.text(r['oddsSup'] * 1.07, y, virgula(r['odds']), va='center', fontsize=8.5,
                color=TEXTO if conjunto else TEXTO2, fontweight='bold' if conjunto else 'normal')
    ax.set_xscale('log')
    ax.set_xlim(0.5, 5.2)
    ax.set_xticks([0.5, 1, 2, 4])
    ax.set_xticklabels(['0,5', '1', '2', '4'])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_title(nome, loc='left', fontsize=9.5, fontweight='bold', color=TEXTO)
    ax.grid(axis='x', color=GRADE, lw=0.6)
    ax.set_axisbelow(True)
    for lado in ['top', 'right', 'left']:
        ax.spines[lado].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.tick_params(axis='x', length=0, pad=4)
eixos[0].set_yticks(list(posicao.values()))
eixos[0].set_yticklabels(list(posicao))
eixos[0].get_yticklabels()[-1].set_fontweight('bold')
eixos[0].set_ylim(0, 6.7)
fig.supxlabel('Razão de chances (escala log); a linha tracejada marca 1, sem efeito', fontsize=8.5, color=TEXTO2, y=-0.04)
fig.savefig(f'{out}/fig2_razao_chances.pdf', bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- Figura 3: categoria dos 30 alertas por escore
ex = pd.read_csv(f'{rep}/exploratoria_zscore.csv')
h3 = pd.read_csv(f'{rep}/h3.csv')
ESCORES = [  # (rótulo, tabela, filtro)
    ('volume · baseline causal', ex, lambda t: t['detector'] == 'volume: baseline causal'),
    ('volume · STL', ex, lambda t: t['detector'] == 'volume: STL'),
    ('log-odds · baseline causal', h3, lambda t: (t['serie'] == '(b) log-odds álcool') & (t['detector'] == 'sazonalPassado')),
    ('log-odds · STL', h3, lambda t: (t['serie'] == '(b) log-odds álcool') & (t['detector'] == 'stl')),
    ('composição · |z| causal', ex, lambda t: t['detector'] == 'composição: |z| causal'),
    ('composição · |z| retrospectivo', ex, lambda t: t['detector'] == 'composição: |z| retrospectivo'),
]
CATEGORIAS = [('comportamento', AZUL, 'data festiva (±1 dia)'), ('outro', '#e4e3de', 'outro dia'),
              ('anoNovo', '#b5b4ac', '1º ou 2 de janeiro'), ('falha', '#df6f6f', 'semana de falha')]
ys = np.array([5.6, 4.6, 3.3, 2.3, 1.0, 0.0])
fig, eixos = plt.subplots(2, 1, figsize=(5.0, 4.4), sharex=True, gridspec_kw={'hspace': 0.32})
for ax, unidade in zip(eixos, ['SP', 'Brasil sem SP']):
    linhas = []
    for rotulo, tab, filtro in ESCORES:
        linha = tab[(tab['unidade'] == unidade) & filtro(tab)]
        assert len(linha) == 1, (unidade, rotulo)
        linhas.append(linha.iloc[0])
    esquerda = np.zeros(len(linhas))
    for cat, cor, _ in CATEGORIAS:
        v = np.array([l[cat] for l in linhas])
        ax.barh(ys, v, left=esquerda, height=0.66, color=cor, edgecolor='white', lw=1)
        esquerda += v
    p95 = linhas[0]['nuloP95comportamento']
    ax.vlines(p95, ys.min() - 0.5, ys.max() + 0.5, color=TEXTO2, lw=0.9, ls=(0, (3, 2)))
    for y, l in zip(ys, linhas):
        ax.text(1.06, y, f"{l['comportamento']:.0%}", va='center', ha='center', fontsize=8.5, color=TEXTO)
        ax.text(1.18, y, f"{l['falha']:.0%}", va='center', ha='center', fontsize=8.5, color=TEXTO)
    ax.text(1.06, ys.max() + 0.75, 'festivas', ha='center', fontsize=8, color=TEXTO2)
    ax.text(1.18, ys.max() + 0.75, 'falhas', ha='center', fontsize=8, color=TEXTO2)
    ax.set_yticks(ys)
    ax.set_yticklabels([e[0] for e in ESCORES])
    ax.set_title(unidade, loc='left', fontsize=9.5, fontweight='bold', color=TEXTO, x=-0.42)
    ax.set_xlim(0, 1)
    ax.set_ylim(ys.min() - 0.6, ys.max() + 1.1)
    ax.tick_params(length=0)
    ax.xaxis.set_visible(False)
    for lado in ['top', 'right', 'left', 'bottom']:
        ax.spines[lado].set_visible(False)
eixos[0].text(p95 + 0.01, ys.max() + 0.75, 'acaso (p95)', fontsize=8, color=TEXTO2)
fig.legend(handles=[Patch(color=c, label=n) for _, c, n in CATEGORIAS], ncol=4, loc='upper center',
           bbox_to_anchor=(0.5, 1.0), frameon=False, fontsize=8.5, handlelength=1.2, columnspacing=1.6)
fig.savefig(f'{out}/fig3_alertas.pdf', bbox_inches='tight')
plt.close(fig)
print('figuras salvas em', out)

# ================================================================= figuras novas (23/11/2026)
import comum as c  # noqa: E402

LARANJA, AGUA = '#eb6834', '#1baf7a'
pos = f'{root}/resultados/pos_hoc'


def limpar(ax, grade='y'):
    for lado in ['top', 'right', 'left']:
        ax.spines[lado].set_visible(False)
    ax.spines['bottom'].set_color(GRADE)
    ax.grid(axis=grade, color=GRADE, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=3)


# ---------------------------------------------------------------- Figura 1: o problema, na série de SP
dias = pd.date_range(c.INICIO, c.FIM_PRINCIPAL)
d = c.carregar(root, c.FIM_PRINCIPAL)
sp = d[d['uf'] == '35']
s = c.seriesPorUf(sp, dias)['35']
semFalha, _ = c.falhas(sp, dias)
a, b = pd.Timestamp('2022-08-01'), pd.Timestamp('2023-01-22')
tot = s.sum(axis=1)
n = s['A'] + s['N']
prop = 100 * s['A'] / n
prop7 = 100 * s['A'].rolling(7, center=True).sum() / n.rolling(7, center=True).sum()
fig, eixos = plt.subplots(2, 1, figsize=(6.3, 4.0), sharex=True, gridspec_kw={'hspace': 0.24})
for ax, diario, media, titulo in [(eixos[0], tot, tot.rolling(7, center=True).mean(), 'Notificações por dia'),
                                  (eixos[1], prop, prop7, 'Casos com suspeita de álcool (% dos classificados)')]:
    for w in semFalha[(semFalha >= a) & (semFalha <= b)]:
        ax.axvspan(w - pd.Timedelta(days=6.5), w + pd.Timedelta(days=0.5), color='#df6f6f', alpha=0.22, lw=0)
    ax.plot(diario.loc[a:b].index, diario.loc[a:b], color=CINZA, lw=0.7, alpha=0.75)
    ax.plot(media.loc[a:b].index, media.loc[a:b], color=AZUL, lw=1.8)
    ax.set_title(titulo, loc='left', fontsize=9.5, fontweight='bold', color=TEXTO)
    limpar(ax)
for ax, serie in zip(eixos, [tot, prop]):
    for dia, rotulo, dx in [(pd.Timestamp('2022-12-25'), 'Natal', -3), (pd.Timestamp('2023-01-01'), '1º/jan', 3)]:
        ax.plot(dia, serie[dia], 'o', ms=5, color=TEXTO, mec='white', mew=0.8, zorder=4)
        ax.annotate(rotulo, (dia, serie[dia]), xytext=(dx, 5), textcoords='offset points', fontsize=8, color=TEXTO,
                    ha='right' if dx < 0 else 'left')
    jogos = c.JOGOS[(c.JOGOS >= a) & (c.JOGOS <= b)]
    ax.plot(jogos, serie[jogos], 'o', ms=4, color=LARANJA, mec='white', mew=0.6, zorder=4)
eixos[0].annotate('semanas de falha\nde registro', (pd.Timestamp('2022-09-08'), 26), xytext=(pd.Timestamp('2022-10-01'), 200),
                  fontsize=8, color=TEXTO2, ha='center', arrowprops={'arrowstyle': '-', 'color': TEXTO2, 'lw': 0.6})
eixos[0].annotate('', (pd.Timestamp('2022-11-04'), 30), xytext=(pd.Timestamp('2022-10-09'), 185),
                  arrowprops={'arrowstyle': '-', 'color': TEXTO2, 'lw': 0.6})
eixos[1].annotate('jogos do Brasil\nna Copa', (pd.Timestamp('2022-12-02'), prop[pd.Timestamp('2022-12-02')]),
                  xytext=(pd.Timestamp('2022-11-20'), 82), fontsize=8, color=TEXTO2, ha='center',
                  arrowprops={'arrowstyle': '-', 'color': TEXTO2, 'lw': 0.6})
eixos[0].set_ylim(0, 270)
eixos[1].set_ylim(20, 95)
eixos[1].set_yticks([40, 60, 80])
eixos[0].set_yticks([0, 100, 200])
eixos[1].xaxis.set_major_locator(matplotlib.dates.MonthLocator())
eixos[1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter('%m/%Y'))
eixos[1].set_xlim(a, b)
fig.savefig(f'{out}/fig1_series.pdf', bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- Figura 4: recall de eventos injetados
met = pd.read_csv(f'{pos}/injecao_metricas.csv')
ordemU = met.drop_duplicates('unidade').sort_values('classificadosDia')['unidade'].tolist()
vol = met.drop_duplicates('unidade').set_index('unidade')['classificadosDia']
DELTAS = ['δ=0.25', 'δ=0.5', 'δ=1', 'δ=2']
LINHAS = [('volume: baseline causal', CINZA, 'volume'), ('log-odds: baseline causal', LARANJA, 'log-odds crua'),
          ('z limpo', AZUL, 'composição (z limpo)')]
rec = met[met['medida'] == 'recall de eventos'].set_index(['unidade', 'escore', 'nivel'])
fig, eixos = plt.subplots(1, 6, figsize=(6.6, 2.25), sharey=True, gridspec_kw={'wspace': 0.14})
for ax, u in zip(eixos, ordemU):
    for escore, cor, _ in LINHAS:
        y = np.array([rec.loc[(u, escore, dl), 'valor'] for dl in DELTAS])
        ep = np.array([rec.loc[(u, escore, dl), 'erroPadrao'] for dl in DELTAS])
        ax.fill_between(range(4), 100 * (y - 1.96 * ep), 100 * (y + 1.96 * ep), color=cor, alpha=0.15, lw=0)
        ax.plot(range(4), 100 * y, color=cor, lw=1.8, marker='o', ms=4, mec='white', mew=0.7)
    ax.set_title(f'{u}\n{virgula(vol[u], 0)} por dia', fontsize=8.5, color=TEXTO, loc='left', linespacing=1.3)
    ax.set_xticks(range(4))
    ax.set_xticklabels(['+25%', '+50%', '+100%', '+200%'], fontsize=6.5, rotation=45, ha='right', rotation_mode='anchor')
    ax.set_ylim(-3, 103)
    ax.set_xlim(-0.3, 3.3)
    limpar(ax)
eixos[0].set_yticks([0, 25, 50, 75, 100])
eixos[0].set_yticklabels(['0%', '25%', '50%', '75%', '100%'], fontsize=8)
fig.legend(handles=[plt.Line2D([], [], color=cor, lw=1.8, marker='o', ms=4, mec='white', label=nome) for _, cor, nome in LINHAS],
           ncol=3, loc='upper center', bbox_to_anchor=(0.5, 1.2), frameon=False, fontsize=8.5, handlelength=1.6, columnspacing=1.8)
fig.supxlabel('Intensidade do evento injetado (casos com álcool a mais no dia)', fontsize=8.5, color=TEXTO2, y=-0.2)
fig.savefig(f'{out}/fig4_recall_injecao.pdf', bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- Figura 5: alerta em falhas e eco
fig, eixos = plt.subplots(1, 2, figsize=(6.6, 2.6), sharey=True, gridspec_kw={'wspace': 0.08})
ys = np.arange(len(ordemU))[::-1]
PAINEIS = [('alerta em falhas', 'espalhada', 'Dias de falha injetada com alerta',
            [('volume: baseline causal', CINZA, 'volume (baseline)'), ('volume: STL', LARANJA, 'volume (STL)'), ('z limpo', AZUL, 'composição (z limpo)')]),
           ('eco', 'evento δ=2', 'Alertas de eco após evento de +200%',
            [('z original', CINZA, 'z original'), ('z limpo (mediana)', LARANJA, 'z limpo, mediana'),
             ('z limpo (datas conhecidas)', AZUL, 'z limpo, data conhecida')])]
for ax, (medida, nivel, titulo, series) in zip(eixos, PAINEIS):
    t = met[(met['medida'] == medida) & (met['nivel'] == nivel)].set_index(['unidade', 'escore'])
    ax.axvline(1, color=TEXTO2, lw=0.8, ls=(0, (3, 2)), zorder=1)
    for y, u in zip(ys, ordemU):
        vals = [100 * t.loc[(u, e), 'valor'] for e, _, _ in series]
        ax.plot([min(vals), max(vals)], [y, y], color=GRADE, lw=2.2, zorder=1, solid_capstyle='round')
        for (e, cor, _), v in zip(series, vals):
            ax.plot(v, y, 'o', ms=6.5, color=cor, mec='white', mew=1, zorder=3)
    ax.set_title(titulo, loc='left', fontsize=9, fontweight='bold', color=TEXTO)
    ax.set_xlim(-1.5, 41)
    ax.set_xticks([1, 10, 20, 30, 40])
    ax.set_xticklabels(['1%', '10%', '20%', '30%', '40%'], fontsize=8)
    limpar(ax, grade='x')
    ax.legend(handles=[plt.Line2D([], [], color=cor, lw=0, marker='o', ms=6, mec='white', label=nome) for _, cor, nome in series],
              loc='upper right', bbox_to_anchor=(1.03, 0.92), ncol=1, frameon=False, fontsize=8, handletextpad=0.2, labelspacing=0.45)
eixos[0].set_yticks(ys)
eixos[0].set_yticklabels(ordemU, fontsize=8.5)
eixos[0].set_ylim(-0.6, len(ordemU) - 0.4)
eixos[0].text(1.8, len(ordemU) - 0.52, 'falso alarme nominal (1%)', fontsize=7.5, color=TEXTO2, va='top')
fig.savefig(f'{out}/fig5_falhas_eco.pdf', bbox_inches='tight')
plt.close(fig)
print('figuras novas salvas em', out)
