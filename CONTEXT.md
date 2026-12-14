# Databricks Master Training for Developers

Treinamento avançado e hands-on, com instrutor, rodado no workspace de cada cliente, com vários **alunos** por turma, todos no catálogo `academydb`. Trilhas independentes sobre o mesmo caso (Vida+ Saúde): 01 - Data Engineering, 02 - Business Intelligence, 03 - Data Governance, 04 - Machine Learning, 05 - Generative AI e 06 - Apps e Lakebase. A trilha 01 publica as tabelas de que as outras partem. Decisões: `docs/adr/`.

Prosa em PT-BR; código, nomes de tabelas e identificadores em inglês/snake_case sem acento.

## Glossário

### Domínio (dados sintéticos)

- **Vida+ Saúde**: a operadora de plano de saúde fictícia. Não use nomes de operadoras reais.
- **Beneficiário**: pessoa coberta pelo plano.
- **Prestador**: hospital, clínica ou médico que solicita a autorização.
- **Autorização** (autorização prévia, ou "guia"): pedido do prestador para realizar um procedimento num beneficiário. Chave: `autorizacao_id`.
- **Evento de autorização**: uma mudança de status de uma autorização (`solicitada → em_analise → aprovada | negada`). É append-only. Várias por autorização.
- **Eventos válidos**: os eventos de autorização que passam nas regras de qualidade (`silver_autorizacao_eventos`, append), com `event_ts` convertido. Alimentam o status atual, a gold e as notificações.
- **Status atual**: o último status de cada autorização (`silver_autorizacao_status`, SCD1), ordenado pela fase da máquina de status e depois pelo `event_ts`. É o que o atendente consulta.
- **Documentos da operadora**: PDFs sintéticos (rol de cobertura, regras de autorização prévia, prazos de atendimento, FAQ do prestador), em `academydb.shared.raw/docs/`. Matéria-prima da trilha 05.

### Treinamento

- **Aluno**: o participante. Use "aluno" (não "usuário", nem "participante") nos textos do treinamento.
- **Schema do aluno**: `academydb.<aluno>` (primeira letra do nome + sobrenome, ex.: `acarneiro`), criado pelo bundle da trilha 01, sem prefixo (target único `treinamento`, sem `mode: development`). Todos os objetos de UC do aluno ficam aqui. As camadas medallion são **prefixos** de tabela (`bronze_`, `silver_`, `gold_`), não schemas. Dois alunos com o mesmo nome colidem: o segundo acrescenta um número.
- **Líder**: o admin do workspace do cliente (um por workspace). Roda o setup, dispara o gerador na abertura e roda o teardown.
- **Recursos compartilhados**: criados pelo setup e usados por todos (catálogo `academydb`, grupo, schema `academydb.shared` com o Volume `raw`, o gerador). Ver ADR-0002.
- **Gerador** (producer): job do líder que escreve em `academydb.shared.raw` o `lote_000` (backlog histórico, ~40% dos eventos) no primeiro run e depois um lote de eventos JSON a cada 10 min, o dia inteiro (42 lotes). Seed fixa, sempre em modo caos e com defeitos (id nulo, status fora do domínio, `event_ts` no futuro ou em formato BR, regressão de status, campo novo `canal`). Todos os defeitos aparecem já no `lote_000`.
- **Modo caos**: duplicatas e eventos fora de ordem. As duplicatas de um lote caem no lote seguinte.
- **Exercício**: na trilha 01, um problema nos dados e a sua correção no pipeline, sempre no ciclo **🔎 Ver → 🛠 Corrigir → ▶️ Rodar → ✅ Conferir**. São 7, cada um um passo do guia. O pipeline roda verde do começo ao fim: o problema é sempre o dado, nunca o erro.
- **Notebook de investigação** (a "lupa"): `src/investigar.py`. Um bloco por exercício, com uma célula 🔎 que mostra o dado errado e uma ✅ que confere a correção (invariantes, nunca contagens fixas). Só lê. Fica fora do job, de propósito: o ciclo do aluno é no notebook, e o job só mantém as tabelas atualizadas.
- **Gabarito**: o último bloco do `investigar.py`. Recalcula o status de cada guia com o `final_status()` do gerador, sobre os mesmos arquivos que o pipeline já leu, e compara com a `silver_autorizacao_status`.
- **Código de partida** / **solução**: `src/pipeline/` vem com os 7 defeitos de propósito, marcados com `# TODO (exercício N)`. `solucao/pipeline/` tem tudo resolvido, para o instrutor e para quem travar.
- **Quarentena**: `silver_autorizacao_eventos_quarentena`. Os eventos com `autorizacao_id` que quebram uma regra do dicionário `QUARENTENA`, com a coluna `motivos`. Os sem `autorizacao_id` são descartados (`DESCARTE`).
- **Equivalente em Structured Streaming** ("por baixo do capô"): comentário `# --- Equivalente em Structured Streaming ---` logo abaixo de cada bloco do pipeline, com o mesmo código "na mão". Só leitura.
- **Checkpoint de validação**: célula `assert` que confirma o estado esperado ao fim de uma etapa. Não confundir com o *checkpoint* de streaming.
- **Guia da trilha**: as páginas de uma trilha no site. O `README.md` da pasta é a entrada (objetivo, a dinâmica, o diagrama "Como fica" e a lista das partes), e os passos ficam nas **partes** ao lado (`1.1 - Deploy do bundle.md`...). Os passos são numerados em sequência na trilha inteira, não por parte: "passo 9" é um endereço estável, citado nos notebooks e no código.
- **Marcador `# TODO (passo N)`** / **`# TODO (exercício N)`**: aponta, no código, o que o aluno muda. O guia mostra o código a colar à vista; só a solução do 🎯 Desafio fica fechada num `<details>`.
- **Bundle**: o `databricks.yml` da trilha 01. Vem pronto com schema, pipeline e job. Um deploy só, no começo: com `source_linked_deployment`, o pipeline lê o código da Git folder, e o aluno não faz redeploy. O job nasce pausado e o aluno o liga no fim. Ver ADR-0005.

## Convenções do guia

O tom e a condução seguem o treinamento de referência ([Databricks-Master-Training](https://github.com/CaduBettanim/Databricks-Master-Training)): clique → veja → porquê.

- **README da trilha**: abre com um gancho "vamos" que retoma a trilha anterior, depois Objetivo, o diagrama "Como fica" e a lista das partes. Cada parte abre com uma frase do que ela faz.
- **Passo**: título com verbo; logo abaixo, a linha `> Recurso · Recurso` com os recursos da plataforma usados; uma frase de introdução; cliques numerados, com os rótulos da UI em **negrito** e caminhos com `→`; depois, "Repare…", no máximo uma frase de porquê e um `>` de dica opcional. Fale com o aluno por "você".
- **Código a colar** fica à vista, dentro do item da lista. As **saídas de erro** que o aluno precisa reconhecer também.
- **👉** (`<details>`): respostas. Saídas de sucesso (`✅`, resultados esperados), a solução do 🎯 Desafio e os arquivos finais do fechamento.
- **💡** (`<details>`): aprofundamentos. Os conceituais ficam no fim da parte; os que explicam o código de um passo (o que cada parte do YAML faz), logo abaixo dele.
- **Render** (Python-Markdown): dois `>` seguidos viram um bloco só (separe com `<!-- -->`), e o número inicial de uma lista é ignorado (não quebre uma lista numerada com um parágrafo no meio). Lista de um item vira texto corrido.

## Site

O repositório também é um site [Zensical](https://zensical.org), publicado em https://cadubettanim.github.io/Databricks-Master-Training-for-Developers/ a cada push no `main`. Para ver localmente:

```bash
pip install -r requirements-docs.txt
zensical serve
```
