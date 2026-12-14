"""Colas de cada exercício (o mesmo texto que vai no guia), aplicadas sobre o código de partida."""

E1_DE = '''@dp.table(
    comment="Status atual de cada autorização.",
    table_properties={"delta.enableChangeDataFeed": "true"},
)
def silver_autorizacao_status():
    return spark.readStream.table("silver_autorizacao_eventos")
'''
E1_PARA = '''dp.create_streaming_table(
    name="silver_autorizacao_status",
    comment="Status atual de cada autorização.",
    table_properties={"delta.enableChangeDataFeed": "true"},
)
dp.create_auto_cdc_flow(
    target="silver_autorizacao_status",
    source="silver_autorizacao_eventos",
    keys=["autorizacao_id"],
    sequence_by="event_ts",
    stored_as_scd_type=1,
)
'''

E2_DE = '''@dp.table(comment="Eventos de autorização, um por mudança de status. Pode repetir eventos (duplicatas do modo caos).")
def silver_autorizacao_eventos():
    return eventos()
'''
E2_PARA = '''# Sem autorizacao_id, o evento não tem dono: não há o que corrigir. Descarte.
DESCARTE = {"autorizacao_id_presente": "autorizacao_id IS NOT NULL"}
# O que quebra uma destas regras sai da silver e vai para a quarentena, com o motivo.
QUARENTENA = {
    "status_no_dominio": "status IN ('solicitada', 'em_analise', 'aprovada', 'negada')",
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
'''

E3_BRONZE_DE = '''        .schema(
            "event_id STRING, autorizacao_id STRING, beneficiario_id STRING, prestador_id STRING, "
            "procedimento STRING, status STRING, event_ts TIMESTAMP"
        )'''
E3_BRONZE_PARA = '''        .option("rescuedDataColumn", "_rescued_data")
        .schema(
            "event_id STRING, autorizacao_id STRING, beneficiario_id STRING, prestador_id STRING, "
            "procedimento STRING, status STRING, event_ts TIMESTAMP, canal STRING"
        )'''
E3_SILVER_DE = '''COLUNAS = ["event_id", "autorizacao_id", "beneficiario_id", "prestador_id", "procedimento", "status", "event_ts"]'''
E3_SILVER_PARA = '''COLUNAS = ["event_id", "autorizacao_id", "beneficiario_id", "prestador_id", "procedimento", "status", "event_ts", "canal"]'''

E4_BRONZE_DE = '''"procedimento STRING, status STRING, event_ts TIMESTAMP, canal STRING"'''
E4_BRONZE_PARA = '''"procedimento STRING, status STRING, event_ts STRING, canal STRING"'''
E4_SILVER_DE = '''    return spark.readStream.table("bronze_autorizacao_eventos").select(*COLUNAS)
'''
E4_SILVER_PARA = '''    return (
        spark.readStream.table("bronze_autorizacao_eventos")
        .select(*COLUNAS)
        # O event_ts chega como texto, em ISO ou em dd/MM/yyyy HH:mm:ss. O que não converter vira NULL.
        .withColumn(
            "event_ts",
            F.coalesce(F.try_to_timestamp("event_ts"), F.try_to_timestamp("event_ts", F.lit("dd/MM/yyyy HH:mm:ss"))),
        )
    )
'''

E5_DE = '''    "status_no_dominio": "status IN ('solicitada', 'em_analise', 'aprovada', 'negada')",
}'''
E5_PARA = '''    "status_no_dominio": "status IN ('solicitada', 'em_analise', 'aprovada', 'negada')",
    "event_ts_no_passado": "event_ts <= current_timestamp()",
}'''

E6_DE = '''    sequence_by="event_ts",'''
E6_PARA = '''    sequence_by=F.struct(
        F.expr("CASE status WHEN 'solicitada' THEN 1 WHEN 'em_analise' THEN 2 ELSE 3 END").alias("fase"),
        F.col("event_ts"),
    ),'''

E7_INICIO = '''    # TODO (exercício 7): o status aqui é recalculado a partir dos eventos.'''
E7_FIM = '''    return por_autorizacao.groupBy("procedimento", "prestador_id").agg('''
E7_PARA = '''    # O status vem da silver_autorizacao_status, a fonte única do status atual.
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
'''


def troca(path, de, para):
    s = open(path).read()
    assert s.count(de) == 1, (path, de[:60])
    open(path, "w").write(s.replace(de, para))


def aplicar(n, raiz):
    p = f"{raiz}/src/pipeline"
    if n == 1:
        troca(f"{p}/silver.py", E1_DE, E1_PARA)
    elif n == 2:
        troca(f"{p}/silver.py", E2_DE, E2_PARA)
    elif n == 3:
        troca(f"{p}/bronze.py", E3_BRONZE_DE, E3_BRONZE_PARA)
        troca(f"{p}/silver.py", E3_SILVER_DE, E3_SILVER_PARA)
    elif n == 4:
        troca(f"{p}/bronze.py", E4_BRONZE_DE, E4_BRONZE_PARA)
        troca(f"{p}/silver.py", E4_SILVER_DE, E4_SILVER_PARA)
    elif n == 5:
        troca(f"{p}/silver.py", E5_DE, E5_PARA)
    elif n == 6:
        troca(f"{p}/silver.py", E6_DE, E6_PARA)
    elif n == 7:
        s = open(f"{p}/gold.py").read()
        i, j = s.index(E7_INICIO), s.index(E7_FIM)
        open(f"{p}/gold.py", "w").write(s[:i] + E7_PARA + s[j:])


if __name__ == "__main__":
    import sys
    aplicar(int(sys.argv[1]), sys.argv[2])
    print("aplicado", sys.argv[1])
