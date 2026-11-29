"""Figuras do artigo, a partir das tabelas em resultados/ (não precisa dos microdados).

  fig_serie_corrigida.pdf   série observada e corrigida de SP
  fig_erro_injecao.pdf      erro por tipo de falha injetada, método e unidade
  fig_detectores.pdf        detectores na série observada e na corrigida
  fig_copa_edicoes.pdf      efeito dos jogos da Copa, agregado e por edição
  fig_recall_alcool.pdf     recall de eventos injetados pelo escore de composição de álcool

Uso: python scripts/figuras.py <raiz do repositório> <pasta de saída>
"""
import glob
import sys

import matplotlib

matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

root, out = sys.argv[1], sys.argv[2]
painel, revisao = f'{root}/resultados/painel', f'{root}/resultados/revisao'
AZUL, LARANJA, AGUA, CINZA = '#2a78d6', '#eb6834', '#1baf7a', '#9a9991'
TEXTO, TEXTO2, GRADE, FAIXA = '#0b0b0b', '#52514e', '#e4e3de', '#f1efe8'
plt.rcParams.update({'font.size': 9, 'font.family': 'sans-serif', 'axes.edgecolor': GRADE, 'xtick.color': TEXTO2,
                     'ytick.color': TEXTO2, 'pdf.fonttype': 42})
MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
SERIES = [('observada', CINZA), ('corrigida', AZUL)]


def limpar(ax, grade='y', pad=4):
    for lado in ['top', 'right', 'left']:
        ax.spines[lado].set_visible(False)
    ax.grid(axis=grade, color=GRADE, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=pad)


def dataCurta(x, _pos=None):
    d = mdates.num2date(x)
    return f'{d.day} {MESES[d.month - 1]}'


def num(v, casas=0, sinal=False):
    return f'{v:{"+" if sinal else ""}.{casas}f}'.replace('.', ',').replace('-', '−')


def virgula(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def legenda(fig, y):
    fig.legend(handles=[Line2D([], [], color=cor, marker='o', ms=6, mec='white', lw=1.8, label=f'série {nome}') for nome, cor in SERIES],
               loc='lower center', ncol=2, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, y), handletextpad=0.5, columnspacing=2.0)


# ---------------------------------------------------------------- série observada e corrigida de SP
dia = pd.read_csv(f'{painel}/serie_corrigida_SP.csv', parse_dates=['dia']).set_index('dia')
dia['obs'] = dia[['A_observado', 'N_observado', 'I_observado']].sum(axis=1)
dia['cor'] = dia[['A_corrigido', 'N_corrigido', 'I_corrigido']].sum(axis=1)
sem = pd.read_csv(f'{painel}/real_semanas.csv', parse_dates=['fimSemana'])
sem = sem[sem['unidade'] == 'SP'].set_index('fimSemana')

fig = plt.figure(figsize=(7.0, 5.3))
gs = fig.add_gridspec(2, 3, height_ratios=[1.15, 1], hspace=0.7, wspace=0.16)
ax = fig.add_subplot(gs[0, :])
tr = dia.loc['2022-10-10':'2022-12-18']
ax.axvspan(pd.Timestamp('2022-10-31 12:00'), pd.Timestamp('2022-11-10 12:00'), color=FAIXA, zorder=0)
ax.plot(tr.index, tr['obs'], color=CINZA, lw=1.6, zorder=2)
ax.plot(tr.index, tr['cor'], color=AZUL, lw=2.0, zorder=3)
for j in pd.to_datetime(['2022-11-24', '2022-11-28', '2022-12-02', '2022-12-05', '2022-12-09']):
    ax.plot(j, 6, marker='^', ms=5, color=LARANJA, mec='white', mew=0.6, zorder=4, clip_on=False)
ax.text(pd.Timestamp('2022-11-11 12:00'), 172, 'nenhuma notificação\ncom data de 1 a 10/11', ha='left', va='top', fontsize=8, color=TEXTO2)
ax.text(pd.Timestamp('2022-12-11'), 12, 'jogos do Brasil\nna Copa', color=LARANJA, fontsize=8, ha='left', va='center')
ax.set_ylim(0, 175)
ax.set_xlim(tr.index[0], tr.index[-1] + pd.Timedelta(days=9))
ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0, interval=2))
ax.xaxis.set_major_formatter(dataCurta)
ax.set_title('São Paulo, casos por dia de ocorrência: a lacuna de datas de novembro de 2022', loc='left', fontsize=9.5, fontweight='bold', color=TEXTO)
limpar(ax)
paineis = [('2019-10-06', '2020-01-05', 'Nov.–dez. de 2019'), ('2020-09-13', '2020-12-27', 'Out.–nov. de 2020'),
           ('2021-12-05', '2022-03-06', 'Jan.–fev. de 2022')]
for i, (a, b, titulo) in enumerate(paineis):
    ax = fig.add_subplot(gs[1, i])
    t = sem.loc[a:b]
    for w, r in t.iterrows():
        if r['completude'] < 0.9:
            ax.axvspan(w - pd.Timedelta(days=6.5), w + pd.Timedelta(days=0.5), color=FAIXA, zorder=0, lw=0)
    ax.plot(t.index - pd.Timedelta(days=3), t['observado'], color=CINZA, lw=1.6, zorder=2)
    ax.plot(t.index - pd.Timedelta(days=3), t['corrigido'], color=AZUL, lw=2.0, zorder=3)
    ax.set_ylim(0, 900)
    ax.set_yticks([0, 300, 600, 900])
    if i:
        ax.set_yticklabels([])
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(lambda x, _p=None: MESES[mdates.num2date(x).month - 1])
    ax.set_title(titulo, loc='left', fontsize=8.5, color=TEXTO2)
    limpar(ax)
fig.text(0.125, 0.47, 'Três perdas de várias semanas: casos por semana de ocorrência', fontsize=9.5, fontweight='bold', color=TEXTO)
fig.legend(handles=[Line2D([], [], color=CINZA, lw=1.6, label='observada'), Line2D([], [], color=AZUL, lw=2, label='corrigida'),
                    Patch(color=FAIXA, label='lacuna ou semana com completude estimada abaixo de 90%')],
           loc='lower center', ncol=3, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, -0.02))
fig.savefig(f'{out}/fig_serie_corrigida.pdf', bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- erro por tipo de falha e método (injeção)
met = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f'{painel}/injecao_metricas_*.csv')) if '2025' not in f])
e = met[met['medida'] == 'erro do total da janela']
tipos = ['lacuna de datas', 'geral de 4 semanas', 'geral', 'concentrada', 'parcial', 'espalhada', 'espalhada de 4 semanas', 'falhas visíveis']
rotulos = ['lacuna de datas\n(10 dias)', 'geral, 4 semanas\n(perda de 50%)', 'geral, 1 semana\n(perda de 30%)', 'concentrada\n(maior fonte)',
           'parcial', 'espalhada\n(1 semana)', 'espalhada\n(4 semanas)', 'todas as falhas']
metodos = [('sem correção', CINZA, 'o'), ('casos por município notificante', LARANJA, 's'), ('regra de cobertura + imputação', AGUA, 'D'),
           ('três camadas', AZUL, 'o')]
unidades = [x for x in ['SP', 'MG', 'RJ', 'PR', 'RS', 'Brasil sem SP'] if x in set(met['unidade'])]
titulos = {'SP': 'SP (desenvolvimento)', 'Brasil sem SP': 'Brasil sem SP'}
fig, eixos = plt.subplots(2, 3, figsize=(7.0, 6.4), sharex=True, sharey=True, gridspec_kw={'wspace': 0.08, 'hspace': 0.16})
ys = np.arange(len(tipos))[::-1].astype(float)
ys[-1] -= 0.5
for ax, un in zip(eixos.ravel(), unidades):
    ax.axhspan(ys[-1] - 0.5, ys[-1] + 0.5, color=FAIXA, zorder=0, lw=0)
    for y, tipo in zip(ys, tipos):
        v = [e[(e['unidade'] == un) & (e['nivel'] == tipo) & (e['metodo'] == m)]['valor'].iloc[0] * 100 for m, _, _ in metodos]
        ax.plot([min(v), max(v)], [y, y], color=GRADE, lw=1.2, zorder=1)
        for (m, cor, marca), x in zip(metodos, v):
            ax.plot(x, y, marker=marca, ms=6.5 if m == 'três camadas' else 4.8, color=cor, mec='white', mew=0.8,
                    zorder=4 if m == 'três camadas' else 3, ls='none')
    ax.set_title(titulos.get(un, un), loc='left', fontsize=9, fontweight='bold', color=TEXTO)
    ax.set_xlim(0, 85)
    ax.set_xticks([0, 20, 40, 60, 80])
    ax.set_xticklabels(['0', '20', '40', '60', '80%'])
    ax.set_yticks(ys)
    ax.set_yticklabels(rotulos, fontsize=8, color=TEXTO)
    limpar(ax, 'x')
    ax.set_ylim(ys[-1] - 0.6, ys[0] + 0.6)
fig.legend(handles=[Line2D([], [], color=cor, marker=marca, ls='none', ms=6.5 if m == 'três camadas' else 5, mec='white', label=m)
                    for m, cor, marca in metodos], loc='lower center', ncol=4, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, 0.005),
           handletextpad=0.2, columnspacing=1.2)
fig.supxlabel('Erro relativo médio do total de casos da janela afetada (menor é melhor)', fontsize=8.5, color=TEXTO2, y=0.055)
fig.savefig(f'{out}/fig_erro_injecao.pdf', bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- detectores: série observada x corrigida (injeção)
DETECTORES = ['baseline sazonal causal', 'STL', 'Matrix Profile sem normalização', 'Matrix Profile z-normalizado', 'MLP', 'LSTM', 'TCN']
ROTULOS = ['baseline sazonal', 'STL', 'Matrix Profile', 'Matrix Profile (z)', 'MLP', 'LSTM', 'TCN']
unidades = ['SP', 'Brasil sem SP']
inj = pd.concat([pd.read_csv(f'{revisao}/r6_injecao_{u.replace(" ", "_")}.csv') for u in unidades])
paineis = [('alerta em falhas', 'falhas visíveis', 'Dias de falha injetada com alerta (ideal: 1%)'),
           ('recall do evento', 'evento', 'Eventos injetados detectados (ideal: 100%)')]
fig, eixos = plt.subplots(2, 2, figsize=(7.0, 4.9), sharey=True, gridspec_kw={'wspace': 0.08, 'hspace': 0.62})
ys = np.arange(len(DETECTORES))[::-1].astype(float)
for i, (medida, nivel, titulo) in enumerate(paineis):
    t = inj[(inj['medida'] == medida) & (inj['nivel'] == nivel)]
    maximo = max(10.0, np.ceil(t['valor'].max() * 100 / 10) * 10)
    for j, un in enumerate(unidades):
        ax = eixos[i, j]
        if medida == 'alerta em falhas':
            ax.axvline(1, color=TEXTO2, lw=0.8, ls=(0, (3, 2)), zorder=1)
        for y, det in zip(ys, DETECTORES):
            v = {s: t[(t['unidade'] == un) & (t['detector'] == det) & (t['serie'] == s)]['valor'].iloc[0] * 100 for s, _ in SERIES}
            ax.plot([v['observada'], v['corrigida']], [y, y], color=GRADE, lw=1.6, zorder=1)
            for s, cor in SERIES:
                ax.plot(v[s], y, marker='o', ms=6 if s == 'corrigida' else 5, color=cor, mec='white', mew=0.8, zorder=3 if s == 'corrigida' else 2, ls='none')
        ax.set_xlim(-0.03 * maximo, maximo * 1.03)
        ax.set_yticks(ys)
        ax.set_yticklabels(ROTULOS, fontsize=8.5, color=TEXTO)
        ax.set_ylim(-0.6, len(DETECTORES) - 0.4)
        ax.xaxis.set_major_formatter(lambda x, _p=None: f'{x:.0f}%')
        ax.set_title(un, loc='left', fontsize=9, fontweight='bold', color=TEXTO)
        limpar(ax, 'x')
    fig.text(0.5, eixos[i, 0].get_position().y0 - 0.075, titulo, ha='center', fontsize=8.5, color=TEXTO2)
legenda(fig, -0.035)
fig.savefig(f'{out}/fig_detectores.pdf', bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- Copa por edição
copa = pd.read_csv(f'{revisao}/r4_copa_por_edicao.csv')
linhas = [('agregado, 2011-2024', 'copa', 'todos os jogos (17)'), ('agregado, sem nov. e dez. de 2022', 'copa', 'sem nov. e dez. de 2022 (12)'),
          ('por edição, 2011-2024', 'copa2014', 'Copa de 2014 (7 jogos)'), ('por edição, 2011-2024', 'copa2018', 'Copa de 2018 (5)'),
          ('por edição, 2011-2024', 'copa2022nov', 'novembro de 2022 (2)'), ('por edição, 2011-2024', 'copa2022dez', 'dezembro de 2022 (3)')]
ys = np.array([6.3, 5.3, 3.7, 2.7, 1.7, 0.7])
fig, ax = plt.subplots(figsize=(6.4, 3.3))
ax.axhspan(4.75, 6.9, color=FAIXA, zorder=0, lw=0)
ax.axvline(0, color=TEXTO2, lw=0.8, ls=(0, (3, 2)), zorder=1)
for y, (modelo, termo, rotulo) in zip(ys, linhas):
    for (serie, cor), dy in zip(SERIES, (0.17, -0.17)):
        r = copa[(copa['modelo'] == modelo) & (copa['termo'] == termo) & (copa['serie'] == serie)].iloc[0]
        ax.plot([r['icInf'], r['icSup']], [y + dy, y + dy], color=cor, lw=1.8, solid_capstyle='round', zorder=2)
        ax.plot(r['efeitoPct'], y + dy, marker='o', ms=5.5, color=cor, mec='white', mew=0.8, zorder=3)
        ax.text(r['icSup'] + 2.5, y + dy, num(r['efeitoPct'], 1 if abs(r['efeitoPct']) < 1 else 0, True) + '%', va='center', fontsize=8, color=TEXTO,
                fontweight='bold' if serie == 'corrigida' else 'normal')
ax.set_yticks(ys)
ax.set_yticklabels([r for _, _, r in linhas], fontsize=8.5, color=TEXTO)
ax.set_ylim(0.1, 6.9)
ax.set_xlim(-22, 150)
ax.set_xticks([0, 25, 50, 75, 100, 125])
ax.set_xticklabels(['0', '+25', '+50', '+75', '+100', '+125%'])
ax.text(148, 6.55, 'termo agregado', ha='right', va='center', fontsize=8, color=TEXTO2)
ax.text(148, 4.25, 'termo aberto por edição', ha='right', va='center', fontsize=8, color=TEXTO2)
limpar(ax, 'x')
ax.set_xlabel('Efeito do dia de jogo do Brasil sobre o total diário de SP (IC de 95%)', fontsize=8.5, color=TEXTO2)
legenda(fig, -0.1)
fig.savefig(f'{out}/fig_copa_edicoes.pdf', bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- série-controle de álcool: recall de eventos injetados
plt.rcParams['ytick.color'] = TEXTO
met = pd.read_csv(f'{root}/resultados/pos_hoc/injecao_metricas.csv')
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
    limpar(ax, pad=3)
eixos[0].set_yticks([0, 25, 50, 75, 100])
eixos[0].set_yticklabels(['0%', '25%', '50%', '75%', '100%'], fontsize=8)
fig.legend(handles=[plt.Line2D([], [], color=cor, lw=1.8, marker='o', ms=4, mec='white', label=nome) for _, cor, nome in LINHAS],
           ncol=3, loc='upper center', bbox_to_anchor=(0.5, 1.2), frameon=False, fontsize=8.5, handlelength=1.6, columnspacing=1.8)
fig.supxlabel('Intensidade do evento injetado (casos com álcool a mais no dia)', fontsize=8.5, color=TEXTO2, y=-0.2)
fig.savefig(f'{out}/fig_recall_alcool.pdf', bbox_inches='tight')
plt.close(fig)

print('figuras gravadas em', out)
