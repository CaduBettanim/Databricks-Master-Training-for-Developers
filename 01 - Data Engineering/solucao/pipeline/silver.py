from pyspark import pipelines as dp
from pyspark.sql import functions as F

# Colunas que a silver leva da bronze. Exercício 3: canal entra aqui.
COLUNAS = [
    "event_id", "autorizacao_id", "beneficiario_id", "prestador_id", "procedimento", "status", "event_ts", "canal",
]


def eventos():
    """Eventos da bronze com as colunas e os tipos da silver. A silver e a quarentena leem daqui."""
    return (
        spark.readStream.table("bronze_autorizacao_eventos")
        .select(*COLUNAS)
        # Exercício 4: converte o event_ts, seja ISO, seja dd/MM/yyyy HH:mm:ss. O que não converter vira NULL.
        .withColumn(
            "event_ts",
            F.coalesce(F.try_to_timestamp("event_ts"), F.try_to_timestamp("event_ts", F.lit("dd/MM/yyyy HH:mm:ss"))),
        )
    )


# Exercício 2: sem autorizacao_id, o evento não tem dono: não há o que corrigir. Descarte.
DESCARTE = {"autorizacao_id_presente": "autorizacao_id IS NOT NULL"}
# Exercício 2: o que quebra uma destas regras sai da silver e vai para a quarentena, com o motivo.
QUARENTENA = {
    "status_no_dominio": "status IN ('solicitada', 'em_analise', 'aprovada', 'negada')",
    # Exercício 5: um event_ts no futuro venceria o AUTO CDC.
    "event_ts_no_passado": "event_ts <= current_timestamp()",
}


@dp.table(comment="Só os eventos válidos, um por mudança de status. Pode repetir eventos (duplicatas do modo caos).")
@dp.expect_all_or_drop({**DESCARTE, **QUARENTENA})
def silver_autorizacao_eventos():
    return eventos()


@dp.table(comment="Eventos com autorizacao_id que quebram alguma regra de QUARENTENA. Ficam aqui para o negócio analisar.")
@dp.expect_all_or_drop(DESCARTE)
def silver_autorizacao_eventos_quarentena():
    # Uma regra que dá NULL também conta como quebrada, como na expectation.
    motivos = [F.when(~F.coalesce(F.expr(regra), F.lit(False)), F.lit(nome)) for nome, regra in QUARENTENA.items()]
    return eventos().withColumn("motivos", F.array_compact(F.array(*motivos))).where(F.size("motivos") > 0)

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


# Exercício 1: uma linha por autorização, com o status atual (AUTO CDC, SCD1).
# O CDF fica ligado: as trilhas seguintes (ex.: synced table no Lakebase) leem as mudanças desta tabela.
dp.create_streaming_table(
    name="silver_autorizacao_status",
    comment="Status atual de cada autorização.",
    table_properties={"delta.enableChangeDataFeed": "true"},
)
dp.create_auto_cdc_flow(
    target="silver_autorizacao_status",
    source="silver_autorizacao_eventos",
    keys=["autorizacao_id"],
    # Exercício 6: primeiro a fase da máquina de status, depois o event_ts. Um em_analise que chega
    # depois de aprovada/negada (fase 3) nunca vence, mesmo com event_ts maior.
    sequence_by=F.struct(
        F.expr("CASE status WHEN 'solicitada' THEN 1 WHEN 'em_analise' THEN 2 ELSE 3 END").alias("fase"),
        F.col("event_ts"),
    ),
    stored_as_scd_type=1,
)

# --- Equivalente em Structured Streaming ---
# O AUTO CDC faz por você o MERGE de cada micro-batch: deduplica, ignora eventos que chegam
# atrasados com sequência menor que a já gravada e atualiza o status da autorização.
#
# def upsert(df, batch_id):
#     ultimo = (df.withColumn("n", F.row_number().over(
#                   Window.partitionBy("autorizacao_id").orderBy(F.col("fase").desc(), F.col("event_ts").desc())))
#               .where("n = 1").drop("n"))
#     (DeltaTable.forName(df.sparkSession, "academydb.<aluno>.silver_autorizacao_status").alias("t")
#         .merge(ultimo.alias("s"), "t.autorizacao_id = s.autorizacao_id")
#         .whenMatchedUpdateAll(condition="(s.fase, s.event_ts) > (t.fase, t.event_ts)")
#         .whenNotMatchedInsertAll()
#         .execute())
#
# (eventos_validos.writeStream
#     .foreachBatch(upsert)
#     .option("checkpointLocation", "/Volumes/academydb/<aluno>/checkpoints/silver")
#     .trigger(availableNow=True)
#     .start())
