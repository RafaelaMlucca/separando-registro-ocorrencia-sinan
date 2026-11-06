# Anomalias em séries de notificações de violência doméstica contra mulheres em São Paulo

Trabalho prático da disciplina SCC5977 — Aprendizado de Máquina para Séries Temporais (ICMC-USP).

**Pergunta principal:** como diferentes definições de anomalia (resíduo sazonal, surpresa preditiva e dissimilaridade de subsequências) recuperam eventos recorrentes de calendário, possíveis descontinuidades de registro e o choque da pandemia numa série diária de notificações?

Dois estudos de caso exploratórios completam a análise: notificações no início da pandemia contra uma projeção pré-pandemia, e associação com os jogos do Brasil na Copa do Mundo.

## Dados

- **SINAN/DATASUS (ficha de violência interpessoal)**, microdados consolidados pelo projeto [Flor de Aço](https://github.com/rafa-trindade/flor-de-aco-foundation) (Kaggle: [`rafatrindade/feminicidio-br`](https://www.kaggle.com/datasets/rafatrindade/feminicidio-br)).
- **Recorte:** mulheres ≥ 18 anos, residentes em SP, agressor parceiro íntimo ou familiar, datas consistentes, indexadas pela data de ocorrência.
- **Período:** análise principal em 2011–2024; 2025 (preliminar, até 28/09) só como sensibilidade.
- As contagens são de notificações, não de mulheres únicas nem da violência em si.
- **Copa do Mundo:** [jfjelstul/worldcup](https://github.com/jfjelstul/worldcup).
- **Calendário:** biblioteca `holidays` mais datas comemorativas, gerado em `data/calendario.csv`.

## Estrutura

```
notebooks/
  01_dados_qualidade.ipynb      recorte, fluxo de exclusões, preenchimento, atraso, datas "redondas",
                                possíveis descontinuidades, série diária e calendário
  02_calendario.ipynb           dia da semana e datas do calendário (descritivo)
  03_deteccao_anomalias.ipynb   detectores retrospectivos x causais, nulos, ablação do Matrix Profile
  04_pandemia.ipynb             projeção pré-pandemia, pseudointervenções, intervalo do total
  05_copa.ipynb                 jogos do Brasil na Copa: Poisson, robustez, placebos, hora a hora
  exploratorio/                 versões anteriores (fora do artigo)
resultados/                     tabelas geradas pelos notebooks
figures/                        figuras
data/raw/                       sinan_violencia_mulher.parquet
```

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
bash rodar.sh
```

O notebook 05 baixa os jogos da Copa do GitHub.
