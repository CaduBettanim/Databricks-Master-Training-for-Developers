# ADR-0007: Bundle como kit de partida, um deploy só

Status: aceito (2026-12-14). Substitui o ADR-0005.

## Contexto
No treinamento de referência, o bundle era a espinha dorsal do dia: deploy em `dev`, correção, promoção para `prod`, e os módulos seguintes acrescentavam recursos ao mesmo `databricks.yml`. Isso gerava muitas idas e voltas entre o painel **Deployments**, o job e o pipeline, além da diferença entre `dev` (código lido da Git folder) e `prod` (código copiado). No Master Training for Developers, as trilhas são independentes, e o tempo da trilha 01 tem que ir para engenharia de dados.

## Decisão
- O bundle da trilha 01 tem **um target só**, `treinamento`, sem `mode`. O `mode: development` prefixaria o schema com `dev_<usuario>_`, e as trilhas seguintes leem de `academydb.<aluno>`.
- `presets.source_linked_deployment: true`: o pipeline lê o código direto da Git folder. O aluno faz **um deploy**, no passo 6, e daí em diante só muda código no editor de pipelines.
- Sem promoção para `prod`. O target `prod`, o `run_as` com service principal e o CI aparecem só num 💡.
- O job nasce com o schedule `PAUSED` (no YAML) e o aluno o liga pela UI no fim da trilha. Um run agendado durante os exercícios disputaria o pipeline com os runs do aluno.
- O pipeline roda com `development: true`: um erro para o update na hora, sem retries.

## Consequências
- Dois alunos com o mesmo nome colidem (não há mais o prefixo de usuário do `dev`). O guia pede um número no fim.
- O aluno liga o schedule pela UI, e o bundle não sabe: um novo deploy voltaria a pausar. O guia avisa.
- `source_linked_deployment` só vale no deploy pelo workspace. Pelo CLI local, o deploy copia os arquivos (o `validate` avisa).
