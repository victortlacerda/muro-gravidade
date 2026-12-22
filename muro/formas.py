"""Formas de muro do quadro Geometry do GEO5 Gravity Wall.

Cada forma devolve duas poligonais no sistema do GEO5 (origem no topo do tardoz, x para o terrapleno, z para baixo):
tardoz, do topo até o bordo de trás da base, e face, do topo até o bordo da frente da base (ponto de giro).
"""
from __future__ import annotations

import math


def _r(s):
    return 1 / s if s else 0.0


def _base(face, tardoz, k5, k6, k3, s2):
    """Acrescenta a base (ponta k5, talão k6, altura k3 na frente, fundo 1:s2) ao fuste."""
    (xf, zf), (xt, zt) = face[-1], tardoz[-1]
    B = k5 + (xt - xf) + k6
    z1 = zf + k3
    f = face + [(xf - k5, zf), (xf - k5, z1)]
    t = tardoz + [(xt + k6, zt), (xt + k6, z1 + B * _r(s2))]
    return f, t


def f_fuste_base(g):
    k2 = g["k2"]
    return _base([(-g["k1"], 0.0), (-g["k1"] - k2 * _r(g.get("s1")), k2)], [(0.0, 0.0), (k2 * _r(g.get("s3")), k2)],
                 g["k5"], g["k6"], g["k3"], g["s2"])


# id = posição da figura no quadro Geometry (0 a 13); 'geral' = forma por pontos
FORMAS = {
    2: {"nome": "Fuste com face da frente inclinada, base com ponta e talão", "campos": ("k1", "k2", "k3", "k5", "k6", "s1", "s2"),
        "f": f_fuste_base},
    8: {"nome": "Fuste com tardoz inclinado, base com ponta e talão", "campos": ("k1", "k2", "k3", "k5", "k6", "s1", "s2"),
        "f": lambda g: f_fuste_base({**g, "s1": 0, "s3": g["s1"]})},
    9: {"nome": "Fuste inclinado dos dois lados, base com ponta e talão", "campos": ("k1", "k2", "k3", "k5", "k6", "s1", "s2", "s3"),
        "f": f_fuste_base},
}


ROTULOS = {"k1": "largura do topo", "k2": "altura do fuste", "k3": "altura da base na frente", "k4": "largura de baixo",
           "k5": "ponta (na frente)", "k6": "talão (atrás)", "s1": "inclinação da face da frente, s1:1 (vertical:horizontal; 0 = vertical)",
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
    if g.get("forma") == "geral":
        face, tardoz = _geral([tuple(p) for p in g["pontos"]])
    else:
        face, tardoz = FORMAS[g.get("forma", 9)]["f"](g)
    face, tardoz = _limpar(face), _limpar(tardoz)
    (xt, zt), (xr, zr) = face[-1], tardoz[-1]
    B = xr - xt
    eta = math.atan2(zr - zt, B)
    # ponta e fuste: degrau horizontal da face na altura da base
    ponta, z_fuste = None, min(zt, zr)
    if len(face) > 3 and abs(face[-3][1] - face[-2][1]) < 1e-9 and face[-2][0] < face[-3][0]:
        ponta = (face[-3][0] - face[-2][0], zt - face[-2][1])
        z_fuste = face[-2][1]
    canto = None                                    # canto do talão: fim do degrau horizontal mais baixo do tardoz
    for i in range(1, len(tardoz)):
        dx, dz = tardoz[i][0] - tardoz[i - 1][0], tardoz[i][1] - tardoz[i - 1][1]
        if dx > 1e-9 and dz <= 1e-9:
            canto = i
            if ponta is None:
                z_fuste = min(z_fuste, tardoz[i][1])
    return {"pts": tardoz + face[::-1], "tardoz": tardoz, "face": face, "B": B, "zt": zt, "zr": zr, "xr": xr, "xt": xt,
            "eta": eta, "L": B / math.cos(eta), "ponta": ponta, "z_fuste": z_fuste, "canto": canto}


def demo(forma):
    """Medidas de partida da figura (as que o GEO5 mostra ao escolher a forma)."""
    d = {"k1": 0.5, "k2": 2.0, "k3": 0.5, "k4": 1.0, "k5": 0.45, "k6": 0.4, "k7": 0.4, "k8": 0.5, "k9": 0.4, "s1": 5.0, "s2": 20.0, "s3": 6.0, "s4": 6.0}
    return {k: FORMAS[forma].get("demo", {}).get(k, d[k]) for k in FORMAS[forma]["campos"]}
