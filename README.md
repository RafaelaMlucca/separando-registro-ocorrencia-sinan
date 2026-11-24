# Separando registro e ocorrência nas notificações de violência doméstica (SINAN)

Trabalho prático da disciplina SCC5977 — Aprendizado de Máquina para Séries Temporais (ICMC-USP).

**Problema.** Uma série diária de notificações de violência doméstica mede a violência que chega aos serviços e também o funcionamento do registro. Uma queda pode ser de comportamento ou de falha do sistema, e o volume sozinho não distingue as duas.

**Proposta.** Corrigir as falhas de registro com séries-controle tiradas da mesma ficha: algo que a falha atinge do mesmo jeito e o comportamento não. São três camadas de correção e uma de verificação:

| Camada | Falha que enxerga | Controle |
|---|---|---|
| 1. Datas | lacuna: dias sem nenhuma notificação | notificações do mesmo dia de ocorrência feitas em outras datas (atraso) |
| 2. Municípios | município muito abaixo da sua participação usual | os outros municípios da mesma semana |
| 3. Tipo de ficha | perda geral: tudo cai junto | fichas de mulheres adultas fora do recorte |
| Álcool (não corrige) | o desvio que sobra | casos sem suspeita de álcool do agressor |

A saída é uma **série diária corrigida**, por data de ocorrência e classe de álcool, para cada unidade: `resultados/painel/serie_corrigida_<unidade>.csv`.

**Onde ler.**
- [artigo/main.pdf](artigo/main.pdf): o artigo.
- [HIPOTESES.md](HIPOTESES.md): hipóteses, critérios, tentativas abandonadas e resultados de cada etapa, na ordem em que foram escritos.

## Resultados em resumo

**Série corrigida (etapa 7).** Método desenvolvido em SP; parâmetros e critérios congelados antes de rodar nas outras unidades. O erro é o do total de casos nas janelas com falha injetada (verdade conhecida).

| Pergunta | Estatuto | Resultado |
|---|---|---|
| P1. O método reduz o erro à metade? | critério congelado, replicação | **Não valeu pelo critério** (pedia 3 de 4 estados). Vale no conjunto do país (34% → 7%), em MG e no RJ; não no PR nem no RS. |
| P2. As semanas normais ficam intactas? | critério congelado, replicação | **Valeu**: distorção de 0,6% a 1,7%. |
| P3. O método ganha dos comparadores simples? | critério congelado, replicação | **Não valeu pelo critério.** Ganha no conjunto, em MG e no RJ; empata com a imputação simples no PR e no RS. |
| P1 a P3 em 2025 (SP e conjunto) | critério congelado | **Valeram** os três (SP: 35,5% → 11,0%; conjunto: 33,8% → 7,3%). |
| O que é corrigido em todas as unidades? | replicação, por tipo | As lacunas de datas: erro de 62%–81% para 4%–11%. |
| Onde o método é fraco? | replicação, por tipo | Perdas gerais em estados com poucas fichas de controle; falha que atinge metade dos municípios ao mesmo tempo. |
| A composição de álcool muda nas semanas corrigidas? | descritivo | Quase nada em SP: a variação da log-odds é 7% da variação do log do volume. |
| Efeito dos jogos da Copa em SP | descritivo | +33% na série observada; +18% (IC 95% +7% a +30%) na corrigida. |
| Previsão semanal depois de uma falha (SP) | descritivo, 27 origens | Erro de 10,8% com o histórico observado e 6,9% com o corrigido. |

**Série-controle de álcool (etapas 1 a 6).**

| Pergunta | Estatuto | Resultado |
|---|---|---|
| H1. Os eventos se concentram nos casos com álcool? | pré-registrada, replicação | Não replicou pelo critério. Natal: sim, em todos os estados. Jogos da Copa: em 2 de 4. |
| H2. As falhas mudam pouco a composição? | pré-registrada, replicação | Replicou nos 4 estados e no conjunto. |
| H3. A log-odds separa os tipos de anomalia? | pré-registrada | Não valeu pelo critério. |
| O escore binomial separa os tipos em 2017–2024? | exploratória | Sim em SP e no conjunto; não nos estados menores. |
| O escore se confirma em 2025? | pré-registrada, confirmação | Não confirmado. |
| O que cada escore enxerga em anomalias de tipo conhecido? | pós-hoc, injeção | A composição alerta em 1% dos dias de falha (igual a dias normais) e detecta eventos de +100% ou mais. |
| A correção da referência muda o resultado de 2025? | pós-hoc | Elimina os falsos alertas de janeiro, mas não mudaria o veredito. |

Dois achados sobre os dados, úteis a quem for usá-los. Os dois foram conferidos nos arquivos originais do DATASUS (`VIOLBR11` a `VIOLBR25`, baixados em 24/11/2026) e estão na fonte, não só na base consolidada:

- **De 1 a 10/09/2022 e de 1 a 10/11/2022, 26 das 27 UFs não têm nenhuma notificação.** Os 817 registros que existem nesses 20 dias foram todos notificados no Espírito Santo, que desde 2020 registra a violência em sistema próprio, fora do SINAN.
- **Nos arquivos de 2011 a 2015, a data de ocorrência é igual à de notificação em 100% dos registros.** Séries "por data de ocorrência" são, até 2015, séries por data de notificação.

A mesma conferência mostrou que a base consolidada é idêntica aos arquivos atuais do DATASUS de 2011 a 2024, que o arquivo preliminar de 2025 já tem 8% mais registros que a versão consolidada, e que os arquivos originais trazem a data de digitação, que a consolidação não tem. Detalhes em `resultados/conferencia_datasus/`.

## Dados

- **SINAN/DATASUS (ficha de violência interpessoal)**, microdados consolidados pelo projeto [Flor de Aço](https://github.com/rafa-trindade/flor-de-aco-foundation) (Kaggle: [`rafatrindade/feminicidio-br`](https://www.kaggle.com/datasets/rafatrindade/feminicidio-br)). O arquivo `sinan_violencia_mulher.parquet` vai em `data/raw/` e não está no repositório.
- **Recorte:** mulheres ≥ 18 anos, agressor parceiro íntimo ou familiar, datas consistentes, por UF de residência e data de ocorrência.
- **Controle:** mulheres ≥ 18 anos com agressor não doméstico ou não informado (só a data e o município de notificação são usados).
- **Período:** 2011–2024. A série corrigida é calibrada de julho de 2016 a dezembro de 2017 e avaliada em 2018–2024. 2025 (preliminar) só entra nas etapas de confirmação.
- As contagens são de notificações, não de mulheres nem de episódios de violência.
- **Copa do Mundo:** [jfjelstul/worldcup](https://github.com/jfjelstul/worldcup).
- **Calendário:** biblioteca `holidays` mais datas comemorativas, em `data/calendario.csv`.

## Estrutura

```
HIPOTESES.md                    registro das hipóteses, critérios e resultados, por data
artigo/                         main.tex, referencias.bib, figuras/ e main.pdf
artigo/versao_anterior/         o artigo antes da série corrigida (só a série-controle de álcool)
notebooks/                      etapa 1: detectores de volume em SP
  01_dados_qualidade.ipynb        recorte, exclusões, preenchimento, atraso, descontinuidades, calendário
  02_calendario.ipynb             dia da semana e datas do calendário (descritivo)
  03_deteccao_anomalias.ipynb     STL, Matrix Profile, MLP, LSTM e TCN; nulos de permutação
  04_pandemia.ipynb               projeção pré-pandemia e intervalo por backtest
  05_copa.ipynb                   jogos do Brasil na Copa: Poisson, robustez, placebos
scripts/
  painel.py                       etapa 7: o método (lacunas, painel de municípios, controle, correção)
  painel_desenvolvimento.py       etapa 7: variantes de parâmetros em SP
  painel_injecao.py               etapa 7: avaliação com anomalias injetadas
  painel_criterios.py             etapa 7: critérios P1 a P3
  painel_real.py                  etapa 7: série corrigida nos dados reais, Copa, pandemia, previsão
  figuras_painel.py               figuras da série corrigida
  conferencia_datasus.py          conferência dos achados da base nos arquivos originais do DATASUS
  replicacao_alcool.py            etapa 3: H1, H2 e H3 (pré-registrado)
  exploratoria_zscore.py          etapa 4: escore binomial de composição
  confirmacao_2025.py             etapa 5: confirmação em 2025 (pré-registrado)
  comum.py                        funções das etapas 6 e 7
  injecao.py                      etapa 6: anomalias injetadas (escores de álcool e de volume)
  escore_corrigido.py             etapa 6: escore corrigido e tipagem nos dados reais
  revisao_copa_pandemia.py        conferência de números da Copa e da pandemia
  figuras_artigo.py               figuras das etapas 3 a 6
resultados/                     tabelas dos notebooks
resultados/replicacao/          tabelas das etapas 3 a 5
resultados/pos_hoc/             tabelas e saídas da etapa 6
resultados/painel/              tabelas, logs e séries corrigidas da etapa 7
resultados/conferencia_datasus/ conferência com os arquivos originais (tamanho e SHA-256 de cada arquivo, tabelas, log)
```

Os três scripts pré-registrados não foram alterados depois de rodados.

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

bash rodar.sh                                              # notebooks 01 a 05 (o 05 baixa os jogos da Copa)

# etapas 3 a 6: série-controle de álcool
python scripts/replicacao_alcool.py . resultados/replicacao
python scripts/exploratoria_zscore.py . resultados/replicacao
python scripts/confirmacao_2025.py . resultados/replicacao
python scripts/injecao.py . resultados/pos_hoc              # 50 réplicas por unidade; leva alguns minutos
python scripts/escore_corrigido.py . resultados/pos_hoc
python scripts/revisao_copa_pandemia.py . resultados/pos_hoc

# etapa 7: série corrigida
python scripts/painel_desenvolvimento.py . resultados/painel 20                    # variantes em SP
python scripts/painel_injecao.py . resultados/painel SP 50                          # desenvolvimento
python scripts/painel_injecao.py . resultados/painel "MG,RJ,PR,RS,Brasil sem SP" 50 # replicação (o conjunto demora)
python scripts/painel_injecao.py . resultados/painel SP 300 2025                    # 2025
python scripts/painel_injecao.py . resultados/painel "Brasil sem SP" 120 2025
python scripts/painel_criterios.py resultados/painel
python scripts/painel_real.py . resultados/painel todas

# conferência com os arquivos originais do DATASUS (cerca de 330 MB de download)
mkdir -p data/raw/datasus && cd data/raw/datasus
for a in $(seq 11 24); do curl -R -O "ftp://ftp.datasus.gov.br/dissemin/publicos/SINAN/DADOS/FINAIS/VIOLBR$a.dbc"; done
curl -R -O "ftp://ftp.datasus.gov.br/dissemin/publicos/SINAN/DADOS/PRELIM/VIOLBR25.dbc"
cd ../../..
python -I scripts/conferencia_datasus.py . resultados/conferencia_datasus

python scripts/figuras_artigo.py . artigo/figuras
python scripts/figuras_painel.py . artigo/figuras
cd artigo && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

Os scripts precisam de `pandas`, `numpy`, `scipy`, `pyarrow`, `statsmodels` e `matplotlib`. `stumpy` e `torch` são usados apenas no notebook 03, e `datasus-dbc` apenas na conferência com os arquivos originais. O DATASUS atualiza esses arquivos; os SHA-256 dos que foram usados estão em `resultados/conferencia_datasus/arquivos.csv`.
