# Mudanças de regime na violência doméstica contra mulheres em São Paulo

Trabalho prático da disciplina SCC5977 — Aprendizado de Máquina para Séries Temporais (ICMC-USP).

**Pergunta:** mudanças estruturais na violência doméstica contra mulheres (pandemia, alterações legais) aparecem nos registros de saúde e do Judiciário? Quando, e com que defasagem entre as fontes?

## Dados

Microdados consolidados pelo projeto [Flor de Aço](https://github.com/rafa-trindade/flor-de-aco-foundation) (Kaggle: [`rafatrindade/feminicidio-br`](https://www.kaggle.com/datasets/rafatrindade/feminicidio-br)).

| Série | Fonte | Recorte | Data |
|---|---|---|---|
| Saúde | SINAN/DATASUS (ficha VIOL) | mulheres ≥ 18 anos, residentes em SP, agressor parceiro íntimo ou familiar | ocorrência |
| Judiciário | DataJud/CNJ (`contexto_domestico`) | TJSP, um registro por processo | ajuizamento |

Periodicidade semanal (semanas terminando no domingo). Faixa etária (18–29, 30–59, 60+) e vínculo mantidos como estratos.

`data/eventos.csv`: eventos de referência para validação qualitativa (conferir datas nas fontes oficiais antes de usar no artigo).

## Estrutura

```
notebooks/
  01_construcao_series.ipynb   download, recorte e agregação semanal
  02_exploratoria.ipynb        cobertura, STL, ACF, ADF/KPSS, composição
  03_matrix_profile.ipynb      discords e FLUSS (z-normalizado e não normalizado), mstump
  04_sensibilidade_m.ipynb     robustez dos achados para m = 4, 8, 13, 26
data/
  raw/          parquets do Kaggle (opcional; senão baixa via kagglehub)
  processed/    series_semanais.parquet
  eventos.csv
figures/
```

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
jupyter lab
```

Executar os notebooks na ordem. O download pelo `kagglehub` dispensa credenciais para datasets públicos; se falhar, baixe os arquivos `datasus_sinan/sinan_violencia_mulher.parquet` e `datajud/datajud_contexto_domestico.parquet` e coloque em `data/raw/`.

## Próximos passos

- Detectores neurais de anomalia/mudança para comparação
- Baselines de change point

