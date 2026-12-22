"""Terreno quebrado com talão, tardoz inclinado e berma: cálculo próprio × relatórios do GEO5 Gravity Wall guardados em
ref_quebrado.json (seção e terreno lidos do próprio relatório). Falha se o cálculo ficar mais de 2,5 % contra a segurança."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from muro import calculo, caso  # noqa: E402

LIMITE = 2.5         # %
# o GEO5 soma ao braço da sobrecarga a cota em que o plano da cunha sai no terreno rebaixado; aqui fica o braço real (GEO5.md)
CONHECIDOS = {"talao longo, desce, com q": "FS_o"}

ruim = 0
for nome, x in json.loads((Path(__file__).parent / "ref_quebrado.json").read_text(encoding="utf-8")).items():
    r, g = calculo.calcular(caso.normalizar(x["caso"])), x["geo5"]
    linha, mal = [], False
    for k in ("FS_o", "FS_s"):
        if not r[k] or math.isinf(r[k]):
            continue
        d = 100 * (r[k] / g[k] - 1)
        linha.append(f"{k} {r[k]:.2f} / {g[k]:.2f} ({d:+.1f} %)")
        mal |= r[k] - g[k] > 0.011 and d > LIMITE and CONHECIDOS.get(nome) != k
    f = {q["nome"]: q for q in r["forcas"]}
    for n in ("Weight - earth wedge", "Active pressure"):
        if n in g["forcas"] or n in f:
            a, b = f.get(n, {"Fx": 0, "Fz": 0}), g["forcas"].get(n, [0, 0])
            linha.append(f"{'cunha' if 'wedge' in n else 'empuxo'} {a['Fx']:.2f}; {a['Fz']:.2f} / {b[0]:.2f}; {b[1]:.2f}")
    ruim += mal
    print("RUIM " if mal else "ok   ", f"{nome:34s}", " | ".join(linha))
print("casos contra a segurança:", ruim)
sys.exit(bool(ruim))
