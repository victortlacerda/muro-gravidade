"""Geometria do modelo do PLAXIS para as 14 formas de muro, os terrenos, a água e a frente, sem o PLAXIS:
os blocos cobrem todo o solo sem se sobrepor e todo contato do muro abaixo do terreno tem interface."""
import copy
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from shapely.geometry import Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from muro import caso as C, formas, terrenos  # noqa: E402
from muro.plaxis import modelo as M, opcoes as O  # noqa: E402

BASE = json.loads((RAIZ / "exemplos" / "muro_exemplo.json").read_text(encoding="utf-8"))
T = {"d": 2.0, "s": 3.0, "x1": 1.0, "x2": 2.0, "x3": 1.0, "x4": 2.0, "z1": 1.0, "z2": 0.6}


def caso(geo, ter, **k):
    e = copy.deepcopy(BASE)
    e.update(geometria=geo, terreno=ter, **k)
    for cm in e["camadas"]:
        cm.setdefault("Rinter", 0.67)
    c = C.normalizar(e)
    return c, O.normalizar(e, c)


def conferir(rot, geo, ter, **k):
    c, o = caso(geo, ter, **k)
    m = M.montar(c, o, None)
    ps = [Polygon(r["pts"]) for r in m["regioes"]]
    muro = Polygon(m["muro"])
    assert all(p.is_valid for p in ps + [muro]), f"{rot}: polígono inválido"
    tudo = unary_union(ps + [muro])
    soma = sum(p.area for p in ps) + muro.area
    xmin, ymin, xmax, _ = m["contorno"]
    # área esperada: retângulos e trapézios sob a frente, o muro e o terreno
    s = C.seccao(c["geometria"])
    esp = Polygon([(xmin, ymin), (xmin, m["yf"]), (m["xf"], m["yf"])] + [(x, -z) for x, z in s["face"][::-1] if -z > m["yf"] + 1e-9]
                  + [(x, -z) for x, z in s["tardoz"] if z < c["terreno"]["h"] - 1e-9 or z == 0] + m["terreno"] + [(xmax, ymin)]).buffer(0).union(muro)
    assert abs(soma - esp.area) < 2e-3 * esp.area ** 0.5, f"{rot}: áreas {soma:.4f} e {esp.area:.4f}"
    assert abs(tudo.area - soma) < 1e-2, f"{rot}: blocos sobrepostos"
    L = {q: sum(math.dist(k["a"], k["b"]) for k in m["contatos"] if k["onde"] == q) for q in ("base", "tardoz", "frente")}
    tz = [p for p in s["tardoz"]]
    Lt = sum(math.dist(a, b) for a, b in zip(tz, tz[1:]))
    if not c["terreno"]["h"]:
        assert abs(L["tardoz"] - Lt) < 0.01, f"{rot}: interface do tardoz {L['tardoz']:.3f} de {Lt:.3f}"
    assert abs(L["base"] - s["L"]) < 0.01, f"{rot}: interface da base {L['base']:.3f} de {s['L']:.3f}"
    assert (L["frente"] > 0) == m["frente_real"], f"{rot}: interface da frente"
    # carga ou interface fora dos lados da malha é ignorada pelo PLAXIS sem aviso
    lados = {frozenset(l) for r in m["regioes"] for l in zip(r["pts"], r["pts"][1:] + r["pts"][:1])}
    for nome, tr in (("sobrecarga", m["trechos_q"]), ("carga na frente", m["trechos_frente"]), ("interface", [(k["a"], k["b"]) for k in m["contatos"]])):
        assert all(frozenset(t) in lados for t in tr), f"{rot}: {nome} fora dos lados dos blocos"
    assert abs(sum(b[0] - a[0] for a, b in m["trechos_q"]) - (m["terreno"][-1][0] - m["terreno"][0][0])) < 0.01, f"{rot}: sobrecarga não cobre o terreno"
    if m["q_frente"] > 0:
        assert abs(sum(b[0] - a[0] for a, b in m["trechos_frente"]) - (m["x_frente"][1] - xmin)) < 0.01, f"{rot}: carga da frente incompleta"
    return m


if __name__ == "__main__":
    n = 0
    plano = {"forma": 0, "h": 0}
    for f in formas.FORMAS:
        conferir(f"forma {f + 1}", {"forma": f, **formas.demo(f)}, plano)
        conferir(f"forma {f + 1} com frente", {"forma": f, **formas.demo(f)}, {"forma": 2, "h": 0.2, "d": 2, "s": 3},
                 ff={"tipo": "at rest", "h": 0.4, "f": 0, "solo": "Aterro"})
        n += 2
    for t, (nome, campos) in terrenos.FORMAS.items():
        ter = {"forma": t, "h": 0, **{k: T[k] for k in campos if k in T}}
        if t == "geral":
            ter["pontos"] = "0 0; 1 0; 3 -1.5; 5 -1.5"
        m = conferir(f"terreno {t}", BASE["geometria"], ter)
        assert bool(m["apoios"]) == (t in (8, 9)), f"terreno {t}: apoio do degrau"
        n += 1
    for h1, h2 in ((2, None), (1, 3), (3.5, 3.6), (6, 7)):
        m = conferir(f"água {h1} {h2}", BASE["geometria"], plano, h1=h1, h2=h2)
        n += 1
        print("água", h1, h2, m["na_inicial"], m["na_final"], [i for i, *_ in M.fases(m)])
    print(f"OK: {n} casos")
