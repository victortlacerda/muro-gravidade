"""Formas de terreno do quadro Terrain do GEO5, na ordem das figuras. Mesmos campos e mesmos nomes do GEO5.

h: profundidade do terreno abaixo do topo do muro. Os pontos saem relativos ao encontro do terreno com o tardoz:
x para o terrapleno e z para baixo (subida negativa). Dois pontos com o mesmo x formam um degrau vertical."""
from __future__ import annotations

FORMAS = {
    0: ("Plano (β = 0)", ()),
    1: ("Inclinado sem fim", ("s",)),
    2: ("Inclinado e depois plano", ("d", "s")),
    3: ("Descendo e depois plano", ("d", "s")),
    4: ("Plano, talude subindo e plano", ("x1", "x2", "z1")),
    5: ("Plano, talude subindo, plano, talude descendo e plano", ("x1", "x2", "x3", "x4", "z1", "z2")),
    6: ("Dois taludes subindo com berma", ("x1", "x2", "x3", "x4", "z1", "z2")),
    7: ("Plano, talude descendo e plano", ("x1", "x2", "z1")),
    8: ("Plano com outra parede atrás (degrau)", ("x1", "z1")),
    9: ("Talude subindo, plano e outra parede atrás (degrau)", ("x1", "x2", "x3", "z1", "z2")),
    "geral": ("Terreno por pontos", ("pontos",)),
}
ROTULOS = {"h": "profundidade do terreno abaixo do topo do muro", "s": "inclinação 1:s (1 na vertical para s na horizontal)",
           "d": "comprimento do talude na horizontal", "x1": "1º trecho horizontal", "x2": "comprimento do 1º talude",
           "x3": "2º trecho horizontal", "x4": "comprimento do 2º talude", "z1": "desnível do 1º talude ou degrau", "z2": "desnível do 2º talude ou degrau"}


def rel(t):
    """Pontos relativos; o último trecho continua sem fim."""
    f = t["forma"]
    g = lambda k: t[k]  # noqa: E731
    if f == 0:
        p = [(0, 0), (1, 0)]
    elif f == 1:
        p = [(0, 0), (g("s"), -1)]
    elif f in (2, 3):
        v = g("d") / g("s") * (-1 if f == 2 else 1)
        p = [(0, 0), (g("d"), v), (g("d") + 1, v)]
    elif f in (4, 7):
        z, a, b = g("z1") * (-1 if f == 4 else 1), g("x1"), g("x1") + g("x2")
        p = [(0, 0), (a, 0), (b, z), (b + 1, z)]
    elif f in (5, 6):
        x = [g("x1")]
        for k in ("x2", "x3", "x4"):
            x.append(x[-1] + g(k))
        z2 = -g("z1") + g("z2") * (1 if f == 5 else -1)
        p = [(0, 0), (x[0], 0), (x[1], -g("z1")), (x[2], -g("z1")), (x[3], z2), (x[3] + 1, z2)]
    elif f == 8:
        p = [(0, 0), (g("x1"), 0), (g("x1"), g("z1")), (g("x1") + 1, g("z1"))]
    elif f == 9:
        a, b, c = g("x1"), g("x1") + g("x2"), g("x1") + g("x2") + g("x3")
        p = [(0, 0), (a, 0), (b, -g("z1")), (c, -g("z1")), (c, g("z2") - g("z1")), (c + 1, g("z2") - g("z1"))]
    else:
        p = [tuple(q) for q in t["pontos"]]
        p = p + [(p[-1][0] + 1, p[-1][1])]
    out = [(float(p[0][0]), float(p[0][1]))]
    for q in p[1:]:
        if (q[0] - out[-1][0]) ** 2 + (q[1] - out[-1][1]) ** 2 > 1e-14:
            out.append((float(q[0]), float(q[1])))
    return out


def descricao(c):
    t = c["terreno"]
    f = lambda v: f"{v:.2f}".replace(".", ",").replace("-", "−")  # noqa: E731
    nome, campos = FORMAS[t["forma"]]
    if t["forma"] == "geral":
        val = "; ".join(f"({f(x)}; {f(z)})" for x, z in t["pontos"])
    else:
        val = ", ".join(f"1:s = 1:{f(t[k])}" if k == "s" else f"{k} = {f(t[k])} m" for k in campos)
    n = "por pontos" if t["forma"] == "geral" else f"figura {t['forma'] + 1}"
    return f"{nome[0].lower()}{nome[1:]} ({n}{', ' + val if val else ''})" + (f", {f(t['h'])} m abaixo do topo do muro" if t["h"] else "")


def cotas(t, pts):
    """Cotas editáveis do terreno, no mesmo formato de formas.cotas (th: horizontal acima do terreno; tv: vertical)."""
    f = t["forma"]
    if f in (0, "geral"):
        return []
    p, out = pts, []

    def h(k, a, b):
        out.append({"campo": k, "tipo": "th", "a": a, "b": b})

    def v(k, a, b):
        out.append({"campo": k, "tipo": "tv", "a": a, "b": b})
    if f in (1, 2, 3):
        if f != 1:
            h("d", p[0], p[1])
        return out + [{"campo": "s", "tipo": "i", "a": p[0], "b": p[1]}]
    # pontos sem os trechos de comprimento zero: refaz pelas medidas
    x = p[0][0]
    z = p[0][1]
    sub = 1 if f in (7, 8) else -1
    q = [(x, z)]
    for k in ("x1", "x2", "x3", "x4"):
        if k in t:
            q.append((q[-1][0] + t[k], 0.0))
    zs = [z, z] + ([z + sub * t["z1"]] * 2 if f != 8 else [])
    if f in (5, 6):
        zs.append(z - t["z1"] + t["z2"] * (1 if f == 5 else -1))
    q = [(a[0], b) for a, b in zip(q, zs)]
    for i, k in enumerate(k for k in ("x1", "x2", "x3", "x4") if k in t):
        if t[k] > 0:
            h(k, q[i], q[i + 1])
    if f == 8:
        v("z1", q[1], (q[1][0], z + t["z1"]))
    else:
        v("z1", q[1], q[2])
    if f in (5, 6):
        v("z2", q[3], q[4])
    if f == 9:
        v("z2", q[3], (q[3][0], q[3][1] + t["z2"]))
    return out
