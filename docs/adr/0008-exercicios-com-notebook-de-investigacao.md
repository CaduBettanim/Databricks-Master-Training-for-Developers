# ADR-0008: Exercícios no ciclo ver → corrigir → rodar → conferir, com o notebook de investigação fora do job

Status: aceito (2026-12-14)

## Contexto
No treinamento de referência, o aluno corrigia um problema só (duplicatas, com `AUTO CDC`), e o resto do pipeline vinha pronto para ler. A verificação era a task `validar` do job, e o aluno via o erro abrindo o run do job.

## Decisão
- A trilha 01 tem **7 exercícios**, cada um um problema real de dado que não quebra o pipeline: duplicatas e fora de ordem (`AUTO CDC`), inválidos (expectations com descarte e quarentena), schema drift (`_rescued_data`), formato de data (ler como texto e converter), ano errado (regra nova na quarentena), regressão de status (`sequence_by` com struct) e gold divergente (fonte única do status).
- Todo exercício segue o ciclo **🔎 Ver → 🛠 Corrigir → ▶️ Rodar → ✅ Conferir**. O ver e o conferir acontecem no `src/investigar.py`, um notebook solto, com um bloco por exercício. O job só roda o pipeline.
- As conferências são invariantes (nenhuma duplicata, nenhuma linha suja), nunca contagens fixas: o gerador escreve lotes novos o dia inteiro.
- O último bloco é um **gabarito**: o `final_status()` do gerador, sobre os mesmos arquivos que o pipeline já leu.
- O gerador escreve um `lote_000` (backlog) com todos os defeitos, para os exercícios funcionarem desde o primeiro run.
- O código de partida (`src/pipeline/`) tem os defeitos marcados com `# TODO (exercício N)`. A solução completa fica em `solucao/pipeline/`.

## Consequências
- A demonstração de dependência entre tasks de um job saiu.
- A quarentena é uma tabela à parte que aplica as regras invertidas: as expectations não roteiam linhas. As regras vivem num dicionário único, lido pela silver e pela quarentena.
- O notebook importa o gerador da pasta `00 - Setup and teardown`, na mesma Git folder.
- Cada exercício foi validado em sequência num workspace real (código de partida + colas do guia, uma a uma).
