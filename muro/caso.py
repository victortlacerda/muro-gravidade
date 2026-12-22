"""Caso de cálculo do muro de gravidade: leitura, conferência dos valores e geometria.

Eixos (os do GEO5): origem no topo do tardoz (canto superior direito do muro), x para o terrapleno, z para baixo.
As formas da seção estão em formas.py e as do terreno em terrenos.py, com os campos do GEO5.

Os campos de comprimento do GEO5 têm duas casas; o caso é arredondado do mesmo jeito para os dois cálculos usarem
os mesmos números.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import formas, terrenos

GAMMA_W = 10.0          # kN/m³, o do GEO5
SEM_AGUA = 1e3
FF_TIPOS = ("nao", "passive", "at rest", "reduced")
FUND_TIPOS = ("profile", "angle", "mu")


class ErroCaso(ValueError):
    pass


def _num(d, k, onde, padrao=None, minimo=None, positivo=False):
    v = d.get(k)
    if v in (None, ""):
        if padrao is None:
            raise ErroCaso(f"{onde}: falta o valor de {k}")
        v = padrao
    try:
        v = float(str(v).replace(",", "."))
    except ValueError:
        raise ErroCaso(f"{onde}: {k} não é um número ({v!r})") from None
    if not math.isfinite(v):
        raise ErroCaso(f"{onde}: {k} não é um número finito")
    if positivo and v <= 0:
        raise ErroCaso(f"{onde}: {k} tem de ser maior que zero")
    if minimo is not None and v < minimo:
        raise ErroCaso(f"{onde}: {k} tem de ser pelo menos {minimo:g}")
    return v


def _x_tardoz(tz, z):
    for (x0, z0), (x1, z1) in zip(tz, tz[1:]):
        if z1 > z0 and z0 <= z <= z1:
            return x0 + (z - z0) * (x1 - x0) / (z1 - z0)
    return 0.0


def _terreno(c):
    t = c.get("terreno")
    if t is None:                                            # casos antigos: só o 1:s
        sl = round(_num(c, "s_terreno", "terreno", padrao=0.0, minimo=0.0), 2)
        t = {"forma": 1, "s": sl} if sl else {"forma": 0}
    f = t.get("forma", 0)
    f = f if f == "geral" else int(f)
    if f not in terrenos.FORMAS:
        raise ErroCaso("terreno: forma desconhecida")
    out = {"forma": f, "h": round(_num(t, "h", "terreno", padrao=0.0, minimo=0.0), 2)}
    if f == "geral":
        out["pontos"] = _pontos(t.get("pontos"), "terreno")
        p = out["pontos"]
        if p[0] != [0.0, 0.0]:
            p.insert(0, [0.0, 0.0])
        if len(p) < 2 or any(b[0] < a[0] for a, b in zip(p, p[1:])):
            raise ErroCaso("terreno: os pontos têm de seguir do muro para trás, com x crescente")
        return out
    for k in terrenos.FORMAS[f][1]:
        out[k] = round(_num(t, k, "terreno", positivo=k in ("s", "d", "x2", "x4", "z1", "z2"), minimo=0.0), 2)
    return out


def _pontos(p, onde):
    """Lista [[x, z], ...] ou texto "x z; x z; ..."."""
    if isinstance(p, str):
        p = [q.replace(",", ".").split() for q in p.split(";") if q.strip()]
    try:
        p = [[round(float(str(x).replace(",", ".")), 2) for x in q] for q in p or []]
    except (TypeError, ValueError):
        raise ErroCaso(f"{onde}: escreva os pontos como x z; x z; x z") from None
    if not p or any(len(q) != 2 or not all(math.isfinite(x) for x in q) for q in p):
        raise ErroCaso(f"{onde}: cada ponto precisa de x e z")
    return p


def _geometria(g0):
    f = g0.get("forma", 9)
    f = f if f == "geral" else int(f)
    if f == "geral":
        p = _pontos(g0.get("pontos"), "geometria")
        if p[0] != [0.0, 0.0]:
            raise ErroCaso("geometria: o primeiro ponto tem de ser 0 0, o topo do tardoz")
        g = {"forma": f, "pontos": p}
    else:
        if f not in formas.FORMAS:
            raise ErroCaso("geometria: forma de muro desconhecida")
        g = {"forma": f}
        for k in formas.FORMAS[f]["campos"]:
            incl = k[0] == "s"
            # o GEO5 recusa medida k igual a zero: para muro sem talão ou sem ponta existe outra figura
            g[k] = round(_num(g0, k, "geometria", positivo=not incl, minimo=0.0, padrao=0.0 if incl else None), 2)
    try:
        s = formas.seccao(g)
    except (ValueError, IndexError, ZeroDivisionError) as e:
        raise ErroCaso(f"geometria: a seção não fecha ({e})") from None
    if s["B"] <= 0 or abs(s["eta"]) > math.pi / 4 + 1e-9:
        raise ErroCaso("geometria: o fundo da base tem de ter largura e no máximo 45° de inclinação")
    if formas.cruza(s["pts"]):
        raise ErroCaso("geometria: o contorno da seção se cruza")
    return g


def normalizar(c):
    """Confere e completa o caso. Devolve uma cópia; valor que falta vira erro, nunca um número adotado em silêncio."""
    g0 = c.get("geometria") or {}
    g = _geometria(g0)
    if not c.get("camadas"):
        raise ErroCaso("O caso não tem camadas de solo.")
    cams, z = [], 0.0
    for i, cm in enumerate(c["camadas"], 1):
        onde, ult = f"camada {i}", i == len(c["camadas"])
        d = {"nome": str(cm.get("nome") or f"Camada {i}").strip()}
        for k in ("gamma", "gamma_sat"):
            d[k] = _num(cm, k, onde, positivo=True)
        d["espessura"] = round(_num(cm, "espessura", onde, padrao=0.0 if ult else None, positivo=not ult), 2)
        d["phi"], d["c"] = _num(cm, "phi", onde, minimo=0.0), _num(cm, "c", onde, minimo=0.0)
        d["delta"] = _num(cm, "delta", onde, minimo=0.0)
        d["E"], d["nu"] = _num(cm, "E", onde, positivo=True), _num(cm, "nu", onde, minimo=0.0)
        if not 0 < d["phi"] < 60:
            raise ErroCaso(f"{onde}: φ' tem de ficar entre 0 e 60° (análise em tensões efetivas)")
        if d["delta"] > d["phi"]:
            raise ErroCaso(f"{onde}: δ não pode passar de φ'")
        if d["gamma_sat"] <= GAMMA_W:
            raise ErroCaso(f"{onde}: γsat tem de ser maior que γw = {GAMMA_W:g} kN/m³")
        if d["nu"] >= 0.5:
            raise ErroCaso(f"{onde}: ν tem de ser menor que 0,5")
        d["Eoed"] = d["E"] * 1000 * (1 - d["nu"]) / ((1 + d["nu"]) * (1 - 2 * d["nu"]))
        d["z_topo"], z = z, (1e9 if ult else round(z + d["espessura"], 2))
        d["z_base"] = z
        cams.append(d)
    nomes = [cm["nome"] for cm in cams]
    if len(set(nomes)) != len(nomes):
        raise ErroCaso("Duas camadas têm o mesmo nome; use nomes diferentes.")
    out = {"nome": str(c.get("nome") or "Muro de gravidade"), "obra": str(c.get("obra") or ""),
           "autor": str(c.get("autor") or ""), "geometria": g, "camadas": cams,
           "gama_muro": round(_num(c, "gama_muro", "muro", positivo=True), 2),
           "q": round(_num(c, "q", "sobrecarga", padrao=0.0, minimo=0.0), 2),
           "terreno": _terreno(c),
           "h1": round(_num(c, "h1", "água", padrao=SEM_AGUA, minimo=0.0), 2),
           "h2": round(_num(c, "h2", "água", padrao=SEM_AGUA, minimo=0.0), 2)}
    out["uplift"] = c.get("uplift") or "not considered"
    if out["uplift"] not in ("not considered", "linear"):
        raise ErroCaso("água: a subpressão tem de ser 'not considered' ou 'linear'")
    if out["h1"] > out["h2"]:
        raise ErroCaso("água: o NA da frente (h2) não pode ficar acima do NA de trás (h1)")
    s = seccao(g)
    h = out["terreno"]["h"]
    if h >= s["z_fuste"]:
        raise ErroCaso("terreno: a profundidade h do terreno passa da altura do fuste")
    x0 = _x_tardoz(s["tardoz"], h)
    out["terreno_pts"] = [(x + x0, z + h) for x, z in terrenos.rel(out["terreno"])]
    (xa, za), (xb, zb) = out["terreno_pts"][-2:]
    if xb > xa and any(math.degrees(math.atan((za - zb) / (xb - xa))) >= cm["phi"] for cm in cams):
        raise ErroCaso("terreno: um talude sem fim precisa de inclinação β menor que o φ' de todas as camadas")
    if min(z for _, z in out["terreno_pts"]) < 0 and out["h1"] < 0:
        raise ErroCaso("água: h1 não pode ser negativo")
    ff = c.get("ff") or {}
    f = {"tipo": ff.get("tipo") or "nao", "h": round(_num(ff, "h", "frente", padrao=0.0, minimo=0.0), 2),
         "f": round(_num(ff, "f", "frente", padrao=0.0, minimo=0.0), 2), "solo": ff.get("solo") or ""}
    if f["tipo"] not in FF_TIPOS:
        raise ErroCaso("frente: tipo de resistência desconhecido")
    if f["h"] > 0 or f["tipo"] != "nao":
        if f["solo"] not in nomes:
            raise ErroCaso("frente: escolha o solo da frente entre as camadas")
        if f["tipo"] != "nao" and f["h"] <= 0:
            raise ErroCaso("frente: informe a espessura de solo h na frente do muro")
    if f["h"] > s["zt"]:
        raise ErroCaso("frente: o solo da frente passa do topo do muro")
    out["ff"] = f
    fd = c.get("fundacao") or {}
    t = fd.get("tipo") or "profile"
    if t not in FUND_TIPOS:
        raise ErroCaso("fundação: tipo de contato desconhecido")
    out["fundacao"] = {"tipo": t}
    if t == "angle":
        out["fundacao"].update(psi=round(_num(fd, "psi", "fundação", positivo=True), 2), a=round(_num(fd, "a", "fundação", minimo=0.0), 2))
    elif t == "mu":
        out["fundacao"].update(mu=round(_num(fd, "mu", "fundação", positivo=True), 2), a=round(_num(fd, "a", "fundação", minimo=0.0), 2))
    out["R_modo"] = c.get("R_modo") or "calculada"
    if out["R_modo"] not in ("calculada", "informada"):
        raise ErroCaso("base: R tem de ser 'calculada' ou 'informada'")
    out["R"] = _num(c, "R", "base", positivo=True) if out["R_modo"] == "informada" else None
    out["tensao"] = c.get("tensao") or "rectangle"
    if out["tensao"] not in ("rectangle", "trapezoid"):
        raise ErroCaso("base: forma do diagrama de tensões desconhecida")
    for k in ("FS_o", "FS_s", "FS_b", "FS_g", "e_adm"):
        out[k] = _num(c, k, "fatores de segurança", positivo=True)
    m = c.get("material") or {}
    mt = m.get("tipo") or "concreto"
    if mt == "concreto":
        out["material"] = {"tipo": mt, "fck": _num(m, "fck", "material", positivo=True),
                           "gama_f": _num(m, "gama_f", "material", positivo=True),
                           # NBR 6118, seção 24: γc do concreto simples = 1,2 × 1,4 (24.5.2.1)
                           "gama_c": _num(m, "gama_c", "material", padrao=1.68, positivo=True)}
    elif mt == "admissiveis":
        out["material"] = {"tipo": mt, **{k: _num(m, k, "material", minimo=0.0) for k in ("sig_c", "sig_t", "tau")}}
    else:
        raise ErroCaso("material: tipo desconhecido")
    jt = c.get("juntas") or []
    if isinstance(jt, str):
        jt = [x for x in jt.replace(",", ".").replace(";", " ").split()]
    try:
        jt = sorted({round(float(x), 2) for x in jt})
    except (TypeError, ValueError):
        raise ErroCaso("juntas: escreva as profundidades em metros, separadas por espaço") from None
    if any(not 0 < x < s["z_fuste"] for x in jt):
        raise ErroCaso("juntas: cada profundidade tem de ficar dentro do fuste (entre o topo e a base)")
    out["juntas"] = jt
    if c.get("otimizador"):
        out["otimizador"] = c["otimizador"]
    return out


def ler(caminho):
    return normalizar(json.loads(Path(caminho).read_text(encoding="utf-8")))


def seccao(g):
    """Pontos e medidas da seção, no sistema do GEO5 (formas.py)."""
    return formas.seccao(g)


def camada(cams, z):
    for cm in cams:
        if z < cm["z_base"] - 1e-9:
            return cm
    return cams[-1]
