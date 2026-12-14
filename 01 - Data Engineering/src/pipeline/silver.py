from pyspark import pipelines as dp
from pyspark.sql import functions as F

# Colunas que a silver leva da bronze.
COLUNAS = ["event_id", "autorizacao_id", "beneficiario_id", "prestador_id", "procedimento", "status", "event_ts"]


def eventos():
    """Eventos da bronze com as colunas e os tipos da silver. A silver (e, no exercício 2, a quarentena) lê daqui."""
    # TODO (exercício 4): converter o event_ts.
    return spark.readStream.table("bronze_autorizacao_eventos").select(*COLUNAS)


# TODO (exercício 2): a silver aceita qualquer evento, até sem autorizacao_id ou com status inexistente.
@dp.table(comment="Eventos de autorização, um por mudança de status. Pode repetir eventos (duplicatas do modo caos).")
def silver_autorizacao_eventos():
    return eventos()

# --- Equivalente em Structured Streaming ---
# Na mão, você filtra com um where e grava numa tabela Delta por conta própria (a expectation
# com drop vira esse filtro, e a quarentena, o filtro invertido):
#
# eventos_validos = (spark.readStream.table("academydb.<aluno>.bronze_autorizacao_eventos")
#     .where("autorizacao_id IS NOT NULL AND status IN ('solicitada', 'em_analise', 'aprovada', 'negada')"))
# (eventos_validos.writeStream
#     .option("checkpointLocation", "/Volumes/academydb/<aluno>/checkpoints/silver_eventos")
#     .trigger(availableNow=True)
#     .toTable("academydb.<aluno>.silver_autorizacao_eventos"))


# TODO (exercício 1): esta tabela deveria ter uma linha por autorização, com o status atual.
# Em append, ela recebe uma linha por evento, duplicatas incluídas.
# O CDF fica ligado: as trilhas seguintes (ex.: synced table no Lakebase) leem as mudanças desta tabela.
@dp.table(
    comment="Status atual de cada autorização.",
    table_properties={"delta.enableChangeDataFeed": "true"},
)
def silver_autorizacao_status():
    return spark.readStream.table("silver_autorizacao_eventos")

# --- Equivalente em Structured Streaming ---
# O AUTO CDC faz por você o MERGE de cada micro-batch: deduplica, ignora eventos que chegam
# atrasados com event_ts menor que o já gravado e atualiza o status da autorização.
#
# def upsert(df, batch_id):
#     ultimo = (df.withColumn("n", F.row_number().over(
#                   Window.partitionBy("autorizacao_id").orderBy(F.col("event_ts").desc())))
#               .where("n = 1").drop("n"))
#     (DeltaTable.forName(df.sparkSession, "academydb.<aluno>.silver_autorizacao_status").alias("t")
#         .merge(ultimo.alias("s"), "t.autorizacao_id = s.autorizacao_id")
#         .whenMatchedUpdateAll(condition="s.event_ts > t.event_ts")
#         .whenNotMatchedInsertAll()
#         .execute())
#
# (eventos_validos.writeStream
#     .foreachBatch(upsert)
#     .option("checkpointLocation", "/Volumes/academydb/<aluno>/checkpoints/silver")
#     .trigger(availableNow=True)
#     .start())
