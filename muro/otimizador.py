"""Busca de seções: varre as dimensões da forma escolhida nas faixas que o usuário informou (sem faixa, a dimensão fica fixa) e devolve as que passam em tudo, da menor
para a maior área de seção. A estabilidade global (mais demorada) é conferida só nas primeiras, nessa ordem."""
from __future__ import annotations

import itertools
import math

from . import calculo, estabilidade, formas
from .caso import ErroCaso, _num, normalizar

MAX_COMB = 20000


def faixa(o, k):
    a, b, p = (_num(o, f"{k}_{x}", f"otimizador, {k}", minimo=0.0) for x in ("min", "max", "passo"))
    if b < a or (b > a and p <= 0):
        raise ErroCaso(f"otimizador: a faixa de {k} precisa de mínimo ≤ máximo e passo maior que zero")
    n = 0 if b == a else int((b - a) / p + 1e-6)
    return [round(a + i * p, 2) for i in range(n + 1)]


def buscar(c, quantas=5, log=lambda *_: None):
    o = c.get("otimizador") or {}
    campos = [k for k in (formas.FORMAS[c["geometria"]["forma"]]["campos"] if c["geometria"]["forma"] != "geral" else ())
              if any(o.get(f"{k}_{x}") not in (None, "") for x in ("min", "max", "passo"))]
    if not campos:
        raise ErroCaso("otimizador: informe a faixa (mínimo, máximo e passo) de pelo menos uma dimensão da seção"
                       + (" (a forma por pontos não tem dimensões para variar)" if c["geometria"]["forma"] == "geral" else ""))
    fx = {k: faixa(o, k) for k in campos}
    n = math.prod(len(v) for v in fx.values())
    if n > MAX_COMB:
        raise ErroCaso(f"otimizador: {n} combinações; aumente os passos (limite {MAX_COMB})")
    bons, cont, invalidas = [], {}, 0
    for vals in itertools.product(*fx.values()):
        try:
            d = normalizar({**c, "geometria": {**c["geometria"], **dict(zip(campos, vals))}, "otimizador": None})
            r = calculo.calcular(d)
        except (ErroCaso, ArithmeticError, ValueError):
            invalidas += 1
            continue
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
    return {"campos": campos, "combinacoes": n, "invalidas": invalidas, "passam_muro": len(bons), "recusadas_global": recusadas, "reprovas": cont, "alternativas": out}
