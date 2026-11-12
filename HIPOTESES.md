# Hipóteses e regras de análise: série-controle com álcool

Escrito em 11/11/2026, **antes** de olhar os dados de qualquer estado além de SP. SP já foi explorado e é a amostra de descoberta; MG, RJ, PR e RS são a replicação.

## Problema

Numa série diária de notificações de violência doméstica, picos e quedas podem vir de mudança de comportamento (festas, jogos) ou de falhas do registro (municípios que deixam de notificar). O volume, sozinho, não distingue os dois.

Proposta: usar os casos **sem** suspeita de uso de álcool pelo agressor como série-controle. Uma falha de registro deve atingir as duas séries de forma parecida; um evento ligado a álcool deve atingir sobretudo a série com álcool. A log-odds de álcool (razão entre as duas séries) seria então um sinal de comportamento pouco contaminado pelo registro.

## Dados e recorte

- SINAN, ficha de violência interpessoal (projeto Flor de Aço). Mesmo recorte do notebook 01: idade ≥ 18 anos, agressor parceiro íntimo ou familiar, datas consistentes, ocorrência de 2011-01-01 a 2024-12-31, por UF de residência.
- Séries diárias por UF, a partir de `AGRESSOR_SUSPEITA_ALCOOL`: **A** = "SIM", **N** = "NAO", **I** = "IGNORADO" ou vazio.
- **Estados de replicação:** MG (31), RJ (33), PR (41), RS (43), os quatro maiores depois de SP. Conjunto **Brasil sem SP** para os testes agregados.
- **Regra de qualidade:** um estado entra se o ignorado for ≤ 40% no período; caso contrário, é reportado e excluído.

## Definições fixas

- **Falha de registro:** semana (domingo a domingo, por data de notificação) com número de municípios notificantes < 65% da mediana das 13 semanas anteriores (mínimo de 8). Usa só a cobertura, não a contagem de casos.
- **Eventos de comportamento:** Natal (25/12); dias de jogo do Brasil nas Copas de 2014, 2018 e 2022 (17 datas, horário de Brasília); Carnaval (2 dias); demais feriados de `data/calendario.csv`.
- **Ano Novo** entra à parte: o dia 1º concentra registros por preenchimento aproximado da data, o que deve elevar também a série sem álcool.
- **Modelo:** binomial (A em A + N) e Poisson por série (A, N, I), com efeitos fixos de dia da semana e de ano-mês; termos para Natal, Ano Novo, Carnaval, dia de jogo, dia seguinte ao jogo e demais feriados; dias em semanas de falha fora da amostra; erros HAC com 14 defasagens.

## Hipóteses

**H1. Os eventos se concentram nos casos com álcool.** Natal e dia de jogo aumentam a chance de um caso ter suspeita de álcool (razão de chances > 1).
- *Replica se:* no conjunto Brasil sem SP, o IC 95% da razão de chances exclui 1 para Natal e para dia de jogo, separadamente; e a estimativa é > 1 em pelo menos 3 dos 4 estados.
- Carnaval e demais feriados são reportados como secundários, sem critério.
- *SP (descoberta):* razão de chances 2,23 no Natal e 1,44 no dia de jogo.

**H2. Falhas de registro mudam pouco a composição.** Nas semanas de falha, em comparação com as 5 semanas em volta, a variação absoluta da log-odds de álcool é menor que metade da variação absoluta do log do volume diário.
- *Replica se:* vale no conjunto Brasil sem SP e em pelo menos 3 dos 4 estados.
- *SP (descoberta):* log-odds −0,22 e log do volume −0,84 (razão 0,26).

**H3. A log-odds separa os tipos de anomalia.** Ainda não testada em nenhum estado.
- Detectores: baseline sazonal causal (|x_t − mediana dos mesmos dias da semana nas 4 semanas anteriores|) e resíduo da STL robusta (período 7; |resíduo| ÷ MAD).
- Séries: (a) log do volume total; (b) log-odds de álcool, log((A + 0,5) / (N + 0,5)).
- Alertas: top 30 em 2017–2024, com exclusão de ±3 dias em volta de cada alerta.
- *Previsão:* na série (b), a fração de alertas em semanas de falha é menor que na (a) e não passa do percentil 95 do acaso (mesma seleção sobre scores aleatórios); a fração de alertas a até ±1 dia de um evento de comportamento é maior na (b) que na (a).
- Testada em SP e no conjunto Brasil sem SP.

## Exploratório (sem critério de sucesso)

- Dia seguinte ao jogo: em SP subiu nas duas séries (cerca de +15%), sem relação com álcool.
- Pandemia (16/03 a 31/05/2020): a composição mudou?
- Composição só nos municípios que continuaram notificando durante as falhas, para saber se a pequena queda da log-odds em SP é efeito de mistura entre municípios.

## Compromisso

Os resultados da replicação serão reportados qualquer que seja o resultado. Qualquer mudança nestas regras depois de olhar os dados de replicação será registrada aqui, com data e motivo.
