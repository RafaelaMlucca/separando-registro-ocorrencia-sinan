"""Etapa 8 (HIPOTESES.md, seção de 25/11/2026), R6: detectores de anomalia sobre a série observada e a corrigida.

Sete detectores de volume (baseline sazonal causal, STL, Matrix Profile sem normalização e z-normalizado, MLP,
LSTM e TCN) aplicados ao total diário por data de ocorrência, observado e corrigido, de 2016 em diante.
As redes têm as arquiteturas e os hiperparâmetros do notebook 03 e são treinadas com origem móvel: para cada
ano Y de 2019 a 2024, treino até Y-2, validação em Y-1, escore em Y.

1. Dados reais: categoria dos 30 primeiros alertas de 2019-2024 em cada série.
2. Injeção (os oito tipos da etapa 7): fração dos dias de falha acima do limiar de 1% de falso alarme e
   recall do evento, na série sem correção e na corrigida.

Uso: python scripts/detectores_corrigida.py <raiz> <pasta de saída> <unidade> [réplicas]
"""
import sys
import time
import warnings

import numpy as np
import pandas as pd
import torch
from statsmodels.tsa.seasonal import STL
from torch import nn

import comum as c
import painel as p
import painel_injecao as inj

warnings.filterwarnings('ignore')
torch.set_num_threads(2)
INI = pd.Timestamp('2016-01-01')                 # a base só tem data de ocorrência própria de 2016 em diante
AVAL = pd.Timestamp('2019-01-01')
ANOS = list(range(2019, 2025))
JANELA, M, SEMENTES, K_ALERTAS = 28, 7, [0, 1, 2], 30
DETECTORES = ['baseline sazonal causal', 'STL', 'Matrix Profile sem normalização', 'Matrix Profile z-normalizado', 'MLP', 'LSTM', 'TCN']
REDES = ['MLP', 'LSTM', 'TCN']
SERIES = ['observada', 'corrigida']


# ---------------------------------------------------------------- redes (iguais às do notebook 03)
class Mlp(nn.Module):
    def __init__(self):
        super().__init__()
        self.rede = nn.Sequential(nn.Linear(JANELA + 7, 64), nn.ReLU(), nn.Linear(64, 1))

    def forward(self, entrada, dow):
        return self.rede(torch.cat([entrada.squeeze(-1), dow], dim=1)).squeeze(-1)


class Lstm(nn.Module):
    def __init__(self):
        super().__init__()
        self.lstm = nn.LSTM(1, 32, batch_first=True)
        self.saida = nn.Linear(32 + 7, 1)

    def forward(self, entrada, dow):
        estados, _ = self.lstm(entrada)
        return self.saida(torch.cat([estados[:, -1], dow], dim=1)).squeeze(-1)


class Tcn(nn.Module):
    def __init__(self):
        super().__init__()
        camadas, canais = [], 1
        for dilatacao in [1, 2, 4, 8]:
            camadas += [nn.ConstantPad1d((2 * dilatacao, 0), 0.0), nn.Conv1d(canais, 32, 3, dilation=dilatacao), nn.ReLU()]
            canais = 32
        self.rede = nn.Sequential(*camadas)
        self.saida = nn.Linear(32 + 7, 1)

    def forward(self, entrada, dow):
        return self.saida(torch.cat([self.rede(entrada.transpose(1, 2))[:, :, -1], dow], dim=1)).squeeze(-1)


ARQ = {'MLP': Mlp, 'LSTM': Lstm, 'TCN': Tcn}


def preparar(x):
    """Entradas e alvo das redes: log1p menos a mediana dos 28 dias anteriores; alvo no dia t, entradas t-28..t-1."""
    y = (pd.Series(x) - pd.Series(x).shift(1).rolling(JANELA).median()).to_numpy(np.float32)
    entradas = np.lib.stride_tricks.sliding_window_view(y, JANELA)[:-1]
    alvo = y[JANELA:]
    valido = ~np.isnan(entradas).any(axis=1) & ~np.isnan(alvo)
    return torch.from_numpy(np.nan_to_num(entradas)).unsqueeze(-1), torch.from_numpy(np.nan_to_num(alvo)), valido


def treinar(x, diasS, dow, registro, rotulo):
    """Treina as redes na série real, com origem móvel. Devolve {(arquitetura, ano): [(estado, centro, mad), ...]}."""
    tX, tY, valido = preparar(x)
    diasAlvo = diasS[JANELA:]
    tD = torch.from_numpy(dow[JANELA:])
    modelos = {}
    for nome, Arquitetura in ARQ.items():
        for ano in ANOS:
            treino = valido & np.asarray(diasAlvo.year <= ano - 2)
            valid = valido & np.asarray(diasAlvo.year == ano - 1)
            iT, iV = torch.from_numpy(np.flatnonzero(treino)), torch.from_numpy(np.flatnonzero(valid))
            for semente in SEMENTES:
                torch.manual_seed(semente)
                rede = Arquitetura()
                otimizador = torch.optim.Adam(rede.parameters(), lr=1e-3)
                melhor, melhorEstado, semMelhora = np.inf, None, 0
                for epoca in range(200):
                    rede.train()
                    for lote in iT[torch.randperm(len(iT))].split(128):
                        otimizador.zero_grad()
                        nn.functional.mse_loss(rede(tX[lote], tD[lote]), tY[lote]).backward()
                        otimizador.step()
                    rede.eval()
                    with torch.no_grad():
                        perda = nn.functional.mse_loss(rede(tX[iV], tD[iV]), tY[iV]).item()
                    if perda < melhor:
                        melhor, melhorEstado, semMelhora = perda, {k: v.clone() for k, v in rede.state_dict().items()}, 0
                    else:
                        semMelhora += 1
                    if semMelhora >= 15:
                        break
                rede.load_state_dict(melhorEstado)
                rede.eval()
                with torch.no_grad():
                    erro = (tY[iT] - rede(tX[iT], tD[iT])).numpy()
                centro = float(np.median(erro))
                mad = float(np.median(np.abs(erro - centro)))
                modelos.setdefault((nome, ano), []).append((rede, centro, mad))
                registro.append({**rotulo, 'arquitetura': nome, 'ano': ano, 'semente': semente, 'diasDeTreino': int(treino.sum()),
                                 'epocas': epoca + 1, 'mseValidacao': melhor})
    return modelos


def escoresRedes(x, diasS, dow, modelos):
    """Escore de cada arquitetura (média das três sementes), só nos anos avaliados."""
    tX, tY, valido = preparar(x)
    diasAlvo = diasS[JANELA:]
    tD = torch.from_numpy(dow[JANELA:])
    saida = {nome: np.full(len(x), np.nan) for nome in ARQ}
    for (nome, ano), redes in modelos.items():
        idx = np.flatnonzero(valido & np.asarray(diasAlvo.year == ano))
        it = torch.from_numpy(idx)
        soma = np.zeros(len(idx))
        with torch.no_grad():
            for rede, centro, mad in redes:
                erro = (tY[it] - rede(tX[it], tD[it])).numpy()
                soma += np.abs(erro - centro) / mad
        saida[nome][idx + JANELA] = soma / len(redes)
    return saida


# ---------------------------------------------------------------- detectores sem treino
def baselineCausal(x):
    ref = np.stack([np.r_[np.full(7 * k, np.nan), x[:-7 * k]] for k in (1, 2, 3, 4)])
    return np.abs(x - np.median(ref, axis=0))


def stl(x):
    r = STL(x, period=M, robust=True).fit().resid
    return np.abs(r - np.median(r)) / np.median(np.abs(r - np.median(r)))


def matrixProfile(x, znorm):
    """Self-join por força bruta, com a zona de exclusão padrão do stumpy (ceil(m/4)). O escore vai para o dia central."""
    S = np.lib.stride_tricks.sliding_window_view(x, M).astype(float)
    if znorm:
        dp = S.std(axis=1, keepdims=True)
        S = np.where(dp > 1e-12, (S - S.mean(axis=1, keepdims=True)) / np.where(dp > 1e-12, dp, 1.0), 0.0)   # janela constante: vetor nulo
    q = (S ** 2).sum(axis=1)
    D = np.maximum(q[:, None] + q[None, :] - 2 * S @ S.T, 0.0)
    nS = len(S)
    for k in range(-int(np.ceil(M / 4)), int(np.ceil(M / 4)) + 1):               # zona de exclusão em volta da diagonal
        i = np.arange(max(0, -k), min(nS, nS - k))
        D[i, i + k] = np.inf
    saida = np.full(len(x), np.nan)
    saida[M // 2:M // 2 + len(S)] = np.sqrt(D.min(axis=1))
    return saida


def todosOsEscores(total, diasS, dow, modelos):
    x = np.log1p(np.asarray(total, float))
    e = {'baseline sazonal causal': baselineCausal(x), 'STL': stl(x), 'Matrix Profile sem normalização': matrixProfile(x, False),
         'Matrix Profile z-normalizado': matrixProfile(x, True)}
    e.update(escoresRedes(x, diasS, dow, modelos))
    return e


# ---------------------------------------------------------------- uma réplica da injeção da etapa 7
def replica(u, cal, rng, wIni, nBlocos, ruim, C, mediaA):
    n, nC = u.n.copy(), u.nC.copy()
    k = min(3 * len(inj.TIPOS), nBlocos - 1)
    blocos = rng.choice(nBlocos, k, replace=False)
    ordem = rng.permutation(np.repeat(np.arange(len(inj.TIPOS)), 3))[:k]
    janelas, injetado = [], np.zeros(nBlocos, bool)
    for b, j in zip(blocos, ordem):
        tipo = inj.TIPOS[j]
        w0 = wIni + b * inj.BLOCO
        dur = inj.DURACAO.get(tipo, 1)
        cand = [w for w in range(w0, w0 + inj.INICIO_BLOCO) if not ruim[max(0, w - 1):w + dur + 2].any()]
        if not cand:
            continue
        w = int(rng.choice(cand))
        injetado[b] = True
        if tipo == 'evento':
            dias = [t for t in range(7 * w - 5, 7 * w + 2) if not C[t] and mediaA[t] > 0]
            linhas = np.array([], dtype=int)
            if dias:
                t = int(rng.choice(dias))
                linhas = np.flatnonzero((u.o == t) & (u.alc == 0) & (n > 0))
            if len(linhas) == 0:
                injetado[b] = False
                continue
            n[linhas] += rng.multinomial(rng.poisson(mediaA[t]), n[linhas] / n[linhas].sum())
            janelas.append((tipo, np.array([t])))
        else:
            dia0 = int(7 * w - 5 + rng.integers(0, 7)) if tipo == 'lacuna de datas' else None
            janelas.append((tipo, inj.injetarFalha(u, n, nC, tipo, w, rng, dia0)))
    return n, nC, janelas, injetado


if __name__ == '__main__':
    root, out, nomeUnidade = sys.argv[1], sys.argv[2], sys.argv[3]
    replicas = int(sys.argv[4]) if len(sys.argv) > 4 else 30
    pd.set_option('display.width', 250)
    pd.set_option('display.max_rows', 500)
    t0 = time.time()
    d = p.carregar(root, c.FIM_PRINCIPAL)
    calend = c.lerCalendario(root)
    u = p.unidades(d, c.FIM_PRINCIPAL, [nomeUnidade])[0]
    cal = p.calibrar(u)
    real = p.corrigir(u, cal)
    dias = pd.date_range(c.INICIO, c.FIM_PRINCIPAL)
    T = len(dias)
    i0 = (INI - c.INICIO).days
    diasS = dias[i0:]
    dow = np.eye(7, dtype=np.float32)[diasS.dayofweek]
    aval = np.asarray(diasS >= AVAL)
    semDia = np.minimum((np.arange(T) + 5) // 7, u.W - 1)
    totais = {'observada': real['observada'].sum(axis=1), 'corrigida': real['corrigida'].sum(axis=1)}

    # ------------------------------------------------------------ treino (uma vez, na série real de cada tipo)
    registro, modelos = [], {}
    for serie in SERIES:
        modelos[serie] = treinar(np.log1p(totais[serie][i0:]), diasS, dow, registro, {'unidade': u.nome, 'serie': serie})
        print(f'{u.nome}: redes treinadas na série {serie} ({time.time() - t0:.0f} s)', flush=True)
    registro = pd.DataFrame(registro)
    rot = u.nome.replace(' ', '_')
    registro.to_csv(f'{out}/r6_treino_{rot}.csv', index=False)
    print(registro.groupby(['serie', 'arquitetura'])[['epocas', 'mseValidacao']].mean().round(4).to_string())

    # ------------------------------------------------------------ 1. dados reais: os 30 primeiros alertas de 2019-2024
    d0 = c.carregar(root, c.FIM_PRINCIPAL)
    sub0 = d0[d0['uf'].isin(p.ufsDoConjunto(d))] if u.nome == 'Brasil sem SP' else d0[d0['uf'] == {v: k for k, v in c.UNIDADES.items()}[u.nome]]
    _, diasCob = c.falhas(sub0, dias)
    obsW, corW = p.semanal(totais['observada'])[:u.W], p.semanal(totais['corrigida'])[:u.W]
    with np.errstate(divide='ignore', invalid='ignore'):
        compl = obsW / corW
    emCobertura = np.asarray(dias.isin(diasCob))[i0:]
    emMetodo = (compl < 0.9)[semDia][i0:] & ~emCobertura
    festivas = np.array(sorted(set(calend['dia']) | set(c.JOGOS)), dtype='datetime64[ns]')
    distFest = np.abs((diasS.to_numpy()[:, None] - festivas[None, :]) / np.timedelta64(1, 'D')).min(axis=1)
    categoria = np.where(emCobertura, 'semana da regra de cobertura', np.where(emMetodo, 'outra semana com completude < 0,9',
                         np.where(distFest <= 1, 'calendário ou jogo (±1 dia)', 'outro')))
    CATS = ['semana da regra de cobertura', 'outra semana com completude < 0,9', 'calendário ou jogo (±1 dia)', 'outro']
    reais, alertas = [], []
    for serie in SERIES:
        esc = todosOsEscores(totais[serie][i0:], diasS, dow, modelos[serie])
        for det in DETECTORES:
            s = np.where(aval, esc[det], np.nan)
            sel = c.selecionar(s, K_ALERTAS)
            cont = pd.Series(categoria[sel]).value_counts()
            for cat in CATS:
                reais.append({'unidade': u.nome, 'detector': det, 'serie': serie, 'categoria': cat, 'alertas': int(cont.get(cat, 0))})
            alertas += [{'unidade': u.nome, 'detector': det, 'serie': serie, 'posicao': k + 1, 'dia': diasS[i].date(), 'categoria': categoria[i],
                         'escore': float(s[i])} for k, i in enumerate(sel)]
    reais = pd.DataFrame(reais)
    reais.to_csv(f'{out}/r6_reais_{rot}.csv', index=False)
    pd.DataFrame(alertas).to_csv(f'{out}/r6_reais_alertas_{rot}.csv', index=False)
    print(f'\n=== {u.nome}: categoria dos {K_ALERTAS} primeiros alertas de 2019-2024 (dias em cada categoria: '
          + ', '.join(f'{cat}: {int((categoria[aval] == cat).sum())}' for cat in CATS) + ') ===')
    print(reais.pivot_table(index='detector', columns=['categoria', 'serie'], values='alertas', sort=False)[CATS].to_string())

    # ------------------------------------------------------------ 2. injeção
    rng = np.random.default_rng(20261125 + 100 + inj.ORDEM_UNIDADES.index(u.nome))
    wIni = int(np.searchsorted(u.fimSemana, AVAL + pd.Timedelta(days=6)))
    nBlocos = (u.W - wIni) // inj.BLOCO
    _, _, falhaCob = inj.comparadores(u, u.n, u.nC, real['observada'])
    with np.errstate(divide='ignore', invalid='ignore'):
        ruim = (compl < 0.95) | (real['diasUteis'] < 7) | falhaCob
    C = c.contaminados(dias, calend, pd.DatetimeIndex([]))
    posO, selO = c.referencia(T)
    mediaA = np.where(selO, real['observada'][:, 0][posO], np.nan).mean(axis=1)
    acum = {}

    def guardar(det, serie, medida, nivel, valor):
        acum.setdefault((det, serie, medida, nivel), []).append(float(valor))

    for r in range(replicas):
        n, nC, janelas, injetado = replica(u, cal, rng, wIni, nBlocos, ruim, C, mediaA)
        cor = p.corrigir(u, cal, n, nC)
        series = {'observada': u.diaria(n).sum(axis=1), 'corrigida': cor['corrigida'].sum(axis=1)}
        normal = np.zeros(u.W, bool)
        for b in np.flatnonzero(~injetado):
            normal[wIni + b * inj.BLOCO:wIni + (b + 1) * inj.BLOCO] = True
        normal &= ~ruim
        diasNormais = np.flatnonzero(normal[semDia] & ~C) - i0
        diasNormais = diasNormais[diasNormais >= 0]
        porTipo = {}
        for tipo, dd in janelas:
            porTipo.setdefault(tipo, []).extend(int(x) - i0 for x in dd if not C[x] and x < T)
        visiveis = np.array([x for tipo in inj.VISIVEIS for x in porTipo.get(tipo, [])], dtype=int)
        for serie in SERIES:
            esc = todosOsEscores(series[serie][i0:], diasS, dow, modelos[serie])
            for det in DETECTORES:
                s = esc[det]
                neg = s[diasNormais]
                limiar = np.quantile(neg[np.isfinite(neg)], 0.99)
                acima = lambda onde: np.mean(np.nan_to_num(s[np.asarray(onde, dtype=int)], nan=-np.inf) > limiar)
                for tipo, onde in porTipo.items():
                    if onde:
                        guardar(det, serie, 'recall do evento' if tipo == 'evento' else 'alerta em falhas', tipo, acima(onde))
                if len(visiveis):
                    guardar(det, serie, 'alerta em falhas', 'falhas visíveis', acima(visiveis))
                guardar(det, serie, 'alerta em dias normais', 'normal', acima(diasNormais))
        if (r + 1) % 5 == 0:
            print(f'{u.nome}: {r + 1} réplicas ({time.time() - t0:.0f} s)', flush=True)
    met = []
    for (det, serie, medida, nivel), v in acum.items():
        v = np.array(v, float)
        met.append({'unidade': u.nome, 'detector': det, 'serie': serie, 'medida': medida, 'nivel': nivel, 'valor': v.mean(),
                    'erroPadrao': v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else np.nan, 'n': len(v)})
    met = pd.DataFrame(met)
    met.to_csv(f'{out}/r6_injecao_{rot}.csv', index=False)
    print(f'\n=== {u.nome}: fração dos dias acima do limiar de 1% de falso alarme ({replicas} réplicas) ===')
    t = met.pivot_table(index=['medida', 'nivel'], columns=['detector', 'serie'], values='valor', sort=False)
    print(t[DETECTORES].round(3).T.to_string())

    # ------------------------------------------------------------ previsões D1 a D3
    fv = met[(met['medida'] == 'alerta em falhas') & (met['nivel'] == 'falhas visíveis')].pivot(index='detector', columns='serie', values='valor').reindex(DETECTORES)
    ev = met[met['medida'] == 'recall do evento'].pivot(index='detector', columns='serie', values='valor').reindex(DETECTORES)
    cob = reais[reais['categoria'] == CATS[0]].pivot(index='detector', columns='serie', values='alertas').reindex(DETECTORES)
    fest = reais[reais['categoria'] == CATS[2]].pivot(index='detector', columns='serie', values='alertas').reindex(DETECTORES)
    resumo = pd.DataFrame({'falhasObservada': fv['observada'], 'falhasCorrigida': fv['corrigida'], 'D1': fv['corrigida'] <= 0.5 * fv['observada'],
                           'eventoObservada': ev['observada'], 'eventoCorrigida': ev['corrigida'], 'D2': ev['corrigida'] >= ev['observada'] - 0.02,
                           'coberturaObservada': cob['observada'], 'coberturaCorrigida': cob['corrigida'],
                           'calendarioObservada': fest['observada'], 'calendarioCorrigida': fest['corrigida'],
                           'D3': (cob['corrigida'] < cob['observada']) & (fest['corrigida'] >= fest['observada'])})
    resumo.insert(0, 'unidade', u.nome)
    resumo.to_csv(f'{out}/r6_previsoes_{rot}.csv')
    print(f'\n=== {u.nome}: previsões D1 a D3 por detector ===')
    print(resumo.drop(columns='unidade').round(3).to_string())
    for crit in ['D1', 'D2', 'D3']:
        print(f'{crit}: vale em {int(resumo[crit].sum())} de {len(resumo)} detectores => {"VALE" if resumo[crit].sum() >= 5 else "NÃO VALE"}')
    print(f'tempo total: {time.time() - t0:.0f} s')
