# 01 - Data Engineering

Os eventos de autorização já estão chegando no Volume: o backlog histórico e, depois, um lote a cada 10 min. Vamos transformá-los no status atual de cada guia, aquele que o atendente consulta.

Você recebe um **bundle** pronto, com o seu schema, um pipeline e um job, e faz um deploy só. O pipeline roda verde desde o primeiro minuto, mas o dado sai errado. Com um notebook que funciona como lupa, você encontra cada problema, corrige o pipeline e confere a correção, até o status bater 100% com o gabarito.

## Objetivo
- Declarar recursos em código com um **bundle** (DABs) e fazer o deploy pela UI
- Construir um pipeline em **Lakeflow Spark Declarative Pipelines**: Auto Loader, expectations, quarentena, `AUTO CDC`, materialized view e sink
- Tratar os problemas reais de dados que chegam de uma origem: duplicatas, eventos fora de ordem, inválidos, schema drift, formatos de data, erros de digitação e transições impossíveis
- Orquestrar o pipeline com um **Lakeflow Job**

## A dinâmica

Cada exercício é um ciclo de quatro movimentos, sempre igual:

```mermaid
flowchart LR
    V["🔎 Ver<br/>investigar.py mostra o dado errado"] --> C["🛠 Corrigir<br/>o pipeline, no editor"]
    C --> R["▶️ Rodar<br/>o pipeline (full refresh quando pede)"]
    R --> F["✅ Conferir<br/>investigar.py de novo"]
    F -.->|próximo exercício| V
```

| # | O problema | A solução |
|---|---|---|
| 1 | A mesma guia aparece várias vezes, com status antigo | `AUTO CDC` (SCD1) |
| 2 | Eventos sem dono e status que não existe | Expectations: descarte e quarentena |
| 3 | Um campo novo some sem aviso | Auto Loader com `_rescued_data` |
| 4 | Eventos sem data | Ler como texto e converter na silver |
| 5 | Eventos que vêm do futuro | Uma regra nova na quarentena |
| 6 | Guia aprovada que "reabre" | `sequence_by` com a fase do status |
| 7 | O KPI não bate com o status | A gold lê o status de uma fonte só |

## Como fica

```mermaid
flowchart LR
    RAW[("Volume<br/>academydb.shared.raw")] -->|Auto Loader| B["bronze_autorizacao_eventos<br/>(+ _rescued_data)"]
    B --> E["silver_autorizacao_eventos"]
    B --> Q["silver_autorizacao_eventos_quarentena"]
    E -->|AUTO CDC| S["silver_autorizacao_status"]
    E --> G["gold_kpi_autorizacoes<br/>(materialized view)"]
    S --> G
    E -->|foreach_batch_sink| N["notif_autorizacao_negada"]
    JOB["Job autorizacoes_#lt;aluno#gt;<br/>a cada 10 min"] -.-> B
```

---

## Partes

| Parte | O quê | Tempo |
|---|---|---|
| [1.1 - Deploy do bundle](1.1%20-%20Deploy%20do%20bundle.md) | A estrutura do bundle e o único deploy da trilha | 20 min |
| [1.2 - O pipeline e a lupa](1.2%20-%20O%20pipeline%20e%20a%20lupa.md) | O primeiro run, o editor de pipelines e o notebook de investigação | 20 min |
| [1.3 - Duplicatas e qualidade](1.3%20-%20Duplicatas%20e%20qualidade.md) | Exercícios 1 e 2: `AUTO CDC`, expectations e quarentena | 35 min |
| [1.4 - Schema e datas](1.4%20-%20Schema%20e%20datas.md) | Exercícios 3, 4 e 5: schema drift, formato de data e ano errado | 40 min |
| [1.5 - Regras de negócio e gold](1.5%20-%20Regras%20de%20neg%C3%B3cio%20e%20gold.md) | Exercícios 6 e 7 e o gabarito | 30 min |
| [1.6 - Orquestração](1.6%20-%20Orquestra%C3%A7%C3%A3o.md) | O job, a fila e os tipos de trigger | 15 min |
