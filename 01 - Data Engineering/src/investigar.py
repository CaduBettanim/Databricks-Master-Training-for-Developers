# Databricks notebook source
# MAGIC %md
# MAGIC # Investigar: o que está errado nos dados?
# MAGIC
# MAGIC O pipeline roda sem erro, mas isso não quer dizer que o dado está certo. Este notebook é a sua lupa: cada bloco mostra **um problema** nas tabelas do seu schema e confere se ele já foi resolvido.
# MAGIC
# MAGIC Para cada exercício do guia, o ciclo é sempre o mesmo:
# MAGIC
# MAGIC 1. **Ver**: rode a célula 🔎 do bloco e olhe o dado errado
# MAGIC 2. **Corrigir**: mude o pipeline como o guia mostra
# MAGIC 3. **Rodar**: rode o pipeline (com full refresh, quando o guia pedir)
# MAGIC 4. **Conferir**: volte aqui e rode as células do bloco de novo, até o ✅
# MAGIC
# MAGIC O notebook só lê: pode rodar quantas vezes quiser, a qualquer momento. Antes da correção, o ❌ é o esperado.
# MAGIC
# MAGIC > Os números mudam ao longo do dia: o gerador escreve um lote novo a cada 10 min. As conferências não dependem de contagens fixas.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 0. Configuração
# MAGIC
# MAGIC Preencha o widget `aluno` com o seu nome de aluno (o mesmo do `databricks.yml`) e rode as duas células abaixo.

# COMMAND ----------

dbutils.widgets.text("aluno", "")
dbutils.widgets.text("catalog", "academydb")

# COMMAND ----------

import json
import os
import sys

from pyspark.sql import functions as F

ALUNO = dbutils.widgets.get("aluno").strip()
assert ALUNO, "Preencha o widget aluno com o seu nome de aluno (ex.: acarneiro) e rode esta célula de novo."
SCHEMA = f"{dbutils.widgets.get('catalog')}.{ALUNO}"
DOMINIO = "('solicitada', 'em_analise', 'aprovada', 'negada')"

BRONZE = f"{SCHEMA}.bronze_autorizacao_eventos"
EVENTOS = f"{SCHEMA}.silver_autorizacao_eventos"
STATUS = f"{SCHEMA}.silver_autorizacao_status"
QUARENTENA = f"{SCHEMA}.silver_autorizacao_eventos_quarentena"
GOLD = f"{SCHEMA}.gold_kpi_autorizacoes"

resultados = {}


def existe(tabela):
    return spark.catalog.tableExists(tabela)


def colunas(tabela):
    return set(spark.table(tabela).columns) if existe(tabela) else set()


def contar(sql):
    return spark.sql(sql).first()[0]


def conferir(exercicio, ok, msg_ok, msg_erro):
    resultados[exercicio] = ok
    print(f"✅ {msg_ok}" if ok else f"❌ {msg_erro}")


for t in (BRONZE, EVENTOS, STATUS, GOLD):
    assert existe(t), f"A tabela {t} não existe. Confira o widget aluno e se o pipeline já rodou (passo 7 do guia)."
print(f"Schema: {SCHEMA}  ·  {contar(f'SELECT count(*) FROM {BRONZE}')} eventos na bronze, "
      f"de {contar(f'SELECT count(DISTINCT arquivo) FROM {BRONZE}')} arquivos")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 1: a mesma guia aparece várias vezes
# MAGIC
# MAGIC A `silver_autorizacao_status` deveria ter **uma linha por autorização**, com o status atual. É o que o atendente consulta.

# COMMAND ----------

# 🔎 Ver: a guia com mais linhas na silver_autorizacao_status
display(spark.sql(f"""
  SELECT autorizacao_id, status, event_ts, event_id
  FROM {STATUS}
  WHERE autorizacao_id = (
    SELECT autorizacao_id FROM {STATUS} WHERE autorizacao_id IS NOT NULL
    GROUP BY autorizacao_id ORDER BY count(*) DESC, autorizacao_id LIMIT 1)
  ORDER BY event_ts
"""))

# COMMAND ----------

# ✅ Conferir
repetidas = contar(f"""
  SELECT count(*) FROM (
    SELECT autorizacao_id FROM {STATUS} WHERE autorizacao_id IS NOT NULL
    GROUP BY autorizacao_id HAVING count(*) > 1)
""")
conferir(1, repetidas == 0,
         "Uma linha por autorização.",
         f"{repetidas} autorizações aparecem em mais de uma linha: uma linha por evento, duplicatas incluídas.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 2: eventos sem dono e status que não existe
# MAGIC
# MAGIC O domínio de status é `solicitada → em_analise → aprovada | negada`. Um evento sem `autorizacao_id` não pertence a guia nenhuma.

# COMMAND ----------

# 🔎 Ver: linhas sujas na silver_autorizacao_status
display(spark.sql(f"""
  SELECT autorizacao_id, status, event_ts, event_id
  FROM {STATUS}
  WHERE autorizacao_id IS NULL OR status NOT IN {DOMINIO}
  ORDER BY autorizacao_id NULLS FIRST
"""))

# COMMAND ----------

# ✅ Conferir
sujas = {
    t: contar(f"SELECT count(*) FROM {t} WHERE autorizacao_id IS NULL OR status NOT IN {DOMINIO}")
    for t in (EVENTOS, STATUS)
}
em_quarentena = contar(f"SELECT count(*) FROM {QUARENTENA}") if existe(QUARENTENA) else 0
print(f"silver_autorizacao_eventos: {sujas[EVENTOS]} sujas · silver_autorizacao_status: {sujas[STATUS]} sujas · "
      f"quarentena: {em_quarentena if existe(QUARENTENA) else 'não existe'}")
conferir(2, sum(sujas.values()) == 0 and em_quarentena > 0,
         "Silver limpa. Os eventos sem id foram descartados, e os de status desconhecido estão na quarentena.",
         "Ainda há linhas sujas na silver, ou a quarentena não existe (ou está vazia).")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 3: um campo novo some sem aviso
# MAGIC
# MAGIC O sistema de origem começou a mandar um campo novo em parte dos eventos. Compare os arquivos com a bronze.

# COMMAND ----------

# 🔎 Ver: o que tem nos arquivos que a bronze já leu
arquivos = [r.arquivo for r in spark.table(BRONZE).select("arquivo").distinct().collect()]
brutos = spark.read.json(arquivos)
print("Campos nos arquivos:", sorted(brutos.columns))
print("Colunas na bronze:  ", sorted(colunas(BRONZE)))
display(brutos.where("canal IS NOT NULL").limit(5))

# COMMAND ----------

# ✅ Conferir
nos_arquivos = brutos.where("canal IS NOT NULL").count()
cols = colunas(BRONZE)
na_bronze = contar(f"SELECT count(*) FROM {BRONZE} WHERE canal IS NOT NULL") if "canal" in cols else 0
print(f"Eventos com canal: {nos_arquivos} nos arquivos · {na_bronze} na bronze · "
      f"_rescued_data na bronze: {'sim' if '_rescued_data' in cols else 'não'} · canal na silver: "
      f"{'sim' if 'canal' in colunas(EVENTOS) else 'não'}")
conferir(3, na_bronze == nos_arquivos and "_rescued_data" in cols and "canal" in colunas(EVENTOS),
         "Nada se perde: o canal chega até a silver, e o que não couber no schema cai em _rescued_data.",
         "A bronze está perdendo dados: o canal não chega, ou não há _rescued_data para pegar o que não cabe no schema.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 4: eventos sem data
# MAGIC
# MAGIC Sem `event_ts`, o `AUTO CDC` não sabe se um evento é mais novo ou mais velho que outro.

# COMMAND ----------

# 🔎 Ver: eventos da silver sem event_ts, e o que chegou no arquivo
sem_data = spark.table(EVENTOS).where("event_ts IS NULL").select("event_id", "autorizacao_id", "status")
display(
    sem_data.join(brutos.select("event_id", F.col("event_ts").alias("event_ts_no_arquivo")).distinct(), "event_id")
    .orderBy("event_id")
)

# COMMAND ----------

# ✅ Conferir
nulos = contar(f"SELECT count(*) FROM {EVENTOS} WHERE event_ts IS NULL")
conferir(4, nulos == 0,
         "Todos os eventos da silver têm event_ts, nos dois formatos que a origem manda.",
         f"{nulos} eventos da silver estão sem event_ts. O dado existe no arquivo, mas num formato que a bronze não entende.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 5: eventos que vêm do futuro
# MAGIC
# MAGIC Um erro de digitação no ano faz um evento antigo parecer o mais novo de todos.

# COMMAND ----------

# 🔎 Ver: guias cujo status atual vem de um event_ts no futuro
display(spark.sql(f"""
  SELECT autorizacao_id, status, event_ts, event_id
  FROM {STATUS} WHERE event_ts > current_timestamp()
  ORDER BY autorizacao_id
"""))

# COMMAND ----------

# ✅ Conferir
futuro = {t: contar(f"SELECT count(*) FROM {t} WHERE event_ts > current_timestamp()") for t in (EVENTOS, STATUS)}
na_quarentena = (
    contar(f"SELECT count(*) FROM {QUARENTENA} WHERE array_contains(motivos, 'event_ts_no_passado')")
    if "motivos" in colunas(QUARENTENA) else 0
)
print(f"No futuro: {futuro[EVENTOS]} eventos na silver · {futuro[STATUS]} guias · {na_quarentena} na quarentena")
conferir(5, sum(futuro.values()) == 0 and na_quarentena > 0,
         "Nenhum evento do futuro na silver: eles estão na quarentena, com o motivo.",
         "Ainda há eventos do futuro na silver, decidindo o status de algumas guias.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 6: guia aprovada que "reabre"
# MAGIC
# MAGIC Depois de `aprovada` ou `negada`, uma guia não volta para análise. Mas o sistema de origem às vezes reenvia um `em_analise` atrasado, com `event_ts` mais novo.

# COMMAND ----------

# 🔎 Ver: guias em aberto na silver_autorizacao_status que já têm um status final nos eventos
reabertas = spark.sql(f"""
  SELECT s.autorizacao_id, s.status AS status_atual, e.status AS status_do_evento, e.event_ts
  FROM {STATUS} s JOIN {EVENTOS} e USING (autorizacao_id)
  WHERE s.status IN ('solicitada', 'em_analise')
    AND s.autorizacao_id IN (SELECT autorizacao_id FROM {EVENTOS} WHERE status IN ('aprovada', 'negada'))
  ORDER BY s.autorizacao_id, e.event_ts
""")
display(reabertas)

# COMMAND ----------

# ✅ Conferir
n_reabertas = reabertas.select("autorizacao_id").distinct().count()
conferir(6, n_reabertas == 0,
         "Nenhuma guia volta atrás depois de aprovada ou negada.",
         f"{n_reabertas} guias aprovadas ou negadas aparecem de novo em aberto.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 7: o KPI não bate com o status
# MAGIC
# MAGIC A `gold_kpi_autorizacoes` é o que o BI vai mostrar. Os totais dela têm que bater com a `silver_autorizacao_status`.

# COMMAND ----------

# 🔎 Ver: totais da gold contra os da silver
reconciliacao = spark.sql(f"""
  WITH gold AS (SELECT sum(autorizacoes) AS autorizacoes, sum(aprovadas) AS aprovadas, sum(negadas) AS negadas FROM {GOLD}),
       silver AS (SELECT count(*) AS autorizacoes, count_if(status = 'aprovada') AS aprovadas,
                         count_if(status = 'negada') AS negadas FROM {STATUS})
  SELECT 'gold' AS origem, * FROM gold UNION ALL SELECT 'silver', * FROM silver
""")
display(reconciliacao)

# COMMAND ----------

# ✅ Conferir
g, s = (r.asDict() for r in reconciliacao.orderBy("origem").collect())
diferencas = {k: g[k] - s[k] for k in ("autorizacoes", "aprovadas", "negadas") if g[k] != s[k]}
conferir(7, not diferencas,
         "A gold bate com a silver: autorizações, aprovadas e negadas.",
         f"A gold não bate com a silver (gold − silver): {diferencas}.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## ✅ Checkpoint de validação
# MAGIC
# MAGIC O resumo dos exercícios e o **gabarito**: o status de cada guia recalculado direto dos arquivos, pelo gerador, comparado com a sua `silver_autorizacao_status`.

# COMMAND ----------

# O gerador fica na pasta do líder, na mesma Git folder: o gabarito é a mesma função que gerou os dados.
sys.path.append(os.path.abspath("../../00 - Setup and teardown/data/src"))
from generator import final_status  # noqa: E402

# Só os arquivos que o pipeline já leu, para comparar com o mesmo pedaço do dia.
gabarito = final_status([json.loads(r.value) for r in spark.read.text(arquivos).collect()])
silver = {r.status: r.n for r in spark.sql(f"SELECT status, count(*) AS n FROM {STATUS} GROUP BY status").collect()}
print(f"{'status':<12}{'gabarito':>10}{'silver':>10}")
for st in sorted(set(gabarito) | set(silver)):
    print(f"{str(st):<12}{gabarito.get(st, 0):>10}{silver.get(st, 0):>10}")
conferir("gabarito", silver == {k: v for k, v in gabarito.items() if v},
         "A sua silver bate 100% com o gabarito.",
         "A sua silver ainda não bate com o gabarito.")

# COMMAND ----------

print("Resumo:")
for ex, ok in resultados.items():
    print(f"  {'✅' if ok else '❌'} {'Exercício ' + str(ex) if ex != 'gabarito' else 'Gabarito'}")
pendentes = [ex for ex, ok in resultados.items() if not ok]
assert not pendentes, f"Ainda falta: {pendentes}. Rode o bloco de cada um para ver o que está errado."
print("✅ Tudo certo: o pipeline entrega o status atual de cada guia, limpo e conferido.")
