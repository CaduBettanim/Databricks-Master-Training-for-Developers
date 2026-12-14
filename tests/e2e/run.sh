#!/bin/bash
# Teste ponta a ponta da trilha 01, num workspace real: código de partida + exercícios 1..7,
# um de cada vez, com o pipeline e o notebook de investigação a cada estado.
#
#   tests/e2e/run.sh <profile> [aluno]
#
# Precisa do catálogo academydb com o schema shared e o Volume raw (o 00_setup cria).
# ⚠️ Apaga os lotes do Volume academydb.shared.raw/autorizacao_eventos e escreve lote_000..003.
# No fim, rode `databricks bundle destroy` na pasta de trabalho indicada para limpar.
set -u
P=${1:?uso: run.sh <profile> [aluno]}
ALUNO=${2:-e2e_teste}
REPO=$(cd "$(dirname "$0")/../.." && pwd)
E=$(mktemp -d /tmp/mtd_e2e.XXXX)
ME=$(databricks current-user me -p $P -o json | python3 -c "import json,sys;print(json.load(sys.stdin)['userName'])")
WS=/Workspace/Users/$ME/mtd_e2e/repo
VOL=dbfs:/Volumes/academydb/shared/raw/autorizacao_eventos
AQUI="$REPO/tests/e2e"
echo "trabalho: $E · aluno: $ALUNO"

mkdir -p $E/lotes
(cd "$REPO/00 - Setup and teardown/data/src" && python3 -c "
import json,sys; sys.path.insert(0,'.'); from generator import batches, generate_events
L=batches(generate_events())
for k in range(4): open('$E/lotes/lote_%03d.json'%k,'w').writelines(json.dumps(e)+'\n' for e in L[k])")
for f in $(databricks fs ls $VOL -p $P 2>/dev/null); do databricks fs rm $VOL/$f -p $P; done
for f in $E/lotes/*; do databricks fs cp $f $VOL/$(basename $f) -p $P --overwrite >/dev/null; done

rsync -a --exclude .git --exclude assets --exclude site "$REPO/" $E/repo/
databricks workspace mkdirs "/Workspace/Users/$ME/mtd_e2e" -p $P
databricks workspace import-dir $E/repo "$WS" --overwrite -p $P >/dev/null && echo "repo importado em $WS"

cp -R "$REPO/01 - Data Engineering" $E/bundle && rm -rf $E/bundle/.databricks
for n in 0 1 2 3 4 5 6 7; do
  echo "================ estado $n"
  [ $n -gt 0 ] && python3 -I "$AQUI/patches.py" $n $E/bundle
  (cd $E/bundle && databricks bundle deploy -p $P --var aluno=$ALUNO 2>&1 | tail -1)
  if [ $n -eq 0 ] || [ $n -eq 7 ]; then FR=""; else FR="--full-refresh-all"; fi
  (cd $E/bundle && databricks bundle run autorizacoes -p $P --var aluno=$ALUNO $FR 2>&1 | grep -E "Update .* is (COMPLETED|FAILED)|ERROR" | tail -3)
  RID=$(databricks jobs submit --no-wait -p $P -o json --json "{\"run_name\":\"mtd_e2e_$n\",\"tasks\":[{\"task_key\":\"inv\",\"notebook_task\":{\"notebook_path\":\"$WS/01 - Data Engineering/src/investigar\",\"base_parameters\":{\"aluno\":\"$ALUNO\"}}}]}" | python3 -c "import json,sys;print(json.load(sys.stdin)['run_id'])")
  while true; do
    ST=$(databricks jobs get-run $RID -p $P -o json | python3 -c "import json,sys;d=json.load(sys.stdin);print(d['state']['life_cycle_state'],d['state'].get('result_state',''),d['tasks'][0]['run_id'])")
    case "$ST" in TERMINATED*|INTERNAL_ERROR*|SKIPPED*) break;; esac; sleep 15
  done
  echo "notebook: $ST"
  databricks jobs export-run $(echo $ST | awk '{print $3}') -p $P -o json > $E/run_$n.json
  python3 -I "$AQUI/parse.py" $E/run_$n.json || true
done
echo "FIM. Para limpar: (cd $E/bundle && databricks bundle destroy -p $P --var aluno=$ALUNO --auto-approve)"
