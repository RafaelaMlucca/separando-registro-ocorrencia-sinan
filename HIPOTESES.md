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

**Acréscimo de 23/11/2026, depois de ver os resultados acima (alertas com limiar fixo).** Os 10 primeiros alertas de 2025 do z limpo têm 2 ou 3 dias com |z| alto (Ano Novo, Carnaval) e o resto com |z| entre 2,2 e 2,9, que é o que o acaso produz em 271 dias. A lista de tamanho fixo obriga a completar os 10 com ruído. Por isso se acrescenta a contagem dos dias com tipo "alta da composição" (z*_C ≥ 3, mesma tipagem e mesmo limiar definidos acima, sem ajuste) por categoria do dia, em 2017–2024 e em 2025, para SP e Brasil sem SP. É descritivo e foi motivado pelos dados.

### Conferência de números do artigo que estavam fora do repositório

`scripts/revisao_copa_pandemia.py` refaz o modelo da Copa do notebook 05 sem os dias de falha e a posição do efeito entre os placebos, e conta os municípios notificantes de SP antes e durante 16/03–31/05/2020. Se os números diferirem dos que estão no rascunho do artigo, valem os do script.

### Resultado (23/11/2026; exploratório e pós-hoc)

Tabelas e saídas completas em `resultados/pos_hoc/`.

**Anomalias injetadas** (50 réplicas por unidade: 150 eventos por intensidade e 150 semanas de cada tipo de falha; limiar com 1% de falso alarme).

- **A composição não enxerga as falhas.** O z limpo alertou em 0,5% a 1,4% dos dias de falha injetada, espalhada ou concentrada, o mesmo que em dias normais. Os detectores de volume alertaram em 5% a 37% dos dias de falha espalhada. A log-odds crua alertou em cerca de 3%, o triplo do nominal.
- **A composição detecta melhor os eventos, mas só os fortes.** Com +100% de casos com álcool (ordem de grandeza do Natal), o z limpo detectou 46% dos eventos em SP e 85% no conjunto, contra 3% e 32% do baseline de volume. Com +25% (ordem dos feriados comuns), detectou 3% e 9%. Nos estados com 14 a 24 casos classificados por dia, detectou de 7% a 20% dos eventos de +100%.
- **O eco reproduz a falha de 2025.** Depois de um evento de +200% não informado, o z original e o z limpo alertaram em 12% (SP) e 26%–32% (conjunto) dos mesmos dias da semana das 4 semanas seguintes. Com a mediana no lugar da soma, o eco caiu para 2%–4%; com a data informada, para 1%–3%. O recall de eventos não mudou com a mediana.
- **Tamanho das falhas injetadas.** A falha espalhada tirou de 27% a 36% do volume da semana; a concentrada, de 2% (RS) a 28% (RJ). São mais brandas que as falhas reais de SP (−57%).
- **Tipagem.** 98,7% a 99,3% dos dias normais ficaram como normais. Os eventos de +200% foram tipados como alta da composição em 83% (SP) e 100% (conjunto) dos casos. Só 25% (SP) e 40% (conjunto) dos dias de falha espalhada passaram o limiar de queda de volume, mas quase nenhum (≤ 0,3%) foi tipado como mudança de composição.

**Dados reais.**

- **Eco de janeiro.** Nos dias 8, 15, 22 e 29/01 de 2017 a 2025, o z original teve média de −1,5 (SP) e −2,3 (conjunto), com 31% e 53% dos dias abaixo de −2. Com o z limpo, a média foi 0,0 e −0,1, com 0% e 3% abaixo de −2.
- **2017–2024.** O z limpo continuou sem alertas em falhas em SP e no conjunto. A fração em datas festivas foi de 47% em SP (53% com o z original) e de 80% no conjunto (60% com o original).
- **2025: a correção não muda o veredito.** Com o z limpo, a fração dos 10 primeiros alertas em datas festivas foi de 20%–30% em SP (acaso: até 30%) e 20% no conjunto (acaso: até 20%). O critério C2 continuaria sem valer. O diagnóstico de 12/11 explicava os falsos alertas de janeiro, mas não bastava para fazer o critério valer: sem o eco, os 10 primeiros lugares têm o 1º de janeiro, o Carnaval e dias com |z| entre 2,2 e 2,9. Os eventos do período (feriados comuns e Carnaval) estão na faixa em que o recall medido na injeção é de 3% a 35%.
- **Limiar fixo (acréscimo).** Em 2017–2024, dos dias tipados como alta da composição, 14 de 17 em SP e 24 de 26 no conjunto estão em datas festivas ou no Ano Novo, e nenhum em semana de falha. Em 2025, o conjunto teve 3 dias (1º/01 e os dois de Carnaval) e SP nenhum.

**Conferência de números.**

- **Copa.** O rascunho do artigo dizia que, sem as semanas de falha, o efeito do dia de jogo caía de +33% para +20%. Esse número vem da regra antiga do notebook 01 (queda de casos, 18 semanas), que é circular. Com a regra de cobertura deste documento (13 semanas), o efeito é +25% (IC 95% +14% a +38%); a véspera fica em +17% e o dia seguinte em +21%. Vale o número da regra de cobertura.
- **Placebos da Copa.** Nenhum dos 11 placebos teve efeito maior que o real (p por posição = 0,083, o menor possível com 11); 2 ou 3 dos 11 tiveram p < 0,05.
- **Pandemia.** Os municípios notificantes por semana caíram de 134,3 para 117,6 (−12,4%), como estava no rascunho.

**Leitura.** A parte do método que trata do registro tem agora duas evidências independentes: a H2 replicada e a injeção com verdade conhecida. A parte do comportamento continua sem confirmação fora da amostra. A injeção mostra por quê: a confirmação de 2025 pedia que eventos fracos dominassem uma lista de tamanho fixo, o que o escore não consegue fazer nem quando funciona. Uma nova confirmação precisa de eventos fortes (Natal de 2025, Copa de 2026) e de um critério com limiar fixo.

## Série corrigida pelo painel de municípios, com o álcool no desvio comum (24/11/2026, antes de rodar)

**Motivo.** O trabalho até aqui usa a composição de álcool sozinha, e o que ela entrega é um alerta por dia, com pouco poder. A ideia desta etapa é mudar a entrega: uma **série corrigida** das falhas de registro, obtida do painel município notificante × semana, com a composição de álcool no papel que o painel não cobre (o desvio que atinge todos os municípios ao mesmo tempo).

**O que já foi visto antes de escrever isto.** Todas as análises anteriores deste documento, inclusive 2025 para a composição. Para esta etapa, só duas tabelas de SP: casos e municípios notificantes por semana, em média anual (2011–2024) e semana a semana de outubro a dezembro de 2022. A coluna de unidade notificadora está vazia na base, e não há data de digitação. Nenhum modelo por município foi ajustado até aqui.

### Método

Unidade: residentes de uma UF (ou do conjunto), como antes. Painel: O(m, w) = notificações do recorte feitas no município notificante m na semana w (segunda a domingo, pela data de notificação), somando as três classes de álcool.

1. **Participação.** π(m, w) = participação do município no total corrigido da unidade nas suas semanas de referência: as semanas mais recentes, antes de w, em que m não foi marcado como anômalo, dentro de uma janela fixa. Só usa o passado. Município sem o mínimo de semanas de referência fica fora do painel (suas notificações contam como estão).
2. **Total comum.** Na semana w, o total esperado da unidade é T(w) = Σ O(m, w) ÷ Σ π(m, w), com as somas sobre os municípios **sãos** (não marcados). T(w) vem dos dados da própria semana: tendência, sazonalidade e eventos que atingem todos os municípios entram nele, sem modelo de previsão.
3. **Município anômalo.** m é marcado na semana w quando O(m, w) é improvável dado π(m, w) × T(w), numa binomial negativa (cauda inferior ou superior, nível α). Os municípios pequenos demais para o teste individual são testados em grupo. Os passos 2 e 3 se repetem até o conjunto de sãos não mudar.
4. **Série corrigida.** O déficit da semana é a soma, nos municípios marcados na cauda inferior, de π(m, w) × T(w) − O(m, w). O déficit é distribuído como peso sobre as notificações dos municípios sãos da mesma semana. Somando os pesos por data de ocorrência e por classe de álcool, sai a série diária corrigida (A, N, I), sem modelo de atraso. Completude estimada da semana: c(w) = observado ÷ corrigido.
5. **Desvio comum e álcool.** O painel é cego, por construção, para o que atinge todos os municípios na mesma proporção. Nesse caso decide a composição: a tipagem volume × composição já definida (z limpo, τ = 3) é aplicada à série corrigida, por dia e por semana. Queda de volume com composição estável = compatível com perda geral de registro ou de acesso ao serviço; alta da composição = compatível com evento ligado ao álcool.

O método corrige falhas de curta duração. A expansão da cobertura ao longo dos anos (entrada de municípios) não é corrigida e continua na série.

### Avaliação com anomalias injetadas (verdade conhecida)

Mesma lógica de 23/11, agora com a série corrigida como objeto. Janela de avaliação: semanas de 2017–2024. Blocos de 9 semanas; 18 blocos por réplica, 3 de cada tipo, anomalia em semana não marcada como falha nos dados reais:

- **espalhada:** cada município notificante da semana sai com probabilidade 0,5;
- **concentrada:** sai o maior município notificante das 13 semanas anteriores (no conjunto, a maior UF);
- **parcial:** metade dos municípios (sorteados) perde cada notificação com probabilidade 0,5; nenhum município some por desenho;
- **espalhada de 4 semanas:** os mesmos municípios, sorteados com probabilidade 0,5, ficam fora por 4 semanas seguidas;
- **geral:** toda notificação da semana some com probabilidade 0,3 (o caso em que o painel é cego);
- **evento ligado ao álcool:** num dia, casos a mais na série A (δ = 1), distribuídos entre os municípios na proporção dos casos A do dia.

A verdade é a série real antes da injeção. **Comparadores:** (0) série sem correção; (1) casos por município notificante (observado × mediana do nº de municípios notificantes das 13 semanas anteriores ÷ nº da semana); (2) regra de cobertura + imputação (nas semanas abaixo de 65%, o total é trocado pela mediana das 4 semanas anteriores não marcadas); (3) painel.

**Medidas:** erro relativo absoluto do total semanal nas semanas de falha, por tipo; distorção nas semanas normais (|corrigido − observado| ÷ observado); razão corrigido ÷ verdadeiro no dia do evento; detecção de semana de falha por 1 − c(w), contra a razão de cobertura; erro da série diária por data de ocorrência; tipagem (por dia e por semana) das falhas gerais e dos eventos.

### Protocolo

- **Desenvolvimento em SP** (dados reais e injeção, 2011–2024): escolha de α, do tamanho mínimo para teste individual, da janela de referência, da sobredispersão e dos limiares numéricos dos critérios abaixo. Tudo o que for tentado em SP fica no log.
- **Congelamento:** os parâmetros e os limiares são escritos neste documento antes de rodar em qualquer outra unidade.
- **Replicação** em MG, RJ, PR, RS e Brasil sem SP, com os parâmetros congelados. Critérios (vale se valer em pelo menos 3 dos 4 estados e também no conjunto):
  - **P1. O painel corrige.** Nas falhas que ele pode ver (espalhada, concentrada, parcial, espalhada de 4 semanas, somadas), o erro médio da série corrigida é menor que uma fração fixada do erro da série sem correção.
  - **P2. O painel não estraga as semanas normais.** A distorção média nas semanas normais fica abaixo de um limite fixado.
  - **P3. O painel ganha dos comparadores** (1) e (2) no erro médio de P1.
  - Sem critério (previsão registrada): na falha geral o painel não corrige; a tipagem semanal marca queda de volume com composição estável; o evento não é apagado nem inflado pela correção.
- **2025** (janeiro a agosto): mesma injeção, parâmetros congelados, mesmos critérios, para SP e Brasil sem SP. 2025 já foi usado na análise da composição, mas não para o painel.

### Usos nos dados reais (descritivo)

Semanas com c(w) baixo e comparação com as semanas de falha da regra de cobertura; novembro de 2022 em SP; efeito da Copa (SP) com a série corrigida, contra a série crua e contra a retirada das semanas de falha; decomposição da queda de 16/03 a 31/05/2020 em parte concentrada e parte comum, com a composição do período; previsão semanal (1 a 4 semanas à frente, origem móvel) com histórico cru e corrigido, avaliada em semanas-alvo sem falha; setembro de 2025 (dados incompletos), como caso real de perda geral.

Scripts: `scripts/painel.py` (método), `scripts/painel_desenvolvimento.py` (SP), `scripts/painel_injecao.py`, `scripts/painel_real.py`. Saídas em `resultados/painel/`.

### Acréscimo de 24/11/2026, no início do desenvolvimento em SP: lacunas de datas

**O que foi visto.** Antes de programar o painel, olhei as falhas reais de SP por dia e por município. As duas falhas de 2022 não são municípios que somem: são **datas de notificação ausentes**. Não há nenhuma notificação com data de 1 a 10/09/2022 nem de 1 a 10/11/2022. As falhas de 2019 e 2020 têm o padrão esperado (alguns municípios grandes a zero, a capital a 55%–60%, outros normais). Para saber se a lacuna era só de SP, contei as notificações por data em MG, RJ, PR e RS: os mesmos 20 dias estão vazios nos quatro. **Isso é um olhar sobre os estados de replicação**, limitado à contagem diária por data de notificação (dias com menos de 40% do esperado). Não ajustei nem avaliei nada neles.

**Consequência para o método.** Uma lacuna de datas atinge todos os municípios ao mesmo tempo, e o painel por município não a vê. Mas ela atua no eixo da data de notificação, e o comportamento atua no eixo da data de ocorrência: 64% das notificações de SP são feitas no dia da ocorrência e 85% em até 6 dias, de modo que parte dos casos ocorridos numa lacuna é notificada depois dela. Acrescenta-se uma camada:

- **Dia de lacuna:** dia em que o total de notificações da unidade, pela data de notificação, é improvável (binomial negativa, cauda inferior, nível bem menor que o do painel) dado o mesmo dia da semana das semanas anteriores.
- **Correção:** para cada dia de ocorrência, a contagem das notificações feitas fora de lacuna é dividida pela fração esperada dessas notificações, tirada da distribuição do atraso em dias de referência. Os pesos do painel de municípios entram antes dessa divisão.

**Consequência para a avaliação.** Entra um sétimo tipo de anomalia injetada, **lacuna de datas** (todas as notificações com data num intervalo de dias consecutivos somem), e cada réplica passa a ter 21 blocos. O erro passa a ser medido na série por **data de ocorrência** (total da semana e dia a dia), que é a série de interesse, para todos os tipos. Os critérios P1 a P3 incluem a lacuna entre as falhas que o método pode ver. A falha geral (perda de 30% espalhada pela semana) continua sendo o caso cego, a cargo da composição.

### Desenvolvimento em SP e congelamento (24/11/2026, antes de rodar nas outras unidades)

O desenvolvimento em SP mudou o desenho. Fica registrado o que os dados mostraram, o que foi tentado e o que ficou. Log: `resultados/painel/desenvolvimento_sp.log`.

**O que os dados de SP mostraram.**

1. **As falhas reais de SP quase não são de municípios.** As de 2022 são lacunas de datas (acima). As de novembro de 2019 e de outubro–novembro de 2020 são **perdas gerais**: a capital, os municípios grandes e os pequenos caem juntos, cerca de 40% a 65%, por 4 a 7 semanas. A regra de cobertura dispara nelas porque, com metade das notificações, os municípios pequenos ficam sem nenhuma por acaso. Falhas de município isolado existem, mas somam cerca de 1,3% do volume de 2018–2024.
2. **Antes de 2016 a base não tem data de ocorrência própria.** Nos arquivos de 2011 a 2015 a data de ocorrência é igual à de notificação em 100% dos registros; de 2016 em diante, em 47%. Tudo o que depende do atraso entre ocorrência e notificação só existe a partir de 2016. Vale também para as análises anteriores deste documento: de 2011 a 2015 as séries "por data de ocorrência" são, na prática, por data de notificação (isso inclui os jogos da Copa de 2014).
3. **As fichas fora do recorte acompanham as falhas gerais.** As notificações de mulheres adultas com agressor não doméstico ou ignorado caíram na mesma proporção que as do recorte nas falhas de 2019 e 2020 (razão à mediana das 13 semanas anteriores: 0,44–0,62 contra 0,45–0,59 em 2019). São do mesmo sistema e da mesma ficha, e servem de série-controle do registro.

**O que foi tentado e abandonado.**

- *Painel que parte do nível das semanas anteriores.* Tratava uma queda comum como falha: "corrigia" a primeira semana da pandemia de 325 para 503 casos. Trocado por um ponto de partida que não depende do nível (quantil ponderado das razões observado ÷ participação).
- *Completude pelas notificações atrasadas* (modelo n(o, s) = λ(o) × p(s − o) × c(s), com c estimada pela repartição das notificações de cada dia de ocorrência entre as datas de notificação). É imune ao comportamento por construção, mas quase não tem informação numa perda de várias semanas: nas semanas de falha de 2019 e 2020 a estatística ficou entre −2,8 e +0,3 desvios. Abandonada. A distribuição do atraso ficou só na correção das lacunas.
- *Fichas de menores de 18 anos no controle.* Em dezembro de 2023 e janeiro de 2024, único período olhado, caíram a 0,76–0,84 do nível das 13 semanas anteriores sem haver falha, o que inflaria o Natal e o Ano Novo na série corrigida. O controle ficou só com adultas.
- *Episódio do controle sem duração máxima.* Marcava a pandemia inteira (23 semanas seguidas) como falha. Entrou a regra de duração máxima.

**Método congelado: três camadas de correção, e a composição de álcool no que sobra.** As três são estimadas pela data de notificação, com todas as notificações de mulheres adultas da unidade (recorte + controle), e aplicadas à série do recorte por data de ocorrência.

1. **Lacunas de datas.** Dia com total ≤ 15% da mediana dos 8 mesmos dias da semana anteriores (sem lacuna) e p < 10⁻⁴ na binomial negativa. As notificações desses dias são descartadas. Para cada dia de ocorrência, as notificações feitas fora de lacuna com atraso de até 28 dias são divididas pela fração esperada dessas notificações (perfil do atraso dos 26 mesmos dias da semana anteriores). Se a fração é menor que 0,5, a estimativa é combinada com o nível dos 4 mesmos dias da semana anteriores (média a posteriori gama–Poisson, com o coeficiente de variação da calibração).
2. **Painel de municípios.** Participação de cada município nas 26 semanas anteriores em que não foi marcado em baixa (mínimo 8). Total comum da semana: começa no quantil ponderado 0,65 das razões observado ÷ participação e é refeito com os municípios sãos até estabilizar. Município com esperado ≥ 5 é testado sozinho (binomial negativa, α = 10⁻³ em cada cauda); os menores são testados em grupo (um grupo por UF). O déficit dos marcados em baixa vira peso nas notificações dos municípios sãos da semana. Se menos de 20% da participação fica sã, a semana não é corrigida.
3. **Controle (fichas de adultas fora do recorte).** Completude da semana = controle ÷ mediana das 8 semanas anteriores completas e não marcadas. Um episódio começa com razão ≤ 0,85 e p < 10⁻³, e continua enquanto a razão ficar ≤ 0,85. Episódio com mais de 12 semanas é tratado como mudança de nível e desfeito. As notificações da semana recebem peso 1 ÷ completude.
4. **Composição de álcool.** Tipagem volume × composição (z limpo, τ = 3) na série corrigida, como definida em 23/11.

Sobredispersões e coeficiente de variação: estimados em cada unidade de 01/07/2016 a 31/12/2017. **Janela de avaliação: 2018–2024** (e não 2017–2024, por causa do item 2 acima).

**Variantes testadas em SP** (20 réplicas, mesma semente; erro médio do total da janela nas falhas visíveis): base 0,118; quantil inicial 0,65: 0,099; quantil 0,75: 0,107; α do painel 10⁻⁴: 0,108 e 10⁻²: 0,133; esperado mínimo 10: 0,119; janela de 13 semanas: 0,132 e de 52: 0,130; α do controle 10⁻²: 0,100; completude máxima 0,75: 0,117; 13 semanas de referência no controle: 0,122; combinação abaixo de 0,3 ou de 0,7: 0,118. Ficou só a troca do quantil inicial. O α do controle a 10⁻² reduzia o erro na falha geral de uma semana (0,18 para 0,09), mas abre episódio com evidência mais fraca; ficou em 10⁻³.

**Anomalias injetadas: mudanças em relação ao plano.** As falhas são aplicadas ao recorte e ao controle. Entra um oitavo tipo, **geral de 4 semanas** (toda notificação some com probabilidade 0,5 por 4 semanas, o padrão de 2019 e 2020); cada réplica tem 24 blocos. Com o controle, a falha geral deixa de ser cega e entra nas **falhas visíveis** (os sete tipos de falha). O comparador (1) conta municípios notificantes em todas as notificações de adultas.

**Resultado em SP** (50 réplicas, 2018–2024; é a amostra de desenvolvimento, não conta como evidência): erro médio do total da janela nas falhas visíveis de 36,5% sem correção, 26,7% com casos por município notificante, 19,8% com regra de cobertura + imputação e 10,5% com as três camadas. Distorção nas semanas normais: 1,8%. Evento: corrigido ÷ verdadeiro = 1,015.

**Ajuste depois do congelamento e antes de ver a replicação.** Com a replicação em andamento, a figura da série corrigida de SP mostrou um buraco: a semana terminada em 08/11/2020, no meio da falha, ficou sem correção pelo controle porque tinha um dia de lacuna e a regra não testava semanas incompletas. Interrompi a replicação sem abrir nenhuma saída (o único conteúdo visto do log foram as linhas de calibração de MG, RJ, PR e RS), apaguei o que tinha sido gravado e mudei a regra: semana com 4 a 6 dias fora de lacuna passa a ser testada, com o nível do controle reduzido na proporção dos dias que sobraram. O resultado de SP foi refeito com a regra nova e quase não mudou: 36,5%, 26,7%, 19,8% e 10,6% (antes, 10,5%); distorção de 1,8%; evento 1,015.

**Critérios congelados para a replicação** (MG, RJ, PR, RS e Brasil sem SP; 50 réplicas; cada critério vale se valer em pelo menos 3 dos 4 estados e também no conjunto):

- **P1.** Erro médio do total da janela nas falhas visíveis, com as três camadas, ≤ metade do erro sem correção.
- **P2.** Distorção média nas semanas normais, com as três camadas, ≤ 3%.
- **P3.** Erro médio das três camadas nas falhas visíveis menor que o do comparador (1) e que o do comparador (2).
- Sem critério (previsão registrada): no dia do evento, corrigido ÷ verdadeiro entre 0,95 e 1,05; a falha geral de uma semana (perda de 30%) é pouco corrigida nos estados menores; depois da correção, os dias de lacuna deixam de ser tipados como queda de volume.
- **2025** (janeiro a agosto, SP e Brasil sem SP): os mesmos P1 a P3.

### Resultado da replicação da série corrigida (24/11/2026)

Rodado uma vez, com os parâmetros congelados. Tabelas em `resultados/painel/` (`injecao_metricas_*.csv`, `criterios.csv`).

| Unidade | Sem correção | Casos por município | Cobertura + imputação | Três camadas | Distorção normal | Evento | P1 | P2 | P3 |
|---|---|---|---|---|---|---|---|---|---|
| SP (desenvolvimento) | 36,5% | 26,7% | 19,8% | 10,6% | 1,8% | 1,015 | sim | sim | sim |
| MG | 34,9% | 20,4% | 15,3% | 13,5% | 0,6% | 1,000 | sim | sim | sim |
| RJ | 37,5% | 29,8% | 23,2% | 16,0% | 1,4% | 1,006 | sim | sim | sim |
| PR | 34,3% | 24,0% | 18,5% | 19,3% | 1,4% | 1,010 | **não** | sim | **não** |
| RS | 27,4% | 21,5% | 16,1% | 16,4% | 1,7% | 0,996 | **não** | sim | **não** |
| Brasil sem SP | 34,0% | 20,2% | 17,1% | 6,9% | 1,4% | 1,014 | sim | sim | sim |

(Erro médio do total da janela nas falhas visíveis; 50 réplicas, 1.050 janelas por unidade.)

- **P1: não vale pelo critério.** Vale no conjunto e em 2 dos 4 estados (MG e RJ); o critério pedia 3. No PR e no RS o erro cai de 34,3% para 19,3% e de 27,4% para 16,4%, menos que a metade exigida.
- **P2: vale.** A distorção nas semanas normais ficou entre 0,6% e 1,7% nos quatro estados e em 1,4% no conjunto (limite: 3%).
- **P3: não vale pelo critério.** Vale no conjunto e em MG e RJ. No PR e no RS, a regra de cobertura com imputação erra um pouco menos no total (18,5% contra 19,3%; 16,1% contra 16,4%).

**Por tipo de falha** (erro do total da janela, sem correção → três camadas):

- *Lacuna de datas:* corrigida em todas as unidades: de 62%–81% para 4%–11%. A regra de cobertura com imputação fica em 19%–31%.
- *Concentrada:* de 3,5%–27% para 1,7%–8% (no RS, 3,5% → 4,0%: a maior fonte pesa pouco).
- *Geral de 4 semanas:* depende do tamanho do controle. Conjunto 41% → 6,5%; SP 42% → 8%; MG 44% → 13%; RJ 43% → 21%; RS 35% → 21%; PR 41% → 28%. O PR e o RS têm cerca de 50 fichas de controle por semana.
- *Geral de uma semana (perda de 30%):* quase sem correção nos estados (MG 21,5% → 21,5%; RJ, PR e RS pioram de 1 a 2 pontos; SP 21% → 17%); conjunto 20% → 8%. Era a previsão registrada.
- *Espalhada (1 e 4 semanas):* a regra de cobertura com imputação erra menos no total da janela em quase todos os casos. As exceções são a de 4 semanas em SP (11,2% contra 10,3% das três camadas) e no conjunto (10,4% contra 8,5%). No PR, as três camadas mal corrigem a de uma semana (34% → 31%).
- *Parcial:* ganho pequeno (17% → 10,5% no conjunto; nenhum em MG e PR).

**Previsões sem critério.** No dia do evento, corrigido ÷ verdadeiro ficou entre 0,996 e 1,015 (previsto: 0,95 a 1,05). Depois da correção, os dias de lacuna tipados como queda de volume passam de 34%–93% para 0%–1%.

**Leitura.** O método corrige bem o que tem informação para corrigir: lacunas em qualquer unidade, e perdas gerais e falhas de município onde há volume (SP, MG, RJ e o conjunto). Nos dois estados menores, a camada 3 não tem fichas de controle suficientes, e o método completo empata com a imputação simples. É o mesmo limite de volume visto nas etapas de álcool. Os critérios P1 e P3 não foram alcançados e ficam assim relatados; não houve ajuste depois deste resultado.

### Resultado em 2025 (24/11/2026)

Mesmos parâmetros e critérios, injeções em janeiro–agosto de 2025. O período tem só 3 blocos de 9 semanas, então cada réplica recebe 2 anomalias e 1 bloco fica normal; foram 300 réplicas em SP (523 falhas) e 120 no conjunto (208 falhas), de 25 a 84 por tipo.

| Unidade | Sem correção | Casos por município | Cobertura + imputação | Três camadas | Distorção normal | Evento | P1 | P2 | P3 |
|---|---|---|---|---|---|---|---|---|---|
| SP | 35,5% | 25,2% | 17,9% | 11,0% | 1,2% | 1,010 | sim | sim | sim |
| Brasil sem SP | 33,8% | 20,9% | 16,4% | 7,3% | 0,8% | 1,007 | sim | sim | sim |

**P1, P2 e P3 valem em 2025**, em SP e no conjunto. É o que a replicação de 2018–2024 fazia esperar, porque são as duas unidades com mais volume; 2025 não testa os estados menores. Por tipo, o padrão é o mesmo: lacuna 76,5% → 5,6% (SP) e 3,7% (conjunto); geral de 4 semanas 42% → 11%; nas falhas espalhadas, a regra de cobertura com imputação continua errando menos no total (5,3% e 8,1% contra 11,4% e 16,0% em SP).

**Registro de um detalhe da tipagem.** Na injeção, a composição da série "três camadas" foi calculada com as contagens corrigidas. Os pesos aumentam as contagens sem aumentar a informação e inflam o escore dentro das janelas corrigidas. Nos dados reais (`painel_real.py`) a composição passou a vir sempre da série observada, e só o volume muda com a correção. As frações de tipagem da injeção ficam como rodaram.

## Conferência dos dois achados da base nos arquivos originais do DATASUS (24/11/2026, antes de baixar os arquivos)

**Motivo.** Os dois achados sobre a base (nenhuma notificação com data de 1 a 10/09/2022 e de 1 a 10/11/2022; data de ocorrência igual à de notificação em 100% dos registros de 2011 a 2015) foram vistos na consolidação do projeto Flor de Aço. Podem ser da fonte ou ter sido criados na consolidação. O artigo se apoia nos dois.

**Arquivos.** `VIOLBR11.dbc` a `VIOLBR24.dbc` (pasta `FINAIS`) e `VIOLBR25.dbc` (pasta `PRELIM`) do FTP do DATASUS (`ftp.datasus.gov.br/dissemin/publicos/SINAN/DADOS/`), baixados hoje. Ficam registrados o tamanho, a data de modificação no servidor e o SHA-256 de cada arquivo. Antes de baixar só vi a listagem do FTP: os arquivos finais têm data de 24/07/2026 e o preliminar de 2025, de 19/10/2026.

**Perguntas e critérios, escritos antes de abrir os arquivos.**

- **C1. Lacunas de 2022.** Conto os registros por data de notificação (todos os arquivos juntos; todos os registros, e só mulheres) e comparo cada um dos 20 dias com a mediana do mesmo dia da semana nas 8 semanas anteriores, que é a regra do método. *Está na fonte* se os 20 dias tiverem até 15% da referência (o limiar do método). *É da consolidação* se tiverem 50% ou mais. Entre os dois, relato como parcial. O mesmo para 30/10/2020. Em seguida aplico a mesma regra a todo o período de 2011 a 2024, para listar outros dias de lacuna que existam na fonte (descritivo).
- **C2. Datas antes de 2016.** Por arquivo, a fração de registros com data de ocorrência igual à de notificação, entre os que têm as duas datas (todos os registros, e só mulheres). *Está na fonte* se a fração for de 99% ou mais em cada arquivo de 2011 a 2015 e ficar abaixo de 70% a partir de 2016. *É da consolidação* se os arquivos de 2011 a 2015 tiverem fração abaixo de 70%, como os seguintes.
- **C3. A consolidação corresponde aos arquivos atuais? (descritivo)** Número de registros de mulheres sem lesão autoprovocada por arquivo, no DATASUS e na consolidação, e a contagem diária por data de notificação nas duas.
- **C4. Campos que o artigo diz não ter (descritivo).** Se os arquivos originais trazem a unidade notificadora e a data de digitação, e com que preenchimento. O artigo aponta a falta dos dois como limitação.

**O que muda conforme o resultado.** Só a redação do artigo e do README (o que é "da base" e o que é "do DATASUS") e a lista de limitações. Nenhuma série é recalculada nesta etapa. Se um achado for da consolidação, isso entra como limitação das etapas anteriores, e qualquer reanálise com os arquivos originais será descrita aqui antes de rodar.

Script: `scripts/conferencia_datasus.py`. Saídas em `resultados/conferencia_datasus/`.

### Resultado da conferência (24/11/2026)

Foram lidos 15 arquivos, com 5.270.703 registros e nenhum marcado como apagado. Tamanho, data no servidor e SHA-256 de cada um estão em `arquivos.csv`.

| Pergunta | Resultado |
|---|---|
| C1. Lacunas de 2022 | **Estão na fonte.** Nos 20 dias, o país tem de 1,2% a 4,0% da referência (15 a 65 registros por dia, contra 820 a 2.137). |
| C1. 30/10/2020 | **Parcial, e na fonte.** O país tem 59% da referência; os residentes em SP, 22%. |
| C2. Datas antes de 2016 | **Está na fonte.** A data de ocorrência é igual à de notificação em 100,0% dos 879.305 registros de 2011 a 2015, e em 49% a 54% de 2016 em diante. |
| C3. Consolidação e arquivos atuais | **Idênticas de 2011 a 2024**: mesma contagem em cada arquivo e em cada dia. Em 2025 a consolidação tem 7,4% menos registros que o arquivo preliminar atual. |
| C4. Campos | Os arquivos públicos **não trazem a unidade notificadora** e **trazem a data de digitação**, preenchida em 97,5% a 100% dos registros. |

**C1 corrige o que eu tinha escrito.** Escrevi que não havia nenhuma notificação nesses 20 dias "em nenhuma das unidades". Isso vale para SP, MG, PR e RS, mas não para o país: há 817 registros nos arquivos do DATASUS (360 de mulheres sem lesão autoprovocada, os mesmos da consolidação). **Todos os 817 foram notificados no Espírito Santo**, que manteve 87% da sua referência nesses dias; as outras 26 UFs têm zero. Por residência, 814 são do ES, 2 do RJ e 1 de SP. No conjunto "Brasil sem SP", portanto, os dias de lacuna não estão vazios: têm as fichas do ES. O método descarta as notificações feitas em dia de lacuna e estima esses dias pelas demais (`usavel = ~gapExt[u.s]` em `painel.py`), de modo que essas fichas não entram duas vezes; nada foi rodado de novo.

**Leitura feita depois de ver o resultado (não estava no plano).** O Espírito Santo deixou o SINAN em 2020 e registra a violência em sistema próprio, o e-SUS VS, segundo a secretaria de saúde do estado: "Em 2020, o ES deixa o sistema de registro do Ministério da Saúde: o SINAN e passa a usar sistema próprio: ESUS-VS" ([relatório de 10/01/2022](https://saude.es.gov.br/Media/sesa/DANTS/viol%C3%AAncia-cultura%20de%20paz/RELATORIO%20VIOLENCIA%20dados%202020-2021%20EM%2012.01.22.pdf)). A lacuna atinge as 26 UFs que registram no SINAN e poupa a única que não registra. Isso é o que se espera de uma perda no sistema nacional e não de uma queda da violência. A causa continua desconhecida.

**Outros dias de lacuna.** Com a regra de até 15% da referência, de 2011 a 2024 só esses 20 dias são marcados, no país e em SP, nos arquivos do DATASUS e na consolidação. O dia 30/10/2020 fica acima do limiar nesta conferência (22% em SP, com todos os registros). Por UF de notificação, esse dia tem 0% da referência em RO, 22% em SP e no PA, 43% no RJ, 51% no PR, 88% em MG e 96% no RS: é uma perda parcial e desigual, não uma lacuna nacional.

**C2 em detalhe.** Nos cinco arquivos de 2011 a 2015 não há um único registro com as duas datas diferentes. De 2016 em diante a fração de datas iguais vai de 49,0% a 53,6% (todos os registros) e de 46,6% a 49,2% (mulheres sem lesão autoprovocada), e quase nenhum registro tem ocorrência depois da notificação.

**C4 em detalhe.** Nenhum dos 15 arquivos tem o campo da unidade notificadora. A data de digitação existe em todos. A mediana entre a notificação e a digitação cai de 17 dias (2011) para 8 dias (2025), e de 30% a 48% dos registros são digitados em até 7 dias. A consolidação não traz esse campo; o que eu tinha anotado como "não há data de digitação" vale só para ela.

**Dois desvios do plano.** (a) No script, um dia só é marcado como lacuna se a referência for de pelo menos 20 registros; isso não muda nada nas séries do país e de SP, que têm referências de centenas. (b) A quebra por UF de notificação foi acrescentada depois de ver que os 20 dias não estavam vazios no país.

**O que muda.** Só redação, como previsto: no artigo e no README, os 20 dias passam a ser "sem notificações em 26 das 27 UFs", os dois achados passam a ser dos arquivos do DATASUS e não só da consolidação, e a data de digitação entra nos trabalhos futuros. Fica registrada uma limitação nova: as etapas que usam 2025 rodaram com uma versão preliminar anterior à atual. Nenhuma série foi recalculada.

## Etapa 8: revisão do artigo — pressupostos da avaliação, Copa por edição e detectores sobre a série corrigida (25/11/2026, antes de rodar)

**Motivo.** Uma leitura crítica do artigo, feita em 25/11/2026, apontou afirmações mais fortes que a evidência e partes da avaliação que embutem os pressupostos do método. Esta etapa faz as análises que faltam para sustentar ou moderar essas afirmações. **O método da etapa 7 não muda**: `scripts/painel.py` e os parâmetros congelados ficam como estão, e o código novo vai em arquivos novos.

**O que já foi visto antes de escrever isto.** Todos os resultados das etapas 1 a 7, inclusive o efeito agregado da Copa na série corrigida de SP (+33% → +18%; de 2016 em diante, +35% → +17%), a série corrigida de cada unidade e, no desenvolvimento de 24/11, as falhas reais de SP por município. Não foi visto: o efeito da Copa por edição em nenhuma das duas séries pelo modelo da etapa 7 (existe `resultados/copa_por_jogo.csv`, da etapa 1, que não reli); nenhum detector de volume aplicado à série corrigida; nenhuma injeção dos tipos novos abaixo; nenhum resultado do conjunto das 22 UFs fora dos cinco estados.

Scripts: `scripts/revisao_injecao.py` (R1 e R3), `scripts/revisao_real.py` (R2, R4 e R5) e `scripts/detectores_corrigida.py` (R6). Saídas em `resultados/revisao/`. Tudo roda uma vez; o que não der o previsto fica relatado.

### R1. O pressuposto da camada 3, posto à prova

Na etapa 7, toda falha injetada apagava o recorte e o controle na mesma proporção, que é o que a camada 3 supõe. Quatro tipos novos quebram esse pressuposto. Mesmo desenho de blocos da etapa 7 (blocos de 9 semanas em 2018–2024, anomalia começando numa das 4 primeiras semanas, só em semanas sem falha real), 24 blocos por réplica (6 de cada tipo), 50 réplicas por unidade, nas seis unidades. Só a série sem correção e a das três camadas.

- **(a) Queda real só no recorte, 4 semanas.** Cada notificação do recorte com *ocorrência* nas 4 semanas some com probabilidade 0,5. O controle não muda. A queda é de comportamento: a verdade é a série depois da retirada. Medida: **fração da queda reposta** = (corrigido − verdade) ÷ casos retirados, no total da janela. Ideal: 0.
- **(b) Queda só no controle, 4 semanas.** Cada ficha do controle com *notificação* nas 4 semanas some com probabilidade 0,5. O recorte não muda, e a verdade é a série real. Medida: **excesso** = corrigido ÷ verdade − 1 na janela. Ideal: 0.
- **(c) Perda desigual, recorte mais atingido.** Por 4 semanas (data de notificação), o recorte perde cada notificação com probabilidade 0,5 e o controle com 0,25. Verdade: a série real. Medida: erro do total da janela e viés.
- **(d) Perda desigual, controle mais atingido.** O inverso: recorte 0,25, controle 0,5.

Previsões, escritas antes:

- **R1a.** A fração reposta fica em até 10% em todas as unidades: o método não apaga uma queda real que é só do recorte. (É quase por construção, porque a camada 3 não olha o recorte; o que pode repor é o painel de municípios, que usa recorte e controle somados.)
- **R1b.** O método infla o recorte: excesso de +50% ou mais onde o controle é grande o bastante para abrir episódio (SP, MG e conjunto), e menor no PR e no RS. Este não é um teste que o método possa passar; ele mede o custo do pressuposto.
- **R1c e R1d.** O erro depois da correção fica perto do que a aritmética dá: cerca de 33% para menos em (c) (0,5 ÷ 0,75) e cerca de 50% para mais em (d) (0,75 ÷ 0,5), onde a camada 3 abrir episódio.

Fica registrado, sem rodar nada, o caso que nenhuma injeção distingue: uma queda real que atinja recorte e controle na mesma proporção por até 12 semanas é, nos dados, idêntica à falha "geral de 4 semanas", e o método a repõe com o mesmo erro medido para essa falha.

### R2. A distorção nas semanas normais, com todas as semanas (descritivo)

O critério P2 mede a distorção em semanas dos blocos sem anomalia **e** sem falha real, e "falha real" ali é definida pelo próprio método (correção acima de 5%, dia de lacuna ou regra de cobertura). Uma correção indevida nos dados reais não entra em P2. A partir de `resultados/painel/real_semanas.csv`, sem rodar o método de novo, calculo por unidade, em 2018–2024: a média de |corrigido − observado| ÷ observado em todas as semanas; a mesma média nas semanas com completude estimada de pelo menos 90%; e a fração das semanas com correção acima de 1% e acima de 5%. É um teto: quanto a série mudaria se todas as correções dos dados reais fossem indevidas.

### R3. O resto do país como unidade independente (descritivo)

"Brasil sem SP" contém MG, RJ, PR e RS. Para ter uma unidade de replicação que não repete as outras, formo o **resto do país**: as UFs do conjunto menos esses quatro estados (mesma regra de inclusão do conjunto). Mesma injeção da etapa 7 (`painel_injecao.rodarUnidade`, 50 réplicas, 2018–2024, semente 20261125), parâmetros congelados. Relato o erro por método, a distorção e o que P1 a P3 dariam. **Não altera o veredito dos critérios congelados**, que nomeavam outras unidades. Previsão: pelo volume, entre MG e o conjunto, os três valeriam.

### R4. O efeito da Copa por edição (SP)

O artigo explica a queda de +33% para +18% pela lacuna de 1 a 10/11/2022, que derruba a média de novembro. Dos cinco jogos de 2022, só dois foram em novembro (24 e 28/11); três foram em dezembro (2, 5 e 9/12). Se a explicação está certa, a mudança deve vir desses dois jogos.

Mesmo modelo da etapa 7 (Poisson, efeitos fixos de dia da semana e de ano-mês, feriados, véspera e dia seguinte em comum, erros HAC com 14 defasagens), com o termo do dia de jogo aberto em quatro: **2014** (7 jogos), **2018** (5), **novembro de 2022** (2) e **dezembro de 2022** (3). Séries: observada e corrigida, 2011–2024, todos os dias. Mais três ajustes do modelo agregado: (i) sem novembro e dezembro de 2022 (12 jogos), nas duas séries; (ii) só 2016–2024, com o termo aberto em 2018, novembro de 2022 e dezembro de 2022; (iii) os placebos de 23/11 (datas deslocadas em múltiplos de 364 dias) refeitos na série corrigida, com o p por posição.

Previsões, se a explicação do artigo está certa:

- **R4a.** Os efeitos de 2014 e de 2018 mudam menos de 3 pontos percentuais entre a série observada e a corrigida.
- **R4b.** O efeito dos jogos de novembro de 2022 cai mais de 20 pontos.
- **R4c.** O efeito dos jogos de dezembro de 2022 muda menos de 5 pontos.
- **R4d.** Sem novembro e dezembro de 2022, o efeito agregado é quase o mesmo nas duas séries (diferença de menos de 3 pontos).

Se R4a, R4c ou R4d não valerem, a explicação do artigo está incompleta e será reescrita com o que aparecer. Em qualquer caso, a frase "cai pela metade" sai do artigo se os intervalos das duas séries se sobrepuserem, como já se sobrepõem no modelo agregado.

### R5. O diagnóstico das falhas de SP, em script (descritivo)

A Seção 6.1 do artigo cita números que vieram de um exame interativo de 24/11 e não saem de nenhum script: a queda "entre 30% e 65%" de capital, municípios grandes e pequenos nas falhas de 2019 e 2020; a razão do controle e do recorte em 2019; e o exemplo de um município que passou de 20–30 para 2–5 notificações por semana. O script refaz as três contas, e os números do artigo passam a ser os do script:

- por semana dos dois episódios (11/11 a 15/12/2019 e 12/10 a 29/11/2020) e por grupo de município notificante (capital; demais municípios com mediana de pelo menos 5 notificações de adultas por semana nas 13 semanas anteriores ao episódio; os outros), a razão entre as notificações da semana e a mediana das 13 semanas anteriores ao episódio, para o recorte e para o controle;
- os cinco municípios com maior déficit somado na camada 2 em 2018–2024, com a mediana semanal de notificações antes e durante as semanas em que ficaram marcados em baixa.

### R6. Detectores de anomalia sobre a série observada e sobre a corrigida

A etapa 1 comparou detectores de volume em SP, com as redes treinadas em 2011–2015, período em que a data de ocorrência da base é a de notificação. Esta análise refaz a comparação de 2016 em diante e pergunta o que a correção muda para quem aplica um detector à série.

- **Unidades:** SP e Brasil sem SP. **Séries:** total diário por data de ocorrência, observado e corrigido (três camadas, congelado). Tudo de 01/01/2016 em diante. **Avaliação:** 2019–2024.
- **Detectores (7):** baseline sazonal causal (|log1p do dia − mediana do log1p dos mesmos dias da semana nas 4 semanas anteriores|); STL robusta (período 7); Matrix Profile com janela de 7 dias, sem normalização e z-normalizado, escore no dia central; MLP, LSTM e TCN. As redes têm as arquiteturas e os hiperparâmetros do notebook 03, sem ajuste: entrada de 28 dias (log1p menos a mediana da janela) mais o dia da semana do dia previsto, erro quadrático, Adam (10⁻³), lotes de 128, parada depois de 15 épocas sem melhora, 3 sementes. O Matrix Profile é calculado por força bruta em numpy (o `stumpy` não está instalado neste ambiente), com a zona de exclusão padrão do `stumpy` (2 dias) e a mesma convenção para janelas constantes.
- **Treino com origem móvel.** Para cada ano avaliado Y, de 2019 a 2024: treino até o fim de Y−2, validação (parada antecipada) em Y−1, escore em Y. As redes da série observada treinam na observada, e as da corrigida, na corrigida. O escore é o erro de previsão menos a mediana do erro no treino, em módulo, dividido pela MAD do erro no treino; o escore de cada arquitetura é a média das três sementes.
- **Dados reais (descritivo).** Os 30 primeiros alertas de 2019–2024 de cada detector em cada série (exclusão de ±3 dias), por categoria, nesta ordem: semana da regra de cobertura (rótulo das etapas anteriores, que não depende do método); outra semana com completude estimada abaixo de 90% (rótulo do próprio método; circular para a série corrigida, e por isso separado); até ±1 dia de data do calendário ou de jogo; outro.
- **Injeção (verdade conhecida).** 30 réplicas por unidade com os oito tipos da etapa 7 (mesmas funções e mesmo desenho de blocos, de 2019 em diante). As redes não são retreinadas nas réplicas. Em cada réplica e série, o limiar de cada detector é o percentil 99 do escore nos dias normais (blocos sem anomalia, fora das datas do calendário e dos jogos, fora das semanas de falha real). Medidas: **alerta em falhas**, a fração dos dias das janelas de falha acima do limiar, por tipo e nos sete tipos somados (para quem procura comportamento, o ideal é 1%); e **recall do evento**, a fração dos dias de evento injetado (+100% de casos com álcool) acima do limiar.

Previsões, por unidade:

- **D1.** Em pelo menos 5 dos 7 detectores, o alerta em falhas na série corrigida é no máximo a metade do alerta na série observada.
- **D2.** Em pelo menos 5 dos 7 detectores, o recall do evento na série corrigida não é menor que o da observada em mais de 2 pontos percentuais.
- **D3.** Nos dados reais, em pelo menos 5 dos 7 detectores, os alertas em semanas da regra de cobertura diminuem da série observada para a corrigida, e os alertas no calendário não diminuem.
- **D4 (sem critério).** Como na etapa 1, as redes não ganham do baseline sazonal causal, nem no recall do evento nem nos alertas no calendário.

SP é a unidade em que a correção foi desenvolvida; nela o resultado é descritivo. O conjunto ficou fora do desenvolvimento da correção. Os detectores não têm nenhum parâmetro escolhido aqui.

### Resultado da etapa 8 (25/11/2026)

O plano acima foi commitado às 15h15 de 25/11/2026 (commit `2e4ce18`), antes de os três scripts existirem. Tabelas e logs em `resultados/revisao/`.

**R1. O pressuposto da camada 3** (50 réplicas, de 179 a 289 janelas por tipo e unidade; `r1_pressuposto_controle.csv`).

| Medida | SP | MG | RJ | PR | RS | Brasil sem SP |
|---|---|---|---|---|---|---|
| (a) Queda real só no recorte: fração da queda reposta | 1,2% | 0,3% | 1,0% | 1,2% | −0,2% | 1,5% |
| (b) Queda só no controle: excesso do corrigido | +80,8% | +82,9% | +57,2% | +64,4% | +44,8% | +79,6% |
| (b) Semanas em que a camada 3 abriu episódio | 96% | 92% | 59% | 54% | 47% | 98% |
| (c) Recorte −50%, controle −25%: viés sem correção → três camadas | −41,8% → −34,9% | −43,3% → −36,6% | −42,5% → −40,9% | −41,9% → −39,9% | −35,4% → −32,6% | −41,1% → −28,7% |
| (d) Recorte −25%, controle −50%: viés sem correção → três camadas | −21,0% → +39,5% | −21,7% → +43,7% | −21,5% → +20,8% | −20,9% → +30,8% | −18,1% → +14,6% | −20,6% → +38,6% |

- **R1a valeu:** a fração reposta ficou em até 1,5% (previsto: até 10%). Descontada a correção que o método já faz nessas semanas sem a injeção, fica entre −1,1% e +0,3%.
- **R1b valeu, e é pior do que eu previa nos estados menores:** excesso de +45% a +83%; previsto +50% ou mais em SP, MG e conjunto e "menor" no PR e no RS. No PR foi +64%.
- **R1c e R1d:** em (c) a camada 3 abre episódio em só 25% das semanas de SP e 65% das do conjunto (uma queda de 25% no controle fica perto do limiar de 0,85), e o método quase não corrige. Em (d) o método passa do ponto: o erro absoluto com as três camadas (29% a 46%) é maior que o erro sem correção (18% a 22%) em todas as unidades. A previsão aritmética (+50%) dava um pouco mais que o observado (+15% a +44%).

**Leitura.** O método não apaga uma queda que é só do recorte, mas erra, e muito, quando o controle cai sozinho ou cai mais que o recorte. Nesses casos é pior corrigir do que não corrigir. A avaliação da etapa 7 não via isso porque toda falha injetada respeitava o pressuposto.

**R2. Distorção com todas as semanas** (`r2_mudanca_todas_as_semanas.csv`, 2018–2024, dados reais).

| Unidade | Mudança média, todas as semanas | Mudança média, semanas com completude ≥ 90% | Semanas com mudança > 1% | > 5% | Fração do volume corrigido nas semanas com completude < 90% |
|---|---|---|---|---|---|
| SP | 7,6% | 2,0% | 58% | 18% | 63% |
| MG | 2,3% | 0,2% | 5% | 2% | 81% |
| RJ | 4,5% | 1,6% | 41% | 14% | 42% |
| PR | 3,2% | 1,4% | 33% | 14% | 34% |
| RS | 1,7% | 0,6% | 17% | 6% | 56% |
| Brasil sem SP | 3,0% | 1,5% | 53% | 3% | 34% |

Se todas as correções dos dados reais fossem indevidas, a distorção média iria de 1,7% a 7,6%, acima do limite de 3% de P2 em SP, RJ e PR. P2 (0,6% a 1,8%) mede só a estabilidade das semanas que o método deixa quase intactas. A última coluna foi acrescentada depois da primeira rodada. O artigo dizia que a correção de SP "se concentra em 34 das 365 semanas"; o certo é que 63% do volume corrigido está nelas.

**R3. Resto do país** (22 UFs; 330.838 notificações no recorte; 621 do recorte e 403 do controle por semana; `r3_resto_do_pais_*.csv`). Erro médio do total da janela nas falhas visíveis: 33,3% sem correção, 19,0% com casos por município notificante, 16,3% com regra de cobertura + imputação e **8,5%** com as três camadas (966 janelas). Distorção nas semanas normais: 1,1%. Evento: 1,008. **P1, P2 e P3 valeriam**, como previsto. Não altera o veredito dos critérios congelados.

**R4. Copa por edição** (`r4_copa_por_edicao.csv`, `r4_copa_placebos.csv`).

| Termo | Série observada | Série corrigida | Diferença |
|---|---|---|---|
| Agregado, 2011–2024 (17 jogos) | +33,4% (+16,4 a +52,9) | +17,8% (+6,7 a +29,9) | −15,6 |
| 2014 (7 jogos) | +44,9% (+23,0 a +70,8) | +35,7% (+17,4 a +56,8) | −9,3 |
| 2018 (5 jogos) | +27,9% (+14,0 a +43,5) | +20,6% (+9,5 a +32,9) | −7,3 |
| Novembro de 2022 (2 jogos) | +47,3% (−6,3 a +131,5) | −0,5% (−12,6 a +13,2) | −47,8 |
| Dezembro de 2022 (3 jogos) | +23,8% (+9,4 a +40,2) | +16,1% (+6,6 a +26,5) | −7,7 |
| Agregado, sem novembro e dezembro de 2022 (12 jogos) | +28,2% (+15,8 a +41,9) | +28,0% (+15,5 a +41,9) | −0,2 |

- **R4a não valeu:** 2014 e 2018 mudaram 9,3 e 7,3 pontos (previsto: menos de 3).
- **R4b valeu:** novembro de 2022 caiu 47,8 pontos (previsto: mais de 20).
- **R4c não valeu:** dezembro de 2022 mudou 7,7 pontos (previsto: menos de 5).
- **R4d valeu:** sem novembro e dezembro de 2022, a diferença é de 0,2 ponto (previsto: menos de 3).

**Por que R4a e R4c falharam (verificação feita depois de ver o resultado; `r4_copa_termos_por_edicao.csv`).** R4a e R4d parecem se contradizer: os efeitos de 2014 e 2018 mudam no modelo por edição, mas o efeito agregado sem 2022 não muda. A explicação é que a véspera, o dia seguinte e o período da Copa são termos comuns às três edições. A lacuna de novembro de 2022 infla o termo do período na série observada, e isso desloca os efeitos fixos dos meses das outras Copas. Com esses três termos abertos por edição, os efeitos de 2014 e de 2018 ficam iguais nas duas séries (+42,2% e +41,0%; +20,4% e +20,7%). Dezembro de 2022 continua mudando (+31,1% → +14,8%), porque os termos de véspera, dia seguinte e período de 2022 são comuns a novembro e dezembro.

**O que muda no artigo.** A explicação anterior ("a lacuna derruba a média de novembro") está certa quanto à origem e incompleta quanto ao alcance: a contaminação entra por novembro de 2022 e se espalha pelos termos comuns. A frase "o efeito cai pela metade" sai. Entram: toda a diferença entre as séries vem da Copa de 2022; o efeito difere entre as edições; e os placebos. **Placebos:** na série observada, nenhum de 11 placebos tem efeito maior que o real (p por posição = 0,083) e 3 têm p < 0,05; na corrigida, 1 de 11 é maior (+19,2% contra +17,8%; p por posição = 0,167) e 2 têm p < 0,05. Com a série corrigida a evidência do efeito fica mais fraca.

**R5. Diagnóstico de SP** (`r5_sp_*.csv`).

- **Queda por grupo.** Nos dois episódios, a razão entre a semana e a mediana das 13 semanas anteriores foi, no recorte: capital 0,41 a 0,85; demais municípios grandes 0,28 a 0,73; outros 0,21 a 0,60; todos 0,32 a 0,71. No controle: capital 0,43 a 0,86; grandes 0,29 a 0,70; outros 0,16 a 0,57; todos 0,36 a 0,62. O artigo dizia "entre 30% e 65%" de queda nos três grupos; os grupos caem, mas os pequenos caem mais que a capital.
- **Recorte e controle.** Em 2019 o controle caiu mais que o recorte em todas as semanas (diferença de 2 a 8,5 pontos); em 2020 caiu menos em quatro das sete semanas. O artigo dizia "na mesma proporção"; o certo é "em proporção parecida".
- **Municípios notificantes (acréscimo ao plano, escrito no script antes de ver qualquer saída).** Afinei cada semana de referência na razão de volume da semana do episódio e contei os municípios notificantes. Em 11 das 12 semanas o observado fica abaixo do percentil 5 da simulação (por exemplo, 51 contra 81 a 105 na semana terminada em 24/11/2019). **Isso contradiz o que eu tinha escrito** em 24/11 e no artigo: a regra de cobertura não dispara só porque municípios pequenos ficam sem notificações por acaso. Há municípios que somem por inteiro. As quedas de 2019 e de 2020 são uma perda que atinge todos os grupos somada a municípios ausentes.
- **A série corrigida nesses episódios (acrescentado depois da primeira rodada).** Em 2019 a série corrigida fica de 2% a 24% acima da mediana das 13 semanas anteriores (média de 14%); em 2020, de 17% abaixo a 9% acima (média de 3% abaixo). Nas mesmas semanas do ano de 2018, 2021, 2023 e 2024, a série observada fica de 0% a 14% acima (2019) e de 2% a 6% acima (2020). O valor de 2019 está no alto da faixa sazonal: pode haver sobrecorreção, que é o caso (d) de R1 nos dados reais.
- **Camada 2.** Em 191 das 365 semanas há algum município em baixa. Os testados sozinhos (esperado de 5 ou mais) são 34 municípios e 275 município-semanas, com 66% do déficit; o grupo dos pequenos foi marcado em 17 semanas. Cinco municípios somam 50% do déficit. O exemplo do artigo ("de 20–30 para 2–5 por semana") é o município 353060: esperado de 26 (23 a 33) e observado de 5,5 (4 a 8) em 42 semanas. Há também o caso contrário: o município 352710 tem zero notificações em 260 das 365 semanas e até 29 numa semana, e o painel o marca em baixa em 50 semanas, repondo 7,5 casos por semana em média. É um município que notifica em lotes, e a correção ali é provavelmente indevida.

**R6. Detectores sobre a série observada e a corrigida** (`r6_*.csv`; 108 redes por unidade e série; 30 réplicas de injeção por unidade; rodou uma vez).

Injeção, fração dos dias acima do limiar de 1% de falso alarme (série observada → corrigida; entre parênteses, o erro-padrão entre réplicas):

| Detector | SP: dias de falha | SP: eventos | Brasil sem SP: dias de falha | Brasil sem SP: eventos |
|---|---|---|---|---|
| Baseline sazonal causal | 23,2% (1,3) → 4,2% (0,5) | 0,0% → 11,7% (4,2) | 29,0% (1,0) → 4,6% (0,8) | 10,0% (3,3) → 50,0% (5,8) |
| STL | 21,6% (1,3) → 2,9% (0,4) | 8,3% (4,8) → 5,0% (3,7) | 17,3% (0,7) → 3,4% (0,3) | 62,2% (5,1) → 62,8% (5,6) |
| Matrix Profile sem normalização | 27,9% (1,4) → 7,3% (1,0) | 9,4% (4,3) → 8,3% (3,2) | 19,9% (1,5) → 4,2% (0,8) | 6,7% (2,9) → 8,9% (3,5) |
| Matrix Profile z-normalizado | 2,3% (0,3) → 1,7% (0,3) | 8,9% (4,1) → 6,1% (3,8) | 5,6% (0,6) → 3,4% (0,4) | 10,0% (3,2) → 6,7% (2,8) |
| MLP | 14,6% (0,7) → 3,5% (0,4) | 7,8% (4,1) → 25,6% (6,0) | 20,4% (0,9) → 4,3% (0,7) | 44,4% (5,7) → 65,6% (5,5) |
| LSTM | 16,3% (0,7) → 3,3% (0,4) | 12,2% (4,5) → 18,9% (5,6) | 20,5% (1,2) → 4,1% (0,6) | 44,4% (6,7) → 69,4% (5,4) |
| TCN | 16,8% (0,8) → 3,9% (0,4) | 11,7% (4,4) → 25,0% (6,1) | 26,1% (1,2) → 4,3% (0,7) | 57,2% (5,6) → 61,1% (5,9) |

Dados reais, alertas entre os 30 primeiros de 2019–2024 (série observada → corrigida):

| Detector | SP: regra de cobertura | SP: outra semana marcada pelo método | SP: calendário | Brasil sem SP: regra de cobertura | Brasil sem SP: calendário |
|---|---|---|---|---|---|
| Baseline sazonal causal | 8 → 3 | 7 → 4 | 8 → 12 | 3 → 0 | 13 → 15 |
| STL | 5 → 2 | 4 → 3 | 8 → 10 | 3 → 0 | 16 → 19 |
| Matrix Profile sem normalização | 12 → 1 | 4 → 5 | 6 → 9 | 4 → 0 | 8 → 10 |
| Matrix Profile z-normalizado | 2 → 5 | 2 → 2 | 4 → 5 | 2 → 0 | 10 → 10 |
| MLP | 6 → 3 | 9 → 5 | 8 → 10 | 3 → 0 | 17 → 15 |
| LSTM | 6 → 3 | 9 → 4 | 8 → 10 | 4 → 0 | 16 → 17 |
| TCN | 9 → 5 | 9 → 4 | 8 → 10 | 3 → 0 | 15 → 15 |

- **D1 valeu** nas duas unidades (6 de 7 detectores). A exceção é o Matrix Profile z-normalizado, que já quase não alertava nas falhas da série observada.
- **D2 valeu** nas duas (5 de 7 em SP; 6 de 7 no conjunto). Em SP caíram mais de 2 pontos a STL (8,3% → 5,0%) e o Matrix Profile z-normalizado, com erro-padrão de 4 a 5 pontos.
- **D3 valeu** nas duas (6 de 7). Falharam o Matrix Profile z-normalizado em SP (alertas em semanas de cobertura sobem de 2 para 5) e a MLP no conjunto (calendário de 17 para 15).
- **D4 não valeu.** Previ empate entre redes e baseline. Nos alertas reais no calendário é empate (série corrigida: 12 contra 10 em SP; 15 contra 15 a 17 no conjunto). No recall do evento injetado, as redes ficam acima do baseline nas duas séries e nas duas unidades: na corrigida, 19% a 26% contra 12% em SP e 61% a 69% contra 50% no conjunto; na observada, 8% a 12% contra 0% e 44% a 57% contra 10%. As diferenças em SP são da ordem de 1 a 2 erros-padrão; no conjunto, maiores.

**Leitura.** Na série corrigida os detectores de volume quase deixam de alertar nas falhas (de 15%–29% para 3%–7% dos dias, em seis detectores), mas não chegam ao nominal de 1%: os alertas que sobram estão nas falhas espalhadas e parciais, que o método corrige mal. Nas lacunas ficam abaixo de 1%. O recall do evento sobe nos detectores causais; uma explicação provável, não testada, é que na série observada os dias com falha na referência sobem o limiar. As redes treinadas na série corrigida têm erro quadrático de validação cerca de 26% menor (SP: 0,033 contra 0,044; conjunto: 0,018 contra 0,025). O resultado sobre redes e baseline contradiz a leitura da etapa 1, que comparava os detectores pelos alertas no calendário e com redes treinadas em 2011–2015.

**Desvios do plano em R2, R4 e R5.** O script `revisao_real.py` rodou quatro vezes. Os números das análises registradas são os mesmos em todas. Entre a primeira e a última entraram, depois de ver resultados: a última coluna de R2; a verificação de R4 com os termos por edição; em R5, a série corrigida nos episódios, a comparação com as mesmas semanas de outros anos e o resumo dos municípios pela comparação entre esperado e observado (a primeira versão usava a mediana das 26 semanas anteriores à primeira marcação, que não descreve municípios marcados em vários períodos); e a fração do volume que a camada 2 repõe em SP antes e durante o início da pandemia (3,4% e 3,1%), que o artigo passou a citar no lugar da queda de 12% no número de municípios notificantes.

**Desvios em R1, R3 e R6.** Nenhum: cada script rodou uma vez. Em R6 o Matrix Profile foi calculado por força bruta, como estava no plano.

**O que muda no artigo.** O texto foi reorganizado em volta da ideia dos dois eixos (a falha atua na data de notificação, no município e no tipo de ficha; o comportamento, na data de ocorrência), e as afirmações foram ajustadas aos resultados acima: as quedas de 2019 e de 2020 passam a ser "gerais e desiguais", e a evidência delas, indireta; o pressuposto do controle e o custo de ele falhar entram no método, na avaliação e nas limitações; o efeito da Copa deixa de "cair pela metade"; os detectores e as redes, retreinadas de 2016 em diante, vão do apêndice para o corpo; entram os erros-padrão, a tabela de parâmetros e o resto do país como unidade independente.

## Compromisso

Os resultados da replicação serão reportados qualquer que seja o resultado. Qualquer mudança nestas regras depois de olhar os dados de replicação será registrada aqui, com data e motivo.
