"""Gerador de eventos de autorização da Vida+ Saúde (dados sintéticos).

Função pura, só stdlib: mesmo seed -> mesmos eventos, na mesma ordem.
Cada autorização percorre solicitada -> em_analise -> aprovada | negada,
com timestamps estritamente crescentes. Parte delas ainda está em aberto
na data de referência (para no meio da máquina de status).

Lotes: os eventos (mais os defeituosos) são ordenados por event_ts. Os primeiros
HIST_FRACTION viram o lote 0 (backlog histórico, chega de uma vez na abertura) e o
resto é fatiado em N_BATCHES lotes ao vivo, que simulam chegada contínua ao longo do
dia. Sempre em modo caos: reenvia duplicatas e atrasa eventos para o lote seguinte
(chegam fora de ordem), sem mudar o status final.

Defeitos (cada um é o alvo de um exercício do notebook de investigação da trilha 01).
Todos aparecem no lote 0, para os exercícios funcionarem desde o primeiro run:

- autorizacao_nula: evento extra sem autorizacao_id.
- status_fora_do_dominio: evento extra com status "cancelada", 1 min depois do último
  válido. Sem o expect_or_drop na silver, ele venceria o AUTO CDC.
- ts_futuro: evento extra, cópia de um evento intermediário com o ano trocado
  (+ANOS_FUTURO). Venceria o AUTO CDC e "reabriria" a autorização.
- regressao_status: evento extra em_analise alguns minutos depois de um status final
  (aprovada/negada). É uma transição impossível: venceria o AUTO CDC por event_ts.
- ts_formato_br: evento legítimo cujo event_ts vem como "dd/MM/yyyy HH:mm:ss". Com o
  schema TIMESTAMP na bronze, vira NULL. O tratamento certo é converter, não descartar.
- canal (schema drift): a partir de DRIFT_DESDE, parte das autorizações vem com o campo
  novo "canal". Com o schema fixo da bronze, o campo some sem erro.

final_status() devolve o status atual "certo": descarta os defeituosos e converte o
formato BR. É o que a silver tem que mostrar depois de todos os exercícios.
"""

import random
from datetime import datetime, timedelta

SEED = 42
REFERENCE_DATE = datetime(2026, 1, 5)
N_BENEFICIARIOS = 500
N_PRESTADORES = 100
N_AUTORIZACOES = 2000
N_BATCHES = 42
HIST_FRACTION = 0.40
CHAOS_DUP_RATE = 0.10
CHAOS_LATE_RATE = 0.05
INVALID_RATE = 0.02
TS_FUTURO_RATE = 0.005
REGRESSAO_RATE = 0.01
TS_FORMATO_BR_RATE = 0.01
DRIFT_DESDE = REFERENCE_DATE - timedelta(days=22)
DRIFT_RATE = 0.5
ANOS_FUTURO = 10
STATUS_INVALIDO = "cancelada"
STATUS_FINAIS = ("aprovada", "negada")
CANAIS = ["portal", "telefone", "app"]
FORMATO_BR = "%d/%m/%Y %H:%M:%S"

PROCEDIMENTOS = [
    "consulta_cardiologia", "ressonancia_magnetica", "tomografia", "endoscopia",
    "cirurgia_ortopedica", "ultrassom", "fisioterapia", "internacao",
]

# Contagens fixadas pelo teste (test_generator.py).
EXPECTED = {
    "eventos": 5414,
    "status_final": {"solicitada": 178, "em_analise": 230, "aprovada": 1349, "negada": 243},
    "defeitos": {
        "autorizacao_nula": 54,
        "status_fora_do_dominio": 54,
        "ts_futuro": 27,
        "regressao_status": 16,
        "ts_formato_br": 54,
    },
    "com_canal": 1908,
    "linhas": 6088,  # lote 0 + 42 lotes, com caos e defeitos
}


def _iso(ts):
    return ts.isoformat()


def generate_events(seed=SEED):
    """Todos os eventos legítimos, ordenados por (event_ts, event_id).

    O event_ts sai sempre em ISO aqui; o formato BR é aplicado em batches(), para
    que final_status() e os testes trabalhem com o valor real.
    """
    rng = random.Random(seed)
    drift = random.Random(seed + 10)
    events = []
    for i in range(1, N_AUTORIZACOES + 1):
        auth_id = f"AUT-{i:05d}"
        base = {
            "autorizacao_id": auth_id,
            "beneficiario_id": f"BEN-{rng.randint(1, N_BENEFICIARIOS):04d}",
            "prestador_id": f"PRE-{rng.randint(1, N_PRESTADORES):03d}",
            "procedimento": rng.choice(PROCEDIMENTOS),
        }
        r = rng.random()
        if r < 0.09:
            path = ["solicitada"]
        elif r < 0.19:
            path = ["solicitada", "em_analise"]
        elif r < 0.88:
            path = ["solicitada", "em_analise", "aprovada"]
        else:
            path = ["solicitada", "em_analise", "negada"]
        ts = REFERENCE_DATE - timedelta(days=30) + timedelta(minutes=rng.randint(0, 26 * 24 * 60))
        # Schema drift: autorizações abertas a partir de DRIFT_DESDE trazem o canal, às vezes.
        # Usa outro Random para não mexer na sequência do rng (e nas contagens de status).
        if ts >= DRIFT_DESDE and drift.random() < DRIFT_RATE:
            base["canal"] = drift.choice(CANAIS)
        for n, status in enumerate(path, 1):
            if n > 1:
                ts += timedelta(minutes=rng.randint(30, 48 * 60))
            events.append({**base, "event_id": f"{auth_id}-{n}", "status": status, "event_ts": _iso(ts)})
    events.sort(key=lambda e: (e["event_ts"], e["event_id"]))
    return events


def _por_autorizacao(events):
    by_auth = {}
    for e in events:
        by_auth.setdefault(e["autorizacao_id"], []).append(e)
    for evs in by_auth.values():
        evs.sort(key=lambda e: e["event_ts"])
    return by_auth


def _amostra(rng, ids, n, hist_ids):
    """n ids sorteados, garantindo pelo menos um terço do backlog histórico (lote 0)."""
    hist = [i for i in ids if i in hist_ids]
    vivo = [i for i in ids if i not in hist_ids]
    n_hist = min(len(hist), max(1, n // 3))
    escolha = rng.sample(hist, n_hist) + rng.sample(vivo, min(len(vivo), n - n_hist))
    return sorted(escolha)


def _hist_ids(events):
    """Autorizações cujo último evento cai no lote 0."""
    corte = events[int(len(events) * HIST_FRACTION) - 1]["event_ts"]
    by_auth = _por_autorizacao(events)
    return {a for a, evs in by_auth.items() if evs[-1]["event_ts"] <= corte}


def invalid_events(events, seed=SEED):
    """Eventos inválidos extras (INVALID_RATE dos eventos): metade sem id, metade com status fora do domínio."""
    by_auth = _por_autorizacao(events)
    rng = random.Random(seed + 2)
    alvo = _amostra(rng, sorted(by_auth), round(len(events) * INVALID_RATE), _hist_ids(events))
    out = []
    for n, auth_id in enumerate(alvo):
        last = by_auth[auth_id][-1]
        e = {**last, "event_id": last["event_id"] + "-inv"}
        if n % 2:
            e["status"] = STATUS_INVALIDO
            e["event_ts"] = _iso(datetime.fromisoformat(e["event_ts"]) + timedelta(minutes=1))
        else:
            e["autorizacao_id"] = None
        out.append(e)
    return out


def future_events(events, seed=SEED):
    """Cópias de um evento intermediário com o ano trocado: um ts no futuro que venceria o AUTO CDC."""
    by_auth = _por_autorizacao(events)
    com_meio = sorted(a for a, evs in by_auth.items() if len(evs) >= 2)
    rng = random.Random(seed + 3)
    alvo = _amostra(rng, com_meio, round(len(events) * TS_FUTURO_RATE), _hist_ids(events))
    out = []
    for auth_id in alvo:
        e = by_auth[auth_id][-2]
        ts = datetime.fromisoformat(e["event_ts"])
        # Chega junto do evento original (_chegada), não no fim por causa do ano trocado.
        out.append({**e, "event_id": e["event_id"] + "-fut", "_chegada": e["event_ts"],
                    "event_ts": _iso(ts.replace(year=ts.year + ANOS_FUTURO))})
    return out


def regression_events(events, seed=SEED):
    """em_analise depois de um status final: transição impossível que venceria o AUTO CDC por event_ts."""
    by_auth = _por_autorizacao(events)
    finais = sorted(a for a, evs in by_auth.items() if evs[-1]["status"] in STATUS_FINAIS)
    rng = random.Random(seed + 4)
    alvo = _amostra(rng, finais, round(len(finais) * REGRESSAO_RATE), _hist_ids(events))
    out = []
    for auth_id in alvo:
        last = by_auth[auth_id][-1]
        ts = datetime.fromisoformat(last["event_ts"]) + timedelta(minutes=rng.randint(5, 120))
        n = len(by_auth[auth_id]) + 1
        out.append({**last, "event_id": f"{auth_id}-{n}", "status": "em_analise", "event_ts": _iso(ts)})
    return out


def br_format_ids(events, seed=SEED):
    """event_ids de eventos legítimos que vão sair com o event_ts no formato BR."""
    rng = random.Random(seed + 5)
    hist = {e["event_id"] for e in events[: int(len(events) * HIST_FRACTION)]}
    ids = sorted(e["event_id"] for e in events)
    return set(_amostra(rng, ids, round(len(events) * TS_FORMATO_BR_RATE), hist))


def defect_events(events, seed=SEED):
    """Todos os eventos extras defeituosos (os que a silver tem que descartar)."""
    return invalid_events(events, seed) + future_events(events, seed) + regression_events(events, seed)


def is_valid(e):
    return e["autorizacao_id"] is not None and e["status"] in EXPECTED["status_final"]


def batches(events, seed=SEED):
    """Lote 0 (backlog) + N_BATCHES lotes ao vivo, com defeitos, duplicatas e atrasos (modo caos).

    Devolve N_BATCHES + 1 listas: a posição k é o arquivo lote_{k:03d}.json.
    """
    br = br_format_ids(events, seed)
    # Ordem de chegada: event_ts, ou _chegada quando o event_ts é mentiroso (ano trocado).
    todos = sorted(events + defect_events(events, seed),
                   key=lambda e: (e.get("_chegada", e["event_ts"]), e["event_id"]))
    corte = int(len(todos) * HIST_FRACTION)
    size = -(-(len(todos) - corte) // N_BATCHES)
    out = [todos[:corte]] + [todos[corte + k * size:corte + (k + 1) * size] for k in range(N_BATCHES)]
    rng = random.Random(seed + 1)
    caos = [[] for _ in out]
    ultimo = len(out) - 1
    for k, lote in enumerate(out):
        for e in lote:
            e = {k: v for k, v in e.items() if k != "_chegada"}
            if e["event_id"] in br:
                e = {**e, "event_ts": datetime.fromisoformat(e["event_ts"]).strftime(FORMATO_BR)}
            late = k < ultimo and rng.random() < CHAOS_LATE_RATE
            caos[k + 1 if late else k].append(e)
            if rng.random() < CHAOS_DUP_RATE:
                caos[min(k + 1, ultimo)].append(dict(e))
    for lote in caos:
        rng.shuffle(lote)
    return caos


def parse_ts(s):
    """Converte o event_ts como a silver corrigida deve converter: ISO ou formato BR."""
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return datetime.strptime(s, FORMATO_BR)


def final_status(rows):
    """Status atual "certo" por autorização, a partir de linhas como chegam nos lotes.

    Descarta inválidos, ts no futuro e regressões; converte o formato BR. Entre os
    restantes, o de maior event_ts vence (como o AUTO CDC na silver corrigida).
    """
    limite = REFERENCE_DATE + timedelta(days=365)
    by_auth = {}
    for e in rows:
        if not is_valid(e):
            continue
        ts = parse_ts(e["event_ts"])
        if ts > limite:
            continue
        by_auth.setdefault(e["autorizacao_id"], []).append((ts, e["status"]))
    counts = dict.fromkeys(EXPECTED["status_final"], 0)
    for evs in by_auth.values():
        evs.sort()
        # Regressão: depois de um status final, nada mais muda o status.
        status = None
        for _, s in evs:
            if status in STATUS_FINAIS:
                break
            status = s
        counts[status] += 1
    return counts
