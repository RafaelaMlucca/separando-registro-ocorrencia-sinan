"""Série corrigida das falhas de registro (HIPOTESES.md, seção de 24/11/2026).

A ideia é uma só, aplicada em três eixos: comparar o que se quer medir com algo que a falha de registro
atinge do mesmo jeito e o comportamento não.

  1. Datas (lacunas): dias em que a unidade quase não tem notificações. Os casos ocorridos nesses dias são
     recuperados pelas notificações feitas depois, divididas pela fração esperada (distribuição do atraso).
  2. Municípios (painel): município notificante muito abaixo da sua participação usual na semana. O déficit
     é reposto a partir dos municípios sãos da mesma semana.
  3. Tipo de ficha (controle): notificações de mulheres adultas FORA do recorte (agressor não doméstico ou
     ignorado), feitas no mesmo sistema. Uma perda geral de registro derruba o controle junto; a razão entre
     o controle e o seu nível recente dá a completude da semana.

As três camadas são estimadas no eixo da data de NOTIFICAÇÃO, com todas as notificações de mulheres adultas
da unidade. A correção é aplicada à série do recorte por data de OCORRÊNCIA e por classe de álcool. O que
sobra (desvio que não aparece em nenhum controle) fica para a composição de álcool (comum.tipar).
"""
import numpy as np
import pandas as pd
from scipy import stats

import comum as c

PAR = {
    # lacunas de datas
    'refLacuna': 8,        # mesmos dias da semana anteriores usados como esperado
    'razaoLacuna': 0.15,   # dia de lacuna: total <= razaoLacuna x esperado ...
    'alfaLacuna': 1e-4,    # ... e improvável numa binomial negativa
    # painel de municípios
    'janela': 26,          # semanas de referência da participação
    'minRef': 8,           # mínimo de semanas de referência para entrar no painel
    'alfa': 1e-3,          # nível do teste por município (cada cauda)
    'muMin': 5.0,          # esperado mínimo para teste individual; abaixo disso, teste em grupo
    'quantilInicial': 0.65,# quantil ponderado das razões observado/participação que inicia o total comum
    'minSaos': 0.2,        # fração mínima da participação que precisa estar sã para corrigir a semana
    'diasUteisMin': 4,     # semana com menos dias fora de lacuna não é testada nem serve de referência
    # controle (fichas de adultas fora do recorte)
    'refControle': 8,      # semanas anteriores, não marcadas, usadas como nível do controle
    'alfaControle': 1e-3,  # nível do teste da completude semanal
    'cMax': 0.85,          # só corrige semanas com completude estimada até este valor
    'cMin': 0.15,          # abaixo disso a completude é truncada
    'duracaoMax': 12,      # episódio mais longo que isso (semanas) é mudança de nível, não falha
    # correção por data de ocorrência
    'kMax': 28,            # atrasos maiores que isso não entram na correção das lacunas
    'refAtraso': 26,       # mesmos dias da semana anteriores usados para a distribuição do atraso
    'pMin': 0.5,           # abaixo disso, a estimativa é combinada com a referência (gama-Poisson)
    'refNivel': 4,         # dias de referência do nível, na combinação
}
COLUNAS = ['DT_OCORRENCIA', 'DT_NOTIFICACAO', 'COD_MUNICIPIO_RESID', 'COD_MUNICIPIO_NOTIFIC', 'IDADE_ANOS',
           'AGRESSOR_PARCEIRO_INTIMO', 'AGRESSOR_FAMILIAR', 'DATAS_CONSISTENTES', 'AGRESSOR_SUSPEITA_ALCOOL']
# Antes de 2016 a data de ocorrência da base é igual à de notificação em 100% dos registros: não há atraso
# observado. O perfil do atraso precisa de 26 semanas, daí a calibração começar em julho de 2016.
CAL_INI, CAL_FIM = pd.Timestamp('2016-07-01'), pd.Timestamp('2017-12-31')
AVAL_INI = pd.Timestamp('2018-01-01')


# ---------------------------------------------------------------- dados
def carregar(root, fim):
    """Mulheres adultas: recorte do trabalho (rec = True) e fichas fora do recorte (controle)."""
    d = pd.read_parquet(f'{root}/data/raw/sinan_violencia_mulher.parquet', columns=COLUNAS)
    d['DT_OCORRENCIA'] = pd.to_datetime(d['DT_OCORRENCIA'], errors='coerce')
    d['DT_NOTIFICACAO'] = pd.to_datetime(d['DT_NOTIFICACAO'], errors='coerce')
    d = d[d['IDADE_ANOS'].ge(18).fillna(False).to_numpy(bool) & d['DT_NOTIFICACAO'].ge(c.INICIO).to_numpy(bool)].copy()
    domestico = (d['AGRESSOR_PARCEIRO_INTIMO'].eq(True) | d['AGRESSOR_FAMILIAR'].eq(True)).fillna(False)
    d['rec'] = (domestico & d['DATAS_CONSISTENTES'].eq(True).fillna(False) & d['DT_OCORRENCIA'].between(c.INICIO, fim)).to_numpy(bool)
    d['ctrl'] = (~domestico).to_numpy(bool)
    d = d[d['rec'] | d['ctrl']]
    d['uf'] = d['COD_MUNICIPIO_RESID'].astype(str).str[:2]
    d = d[d['uf'].str.fullmatch(r'\d\d')]
    d['alc'] = d['AGRESSOR_SUSPEITA_ALCOOL'].map({'SIM': 'A', 'NAO': 'N'}).fillna('I')
    return d


def ufsDoConjunto(d):
    """UFs de 'Brasil sem SP': mesma regra de comum.montarUnidades (até 40% de álcool ignorado em 2011-2024)."""
    r = d[d['rec'] & (d['DT_OCORRENCIA'] <= c.FIM_PRINCIPAL)]
    ign = r.groupby('uf')['alc'].apply(lambda s: (s == 'I').mean())
    return [u for u in ign.index if u != '35' and ign[u] <= 0.40]


class Unidade:
    """Recorte agregado por (data de notificação, município, dia de ocorrência, classe) e controle por (data, município)."""

    def __init__(self, nome, sub, fim, porUf=False):
        self.nome = nome
        self.dias = pd.date_range(c.INICIO, fim)
        self.T = len(self.dias)
        r = sub[sub['rec']]
        g = r.groupby(['DT_NOTIFICACAO', 'COD_MUNICIPIO_NOTIFIC', 'DT_OCORRENCIA', 'alc']).size().reset_index(name='n')
        g = g.sort_values('DT_NOTIFICACAO', kind='stable').reset_index(drop=True)
        k = sub[sub['ctrl']].groupby(['DT_NOTIFICACAO', 'COD_MUNICIPIO_NOTIFIC']).size().reset_index(name='n')
        k = k.sort_values('DT_NOTIFICACAO', kind='stable').reset_index(drop=True)
        cod = pd.factorize(pd.concat([g['COD_MUNICIPIO_NOTIFIC'], k['COD_MUNICIPIO_NOTIFIC']]).astype(str))
        self.municipios = cod[1]
        self.M = len(self.municipios)
        self.mun, self.munC = cod[0][:len(g)], cod[0][len(g):]
        self.s = ((g['DT_NOTIFICACAO'] - c.INICIO).dt.days).to_numpy()          # dia de notificação
        self.o = ((g['DT_OCORRENCIA'] - c.INICIO).dt.days).to_numpy()           # dia de ocorrência
        self.alc = g['alc'].map({'A': 0, 'N': 1, 'I': 2}).to_numpy()
        self.n = g['n'].to_numpy(float)
        self.sC = ((k['DT_NOTIFICACAO'] - c.INICIO).dt.days).to_numpy()
        self.nC = k['n'].to_numpy(float)
        self.W = (self.T - 2) // 7 + 1                                            # semanas completas (seg-dom); a semana w termina no dia 7w+1
        self.S = 7 * (self.W - 1) + 2                                            # dias de notificação cobertos
        self.sem, self.semC = (self.s + 5) // 7, (self.sC + 5) // 7
        self.fimSemana = c.INICIO + pd.to_timedelta(7 * np.arange(self.W) + 1, unit='D')
        self.fronteira = int(max(self.s.max(), self.sC.max()))                   # último dia de notificação nos dados
        ufMun = pd.Series(self.municipios).str[:2].to_numpy()
        self.grupo = pd.factorize(ufMun)[0]                                      # grupo dos municípios pequenos (um por UF)
        self.fonte = self.grupo if porUf else np.arange(self.M)                  # fonte da falha concentrada
        self.dentro, self.dentroC = self.s < self.S, self.sC < self.S

    def diaria(self, n=None, peso=None):
        """Série diária do recorte por data de ocorrência e classe (T x 3)."""
        v = self.n if n is None else n
        if peso is not None:
            v = v * peso
        return np.bincount(self.o * 3 + self.alc, weights=v, minlength=self.T * 3).reshape(self.T, 3)

    def painel(self, n, nC):
        """O[w, m]: notificações (recorte + controle) do município m na semana de notificação w."""
        a = np.bincount(self.sem[self.dentro] * self.M + self.mun[self.dentro], weights=n[self.dentro], minlength=self.W * self.M)
        b = np.bincount(self.semC[self.dentroC] * self.M + self.munC[self.dentroC], weights=nC[self.dentroC], minlength=self.W * self.M)
        return (a + b).reshape(self.W, self.M)

    def porDiaNotif(self, n, nC):
        a = np.bincount(self.s[self.dentro], weights=n[self.dentro], minlength=self.S)
        return a + np.bincount(self.sC[self.dentroC], weights=nC[self.dentroC], minlength=self.S)


def unidades(d, fim, nomes=None):
    """Unidades do trabalho: SP, MG, RJ, PR, RS e Brasil sem SP."""
    saida = []
    for uf, nome in c.UNIDADES.items():
        if nomes is None or nome in nomes:
            saida.append(Unidade(nome, d[d['uf'] == uf], fim))
    if nomes is None or 'Brasil sem SP' in nomes:
        saida.append(Unidade('Brasil sem SP', d[d['uf'].isin(ufsDoConjunto(d))], fim, porUf=True))
    return saida


# ---------------------------------------------------------------- binomial negativa
def caudas(x, mu, phi):
    """P(X <= x) e P(X >= x) para X ~ BN(média mu, variância mu + phi mu²)."""
    x, mu = np.asarray(x, float), np.asarray(mu, float)
    phi = np.broadcast_to(np.asarray(phi, float), mu.shape)
    baixo, alto = np.ones(mu.shape), np.ones(mu.shape)
    ok = mu > 0
    r = 1.0 / np.maximum(phi[ok], 1e-8)
    p = r / (r + mu[ok])
    baixo[ok] = stats.nbinom.cdf(np.floor(x[ok]), r, p)
    alto[ok] = stats.nbinom.sf(np.ceil(x[ok]) - 1, r, p)
    return baixo, alto


def phiRobusto(obs, esp):
    """Sobredispersão a partir do desvio-padrão robusto de obs/esp, descontado o ruído de Poisson."""
    ok = esp > 0
    r = (obs[ok] - esp[ok]) / esp[ok]
    dp = 1.4826 * np.median(np.abs(r - np.median(r)))
    return max(float(dp ** 2 - np.mean(1 / esp[ok])), 1e-3)


# ---------------------------------------------------------------- camada 1: lacunas de datas
def lacunas(N, phi, par=PAR):
    """Dias de lacuna na série diária por data de notificação. Usa só o passado."""
    S = len(N)
    gap = np.zeros(S, bool)
    esperado = np.full(S, np.nan)
    for s in range(S):
        ref = [N[s - 7 * k] for k in range(1, 13) if s - 7 * k >= 0 and not gap[s - 7 * k]][:par['refLacuna']]
        if len(ref) < 4:
            continue
        e = float(np.median(ref))
        esperado[s] = e
        if e > 0 and N[s] <= par['razaoLacuna'] * e:
            gap[s] = caudas(N[s], e, phi)[0] < par['alfaLacuna']
    return gap, esperado


# ---------------------------------------------------------------- camada 2: painel de municípios
def participacao(cumO, cumT, cumZ, w, par):
    lo = max(0, w - par['janela'])
    den = cumT[w] - cumT[lo]
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(((cumZ[w] - cumZ[lo]) >= par['minRef']) & (den > 0), (cumO[w] - cumO[lo]) / den, 0.0)


def painelMunicipios(O, grupo, diasUteis, phi, phiGrupo, par=PAR):
    """Marca municípios anômalos por semana e calcula o déficit. Sequencial no tempo (só usa o passado).

    Devolve dict com: baixo, alto, saos (W x M, bool), T (total comum, numa escala arbitrária), mu (W x M,
    esperado), deficit (W), fator (W; peso das notificações dos municípios sãos), semBase (W, bool).
    """
    W, M = O.shape
    alfa = par['alfa']
    baixo, alto, saos = np.zeros((W, M), bool), np.zeros((W, M), bool), np.zeros((W, M), bool)
    mus = np.zeros((W, M))
    T, deficit, fator = np.full(W, np.nan), np.zeros(W), np.ones(W)
    semBase = np.zeros(W, bool)
    valida = diasUteis >= par['diasUteisMin']
    # somas acumuladas das semanas de referência: z = semana válida e município não marcado em baixa
    cumO, cumT, cumZ = np.zeros((W + 1, M)), np.zeros((W + 1, M)), np.zeros((W + 1, M))
    nG = int(grupo.max()) + 1
    for w in range(W):
        pi = participacao(cumO, cumT, cumZ, w, par)
        P = pi > 0
        Ow = O[w]
        if valida[w] and P.any():
            # ponto de partida: quantil ponderado das razões observado/participação. Uma queda (ou alta) que atinge
            # todos os municípios na mesma proporção muda o total comum e não marca ninguém.
            Tbruto = Ow[P].sum() / pi[P].sum()
            grande = P & (pi * Tbruto >= par['muMin'])
            pequeno = P & ~grande
            og = np.bincount(grupo[pequeno], weights=Ow[pequeno], minlength=nG)
            pg = np.bincount(grupo[pequeno], weights=pi[pequeno], minlength=nG)
            raz = np.concatenate([Ow[grande] / pi[grande], og[pg > 0] / pg[pg > 0]])
            pes = np.concatenate([pi[grande], pg[pg > 0]])
            ordem = np.argsort(raz)
            acum = np.cumsum(pes[ordem])
            Tw = float(raz[ordem][min(np.searchsorted(acum, par['quantilInicial'] * acum[-1]), len(raz) - 1)])
            if Tw <= 0:
                Tw = Tbruto
            H = P.copy()
            lw, hi = np.zeros(M, bool), np.zeros(M, bool)
            for _ in range(12):
                mu = pi * Tw
                lw, hi = np.zeros(M, bool), np.zeros(M, bool)
                b, a = caudas(Ow[grande], mu[grande], phi)
                lw[grande], hi[grande] = b < alfa, a < alfa
                if pequeno.any():
                    mg = np.bincount(grupo[pequeno], weights=mu[pequeno], minlength=nG)
                    b, a = caudas(og, mg, phiGrupo)
                    testavel = mg >= par['muMin']
                    lw[pequeno] = (testavel & (b < alfa))[grupo[pequeno]]
                    hi[pequeno] = (testavel & (a < alfa))[grupo[pequeno]]
                novo = P & ~lw & ~hi
                if pi[novo].sum() < par['minSaos'] * pi[P].sum():
                    semBase[w] = True
                    break
                Tn = Ow[novo].sum() / pi[novo].sum()
                if (novo == H).all() and abs(Tn - Tw) <= 1e-9 * max(Tw, 1.0):
                    break
                H, Tw = novo, Tn
            if semBase[w]:
                # quase tudo anômalo: não há base para corrigir; a semana fica como está
                Tw = Tbruto
                lw, hi = np.zeros(M, bool), np.zeros(M, bool)
                H = P.copy()
            mu = pi * Tw
            d = np.maximum(mu[lw & grande] - Ow[lw & grande], 0.0).sum()
            pq = lw & pequeno
            if pq.any():
                d += np.maximum(np.bincount(grupo[pq], weights=mu[pq], minlength=nG)
                                - np.bincount(grupo[pq], weights=Ow[pq], minlength=nG), 0.0).sum()
            oh = Ow[H].sum()
            T[w], deficit[w], mus[w] = Tw, d, mu
            baixo[w], alto[w], saos[w] = lw, hi, H
            if d > 0 and oh > 0:
                fator[w] = 1.0 + d / oh
            z = ~lw
            cumO[w + 1], cumT[w + 1], cumZ[w + 1] = cumO[w] + Ow * z, cumT[w] + Tw * z, cumZ[w] + z
        elif valida[w]:
            # ainda sem painel (início da série): o total observado serve de escala
            T[w] = Ow.sum()
            cumO[w + 1], cumT[w + 1], cumZ[w + 1] = cumO[w] + Ow, cumT[w] + T[w], cumZ[w] + 1
        else:
            cumO[w + 1], cumT[w + 1], cumZ[w + 1] = cumO[w], cumT[w], cumZ[w]
    return {'baixo': baixo, 'alto': alto, 'saos': saos, 'T': T, 'mu': mus, 'deficit': deficit, 'fator': fator, 'semBase': semBase}


def estimarPhiPainel(O, grupo, diasUteis, w0, w1, par=PAR, phi0=0.02):
    """Sobredispersão por momentos nas semanas w0..w1 (calibração): municípios grandes e grupo dos pequenos."""
    phi, phiG = phi0, phi0

    def momento(obs, mu, f):
        e2 = (obs - mu) ** 2
        corte = e2 <= np.quantile(e2 / (mu + f * mu ** 2), 0.99) * (mu + f * mu ** 2)   # apara 1% dos maiores resíduos
        return max(float((e2[corte] - mu[corte]).sum() / (mu[corte] ** 2).sum()), 1e-4)

    for _ in range(4):
        res = painelMunicipios(O[:w1], grupo, diasUteis[:w1], phi, phiG, par)
        mu = res['mu']
        grande = mu >= par['muMin']
        k = grande & ~res['baixo'] & ~res['alto']
        k[:w0] = False
        novo = momento(O[:w1][k], mu[k], phi)
        peq = (mu > 0) & ~grande
        Og, Mg = np.where(peq, O[:w1], 0).sum(axis=1)[w0:], np.where(peq, mu, 0).sum(axis=1)[w0:]
        ok = Mg >= par['muMin']
        novoG = momento(Og[ok], Mg[ok], phiG) if ok.sum() > 20 else novo
        parar = abs(novo - phi) < 1e-4 and abs(novoG - phiG) < 1e-4
        phi, phiG = novo, novoG
        if parar:
            break
    return phi, phiG


# ---------------------------------------------------------------- camada 3: controle (fichas fora do recorte)
def controleSemanal(X, diasUteis, phi, par=PAR):
    """Completude de cada semana pela série-controle.

    X[w]: notificações do controle na semana w, fora dos dias de lacuna. O nível é a mediana das `refControle`
    semanas anteriores completas e não marcadas; numa semana com dias de lacuna ele é reduzido na proporção dos
    dias que sobraram (com menos de `diasUteisMin` dias, a semana não é testada). Um episódio começa com uma
    semana significativamente baixa e continua enquanto a razão ficar até `cMax`. Falha de registro acaba:
    episódio com mais de `duracaoMax` semanas é tratado como mudança de nível, é desmarcado inteiro e passa a
    servir de referência (por isso a marcação de uma semana pode ser desfeita depois; o resto só usa o passado).
    """
    W = len(X)
    cW, razao, marcada = np.ones(W), np.full(W, np.nan), np.zeros(W, bool)
    cheia = diasUteis >= 7
    inicio = None                                                         # primeira semana do episódio em curso
    w = 0
    while w < W:
        ref = [X[v] for v in range(w - 1, max(-1, w - 27), -1) if cheia[v] and not marcada[v]][:par['refControle']]
        e = float(np.median(ref)) * diasUteis[w] / 7.0 if len(ref) >= 4 else 0.0
        if e <= 0 or diasUteis[w] < par['diasUteisMin']:
            w += 1                                                        # semana não testável: não abre nem fecha episódio
            continue
        razao[w] = X[w] / e
        if razao[w] <= par['cMax'] and (inicio is not None or caudas(X[w], e, phi)[0] < par['alfaControle']):
            if inicio is None:
                inicio = w
            if w - inicio + 1 > par['duracaoMax']:
                marcada[inicio:w], cW[inicio:w] = False, 1.0              # mudança de nível: desfaz e reavalia a semana
                inicio = None
                continue
            marcada[w], cW[w] = True, max(razao[w], par['cMin'])
        else:
            inicio = None
        w += 1
    return cW, razao


# ---------------------------------------------------------------- correção por data de ocorrência
def perfilAtraso(D, valido, par=PAR):
    """pk[o, k]: fração das notificações (atraso <= K) do dia de ocorrência o que chega com atraso k.

    Média dos `refAtraso` mesmos dias da semana anteriores, só nas células fora de lacuna e dentro dos dados.
    """
    T, K1 = D.shape
    R = par['refAtraso']
    m = np.zeros((T, K1))
    for r in range(7):
        idx = np.arange(r, T, 7)
        a = np.vstack([np.zeros(K1), np.cumsum(D[idx] * valido[idx], axis=0)])
        b = np.vstack([np.zeros(K1), np.cumsum(valido[idx].astype(float), axis=0)])
        j = np.arange(len(idx))
        lo = np.maximum(0, j - R)
        with np.errstate(divide='ignore', invalid='ignore'):
            m[idx] = np.where(b[j] - b[lo] > 0, (a[j] - a[lo]) / (b[j] - b[lo]), 0.0)
    tot = m.sum(axis=1, keepdims=True)
    geral = D.sum(axis=0) / max(D.sum(), 1.0)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(tot > 0, m / tot, geral[None, :])


CAMADAS = ('lacunas', 'municipios', 'controle')


def corrigir(u, cal, n=None, nC=None, par=PAR, camadas=CAMADAS, combinar=True):
    """Série diária corrigida do recorte (T x 3) e diagnósticos. `n` e `nC` substituem as contagens (injeção)."""
    n = u.n if n is None else n
    nC = u.nC if nC is None else nC
    T, K = u.T, par['kMax']
    Sx = max(u.fronteira + 1, T) + K + 8                                   # dias de notificação, com folga
    N = u.porDiaNotif(n, nC)
    gap = lacunas(N, cal['phiDia'], par)[0] if 'lacunas' in camadas else np.zeros(u.S, bool)
    gapExt = np.zeros(Sx, bool)
    gapExt[:u.S] = gap
    gapExt[u.fronteira + 1:] = True                                       # depois do fim dos dados nada é observado
    diasUteis = np.bincount((np.arange(u.S) + 5) // 7, weights=(~gap).astype(float), minlength=u.W)[:u.W]
    diasUteis[0] = 7.0                                                    # a primeira semana tem só 2 dias
    # camada 2: pesos dos municípios sãos nas semanas com déficit
    peso, pesoC, res = np.ones(len(n)), np.ones(len(nC)), None
    if 'municipios' in camadas:
        res = painelMunicipios(u.painel(np.where(gapExt[u.s], 0.0, n), np.where(gapExt[u.sC], 0.0, nC)), u.grupo, diasUteis,
                               cal['phiMun'], cal['phiGrupo'], par)
        k = u.dentro
        peso[k] = np.where(res['saos'][u.sem[k], u.mun[k]], res['fator'][u.sem[k]], 1.0)
        k = u.dentroC
        pesoC[k] = np.where(res['saos'][u.semC[k], u.munC[k]], res['fator'][u.semC[k]], 1.0)
    # camada 3: completude semanal pelo controle
    cW, razaoC = np.ones(u.W), np.full(u.W, np.nan)
    k = u.dentroC & ~gapExt[u.sC]
    X = np.bincount(u.semC[k], weights=(nC * pesoC)[k], minlength=u.W)[:u.W]
    if 'controle' in camadas:
        cW, razaoC = controleSemanal(X, diasUteis, cal['phiControle'], par)
    cS = np.ones(Sx)
    cS[:u.S] = cW[(np.arange(u.S) + 5) // 7]
    # camada 1: o que foi notificado fora de lacuna, dividido pela fração esperada dessas notificações
    atraso = u.s - u.o
    curto = atraso <= K
    usavel = ~gapExt[u.s]
    pesoFinal = peso / cS[u.s]
    obs = u.diaria(n)
    longo = u.diaria(np.where(~curto & usavel, n, 0.0), pesoFinal)
    curtoSao = u.diaria(np.where(curto & usavel, n, 0.0), pesoFinal)
    P = np.ones(T)
    afetados = np.zeros(T, bool)
    for s in np.flatnonzero(gapExt[:T + K + 1]):
        afetados[max(0, s - K):min(T, s + 1)] = True
    if afetados.any():
        kk = curto & usavel
        D = np.bincount(u.o[kk] * (K + 1) + atraso[kk], weights=(n * pesoFinal)[kk], minlength=T * (K + 1)).reshape(T, K + 1)
        cel = np.arange(T)[:, None] + np.arange(K + 1)[None, :]
        valido = ~gapExt[cel]
        P = (perfilAtraso(D, valido, par) * valido).sum(axis=1)
        P[~afetados] = 1.0
    cor = longo + curtoSao / np.maximum(P, 1e-9)[:, None]
    cor[P <= 0] = longo[P <= 0]
    fracos = np.flatnonzero(P < par['pMin'])
    if combinar and len(fracos):
        a = 1.0 / cal['cv'] ** 2
        for o in fracos:
            # nível de referência: mesmos dias da semana anteriores, já corrigidos, fora das lacunas fundas
            refs = [o - 7 * j for j in range(1, 13) if o - 7 * j >= 0 and P[o - 7 * j] >= par['pMin']][:par['refNivel']]
            if not refs:
                continue
            base = np.median(cor[refs] - longo[refs], axis=0)           # por classe, só a parte de atraso curto
            b = base.sum()
            if b <= 0:
                continue
            cor[o] = longo[o] + (a * base / b + curtoSao[o]) / (a / b + P[o])
    return {'corrigida': cor, 'observada': obs, 'lacuna': gap, 'P': P, 'painel': res, 'diasUteis': diasUteis, 'N': N,
            'cSemana': cW, 'razaoControle': razaoC, 'controle': X}


def semanal(x):
    """Soma por semana (seg-dom) de uma série diária que começa em comum.INICIO."""
    x = np.asarray(x, float)
    return np.bincount((np.arange(len(x)) + 5) // 7, weights=x)


def calibrar(u, ini=CAL_INI, fim=CAL_FIM, par=PAR):
    """Sobredispersões e cv do nível, estimados na própria unidade antes da janela de avaliação."""
    w0, w1 = int(np.searchsorted(u.fimSemana, ini)), int(np.searchsorted(u.fimSemana, fim))
    s0, s1 = (ini - c.INICIO).days, (fim - c.INICIO).days
    N = u.porDiaNotif(u.n, u.nC)
    e = np.median(np.stack([np.roll(N, 7 * k) for k in range(1, 9)])[:, s0:s1], axis=0)
    # var(N/E) ~ (1/E + phi) x (1 + pi/16): o esperado é uma mediana de 8 dias
    phiDia = max((phiRobusto(N[s0:s1], e) + np.mean(1 / e[e > 0])) / (1 + np.pi / 16) - np.mean(1 / e[e > 0]), 1e-3)
    gap = lacunas(N, phiDia, par)[0]
    diasUteis = np.bincount((np.arange(u.S) + 5) // 7, weights=(~gap).astype(float), minlength=u.W)[:u.W]
    diasUteis[0] = 7.0
    phiMun, phiGrupo = estimarPhiPainel(u.painel(u.n, u.nC), u.grupo, diasUteis, w0, w1, par)
    cal = {'phiDia': float(phiDia), 'phiMun': phiMun, 'phiGrupo': phiGrupo, 'phiControle': 0.01, 'cv': float(np.sqrt(phiDia))}
    r0 = corrigir(u, cal, par=par, camadas=('lacunas', 'municipios'))
    X = r0['controle']
    eX = np.array([np.median(X[max(0, w - par['refControle']):w]) if w >= 4 else np.nan for w in range(u.W)])
    k = np.zeros(u.W, bool)
    k[w0:w1] = True
    k &= np.isfinite(eX) & (eX > 0) & (r0['diasUteis'] >= 7)
    cal['phiControle'] = max((phiRobusto(X[k], eX[k]) + np.mean(1 / eX[k])) / (1 + np.pi / 16) - np.mean(1 / eX[k]), 1e-3)
    return cal
