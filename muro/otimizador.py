"""Busca de seções: varre k5, k6 e s1 nas faixas que o usuário informou e devolve as que passam em tudo, da menor
para a maior área de seção. A estabilidade global (mais demorada) é conferida só nas primeiras, nessa ordem."""
from __future__ import annotations

import copy

from . import calculo, estabilidade
from .caso import ErroCaso, _num, normalizar

CAMPOS = ("k5", "k6", "s1")
MAX_COMB = 20000


def faixa(o, k):
    a, b, p = (_num(o, f"{k}_{x}", f"otimizador, {k}", minimo=0.0) for x in ("min", "max", "passo"))
    if b < a or (b > a and p <= 0):
        raise ErroCaso(f"otimizador: a faixa de {k} precisa de mínimo ≤ máximo e passo maior que zero")
    n = 0 if b == a else int((b - a) / p + 1e-6)
    return [round(a + i * p, 2) for i in range(n + 1)]


def buscar(c, quantas=5, log=lambda *_: None):
    o = c.get("otimizador") or {}
    fx = {k: faixa(o, k) for k in CAMPOS}
    n = len(fx["k5"]) * len(fx["k6"]) * len(fx["s1"])
    if n > MAX_COMB:
        raise ErroCaso(f"otimizador: {n} combinações; aumente os passos (limite {MAX_COMB})")
    bons, cont = [], {}
    for k5 in fx["k5"]:
        for k6 in fx["k6"]:
            for s1 in fx["s1"]:
                d = copy.deepcopy(c)
                d["geometria"].update(k5=k5, k6=k6, s1=s1)
                r = calculo.calcular(d)
                if r["ok"]:
                    bons.append((r["forcas"][0]["area"], d, r))
                else:
                    for v, ok in (r["verificacoes"] or {"tombamento": False}).items():
                        cont[v] = cont.get(v, 0) + (not ok)
    bons.sort(key=lambda t: t[0])
    log(f"{n} seções calculadas, {len(bons)} passam nas verificações do muro")
    out, recusadas = [], 0
    for A, d, r in bons:
        g = estabilidade.calcular(d, r["seccao"])
        if g is None or not g["ok"]:
            recusadas += 1
            if recusadas >= 20:
                break
            continue
        out.append({"geometria": d["geometria"], "area": A, "B": r["seccao"]["B"], "FS_o": r["FS_o"], "FS_s": r["FS_s"],
                    "FS_b": r["FS_b"], "e_rel": r["e_rel"], "FS_g": g["FS"]})
        if len(out) >= quantas:
            break
    return {"combinacoes": n, "passam_muro": len(bons), "recusadas_global": recusadas, "reprovas": cont, "alternativas": out}
