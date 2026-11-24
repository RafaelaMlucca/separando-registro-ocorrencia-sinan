"""Funções comuns às análises pós-hoc de 23/11/2026 (HIPOTESES.md).

Os scripts pré-registrados (replicacao_alcool.py, exploratoria_zscore.py, confirmacao_2025.py)
não usam este módulo e ficam como estavam. As definições daqui repetem as deles.
"""
import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL

INICIO = pd.Timestamp('2011-01-01')
FIM_PRINCIPAL = pd.Timestamp('2024-12-31')
FIM_2025 = pd.Timestamp('2025-09-28')
AVAL_INICIO = pd.Timestamp('2017-01-01')
UNIDADES = {'35': 'SP', '31': 'MG', '33': 'RJ', '41': 'PR', '43': 'RS'}
JOGOS = pd.to_datetime(['2014-06-12', '2014-06-17', '2014-06-23', '2014-06-28', '2014-07-04', '2014-07-08', '2014-07-12',
                        '2018-06-17', '2018-06-22', '2018-06-27', '2018-07-02', '2018-07-06',
                        '2022-11-24', '2022-11-28', '2022-12-02', '2022-12-05', '2022-12-09'])
COLUNAS = ['DT_OCORRENCIA', 'DT_NOTIFICACAO', 'COD_MUNICIPIO_RESID', 'COD_MUNICIPIO_NOTIFIC', 'IDADE_ANOS',
           'AGRESSOR_PARCEIRO_INTIMO', 'AGRESSOR_FAMILIAR', 'DATAS_CONSISTENTES', 'AGRESSOR_SUSPEITA_ALCOOL']


# ---------------------------------------------------------------- dados
def carregar(root, fim):
    """Microdados no recorte do trabalho, com UF de residência, classe de álcool e semana de notificação."""
    d = pd.read_parquet(f'{root}/data/raw/sinan_violencia_mulher.parquet', columns=COLUNAS)
    d['DT_OCORRENCIA'] = pd.to_datetime(d['DT_OCORRENCIA'])
    d['DT_NOTIFICACAO'] = pd.to_datetime(d['DT_NOTIFICACAO'])
    rec = (d['IDADE_ANOS'].ge(18).fillna(False)
           & (d['AGRESSOR_PARCEIRO_INTIMO'].eq(True) | d['AGRESSOR_FAMILIAR'].eq(True)).fillna(False)
           & d['DATAS_CONSISTENTES'].eq(True).fillna(False)
           & d['DT_OCORRENCIA'].between(INICIO, fim))
    d = d[rec.to_numpy(bool)].copy()
    d['uf'] = d['COD_MUNICIPIO_RESID'].astype(str).str[:2]
    d = d[d['uf'].str.fullmatch(r'\d\d')]
    d['alc'] = d['AGRESSOR_SUSPEITA_ALCOOL'].map({'SIM': 'A', 'NAO': 'N'}).fillna('I')
    d['semNotif'] = d['DT_NOTIFICACAO'].dt.to_period('W-SUN').dt.end_time.dt.normalize()
    return d


def seriesPorUf(d, dias):
    cont = d.groupby(['uf', 'DT_OCORRENCIA', 'alc']).size().unstack('alc', fill_value=0)
    return {u: cont.loc[u].reindex(dias, fill_value=0).reindex(columns=['A', 'N', 'I'], fill_value=0)
            for u in sorted(d['uf'].unique())}


def falhas(sub, dias):
    """Semanas (fim no domingo) com municípios notificantes < 65% da mediana das 13 anteriores, e os dias delas."""
    semanas = pd.date_range('2011-01-09', dias[-1], freq='W-SUN')
    mun = sub.groupby('semNotif')['COD_MUNICIPIO_NOTIFIC'].nunique().reindex(semanas, fill_value=0)
    ref = mun.shift(1).rolling(13, min_periods=8).median()
    sem = mun.index[(mun < 0.65 * ref).to_numpy()]
    dd = pd.DatetimeIndex(sorted({w - pd.Timedelta(days=k) for w in sem for k in range(7)})).intersection(dias)
    return sem, dd


def montarUnidades(d, dias):
    """Lista de (nome, série A/N/I, semanas de falha, dias de falha, microdados da unidade)."""
    ser = seriesPorUf(d, dias)
    fimQual = min(dias[-1], FIM_PRINCIPAL)  # regra de qualidade sempre com 2011-2024
    ign = {u: s.loc[:fimQual, 'I'].sum() / s.loc[:fimQual].to_numpy().sum() for u, s in ser.items()}
    incl = [u for u in ser if u != '35' and ign[u] <= 0.40]
    unidades = []
    for u, nome in UNIDADES.items():
        sub = d[d['uf'] == u]
        unidades.append((nome, ser[u], *falhas(sub, dias), sub))
    sub = d[d['uf'].isin(incl)]
    unidades.append(('Brasil sem SP', sum(ser[u] for u in incl), *falhas(sub, dias), sub))
    return unidades


def lerCalendario(root):
    return pd.read_csv(f'{root}/data/calendario.csv', parse_dates=['dia'])


def contaminados(dias, cal, diasFalha, extras=None):
    """Conjunto C: falhas; datas do calendário e 2 de janeiro, com ±1 dia; jogos e dia seguinte."""
    datas = set(cal['dia']) | {pd.Timestamp(f'{a}-01-02') for a in range(dias[0].year, dias[-1].year + 1)}
    c = set(diasFalha) | set(JOGOS) | set(JOGOS + pd.Timedelta(days=1))
    for k in (-1, 0, 1):
        c |= {x + pd.Timedelta(days=k) for x in datas}
    if extras is not None:
        c |= set(extras)
    return np.asarray(dias.isin(pd.DatetimeIndex(sorted(c))))


# ---------------------------------------------------------------- referências e escores
def referencia(nDias, contaminado=None, lados=('passado',), nRef=4, maxSemanas=12):
    """Posições dos dias de referência de cada dia t (mesmo dia da semana).

    Sem `contaminado`: as nRef semanas imediatamente anteriores (e posteriores), como no escore original.
    Com `contaminado`: os nRef dias limpos mais próximos de cada lado, até maxSemanas.
    Devolve (posições, selecionado), matrizes nDias x (nº de candidatos).
    """
    t = np.arange(nDias)[:, None]
    partes = []
    for lado in lados:
        sinal = -1 if lado == 'passado' else 1
        ks = np.arange(1, (nRef if contaminado is None else maxSemanas) + 1)[None, :]
        pos = t + sinal * 7 * ks
        dentro = (pos >= 0) & (pos < nDias)
        posSegura = np.where(dentro, pos, 0)
        if contaminado is None:
            sel = dentro
        else:
            limpo = dentro & ~contaminado[posSegura]
            sel = limpo & (np.cumsum(limpo, axis=1) <= nRef)
        partes.append((posSegura, sel))
    return np.concatenate([p for p, _ in partes], axis=1), np.concatenate([s for _, s in partes], axis=1)


def zComposicao(A, N, pos, sel, estimador='soma', minRef=2):
    """Escore binomial de composição (teste de duas proporções contra os dias de referência)."""
    A, N = np.asarray(A, float), np.asarray(N, float)
    n = A + N
    aRef = np.where(sel, A[pos], 0.0).sum(axis=1)
    nRef = np.where(sel, n[pos], 0.0).sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        if estimador == 'soma':
            p = aRef / nRef
        else:
            prop = np.where(sel & (n[pos] > 0), A[pos] / n[pos], np.nan)
            p = np.full(len(A), np.nan)
            tem = np.isfinite(prop).any(axis=1)
            p[tem] = np.nanmedian(prop[tem], axis=1)
        z = (A - n * p) / np.sqrt(n * p * (1 - p) * (1 + n / nRef))
    ok = (n > 0) & (p > 0) & (p < 1) & (sel.sum(axis=1) >= minRef)
    return np.where(ok, z, np.nan)


def desvioMediana(x, pos, sel, minRef=2):
    """x_t menos a mediana de x nos dias de referência."""
    x = np.asarray(x, float)
    ref = np.where(sel, x[pos], np.nan)
    med = np.full(len(x), np.nan)
    tem = sel.sum(axis=1) >= minRef
    med[tem] = np.nanmedian(ref[tem], axis=1)
    return x - med


def stlEscore(x):
    res = STL(np.asarray(x, float), period=7, robust=True).fit().resid
    mad = np.median(np.abs(res - np.median(res)))
    return np.abs(res) / mad


def padronizar(s, janela=364, minimo=180):
    """(s - mediana) / (1,4826 MAD), com mediana e MAD dos `janela` dias anteriores."""
    s = np.asarray(s, float)
    saida = np.full(len(s), np.nan)
    if len(s) <= janela:
        return saida
    janelas = np.lib.stride_tricks.sliding_window_view(s, janela)[:-1]  # linha i = dias i .. i+janela-1; alvo = i+janela
    med = np.nanmedian(janelas, axis=1)
    mad = np.nanmedian(np.abs(janelas - med[:, None]), axis=1)
    validos = np.isfinite(janelas).sum(axis=1) >= minimo
    with np.errstate(divide='ignore', invalid='ignore'):
        saida[janela:] = np.where(validos & (mad > 0), (s[janela:] - med) / (1.4826 * mad), np.nan)
    # primeiros dias: janela parcial, desde que tenha o mínimo de observações
    for i in range(minimo, janela):
        trecho = s[:i]
        trecho = trecho[np.isfinite(trecho)]
        if len(trecho) >= minimo:
            m = np.median(trecho)
            d = np.median(np.abs(trecho - m))
            if d > 0:
                saida[i] = (s[i] - m) / (1.4826 * d)
    return saida


TIPOS = ['alta da composição', 'queda da composição', 'queda de volume', 'alta de volume', 'normal']


def tipar(zC, zV, tau=3.0):
    """Tipagem volume x composição, na ordem fixada em HIPOTESES.md. Escores já padronizados, com sinal."""
    zC, zV = np.asarray(zC, float), np.asarray(zV, float)
    tipo = np.select([zC >= tau, zC <= -tau, zV <= -tau, zV >= tau], TIPOS[:4], default='normal')
    return np.where(np.isfinite(zC) & np.isfinite(zV), tipo, 'sem escore')


# ---------------------------------------------------------------- seleção e categorias dos alertas (igual à H3)
def selecionar(score, k, exclusao=3):
    s = np.where(np.isfinite(score), score, -np.inf).astype(float)
    escolhidos = []
    for _ in range(k):
        i = int(np.argmax(s))
        if not np.isfinite(s[i]):
            break
        escolhidos.append(i)
        s[max(0, i - exclusao):i + exclusao + 1] = -np.inf
    return np.array(escolhidos, dtype=int)


def categorizador(aval, cal, diasFalha, comJogos=True, atraso=None):
    """Categoria de cada dia de `aval`, na ordem: falha, atraso, Ano Novo, comportamento, outro."""
    B = set(cal.loc[cal['data'] != 'Confraternização Universal', 'dia'])
    if comJogos:
        B |= set(JOGOS)
    B = np.array(sorted(B), dtype='datetime64[ns]')
    distB = np.abs((aval.to_numpy()[:, None] - B[None, :]) / np.timedelta64(1, 'D')).min(axis=1)
    anoNovo = np.asarray((aval.month == 1) & aval.day.isin([1, 2]))
    cat = np.where(anoNovo, 'anoNovo', np.where(distB <= 1, 'comportamento', 'outro'))
    if atraso is not None:
        cat = np.where(aval.isin(atraso), 'atraso', cat)
    return np.where(aval.isin(diasFalha), 'falha', cat)


def fracoes(cat, sel, cats):
    return pd.Series(cat[sel]).value_counts(normalize=True).reindex(cats, fill_value=0.0)
