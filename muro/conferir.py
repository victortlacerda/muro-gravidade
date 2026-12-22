"""Compara o cálculo próprio com o relatório do GEO5 Gravity Wall."""
from __future__ import annotations

import math

from .memoria import NOMES

TOL = 1.0            # %


def comparar(c, r, geo):
    linhas, fora = [], []

    def par(nome, a, b, casas=2, abs_=0.03, conta=True):
        """abs_: o relatório do GEO5 tem 2 casas e soma parcelas arredondadas."""
        if a is None or b is None or (math.isinf(a) and not b):
            return
        dif = 0.0 if abs(a - b) < 1e-12 else 100 * (a - b) / b if b else math.inf
        ok = abs(a - b) <= abs_ or abs(dif) <= TOL
        linhas.append({"nome": nome, "app": a, "geo5": b, "dif": dif if math.isfinite(dif) else 0.0, "casas": casas, "ok": ok})
        if conta and not ok:
            fora.append(nome)
    F = {f["nome"]: f for f in r["forcas"]}
    soma = {}                                  # o GEO5 lista cada cunha de terra numa linha: soma as de mesmo nome
    for g in geo["forcas"]:
        t = soma.setdefault(g["nome"], {"nome": g["nome"], "Fx": 0.0, "Fz": 0.0})
        t["Fx"], t["Fz"] = t["Fx"] + g["Fx"], t["Fz"] + g["Fz"]
    for g in soma.values():
        f = F.get(g["nome"])
        if f:
            n = NOMES[f["nome"]]
            if abs(g["Fx"]) + abs(f["Fx"]) > 0.005:
                par(f"{n}, Fx (kN/m)", f["Fx"], g["Fx"])
            if abs(g["Fz"]) + abs(f["Fz"]) > 0.005:
                par(f"{n}, Fz (kN/m)", f["Fz"], g["Fz"])
        elif abs(g["Fx"]) + abs(g["Fz"]) > 0.005:
            fora.append(f"força {g['nome']} só no GEO5")
    atras = not r.get("instavel") and r["e"] < 0
    if atras:                                  # resultante atrás do centro da base: o GEO5 adota e = 0
        L, R = r["seccao"]["L"], r["FS_b"] * r["sigma"]
        sig = r["N"] / L
        r = {**r, "e_rel": 0.0, "sig_ret": sig, "sig_max": sig, "Hres": r["N"] * r["tg"] + r["coesao"] * L, "FS_b": R / sig}
        r["FS_s"] = r["Hres"] / r["T"] if r["T"] > 0 else math.inf
    par("Momento resistente (kN·m/m)", r["Mres"], geo["Mres"], abs_=0.1)
    par("Momento de tombamento (kN·m/m)", r["Movr"], geo["Movr"], abs_=0.1)
    par("FS ao tombamento", r["FS_o"], geo["FS_o"], abs_=0.011)
    par("Força horizontal resistente (kN/m)", r.get("Hres"), geo["Hres"], abs_=0.1)
    par("FS ao deslizamento", r["FS_s"], geo["FS_s"], abs_=0.011)
    par("Excentricidade e/B", r.get("e_rel"), geo["e_rel"], 3, 0.0011)
    par("Tensão na base (kPa)", r.get("sig_ret") if c["tensao"] == "rectangle" else r.get("sig_max"), geo["sigma"], abs_=0.5)
    par("FS da base", r["FS_b"], geo["FS_b"], abs_=0.011)
    return {"linhas": linhas, "fora": fora, "confere": not fora,
            "nota": f"Tolerância de {TOL:.0f} % ou do arredondamento do relatório do GEO5. A verificação das seções do muro não entra na "
                    "comparação: o GEO5 usa critério próprio para o concreto."
                    + (" A resultante cai atrás do centro da base; nesse caso o GEO5 adota e = 0. Os valores da comparação seguem o GEO5, e a "
                       "verificação desta memória mantém a excentricidade real, a favor da segurança." if atras else "")}
