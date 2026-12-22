"""Caso de cálculo do muro de gravidade: leitura, conferência dos valores e geometria.

Eixos (os do GEO5): origem no topo do tardoz (canto superior direito do muro), x para o terrapleno, z para baixo.
A seção usa os nomes da forma nº 10 do quadro Geometry do Gravity Wall:

    k1 largura do topo; k2 altura do fuste; k3 altura da base na frente; k5 ponta (na frente); k6 talão (atrás)
    s1 inclinação da face da frente, s1:1 (vertical:horizontal); s3 inclinação do tardoz, s3:1; 0 = face vertical
    s2 inclinação do fundo da base, 1:s2 (desce para trás); 0 = fundo horizontal
    k4 largura do fuste embaixo (calculada) = k1 + k2/s1 + k2/s3

Os campos de comprimento do GEO5 têm duas casas; o caso é arredondado do mesmo jeito para os dois cálculos usarem
os mesmos números.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

GAMMA_W = 10.0          # kN/m³, o do GEO5
SEM_AGUA = 1e3
GEOM = ("k1", "k2", "k3", "k5", "k6", "s1", "s2", "s3")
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


def normalizar(c):
    """Confere e completa o caso. Devolve uma cópia; valor que falta vira erro, nunca um número adotado em silêncio."""
    g0 = c.get("geometria") or {}
    g = {k: round(_num(g0, k, "geometria", positivo=k in ("k1", "k2", "k3"), minimo=0.0,
                       padrao=0.0 if k in ("s1", "s2", "s3") else None), 2) for k in GEOM}
    if g["k3"] <= 0:
        raise ErroCaso("geometria: k3 tem de ser maior que zero")
    if 0 < g["s2"] < 1:
        raise ErroCaso("geometria: o GEO5 aceita o fundo da base com até 45° (s2 maior ou igual a 1)")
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
           "s_terreno": round(_num(c, "s_terreno", "terreno", padrao=0.0, minimo=0.0), 2),
           "h1": round(_num(c, "h1", "água", padrao=SEM_AGUA, minimo=0.0), 2),
           "h2": round(_num(c, "h2", "água", padrao=SEM_AGUA, minimo=0.0), 2)}
    out["uplift"] = c.get("uplift") or "not considered"
    if out["uplift"] not in ("not considered", "linear"):
        raise ErroCaso("água: a subpressão tem de ser 'not considered' ou 'linear'")
    if out["h1"] > out["h2"]:
        raise ErroCaso("água: o NA da frente (h2) não pode ficar acima do NA de trás (h1)")
    beta = math.atan(1 / out["s_terreno"]) if out["s_terreno"] else 0.0
    if any(math.degrees(beta) >= cm["phi"] for cm in cams):
        raise ErroCaso("terreno: a inclinação β tem de ser menor que o φ' de todas as camadas")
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
    if f["h"] > g["k2"] + g["k3"]:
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
                           "gama_f": _num(m, "gama_f", "material", positivo=True)}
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
    if any(not 0 < x < g["k2"] for x in jt):
        raise ErroCaso("juntas: cada profundidade tem de ficar dentro do fuste (entre 0 e k2)")
    out["juntas"] = jt
    if c.get("otimizador"):
        out["otimizador"] = c["otimizador"]
    return out


def ler(caminho):
    return normalizar(json.loads(Path(caminho).read_text(encoding="utf-8")))


def seccao(g):
    """Pontos e medidas da seção, no sistema do GEO5."""
    d1 = g["k2"] / g["s1"] if g["s1"] else 0.0
    d3 = g["k2"] / g["s3"] if g["s3"] else 0.0
    k4 = g["k1"] + d1 + d3
    B = g["k5"] + k4 + g["k6"]
    zt = g["k2"] + g["k3"]                                   # bordo da frente da base (ponto de giro)
    zr = zt + (B / g["s2"] if g["s2"] else 0.0)              # bordo de trás da base
    xr = d3 + g["k6"]
    xt = xr - B
    pts = [(0.0, 0.0), (d3, g["k2"]), (xr, g["k2"]), (xr, zr), (xt, zt), (xt, g["k2"]), (-g["k1"] - d1, g["k2"]), (-g["k1"], 0.0)]
    limpo = [p for i, p in enumerate(pts) if math.dist(p, pts[i - 1]) > 1e-9]
    return {"pts": limpo, "k4": k4, "B": B, "zt": zt, "zr": zr, "xr": xr, "xt": xt, "d1": d1, "d3": d3,
            "eta": math.atan2(zr - zt, B), "L": B / math.cos(math.atan2(zr - zt, B))}


def camada(cams, z):
    for cm in cams:
        if z < cm["z_base"] - 1e-9:
            return cm
    return cams[-1]
