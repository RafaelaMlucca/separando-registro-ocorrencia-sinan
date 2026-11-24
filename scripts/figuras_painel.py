"""Figuras da série corrigida, a partir das tabelas em resultados/painel (não precisa dos microdados).

Uso: python scripts/figuras_painel.py <raiz do repositório> <pasta de saída>
"""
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
res = f'{root}/resultados/painel'
AZUL, LARANJA, AGUA, CINZA = '#2a78d6', '#eb6834', '#1baf7a', '#9a9991'
TEXTO, TEXTO2, GRADE, FAIXA = '#0b0b0b', '#52514e', '#e4e3de', '#f1efe8'
plt.rcParams.update({'font.size': 9, 'font.family': 'sans-serif', 'axes.edgecolor': GRADE, 'xtick.color': TEXTO2,
                     'ytick.color': TEXTO2, 'pdf.fonttype': 42})
MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']


def limpar(ax, grade='y'):
    for lado in ['top', 'right', 'left']:
        ax.spines[lado].set_visible(False)
    ax.grid(axis=grade, color=GRADE, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=4)


def dataCurta(x, _pos=None):
    d = mdates.num2date(x)
    return f'{d.day} {MESES[d.month - 1]}'


def pct(v, casas=0):
    return f'{v:.{casas}f}'.replace('.', ',') + '%'


# ---------------------------------------------------------------- Figura 1: SP, observada e corrigida
dia = pd.read_csv(f'{res}/serie_corrigida_SP.csv', parse_dates=['dia']).set_index('dia')
dia['obs'] = dia[['A_observado', 'N_observado', 'I_observado']].sum(axis=1)
dia['cor'] = dia[['A_corrigido', 'N_corrigido', 'I_corrigido']].sum(axis=1)
sem = pd.read_csv(f'{res}/real_semanas.csv', parse_dates=['fimSemana'])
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
ax.text(pd.Timestamp('2022-11-05 12:00'), 30, 'observada', color=TEXTO2, fontsize=8.5, ha='center', va='bottom')
ax.text(pd.Timestamp('2022-11-03 12:00'), 108, 'corrigida', color=AZUL, fontsize=8.5, ha='center', va='bottom', fontweight='bold')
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
fig.text(0.125, 0.47, 'Três perdas gerais: casos por semana de ocorrência', fontsize=9.5, fontweight='bold', color=TEXTO)
fig.legend(handles=[Line2D([], [], color=CINZA, lw=1.6, label='observada'), Line2D([], [], color=AZUL, lw=2, label='corrigida'),
                    Patch(color=FAIXA, label='lacuna ou semana com completude estimada abaixo de 90%')],
           loc='lower center', ncol=3, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, -0.02))
fig.savefig(f'{out}/fig_serie_corrigida.pdf', bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- Figura 2: erro por tipo de falha e método (injeção)
import glob
met = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f'{res}/injecao_metricas_*.csv')) if '2025' not in f])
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

# ---------------------------------------------------------------- Figura 3: efeito da Copa conforme a série
copa = pd.read_csv(f'{res}/real_copa.csv')
copa = copa[copa['termo'] == 'copa']
amostras = [('série observada, todos os dias', 'observada, todos os dias', CINZA),
            ('série observada, sem as semanas de falha (regra de cobertura)', 'observada, sem as semanas\nda regra de cobertura', AGUA),
            ('série corrigida, todos os dias', 'corrigida, todos os dias', AZUL)]
fig, eixos = plt.subplots(1, 2, figsize=(7.0, 1.9), sharey=True, gridspec_kw={'wspace': 0.08})
for ax, (periodo, titulo) in zip(eixos, [('2011-2024', '2011–2024 (17 jogos)'), ('2016-2024 (data de ocorrência própria)', '2016–2024 (10 jogos)')]):
    ax.axvline(0, color=TEXTO2, lw=0.8, ls=(0, (3, 2)), zorder=1)
    for y, (am, rot, cor) in zip([2, 1, 0], amostras):
        r = copa[(copa['periodo'] == periodo) & (copa['amostra'] == am)].iloc[0]
        ax.plot([r['icInf'], r['icSup']], [y, y], color=cor, lw=1.8, solid_capstyle='round', zorder=2)
        ax.plot(r['efeitoPct'], y, marker='o', ms=6, color=cor, mec='white', mew=0.8, zorder=3)
        ax.text(r['icSup'] + 2, y, '+' + pct(r['efeitoPct']), va='center', fontsize=8.5, color=TEXTO, fontweight='bold' if cor == AZUL else 'normal')
    ax.set_xlim(-5, 72)
    ax.set_xticks([0, 20, 40, 60])
    ax.set_xticklabels(['0', '+20', '+40', '+60%'])
    ax.set_ylim(-0.6, 2.6)
    ax.set_title(titulo, loc='left', fontsize=9, fontweight='bold', color=TEXTO)
    limpar(ax, 'x')
eixos[0].set_yticks([2, 1, 0])
eixos[0].set_yticklabels([a[1] for a in amostras], fontsize=8.5, color=TEXTO)
fig.supxlabel('Efeito do dia de jogo do Brasil na Copa sobre o total diário de SP (IC de 95%)', fontsize=8.5, color=TEXTO2, y=-0.16)
fig.savefig(f'{out}/fig_copa_series.pdf', bbox_inches='tight')
plt.close(fig)
print('figuras gravadas em', out)
