import base64, json, re, sys, urllib.parse
d = json.load(open(sys.argv[1]))
html = d["views"][0]["content"]
m = re.search(r"__DATABRICKS_NOTEBOOK_MODEL = '([^']+)'", html)
model = json.loads(urllib.parse.unquote(base64.b64decode(m.group(1)).decode()))

def flat(x):
    if isinstance(x, str): return x
    if isinstance(x, dict): return flat(x.get("data", ""))
    if isinstance(x, list): return "\n".join(flat(i) for i in x)
    return str(x)

keys = ("✅", "❌", "Schema:", "status ", "gabarito", "silver_autorizacao", "Eventos com canal", "No futuro", "Campos nos", "Colunas na", "aprovada ", "negada ", "em_analise ", "solicitada ", "Exerc", "Gabarito")
for c in model["commands"]:
    r = c.get("results") or {}
    if r.get("type") == "table" and sys.argv[2:] == ["-t"]:
        print("    TABLE rows:", len(r.get("data", [])))
    items = r.get("data") if r.get("type") == "listResults" else [r]
    txt = "\n".join(flat(i.get("data")) for i in (items or []) if isinstance(i, dict) and i.get("type") in ("text", "ansi"))
    for line in txt.splitlines():
        if any(k in line for k in keys):
            print("   ", line[:230])
    es = c.get("errorSummary") or c.get("error")
    if es:
        print("    ERRO:", re.sub(r"<[^>]+>|\x1b\[[0-9;]*m", "", str(es))[:400])
