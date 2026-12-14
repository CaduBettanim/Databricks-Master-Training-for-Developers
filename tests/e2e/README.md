# Testes da trilha 01

- `check_guia.py`: confere, sem workspace, que cada código a colar do guia é idêntico ao de `patches.py`. Rode depois de mexer no guia ou nas colas.
- `run.sh <profile> [aluno]`: teste ponta a ponta num workspace real. Aplica as colas de `patches.py` sobre o código de partida, uma de cada vez, e a cada estado roda o pipeline e o `investigar.py`. O esperado: no estado N, os exercícios 1..N com ✅ (o 7 pode aparecer ✅ antes da hora, até o 6 corrigir a silver), e no estado 7 tudo ✅, inclusive o gabarito.
- `patches.py`: as colas de cada exercício, a fonte única do código que o guia mostra.
- `parse.py`: extrai os ✅/❌ de um run exportado do notebook.

E o teste do gerador fica em `00 - Setup and teardown/data/src/test_generator.py`.
