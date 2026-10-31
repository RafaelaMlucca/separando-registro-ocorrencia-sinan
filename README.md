# Violência doméstica contra mulheres em São Paulo: anomalias de calendário e o efeito da pandemia

Trabalho prático da disciplina SCC5977 — Aprendizado de Máquina para Séries Temporais (ICMC-USP).

**Perguntas**
1. Detectores não supervisionados (Matrix Profile, STL, MLP) recuperam as datas de calendário em que a violência doméstica se altera, sem conhecê-las previamente? O calendário serve de gabarito para medir precisão e recall.
2. Quanto as notificações em 2020 se afastaram do esperado sem a pandemia? Contrafactual com modelos clássicos, rede neural e modelo de fundação (Chronos), com intervalos conformes.

## Dados

Microdados consolidados pelo projeto [Flor de Aço](https://github.com/rafa-trindade/flor-de-aco-foundation) (Kaggle: [`rafatrindade/feminicidio-br`](https://www.kaggle.com/datasets/rafatrindade/feminicidio-br)).

| Série | Fonte | Recorte | Data |
|---|---|---|---|
| Saúde | SINAN/DATASUS (ficha VIOL) | mulheres ≥ 18 anos, residentes em SP, agressor parceiro íntimo ou familiar | ocorrência |
| Judiciário | DataJud/CNJ (`contexto_domestico`) | TJSP, um registro por processo | ajuizamento |

`data/eventos.csv` (leis e quarentena) e `data/calendario.csv` (feriados e datas comemorativas, gerado no notebook 05). Conferir as datas de `eventos.csv` nas fontes oficiais antes de usar no artigo.

## Estrutura

```
notebooks/
  01_construcao_series.ipynb        recorte e séries semanais (SINAN e DataJud)
  02_exploratoria.ipynb             cobertura, STL, ACF, ADF/KPSS, composição
  03_matrix_profile.ipynb           discords e FLUSS semanais (qualidade de dados)
  04_sensibilidade_m.ipynb          robustez dos achados para m = 4, 8, 13, 26
  05_serie_diaria.ipynb             série diária, calendário, efeito de dia da semana e feriados
  06_anomalias_calendario.ipynb     detectores avaliados contra o calendário
  07_contrafactual_pandemia.ipynb   backtest, intervalos conformes e efeito em 2020
  08_futebol.ipynb                  jogos (Brasileirão e Copa) e casos diários
  09_comparacao_detectores.ipynb    LSTM, TCN e Chronos somados aos detectores do 06
  10_estratos_hora.ipynb            efeitos por estrato, pandemia por estrato e hora da ocorrência
  11_futebol_odds.ipynb             derrotas inesperadas com odds (replicação de Card & Dahl)
  12_cobertura_intervalos.ipynb     cobertura dos intervalos conformes e nativos
  13_torneios.ipynb                 Brasileirão, Copa do Brasil, Libertadores e Copa do Mundo (eliminações e títulos)
resultados/                         tabelas para o artigo (geradas por 07, 08 e 09)
rodar.sh                            executa 07 a 12 (ou só os indicados: bash rodar.sh 10_estratos_hora)
```

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
jupyter lab
```

Executar na ordem. O notebook 05 lê o parquet do SINAN em `data/raw/`. O 07 baixa o Chronos-Bolt do Hugging Face na primeira execução.
