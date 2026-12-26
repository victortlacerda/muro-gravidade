"""Adaptador do muro de gravidade para o módulo slide_global (botão "Verificar estabilidade global")."""
from __future__ import annotations

import copy

from . import caso as C, estabilidade
from .calculo import x_em

DE_CAMADA = [("gamma", "γ, peso específico natural", "kN/m³"), ("phi", "φ′, ângulo de atrito efetivo", "°"), ("c", "c′, coesão efetiva", "kPa")]
# campos que o app exige e que o modelo do Slide não usa: se estiverem vazios, recebem estes números só para o caso passar na conferência
NEUTROS = {"FS_o": 1, "FS_s": 1, "FS_b": 1, "FS_g": 1, "e_adm": 1}


def _vazio(v):
    return v is None or v == ""


def _com_agua(caso):
    return not _vazio(caso.get("h1")) and float(str(caso["h1"]).replace(",", ".")) < C.SEM_AGUA


def campos(caso):
    ff = caso.get("ff") or {}
    if not any(float(str(ff.get(k) or 0).replace(",", ".")) for k in ("h", "f")):
        return []
    return [{"id": "frente", "grupo": "Projeto", "rotulo": "Solo e sobrecarga na frente do muro", "tipo": "opcao", "padrao": "entra",
             "opcoes": [["entra", "entram, como no desenho"], ["não entra", "não entram: terreno da frente no nível da base"]],
             "dica": "O solo da frente ajuda a segurar a ruptura. Tire-o se ele puder ser escavado ou erodido."}]


def pendencias(caso, respostas):
    """O que falta para o Slide. onde = "caso": a resposta vai para o formulário do app; "slide": vale só para o modelo."""
    out, cams = [], caso.get("camadas") or []
    for i, cm in enumerate(cams):
        nome = cm.get("nome") or f"Camada {i + 1}"
        lista = DE_CAMADA + ([("gamma_sat", "γsat, peso específico saturado", "kN/m³")] if _com_agua(caso) else [])
        if i < len(cams) - 1:
            lista = [("espessura", "espessura", "m")] + lista
        out += [{"id": f"camadas.{i}.{k}", "onde": "caso", "rotulo": f"{nome}: {r}", "un": un} for k, r, un in lista if _vazio(cm.get(k))]
    if _vazio(caso.get("gama_muro")):
        out.append({"id": "gama_muro", "onde": "caso", "rotulo": "Peso específico do muro", "un": "kN/m³"})
    if _com_agua(caso) and _vazio(caso.get("h2")) and "na_frente" not in respostas:
        s = C.seccao(C._geometria(caso.get("geometria") or {}))
        out.append({"id": "na_frente", "onde": "slide", "rotulo": "Nível d'água na frente do muro, abaixo do topo", "un": "m",
                    "sugestao": round(max(float(str(caso["h1"]).replace(",", ".")), s["zt"]), 2),
                    "dica": "O Slide precisa da linha d'água até a frente do modelo. O valor sugerido é a cota da base do muro, ou a do NA de trás se ele for mais fundo."})
    return out


def _completo(caso):
    c = copy.deepcopy(caso)
    for k, v in NEUTROS.items():
        if _vazio(c.get(k)):
            c[k] = v
    for cm in c.get("camadas") or []:
        for k, v in (("delta", 0), ("E", 1), ("nu", 0.3), ("gamma_sat", max(float(str(cm.get("gamma") or 0).replace(",", ".")), C.GAMMA_W + 1))):
            if _vazio(cm.get(k)):
                cm[k] = v
    c["material"], c["R_modo"], c["juntas"] = {"tipo": "admissiveis", "sig_c": 0, "sig_t": 0, "tau": 0}, "calculada", []
    return c


def dados(caso, op, respostas):
    """O projeto no formato de slide_global/LEIA.md. Eixos: x do caso; y = −z, zero no topo do muro."""
    caso = _completo(caso)
    if op.get("frente") == "não entra":
        caso["ff"] = {"tipo": "nao", "h": 0, "f": 0}
    if "na_frente" in respostas:
        caso["h2"] = respostas["na_frente"]
    c = C.normalizar(caso)
    s, ff = C.seccao(c["geometria"]), c["ff"]
    zf, h = s["zt"] - ff["h"], c["terreno"]["h"]
    face = [(x, -z) for x, z in reversed(s["face"]) if z < zf - 1e-9]                    # do solo da frente até o topo
    xf = x_em(s["face"], zf)
    alto = [(x, -z) for x, z in s["tardoz"] if z < h - 1e-9]                              # tardoz acima do terreno
    sup = [(xf, -zf)] + face + alto + [(x, -z) for x, z in c["terreno_pts"]]
    sup = [p for i, p in enumerate(sup) if not i or p != sup[i - 1]]
    mats = {f"S{i}": {"nome": cm["nome"], "gamma": cm["gamma"], "gamma_sat": cm["gamma_sat"], "c": cm["c"], "phi": cm["phi"]} for i, cm in enumerate(c["camadas"], 1)}
    mats["MURO"] = {"nome": "Muro", "gamma": c["gama_muro"], "infinito": True, "cor": "#9AA0A8"}
    trechos, avisos = [], []
    if ff["h"] > 0:
        k = next(i for i, cm in enumerate(c["camadas"], 1) if cm["nome"] == ff["solo"])
        abaixo = [(x, -z) for x, z in s["face"] if z > zf - 1e-9]
        trechos.append({"material": f"S{k}", "pts": [(-1e4, -zf), (xf, -zf)] + abaixo + [(-1e4, -s["zt"])]})
        perfil = [cm["nome"] for cm in c["camadas"] if cm["z_topo"] < s["zt"] - 1e-9 and cm["z_base"] > zf + 1e-9]
        if perfil != [ff["solo"]]:
            avisos.append(f"O solo da frente do muro entra no modelo como {ff['solo']}, o que você escolheu. O Bishop do cálculo manual usa ali "
                          f"as camadas do perfil ({', '.join(perfil)}), então os dois FS diferem um pouco.")
    na = None
    if c["h1"] < C.SEM_AGUA:
        xa = x_em(s["face"], c["h2"]) if c["h2"] < s["zt"] else s["xt"]
        xb = x_em(s["tardoz"], c["h1"]) if c["h1"] < s["zr"] else s["xr"]
        na = [(xa, -c["h2"]), (max(xb, xa + 0.01), -c["h1"])]
    r = estabilidade.calcular(c, s)
    x0 = c["terreno_pts"][0][0]
    return {"nome": c["nome"], "avisos": avisos, "H": max(s["zt"], s["zr"]), "topo": 0.0, "pe": (s["xt"], -s["zt"]), "tras": (s["xr"], -s["zr"]), "superficie": sup,
            "muro": [{"material": "MURO", "pts": [(x, -z) for x, z in s["pts"]]}], "trechos": trechos, "materiais": mats,
            "camadas": [{"material": f"S{i}", "y_base": -cm["z_base"]} for i, cm in enumerate(c["camadas"], 1)], "na": na, "gamma_w": C.GAMMA_W,
            "cargas": [{"nome": f"Sobrecarga q = {c['q']:g} kPa".replace(".", ","), "x1": x0, "x2": None, "q": c["q"]},
                       {"nome": f"Sobrecarga na frente f = {ff['f']:g} kPa".replace(".", ","), "x1": None, "x2": xf, "q": ff["f"]}],
            "circulo": {"xc": r["xc"], "yc": -r["zc"], "r": r["R"], "x1": r["xa"], "x2": r["xb"], "FS": r["FS"]} if r else None}
