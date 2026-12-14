"""Teste local do gerador: python3 "00 - Setup and teardown/data/src/test_generator.py" """

import json
import re

from generator import (ANOS_FUTURO, EXPECTED, N_AUTORIZACOES, N_BATCHES, STATUS_FINAIS, STATUS_INVALIDO,
                       batches, br_format_ids, final_status, future_events, generate_events, invalid_events,
                       is_valid, regression_events)

events = generate_events()
lotes = batches(events)
rows = [e for b in lotes for e in b]
BR = re.compile(r"^\d\d/\d\d/\d{4} \d\d:\d\d:\d\d$")

# Determinismo: mesmo seed -> mesmos bytes, inclusive caos e defeitos.
assert json.dumps(events) == json.dumps(generate_events())
assert json.dumps(lotes) == json.dumps(batches(generate_events()))

# Contagens fixadas em EXPECTED.
assert len(events) == EXPECTED["eventos"]
assert final_status(events) == EXPECTED["status_final"]
assert sum(EXPECTED["status_final"].values()) == N_AUTORIZACOES
assert len(lotes) == N_BATCHES + 1 and all(lotes)  # lote 0 + 42 ao vivo
assert len(rows) == EXPECTED["linhas"]
assert sum("canal" in e for e in events) == EXPECTED["com_canal"]

# Máquina de status: timestamps estritamente crescentes por autorização.
order = ["solicitada", "em_analise", "aprovada", "negada"]
by_auth = {}
for e in events:
    by_auth.setdefault(e["autorizacao_id"], []).append(e)
for evs in by_auth.values():
    evs.sort(key=lambda e: e["event_id"])
    assert [e["status"] for e in evs] == order[:len(evs)] or [e["status"] for e in evs] == order[:2] + ["negada"]
    assert all(a["event_ts"] < b["event_ts"] for a, b in zip(evs, evs[1:]))
    # O canal é da autorização: ou todos os eventos têm (o mesmo), ou nenhum.
    assert len({e.get("canal") for e in evs}) == 1

# Defeitos: contagens e, para cada um, que ele estraga o status se não for tratado.
inv, fut, reg, br = invalid_events(events), future_events(events), regression_events(events), br_format_ids(events)
d = EXPECTED["defeitos"]
assert sum(e["autorizacao_id"] is None for e in inv) == d["autorizacao_nula"]
assert sum(e["status"] == STATUS_INVALIDO for e in inv) == d["status_fora_do_dominio"]
assert (len(fut), len(reg), len(br)) == (d["ts_futuro"], d["regressao_status"], d["ts_formato_br"])
assert not any(map(is_valid, inv)) and all(map(is_valid, events)) and all(map(is_valid, fut + reg))
ultimo = {a: max(v["event_ts"] for v in evs) for a, evs in by_auth.items()}
for e in inv:
    if e["status"] == STATUS_INVALIDO:
        assert e["event_ts"] > ultimo[e["autorizacao_id"]]
por_id = {e["event_id"]: e for e in events}
for e in fut:
    orig = por_id[e["event_id"].removesuffix("-fut")]
    assert e["event_ts"][4:] == orig["event_ts"][4:] and int(e["event_ts"][:4]) == int(orig["event_ts"][:4]) + ANOS_FUTURO
    assert e["status"] != by_auth[e["autorizacao_id"]][-1]["status"]  # venceria com outro status
for e in reg:
    evs = by_auth[e["autorizacao_id"]]
    assert evs[-1]["status"] in STATUS_FINAIS and e["status"] == "em_analise" and e["event_ts"] > ultimo[e["autorizacao_id"]]

# Nos lotes: nenhum campo interno vaza; o formato BR aparece só nos eventos sorteados.
assert not any("_chegada" in e for e in rows)
assert {e["event_id"] for e in rows if BR.match(e["event_ts"])} == br

# Lote 0 (backlog): todos os tipos de defeito presentes, para os exercícios funcionarem no 1º run.
l0 = lotes[0]
ids_fut, ids_reg = {e["event_id"] for e in fut}, {e["event_id"] for e in reg}
assert any(e["autorizacao_id"] is None for e in l0)
assert any(e["status"] == STATUS_INVALIDO for e in l0)
assert any(e["event_id"] in ids_fut for e in l0)
assert any(e["event_id"] in ids_reg for e in l0)
assert any(BR.match(e["event_ts"]) for e in l0)
assert any("canal" in e for e in l0) and any("canal" not in e for e in l0)

# Caos: mais linhas, os mesmos eventos distintos, e o status "certo" igual ao dos eventos limpos.
assert {e["event_id"] for e in rows} == {e["event_id"] for e in events + inv + fut + reg}
assert final_status(rows) == EXPECTED["status_final"]

print("ok")
