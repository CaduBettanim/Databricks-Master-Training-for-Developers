from pyspark import pipelines as dp
from pyspark.sql import functions as F


@dp.materialized_view(comment="KPIs por procedimento e prestador: volume, taxa de negativa e tempo médio de aprovação.")
def gold_kpi_autorizacoes():
    # Exercício 7: o status vem da silver_autorizacao_status, a fonte única do status atual. Recalcular
    # o status a partir dos eventos repetiria (errado) o trabalho do AUTO CDC.
    status = spark.read.table("silver_autorizacao_status").select(
        "autorizacao_id", "procedimento", "prestador_id", "status"
    )
    # Dos eventos, só os timestamps de cada status. min e max não mudam com eventos repetidos.
    tempos = (
        spark.read.table("silver_autorizacao_eventos")
        .groupBy("autorizacao_id")
        .agg(
            F.min(F.when(F.col("status") == "solicitada", F.col("event_ts"))).alias("solicitada_em"),
            F.max(F.when(F.col("status") == "aprovada", F.col("event_ts"))).alias("aprovada_em"),
        )
    )
    por_autorizacao = status.join(tempos, "autorizacao_id", "left")
    return por_autorizacao.groupBy("procedimento", "prestador_id").agg(
        F.count("*").alias("autorizacoes"),
        F.sum((F.col("status") == "aprovada").cast("int")).alias("aprovadas"),
        F.sum((F.col("status") == "negada").cast("int")).alias("negadas"),
        F.round(F.avg((F.col("status") == "negada").cast("int")), 4).alias("taxa_negativa"),
        F.round(
            F.avg((F.unix_timestamp("aprovada_em") - F.unix_timestamp("solicitada_em")) / 3600), 1
        ).alias("tempo_medio_aprovacao_horas"),
    )

# --- Equivalente em Structured Streaming ---
# Não há um equivalente direto: um agregado sobre a base inteira, refeito a cada lote, é um
# job batch. Na mão, você recalcula e sobrescreve a tabela a cada execução:
#
# kpis.write.mode("overwrite").saveAsTable("academydb.<aluno>.gold_kpi_autorizacoes")
#
# A materialized view faz isso por você e, quando consegue, atualiza só o que mudou.
