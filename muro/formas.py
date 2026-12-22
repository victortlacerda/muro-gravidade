"""Formas de muro do quadro Geometry do GEO5 Gravity Wall.

Cada forma devolve duas poligonais no sistema do GEO5 (origem no topo do tardoz, x para o terrapleno, z para baixo):
tardoz, do topo até o bordo de trás da base, e face, do topo até o bordo da frente da base (ponto de giro).
"""
from __future__ import annotations

import math


def _r(s):
    return 1 / s if s else 0.0


def _fundo(xt, zt, s2, x, z, m):
    """Encontro do fundo da base (de (xt, zt) para trás, 1:s2) com a reta do tardoz que passa em (x, z) com dx/dz = m."""
    i = _r(s2)
    zf = (zt + i * (x - m * z - xt)) / (1 - i * m)
    return x + m * (zf - z), zf


def _montar(g):
    """Formas do quadro Geometry, pelos campos: s1 face da frente, s3 tardoz (abaixo de k8 ou de k2), k7/k8/k9 recorte do topo."""
    k1, k2, k3 = g["k1"], g["k2"], g["k3"]
    f = g["forma"]
    k7 = g.get("k7", 0.0)
    if f in (4, 5, 6):                          # recorte: k1 é a largura total, com k7 dentro dela
        topo, tardoz = k1 - k7, [(0.0, 0.0), (0.0, g["k8"]), (k7, g["k8"] + g["k9"]), (k7, k2)]
    elif f in (3, 7):                           # tardoz vertical até k8 e depois inclinado para a frente
        topo, tardoz = k1, [(0.0, 0.0), (0.0, g["k8"]), (-(k2 - g["k8"]) * _r(g["s3"]), k2)]
    elif f in (12, 13):                         # tardoz s4 até k8, degrau k7, depois inclinado para a frente
        x = g["k8"] * _r(g["s4"])
        topo, tardoz = k1, [(0.0, 0.0), (x, g["k8"]), (x + k7, g["k8"]), (x + k7 - (k2 - g["k8"]) * _r(g["s3"]), k2)]
    elif f == 8:
        topo, tardoz = k1, [(0.0, 0.0), (k2 * _r(g["s1"]), k2)]
    elif f == 11:
        topo, tardoz = k1, [(0.0, 0.0), (-k2 * _r(g["s3"]), k2)]
    else:
        topo, tardoz = k1, [(0.0, 0.0), (k2 * _r(g["s3"]) if f == 9 else 0.0, k2)]
    xf = -topo - (0.0 if f == 8 else k2 * _r(g["s1"]))
    k5 = g.get("k5", 0.0)
    face = [(-topo, 0.0), (xf, k2), (xf - k5, k2), (xf - k5, k2 + k3)]
    xt, zt = face[-1]
    if "k6" in g:                               # talão, com o lado de trás vertical
        x = tardoz[-1][0] + g["k6"]
        tardoz += [(x, k2), (x, zt + (x - xt) * _r(g["s2"]))]
    else:                                       # o lado de trás segue inclinado para a frente até o fundo
        tardoz.append(_fundo(xt, zt, g["s2"], *tardoz[-1], -_r(g["s3"])))
    return face, tardoz


def _trapezio(g):
    return [(-g["k1"], 0.0), (-g["k1"], g["k2"])], [(0.0, 0.0), (g["k4"] - g["k1"], g["k2"] + g["k3"])]


# id = posição da figura no quadro Geometry (0 a 13); 'geral' = forma por pontos
_K, _S = ("k1", "k2", "k3"), ("s1", "s2")
FORMAS = {
    0: ("Face da frente inclinada, sem base", _K + _S + ("s3",)),
    1: ("Face da frente inclinada, com ponta", _K + ("k5",) + _S + ("s3",)),
    2: ("Face da frente inclinada, base com ponta e talão", _K + ("k5", "k6") + _S),
    3: ("Inclinado para o terrapleno, sem base", _K + ("k8",) + _S + ("s3",)),
    4: ("Recorte no topo do tardoz, sem base", _K + ("k7", "k8", "k9") + _S + ("s3",)),
    5: ("Recorte no topo do tardoz, com ponta", _K + ("k5", "k7", "k8", "k9") + _S + ("s3",)),
    6: ("Recorte no topo do tardoz, base com ponta e talão", _K + ("k5", "k6", "k7", "k8", "k9") + _S),
    7: ("Inclinado para o terrapleno, com ponta", _K + ("k5", "k8") + _S + ("s3",)),
    8: ("Face da frente vertical e tardoz inclinado, base com ponta e talão", _K + ("k5", "k6") + _S),
    9: ("Fuste inclinado dos dois lados, base com ponta e talão", _K + ("k5", "k6") + _S + ("s3",)),
    10: ("Trapézio com face vertical e fundo inclinado", _K + ("k4",)),
    11: ("Fuste inclinado para o terrapleno, base com ponta e talão", _K + ("k5", "k6") + _S + ("s3",)),
    12: ("Tardoz com degrau, base com ponta e talão", _K + ("k5", "k6", "k7", "k8") + _S + ("s3", "s4")),
    13: ("Tardoz com degrau, com ponta", _K + ("k5", "k7", "k8") + _S + ("s3", "s4")),
}
_F = "inclinação da face da frente, s1:1 (vertical:horizontal; 0 = vertical)"
_RT = {**{(f, "s3"): "inclinação do lado de trás da base, s3:1, para a frente (0 = vertical)" for f in (0, 1, 4, 5)},
       **{(f, "s3"): "inclinação do tardoz para a frente, s3:1 (0 = vertical)" for f in (3, 7, 11, 12, 13)},
       **{(f, "k8"): "altura do trecho vertical do tardoz" for f in (3, 7)}, **{(f, "k8"): "altura do recorte" for f in (4, 5, 6)},
       **{(f, "k8"): "profundidade do degrau" for f in (12, 13)}, **{(f, "k7"): "largura do recorte (dentro de k1)" for f in (4, 5, 6)},
       **{(f, "k7"): "largura do degrau" for f in (12, 13)}, **{(f, "k1"): "largura do topo, com o recorte" for f in (4, 5, 6)},
       (8, "s1"): "inclinação do tardoz, s1:1 (vertical:horizontal; 0 = vertical)", (10, "k2"): "altura na frente",
       (10, "k3"): "desnível do fundo", (10, "k4"): "largura da base"}
FORMAS = {k: {"nome": n, "campos": c, "f": _trapezio if k == 10 else _montar, "rotulos": {x: _RT[k, x] for x in c if (k, x) in _RT}} for k, (n, c) in FORMAS.items()}

ROTULOS = {"k1": "largura do topo", "k2": "altura do fuste", "k3": "altura da base na frente", "k4": "largura de baixo",
           "k5": "ponta (na frente)", "k6": "talão (atrás)", "k9": "altura do chanfro do recorte", "s1": _F,
           "s4": "inclinação do tardoz acima do degrau, s4:1 (0 = vertical)",
           "s2": "inclinação do fundo da base, 1:s2 (desce para trás; 0 = horizontal)", "s3": "inclinação do tardoz, s3:1 (0 = vertical)"}


def rotulo(forma, k):
    return FORMAS[forma].get("rotulos", {}).get(k) or ROTULOS[k]


def cruza(p):
    """O contorno se cruza (lados não vizinhos que se cortam)."""
    n = len(p)
    def lado(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            a, b, c, d = p[i], p[(i + 1) % n], p[j], p[(j + 1) % n]
            if lado(a, b, c) * lado(a, b, d) < -1e-12 and lado(c, d, a) * lado(c, d, b) < -1e-12:
                return True
    return False


def _limpar(p):
    out = [p[0]]
    for q in p[1:]:
        if math.dist(q, out[-1]) > 1e-9:
            out.append(q)
    return out


def _geral(pontos):
    """Separa a poligonal fechada (horária a partir de [0; 0], descendo pelo tardoz) em tardoz e face pelo fundo da base:
    o lado que vai da direita para a esquerda e fica mais embaixo."""
    n = len(pontos)
    lados = [(i, pontos[i], pontos[(i + 1) % n]) for i in range(1, n - 1)]
    lados = [(a[1] + b[1], i) for i, a, b in lados if b[0] < a[0] - 1e-9]
    if not lados:
        raise ValueError("a forma geral não tem fundo de base")
    i = max(lados)[1]
    return pontos[i + 1:][::-1], pontos[:i + 1]


def seccao(g):
    f, z_fuste, ponta = g.get("forma", 9), None, None
    if f == "geral":
        face, tardoz = _geral([tuple(p) for p in g["pontos"]])
        if len(face) > 3 and abs(face[-3][1] - face[-2][1]) < 1e-9 and face[-2][0] < face[-3][0]:     # ponta: degrau horizontal da face
            ponta = (face[-3][0] - face[-2][0], face[-1][1] - face[-2][1])
            z_fuste = face[-2][1]
    else:
        face, tardoz = FORMAS[f]["f"]({**g, "forma": f})
        z_fuste = g["k2"]
        if g.get("k5"):
            ponta = (g["k5"], g["k3"])
    face, tardoz = _limpar(face), _limpar(tardoz)
    (xt, zt), (xr, zr) = face[-1], tardoz[-1]
    if xr <= xt or zr <= 0 or zt <= 0 or any(b[1] < a[1] - 1e-9 for p in (face, tardoz) for a, b in zip(p, p[1:])):
        raise ValueError("as medidas não formam um muro: confira alturas, recortes e inclinações")
    B = xr - xt
    eta = math.atan2(zr - zt, B)
    return {"pts": tardoz + face[::-1], "tardoz": tardoz, "face": face, "B": B, "zt": zt, "zr": zr, "xr": xr, "xt": xt, "eta": eta,
            "L": B / math.cos(eta), "ponta": ponta, "z_fuste": min(zt, zr) if z_fuste is None else z_fuste}


def demo(forma):
    """Medidas de partida da figura (as que o GEO5 mostra ao escolher a forma)."""
    d = {"k1": 0.5, "k2": 2.0, "k3": 0.5, "k4": 1.0, "k5": 0.45, "k6": 0.4, "k7": 0.25, "k8": 0.3, "k9": 0.1, "s1": 5.0, "s2": 20.0, "s3": 5.0, "s4": 6.0}
    if forma in (12, 13):
        d.update(k7=0.3, k8=1.0)
    return {k: d[k] for k in FORMAS[forma]["campos"]}


def cotas(g, s):
    """Cotas editáveis do desenho: [{campo, tipo, a, b}]; tipo h (horizontal, em cima), hb (horizontal, na base), v (vertical à
    esquerda), vd (vertical à direita) ou i (inclinação, escrita no próprio lado)."""
    f, out = g["forma"], []
    if f == "geral":
        return out
    k1, k2, k3 = g["k1"], g["k2"], g["k3"]
    esq, dir_ = -(k1 - g["k7"] if f in (4, 5, 6) else k1), g["k7"] if f in (4, 5, 6) else 0.0
    face, tz = s["face"], s["tardoz"]

    def c(campo, tipo, a, b):
        out.append({"campo": campo, "tipo": tipo, "a": a, "b": b})

    def lado(campo, l, z0, z1):
        """Inclinação no lado da poligonal que cobre o meio de z0 a z1."""
        zm = (z0 + z1) / 2
        for a, b in zip(l, l[1:]):
            if b[1] > a[1] + 1e-9 and a[1] <= zm <= b[1]:
                return c(campo, "i", a, b)
    c("k1", "h", (esq, 0.0), (dir_, 0.0))
    c("k2", "v", (esq, 0.0), (s["xt"], k2))
    c("k3", "v", (s["xt"], k2), (s["xt"], k2 + k3))
    if f == 10:
        c("k4", "hb", (s["xt"], s["zr"]), (s["xr"], s["zr"]))
        return out
    xf = s["xt"] + g.get("k5", 0.0)                      # pé da face da frente
    if "k5" in g:
        c("k5", "hb", (s["xt"], k2), (xf, k2))
    if "k6" in g:
        c("k6", "hb", (s["xr"] - g["k6"], k2), (s["xr"], k2))
    if f in (4, 5, 6):
        c("k7", "h", (0.0, 0.0), (g["k7"], 0.0))
        c("k8", "vd", (0.0, 0.0), (0.0, g["k8"]))
        c("k9", "vd", (0.0, g["k8"]), (g["k7"], g["k8"] + g["k9"]))
    elif "k8" in g:
        x = x8 = max(x for x, z in tz if abs(z - g["k8"]) < 1e-9) if any(abs(z - g["k8"]) < 1e-9 for _, z in tz) else 0.0
        c("k8", "vd", (0.0, 0.0), (x, g["k8"]))
        if "k7" in g:
            c("k7", "h", (x8 - g["k7"], g["k8"]), (x8, g["k8"]))
    if f == 8:
        lado("s1", tz, 0, k2)
    else:
        lado("s1", face, 0, k2)
    c("s2", "i", face[-1], tz[-1])
    if "s3" in g:
        z = (0, k2) if f in (9, 11) else (k2, s["zr"]) if f in (0, 1, 4, 5) else (g["k8"], k2)
        lado("s3", tz, *z)
    if "s4" in g:
        lado("s4", tz, 0, g["k8"])
    return out
