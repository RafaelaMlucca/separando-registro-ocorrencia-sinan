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

## Esclarecimentos (12/11/2026, antes de olhar os dados de replicação)

Pontos que o texto acima deixava ambíguos, resolvidos ao escrever o código:

1. **UF de residência** = dois primeiros dígitos de `COD_MUNICIPIO_RESID`, como no notebook 01.
2. **Brasil sem SP** = todos os outros 26 estados que passam na regra de qualidade.
3. **Falhas por estado.** A regra de falha é aplicada a cada estado separadamente, com semanas sem nenhum município notificante contadas como zero.
4. **H1 no conjunto:** modelo binomial sobre as somas de A e N dos estados incluídos, retirando de cada dia os casos dos estados que estão em semana de falha. O Poisson do conjunto (descritivo) usa as mesmas somas, com offset para a fração do volume esperado que ficou na amostra.
5. **H2 no conjunto:** somam-se os casos de todos os episódios de falha (estado × semana) e das 5 semanas em volta de cada um, e aplica-se o critério ao total. Um estado de replicação sem nenhuma semana de falha conta como "não replicou" na regra de 3 em 4.
6. **H3 no conjunto:** a regra de falha é aplicada à série agregada (municípios notificantes de todos os estados incluídos).
7. **H3, classificação dos alertas,** nesta ordem: *falha* (dia em semana de falha); *Ano Novo* (1º ou 2 de janeiro); *comportamento* (até ±1 dia do Natal, de um jogo, do Carnaval ou de outra data de `calendario.csv`, exceto a Confraternização Universal); *outro*.
8. **H3 vale numa unidade (SP ou o conjunto)** se as duas previsões valem para os dois detectores.
9. **Limitação:** `calendario.csv` foi gerado com os feriados de SP. Nos outros estados, "demais feriados" inclui o 9 de julho (feriado só de SP) e deixa de fora feriados estaduais.

## Resultado da replicação (12/11/2026)

Script: `scripts/replicacao_alcool.py`. Tabelas: `resultados/replicacao/`. Nenhum estado foi excluído pela regra de qualidade (ignorado entre 20% e 30% nos estados de replicação).

- **H1: não replica pelo critério.** O Natal replica com folga: razão de chances de 2,2 a 2,6 nos quatro estados e 2,26 [1,74; 2,94] no conjunto. O dia de jogo fica significativo no conjunto, 1,18 [1,05; 1,31], mas a razão é > 1 só em 2 dos 4 estados (MG 1,24; RJ 1,72; PR 0,86; RS 0,92), abaixo dos 3 exigidos.
- **H2: replica.** A razão |Δ log-odds| ÷ |Δ log volume| ficou entre 0,03 e 0,24 nos quatro estados e em 0,05 no conjunto, abaixo do limite de 0,5.
- **H3: não vale pelo critério, nem em SP nem no conjunto.** A direção é a prevista em 6 das 8 comparações. No conjunto, a fração de alertas em eventos de comportamento sobe de 0,23–0,37 (volume) para 0,60–0,63 (log-odds). Mas em SP o baseline causal sobre a log-odds ainda põe 13% dos alertas em falhas (acaso: até 10%), e a STL sobre a log-odds marca sobretudo dias sem evento nem falha (67%).

## Análise exploratória pós-replicação (12/11/2026)

Definida depois de ver a H3 e antes de rodar. Não tem critério de sucesso.

**Motivo:** a log-odds crua ignora quantos casos houve no dia. Com poucos casos ela oscila muito por acaso, e foram esses dias que a STL marcou em SP.

**Escore de composição (teste de duas proporções).** Para o dia t: n_t = A_t + N_t; p̂ = proporção com álcool nos dias de referência (soma de A ÷ soma de n); m = total de casos classificados nos dias de referência.

z_t = (A_t − n_t p̂) / √( n_t p̂ (1 − p̂) (1 + n_t / m) )

- **Causal:** referência = mesmos dias da semana nas 4 semanas anteriores.
- **Retrospectivo:** referência = mesmos dias da semana nas 4 semanas anteriores e nas 4 posteriores.
- Escore principal: |z|. Secundário: só z positivo (aumentos da proporção com álcool).

**Comparação** com os detectores de volume da H3 (baseline causal e STL sobre o log do volume), usando a mesma seleção de 30 alertas em 2017–2024, as mesmas categorias e o mesmo acaso. Unidades: SP, MG, RJ, PR, RS e Brasil sem SP.

**Resultado (12/11/2026; exploratório).** Script: `scripts/exploratoria_zscore.py`. Tabela: `resultados/replicacao/exploratoria_zscore.csv`.

- **SP e Brasil sem SP** (56 e 142 casos classificados por dia): o |z| de composição não pôs nenhum dos 30 alertas em semana de falha, contra 10%–27% dos detectores de volume. A fração em eventos de comportamento ficou entre 50% e 73%, contra 20%–37% do volume. Com o z positivo, chegou a 60%–87%.
- **MG, RJ, PR e RS** (14 a 24 casos classificados por dia): as falhas também quase somem dos alertas (0% a 7%), mas a maioria dos alertas cai em dias sem evento conhecido (43%–77%), e a fração em eventos de comportamento fica entre 17% e 50%.
- **Leitura:** o escore de composição separa bem os tipos de anomalia quando há volume. Com menos de uns 25 casos classificados por dia, ainda descarta as falhas, mas os eventos se perdem no ruído. Parte dos "outros" nos estados pode ser feriado estadual ausente de `calendario.csv`.

## Confirmação em 2025 (12/11/2026, antes de olhar os dados de 2025 para esta análise)

O período de 1º/01 a 28/09/2025 (dados preliminares) nunca foi usado em análises de álcool ou de detecção. Ele só apareceu em tabelas descritivas do notebook 01 (atraso, preenchimento, dia 1º).

- **Unidades confirmatórias:** SP e Brasil sem SP, as que têm 50 ou mais casos classificados por dia. MG, RJ, PR e RS entram só como descrição.
- **Escores:** composição |z| causal e retrospectiva (definidos na seção anterior), comparados, respectivamente, ao baseline causal e à STL sobre o log do volume. Tudo calculado na série de 2011 até 28/09/2025.
- **Alertas:** top 10 entre 1º/01 e 28/09/2025, com exclusão de ±3 dias. O k cai de 30 para 10 porque o período tem 271 dias, e não 2.922.
- **Categorias, nesta ordem:**
  - *falha*: semana de falha pela regra de cobertura;
  - *atraso*: 01 a 28/09/2025, quando parte das notificações tardias ainda não tinha entrado na base;
  - *Ano Novo*: 1º e 2/01;
  - *comportamento*: até ±1 dia de uma data de `calendario.csv`, exceto a Confraternização Universal;
  - *outro*.
- **Acaso:** a mesma seleção sobre 500 vetores de scores aleatórios.
- **Critérios,** para cada par (causal × causal e retrospectivo × retrospectivo):
  - **C1:** a fração de alertas em *falha* + *atraso* é menor na composição que no volume. Se o volume não tiver nenhum alerta nessas categorias, C1 é "não testável".
  - **C2:** a fração em *comportamento* é maior na composição que no volume e maior que o percentil 95 do acaso.
- **Veredito:** confirma numa unidade se C2 vale nos dois pares e C1 vale ou não é testável nos dois. **Confirmado** se confirmar em SP e no conjunto; **parcial** se em só um deles.
- **Limitação conhecida:** 2025 não tem Natal nem jogos do Brasil no período. Os eventos são Carnaval e feriados com efeito menor, o que reduz o poder do teste.

**Resultado (12/11/2026): não confirmado.** Script: `scripts/confirmacao_2025.py`. Tabelas: `resultados/replicacao/confirmacao_2025*.csv`.

- **C2 falhou nas duas unidades.** A fração de alertas em datas festivas ficou em 20%–30% em SP (acaso: até 30%) e em 20% no conjunto (acaso: até 20%).
- **C1 valeu onde pôde ser testado.** Não houve semana de falha em 2025. No fim da série, o volume pôs um alerta em setembro (atraso) e a composição nenhum, em SP.
- **Diagnóstico (descritivo, feito depois do teste).** O efeito das datas festivas existe em 2025: z médio de +0,68 em SP e +1,05 no conjunto, contra cerca de −0,1 nos demais dias; o Carnaval ficou no percentil 97–98 de |z|. O que tomou os primeiros lugares foram dias normais de janeiro com z muito negativo (8, 15, 22 e 29/01, até −6,1). A referência desses dias soma os 4 mesmos dias da semana anteriores, e isso inclui o Natal e o Ano Novo, que caem sempre no mesmo dia da semana (em 2024–25, quarta-feira) e têm proporção de álcool muito alta. Com a referência inflada, um dia normal parece uma queda forte. Os detectores de volume usam a mediana, que resiste a isso; o escore de composição usa a soma, que não resiste. A escolha estava errada.
- **Consequência:** não resta amostra intocada nesta base. Qualquer correção do escore (por exemplo, tirar datas do calendário da referência) será exploratória.

## Correção do escore e avaliação com anomalias injetadas (23/11/2026, antes de rodar)

Tudo nesta seção é **exploratório e pós-hoc**: a causa da falha de 2025 já é conhecida e não resta amostra intocada. Nenhum resultado daqui substitui a confirmação. As definições abaixo foram escritas antes de rodar qualquer uma destas análises. Scripts: `scripts/comum.py`, `scripts/injecao.py`, `scripts/escore_corrigido.py`.

**Motivo.** (i) O diagnóstico de 2025 aponta a referência contaminada como causa da falha, mas a correção nunca foi testada. (ii) A avaliação por categoria dos primeiros alertas não tem verdade conhecida: "outro" pode ser evento real, e com k = 10 a decisão depende de 1 ou 2 alertas. Injetar anomalias de tipo conhecido na série real dá rótulos por construção e não depende de amostra intocada.

### Escores

Conjunto de dias contaminados **C** (conhecido de antemão): dias em semana de falha (regra de cobertura); todas as datas de `calendario.csv` e o 2 de janeiro, com ±1 dia; dias de jogo do Brasil na Copa e o dia seguinte.

- **z original:** como definido acima (soma dos mesmos dias da semana nas 4 semanas anteriores).
- **z limpo (escore corrigido principal):** a referência são os 4 mesmos dias da semana mais recentes que não estão em C, procurando até 12 semanas atrás (mínimo de 2 dias; senão, sem escore). O resto da fórmula não muda. Versão retrospectiva: 4 dias limpos antes e 4 depois, até 12 semanas para cada lado.
- **Ablação (estimador):** em vez da proporção da soma, p̂ = mediana das proporções diárias dos dias de referência, com e sem referência limpa. São quatro variantes: {referência original, limpa} × {soma, mediana}.
- **Volume com referência limpa (para a tipagem):** v_t = log(y_t + 0,5) − mediana do log nos mesmos 4 dias de referência limpos.
- **Padronização robusta (só para limiares fixos):** s*_t = (s_t − mediana) ÷ (1,4826 × MAD), com mediana e MAD dos 364 dias anteriores (mínimo de 180).
- Comparações: volume baseline causal e STL (como na H3) e log-odds crua com baseline causal.

### Anomalias injetadas

Unidades: SP, MG, RJ, PR, RS e Brasil sem SP. Janela: 2017–2024. Em cada réplica, a janela é dividida em blocos de 63 dias; sorteiam-se 18 blocos, e cada um recebe uma anomalia nos seus primeiros 28 dias, em dia (ou semana) fora de C. 50 réplicas por unidade, semente fixa.

- **Evento ligado ao álcool** (12 por réplica, 3 de cada intensidade δ ∈ {0,25; 0,5; 1; 2}): A_t recebe Poisson(δ × Ā_t) casos a mais, com Ā_t = média de A nos mesmos dias da semana das 4 semanas anteriores. N e I não mudam. Para referência, as estimativas reais são: demais feriados +15% a +28%, dia de jogo +19% a +43%, Natal +61% a +133%, Ano Novo +111% a +216%.
- **Falha de registro** (6 por réplica), feita nos microdados: apagam-se as notificações de um conjunto de municípios notificantes numa semana (segunda a domingo, pela data de notificação) e as séries são recontadas.
  - *Falha espalhada* (3): cada município notificante da semana sai com probabilidade 0,5.
  - *Falha concentrada* (3): sai só a maior fonte de notificações das 13 semanas anteriores (o maior município notificante; no conjunto, a maior UF).
  - Os 7 dias da semana ficam rotulados como falha.
- As anomalias injetadas **não** são informadas aos escores (não entram em C), salvo na medida de eco indicada abaixo.

**Dias normais** (negativos): dias de 2017–2024 fora de C, sem anomalia injetada e fora dos 28 dias seguintes a uma injeção.

**Medidas**, por unidade e escore, com o limiar no percentil 99 do escore nos dias normais da réplica (1% de falso alarme):
1. **Recall de eventos**, por δ, e AUC (evento injetado × dia normal).
2. **Alerta em falhas**: fração dos dias de falha injetada acima do limiar, por tipo de falha. O ideal para um detector de comportamento é 1% (falha indistinguível de dia normal).
3. **Eco**: fração dos dias t+7, t+14, t+21 e t+28 acima do limiar, depois de evento com δ = 2 e depois de falha. Para o z limpo, o eco também é medido com as datas injetadas informadas em C (caso de data conhecida, como o Natal).

Não há critério de sucesso. Leitura planejada: o z de composição deve ter recall de eventos crescente com δ e com o volume da unidade, alerta em falhas perto de 1% na falha espalhada, e pode subir na concentrada (efeito de mistura entre municípios); os detectores de volume devem alertar nas falhas.

### Tipagem (volume × composição)

Com os escores padronizados z*_C (z limpo, com sinal) e z*_V (volume limpo, com sinal) e limiar fixo τ = 3, nesta ordem:
- z*_C ≥ τ: **alta da composição** (compatível com evento ligado ao álcool);
- z*_C ≤ −τ: **queda da composição**;
- z*_V ≤ −τ: **queda de volume com composição estável** (compatível com falha de registro);
- z*_V ≥ τ: **alta de volume com composição estável** (compatível com artefato de data ou evento sem relação com álcool);
- senão: normal.

Avaliação: distribuição dos tipos atribuídos aos dias de evento injetado (por δ), de falha injetada (por tipo) e normais; e, nos dados reais de 2017–2024, aos dias de falha, Natal, 1º de janeiro, Carnaval, jogo, dia seguinte ao jogo, demais datas do calendário e demais dias. Descritivo.

### Dados reais com o escore corrigido

- 2017–2024: mesma seleção de 30 alertas, mesmas categorias e mesmo acaso da análise exploratória, para as quatro variantes causais e o z limpo retrospectivo.
- 2025: mesma seleção de 10 alertas e mesmos critérios C1 e C2, reportados como "o que teria acontecido". **Não é confirmação.**
- Eco real: z médio nos 4 mesmos dias da semana seguintes ao Natal e ao Ano Novo (2017–2025), z original × z limpo.

### Conferência de números do artigo que estavam fora do repositório

`scripts/revisao_copa_pandemia.py` refaz o modelo da Copa do notebook 05 sem os dias de falha e a posição do efeito entre os placebos, e conta os municípios notificantes de SP antes e durante 16/03–31/05/2020. Se os números diferirem dos que estão no rascunho do artigo, valem os do script.

## Compromisso

Os resultados da replicação serão reportados qualquer que seja o resultado. Qualquer mudança nestas regras depois de olhar os dados de replicação será registrada aqui, com data e motivo.
