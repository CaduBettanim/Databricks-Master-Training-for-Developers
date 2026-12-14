# Databricks Master Training for Developers

Treinamento avançado e hands-on de Databricks, com instrutor, sobre a Vida+ Saúde, uma operadora de plano de saúde fictícia. Roda no workspace do próprio cliente, com vários alunos ao mesmo tempo, todos no catálogo `academydb`.

Antes de uma ressonância, uma cirurgia ou uma internação, o prestador (hospital, clínica, médico) pede uma **autorização prévia**, a "guia". O atendente da operadora passa o dia respondendo a mesma pergunta, por telefone: *"qual o status da guia AUT-00058?"*. E, entre uma ligação e outra, as dúvidas de regra: *"qual o prazo para autorizar uma ressonância?"*.

Ao longo do treinamento, vamos construir os dados que respondem a essas perguntas e, sobre eles, BI, governança, modelos de ML, IA generativa e o app do atendente.

## Trilhas

| Trilha | Conteúdo |
|---|---|
| **[00 - Setup and teardown](00%20-%20Setup%20and%20teardown/README.md)** | Só do líder. Antes do treinamento, prepara o ambiente compartilhado. Depois, o teardown. |
| **[01 - Data Engineering](01%20-%20Data%20Engineering/README.md)** | Um bundle cria o seu schema, o pipeline e o job. Depois, 7 exercícios no ciclo ver → corrigir → rodar → conferir, no editor de pipelines: `AUTO CDC`, expectations e quarentena, `_rescued_data`, conversão de tipos, `sequence_by` e materialized view. No fim, o status bate 100% com o gabarito. |
| **[02 - Business Intelligence](02%20-%20Business%20Intelligence/README.md)** | 🚧 Em construção. |
| **[03 - Data Governance](03%20-%20Data%20Governance/README.md)** | 🚧 Em construção. |
| **[04 - Machine Learning](04%20-%20Machine%20Learning/README.md)** | 🚧 Em construção. |
| **[05 - Generative AI](05%20-%20Generative%20AI/README.md)** | 🚧 Em construção. |
| **[06 - Apps e Lakebase](06%20-%20Apps%20e%20Lakebase/README.md)** | 🚧 Em construção. |

## Arquitetura

```mermaid
flowchart LR
    subgraph compartilhado["Compartilhado (preparado pelo líder)"]
        G["Gerador<br/>1 lote a cada 10 min"] --> RAW[("Volume<br/>academydb.shared.raw")]
        PDF["9 PDFs da operadora"] --> RAW
    end
    subgraph aluno["Seu schema: academydb.#lt;aluno#gt;"]
        PIPE["01 - Pipeline<br/>bronze → silver → gold"]
        BI["02 - BI"]
        GOV["03 - Governança"]
        ML["04 - ML"]
        GENAI["05 - GenAI"]
        APP["06 - Apps e Lakebase"]
    end
    RAW --> PIPE
    PIPE --> BI
    PIPE --> GOV
    PIPE --> ML
    PIPE --> GENAI
    PIPE --> APP
    RAW --> GENAI
```

- **Compartilhado** (criado uma vez pelo líder): o catálogo `academydb`, o schema `academydb.shared` com o Volume dos eventos e dos PDFs, e o gerador.
- **Seu**: o schema `academydb.<aluno>`, criado pelo bundle da trilha 01. As tabelas que você publica nela são o ponto de partida das trilhas seguintes.

## Os dados

Cada mudança de status de uma guia é um **evento de autorização**:

```json
{"autorizacao_id": "AUT-00826", "beneficiario_id": "BEN-0212", "prestador_id": "PRE-034", "procedimento": "tomografia", "event_id": "AUT-00826-1", "status": "solicitada", "event_ts": "2025-12-06T00:06:00"}
```

Uma guia passa por vários eventos:

```mermaid
flowchart LR
    solicitada --> em_analise
    em_analise --> aprovada
    em_analise --> negada
```

O atendente só quer o **status atual**, o último evento de cada guia. Parece simples, mas os eventos chegam como num sistema real:

- **um backlog histórico** (`lote_000`, ~40% dos eventos) na abertura e depois **um lote a cada 10 min**, o dia inteiro (~5.400 eventos, ~2.000 guias). As respostas mudam ao longo do dia;
- **com duplicatas**: o mesmo evento chega duas vezes;
- **fora de ordem**: um evento atrasado chega depois de outro mais novo da mesma guia;
- **com defeitos**: sem `autorizacao_id`, com um status que não existe, com o ano errado no `event_ts`, com o `event_ts` em outro formato, ou "reabrindo" uma guia já aprovada ou negada;
- **com schema drift**: a partir de certa data, parte das guias traz um campo novo, `canal`.

Os lotes caem em `/Volumes/academydb/shared/raw/autorizacao_eventos/`. Ao lado, em `raw/docs/`, ficam os 9 PDFs da operadora (rol de cobertura, regras de autorização, prazos...).

### Como as trilhas funcionam
- **Passos**: cada trilha se divide em partes (1.1, 1.2...), e os passos seguem uma numeração só ao longo da trilha.
- **🎯 Desafio**: opcional, para quem terminar antes. A solução fica fechada num bloco 👉: tente antes de abrir.

## Como começar

- **Aluno:** abra a **[01 - Data Engineering](01%20-%20Data%20Engineering/README.md)**.
- **Líder** (o admin do workspace): antes do treinamento, siga o **[00 - Setup and teardown](00%20-%20Setup%20and%20teardown/README.md)**.
