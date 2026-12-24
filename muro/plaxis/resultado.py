"""Verificações do muro com as tensões lidas nas interfaces do PLAXIS.

Cada interface dá, ponto a ponto, a tensão normal total e efetiva e a tensão cisalhante. A soma ao longo do contato é a força do
solo e da água no muro. Com ela saem tombamento, deslizamento, excentricidade, tensão na base e esforços nas seções, com as mesmas
definições do cálculo manual. O equilíbrio do bloco (peso + contatos = 0) é a prova de que a leitura está certa.

Eixos: x para o terrapleno, y para cima. O contorno do muro corre no sentido horário: o solo fica à esquerda de cada lado."""
from __future__ import annotations

import math

from ..calculo import _tensoes, area_cg, capacidade, ponta, resistencias, x_em
from ..caso import GAMMA_W, SEM_AGUA, seccao

EQ_MAX = 0.05            # resíduo de equilíbrio aceito, em fração do peso do muro


def _integrar(k, d):
    """Forças por trecho entre pontos vizinhos da interface k: normal total, normal efetiva e cisalhante, com o ponto de aplicação."""
    (xa, ya), (xb, yb) = k["a"], k["b"]
    Lk = math.dist(k["a"], k["b"])
    t = ((xb - xa) / Lk, (yb - ya) / Lk)
    n = (t[1], -t[0])                                     # normal que entra no muro (à direita do sentido de percurso)
    pts = {}
    for x, y, sn, se, ta in zip(d["x"], d["y"], d["sn"], d["sn_ef"], d["tau"]):
        s = (x - xa) * t[0] + (y - ya) * t[1]
        pts.setdefault(round(s, 4), []).append((-sn, -se, ta))     # compressão positiva; o PLAXIS dá tração positiva
    ps = sorted((s, *(sum(v[i] for v in l) / len(l) for i in range(3))) for s, l in pts.items())
    if len(ps) < 2:
        raise ValueError("interface com menos de dois pontos de tensão")
    if ps[0][0] > 1e-3:
        ps.insert(0, (0.0, *ps[0][1:]))
    if ps[-1][0] < Lk - 1e-3:
        ps.append((Lk, *ps[-1][1:]))
    out = []
    for p, q in zip(ps, ps[1:]):
        h = q[0] - p[0]
        if h < 1e-9:
            continue

        def res(i):
            f = (p[i] + q[i]) / 2 * h
            return f, p[0] + (h * (p[i] + 2 * q[i]) / (3 * (p[i] + q[i])) if abs(p[i] + q[i]) > 1e-9 and p[i] * q[i] >= 0 else h / 2)
        (N, sN), (E, sE), (S, sS) = res(1), res(2), res(3)
        at = lambda s: (xa + t[0] * s, ya + t[1] * s)  # noqa: E731
        out.append({"onde": k["onde"], "N": N, "E": E, "S": S, "n": n, "t": t, "pN": at(sN), "pE": at(sE), "pS": at(sS),
                    "A": at(p[0]), "B": at(q[0]), "p": (p[1:], q[1:])})
    return out


def _agua_livre(c, s, m):
    """Água da frente sobre a face do muro acima do terreno, que não tem interface: [(Fx, Fy, x, y)]."""
    if c["h2"] >= SEM_AGUA or c["h2"] >= -m["yf"]:
        return []
    out, zf = [], -m["yf"]
    for (x0, z0), (x1, z1) in zip(s["face"], s["face"][1:]):
        a, b = max(z0, c["h2"]) if z1 > z0 else z0, min(z1, zf) if z1 > z0 else z1
        if z1 > z0 + 1e-9 and b > a:
            mm = (x1 - x0) / (z1 - z0)
            pa, pb = GAMMA_W * (a - c["h2"]), GAMMA_W * (b - c["h2"])
            P, zc = (pa + pb) / 2 * (b - a), a + (b - a) * (pa + 2 * pb) / (3 * (pa + pb))
            out.append((P, P * mm, x0 + (zc - z0) * mm, -zc))        # empurra para trás; face inclinada: componente vertical
        elif abs(z1 - z0) <= 1e-9 and c["h2"] < z0 <= zf and abs(x1 - x0) > 1e-9:       # topo da ponta
            out.append((0.0, -GAMMA_W * (z0 - c["h2"]) * abs(x1 - x0), (x0 + x1) / 2, -z0))
    return out


def forcas(c, m, ifs):
    """Forças no muro (kN/m) somadas por contato, sinal da cisalhante pelo equilíbrio e resíduo."""
    s = seccao(c["geometria"])
    tr = [f for k, d in zip(m["contatos"], ifs) for f in _integrar(k, d)]
    A, xg, zg = area_cg(s["pts"])
    W = A * c["gama_muro"]
    livre = _agua_livre(c, s, m)

    def soma(sg):
        fs = [(0.0, -W, xg, -zg)] + livre
        for f in tr:
            fs += [(f["N"] * f["n"][0], f["N"] * f["n"][1], *f["pN"]), (sg * f["S"] * f["t"][0], sg * f["S"] * f["t"][1], *f["pS"])]
        X, Y = sum(f[0] for f in fs), sum(f[1] for f in fs)
        M = sum(f[1] * (f[2] - s["xt"]) - f[0] * (f[3] + s["zt"]) for f in fs)
        return X, Y, M
    # o sentido positivo da cisalhante é uma convenção do PLAXIS, a mesma em todas as interfaces: vale o que equilibra o bloco
    sg = min((1, -1), key=lambda g: math.hypot(*soma(g)[:2]))
    X, Y, M = soma(sg)
    return {"trechos": tr, "sinal": sg, "W": W, "area": A, "xg": xg, "zg": zg, "livre": livre, "seccao": s,
            "residuo": {"Fx": X, "Fy": Y, "M": M, "rel": math.hypot(X, Y) / W, "rel_M": abs(M) / (W * s["B"])}}


def _vet(f, sg, efetiva=False):
    """[(Fx, Fy, x, y)] de um trecho."""
    N, p = (f["E"], f["pE"]) if efetiva else (f["N"], f["pN"])
    return [(N * f["n"][0], N * f["n"][1], *p), (sg * f["S"] * f["t"][0], sg * f["S"] * f["t"][1], *f["pS"])]


def verificar(c, m, ifs, manual):
    """FS com as forças do PLAXIS, no formato do cálculo manual (Fx > 0 empurra para a frente; Fz > 0 para baixo)."""
    F = forcas(c, m, ifs)
    s, sg = F["seccao"], F["sinal"]
    xt, zt = s["xt"], s["zt"]

    def grupo(nome, fs):
        Fx, Fz = -sum(f[0] for f in fs), -sum(f[1] for f in fs)
        Mt = sum(-f[0] * (f[3] + zt) for f in fs)                    # horizontais: tombam
        Mr = sum(-f[1] * (f[2] - xt) for f in fs)                    # verticais: resistem
        return {"nome": nome, "Fx": Fx, "Fz": Fz, "Mtomb": Mt, "Mres": Mr, "x": Mr / Fz if abs(Fz) > 1e-6 else None,
                "z": Mt / Fx if abs(Fx) > 1e-6 else None}
    por = {q: [f for f in F["trechos"] if f["onde"] == q] for q in ("tardoz", "frente", "base")}
    fl = [grupo("Peso do muro", [(0.0, -F["W"], F["xg"], -F["zg"])]),
          grupo("Solo e água no tardoz", [v for f in por["tardoz"] for v in _vet(f, sg)])]
    if por["frente"]:
        fl.append(grupo("Solo e água na frente", [v for f in por["frente"] for v in _vet(f, sg)]))
    if F["livre"]:
        fl.append(grupo("Água livre na frente", F["livre"]))
    # água sob a base: a parte do NA da frente alivia o peso do muro (submerso); o que passa dela é a subpressão
    alivio, excesso = [], []
    for f in por["base"]:
        L, xm, ym = math.dist(f["A"], f["B"]), (f["A"][0] + f["B"][0]) / 2, (f["A"][1] + f["B"][1]) / 2
        u, u0 = f["N"] - f["E"], GAMMA_W * max(-ym - c["h2"], 0.0) * L
        alivio.append((u0 * f["n"][0], u0 * f["n"][1], xm, ym))
        excesso.append(((u - u0) * f["n"][0], (u - u0) * f["n"][1], xm, ym))
    sub = grupo("Subpressão na base", excesso)
    for q in (grupo("Alívio do peso pelo NA da frente", alivio), sub):
        if abs(q["Fz"]) > 1e-3 * F["W"]:
            fl.append(q)
    # tombamento: forças horizontais e subpressão tombam, verticais resistem (como no cálculo manual)
    ups = [f for f in fl if f is sub]
    Movr = sum(f["Mtomb"] for f in fl) - sum(f["Mres"] for f in ups)
    Mres = sum(f["Mres"] for f in fl if f is not sub)
    # base: resultante das tensões efetivas de contato
    eta, d = s["eta"], s["L"]
    N = sum(f["E"] for f in por["base"])
    b0 = (xt, -zt)
    tb = (math.cos(eta), -math.sin(eta))                            # da frente para trás, no plano da base
    a = sum(f["E"] * ((f["pE"][0] - b0[0]) * tb[0] + (f["pE"][1] - b0[1]) * tb[1]) for f in por["base"]) / N if N > 0 else 0.0
    T = sum(sg * f["S"] * (f["t"][0] * tb[0] + f["t"][1] * tb[1]) for f in por["base"])       # o solo segura o muro para trás
    e, Bef = d / 2 - a, 2 * min(a, d - a)
    r = {"forcas": fl, "residuo": F["residuo"], "equilibrio": F["residuo"]["rel"] <= EQ_MAX and F["residuo"]["rel_M"] <= EQ_MAX,
         "N": N, "T": T, "a": a, "e": e, "d": d, "Bef": Bef, "Mres": Mres, "Movr": Movr, "FS_o": Mres / Movr if Movr > 0 else math.inf,
         "H": sum(f["Fx"] for f in fl), "V": sum(f["Fz"] for f in fl)}
    if N <= 0 or Bef <= 0:
        return {**r, "instavel": True, "verificacoes": {}}
    tg, co = manual["tg"], manual["coesao"]
    Hres = N * tg + co * Bef
    if abs(e) <= d / 6:
        smax = N / d * (1 + 6 * abs(e) / d)
    else:
        smax = 2 * N / (3 * (d / 2 - abs(e)))
    cap = capacidade(c, s, N, max(T, 0.0), Bef)
    R = c["R"] if c["R_modo"] == "informada" else cap["R"]
    sig = N / Bef if c["tensao"] == "rectangle" else smax
    r.update(tg=tg, coesao=co, Hres=Hres, FS_s=Hres / T if T > 0 else math.inf, e_rel=abs(e) / s["B"], sig_ret=N / Bef, sig_max=smax, sigma=sig,
             R=R, FS_b=R / sig, instavel=False)
    r["secoes"] = secoes(c, s, F, sg, N, a)
    r["verificacoes"] = {"tombamento": r["FS_o"] >= c["FS_o"], "deslizamento": r["FS_s"] >= c["FS_s"], "excentricidade": r["e_rel"] <= c["e_adm"],
                         "capacidade": r["FS_b"] >= c["FS_b"], "secoes": all(x["ok"] for x in r["secoes"])}
    r["base"] = _perfil(por["base"], lambda x, y: (x - b0[0]) * tb[0] + (y - b0[1]) * tb[1])
    r["tardoz"] = []                                                # tensão horizontal por metro de altura
    for f in por["tardoz"]:
        dy = abs(f["t"][1])
        if dy > 0.05:
            px = [-(p[0] * f["n"][0] + sg * p[2] * f["t"][0]) / dy for p in f["p"]]
            r["tardoz"].append({"z0": -f["A"][1], "z1": -f["B"][1], "p0": px[0], "p1": px[1]})
    r["tardoz"].sort(key=lambda q: q["z0"])
    return r


def _perfil(fs, s_de):
    """Tensões de contato ao longo da base, da frente para trás."""
    out = []
    for f in fs:
        L = math.dist(f["A"], f["B"])
        out.append((s_de((f["A"][0] + f["B"][0]) / 2, (f["A"][1] + f["B"][1]) / 2), f["E"] / L, (f["N"] - f["E"]) / L, abs(f["S"]) / L))
    out.sort()
    return {"s": [o[0] for o in out], "sn_ef": [o[1] for o in out], "u": [o[2] for o in out], "tau": [o[3] for o in out]}


def secoes(c, s, F, sg, N, a):
    """Esforços nas mesmas seções do cálculo manual, com o que age no muro acima de cada uma."""
    rs, out = resistencias(c["material"]), []
    for z in c["juntas"] + [s["z_fuste"]]:
        tz = [p for p in s["tardoz"] if p[1] < z - 1e-9] + [(x_em(s["tardoz"], z), z)]
        fr = [p for p in s["face"] if p[1] < z - 1e-9] + [(x_em(s["face"], z), z)]
        A, xg, zg = area_cg(tz + fr[::-1])
        fs = [(0.0, -A * c["gama_muro"], xg, -zg)] + [f for f in F["livre"] if f[3] > -z]
        for f in F["trechos"]:
            if f["onde"] != "base" and f["pN"][1] > -z + 1e-6:
                fs += _vet(f, sg)
        xm = (tz[-1][0] + fr[-1][0]) / 2
        Nz, V = -sum(f[1] for f in fs), -sum(f[0] for f in fs)
        M = sum(-f[0] * (f[3] + z) for f in fs) - sum(-f[1] * (f[2] - xm) for f in fs)
        nome = "base do fuste" if abs(z - s["z_fuste"]) < 1e-9 else f"junta a {z:.2f} m".replace(".", ",")
        out.append(_tensoes(nome, tz[-1][0] - fr[-1][0], Nz, V, M, rs, z=z))
    p = ponta(c, s, N, a, rs)
    return out + ([p] if p else [])


def resumir(c, o, m, info, res, manual):
    """Junta tudo o que a tela e a memória mostram de uma rodada."""
    out = {"modelo": m["modelo"], "FS": res["FS"], "t_calc_s": info.get("t_calc_s"), "faltou": list(res["faltou"]), "avisos": [], "imagens": res["imagens"],
           "curva_msf": res["curva_msf"], "fases": [], "forcas": None}
    for f in res["fases"]:
        p = f["muro"]
        alt = p["topo"]["y"] - p["pe"]["y"]
        out["fases"].append({"nome": f["nome"], "u_topo": -1000 * p["topo"]["ux"], "u_pe": -1000 * p["pe"]["ux"], "rec_pe": -1000 * p["pe"]["uy"],
                             "rec_tras": -1000 * p["tras"]["uy"], "rot": -(p["topo"]["ux"] - p["pe"]["ux"]) / alt})
    if res["fases"]:
        out["superficie"] = res["fases"][-1].get("superficie")
    if res["interfaces"]:
        out["forcas"] = verificar(c, m, res["interfaces"], manual)
        if not out["forcas"]["equilibrio"]:
            q = out["forcas"]["residuo"]
            out["avisos"].append("as forças lidas nas interfaces não fecham o equilíbrio do muro (sobra de "
                                 f"{100 * max(q['rel'], q['rel_M']):.1f} %): ".replace(".", ",") + "não use os FS com as forças do PLAXIS desta rodada")
    cv = res["curva_msf"]
    if cv and len(cv["msf"]) >= 5:
        fim = cv["msf"][-5:]
        if (max(fim) - min(fim)) / max(fim) > 0.01:
            out["avisos"].append("a curva ΣMsf não tem patamar no fim da fase Safety: aumente os Max steps e confira o FS")
        elif len(cv["msf"]) >= 8:
            meio, ult = cv["u_mm"][len(cv["u_mm"]) // 2], cv["u_mm"][-1]
            out["local"] = abs(ult - meio) < 0.05 * max(abs(meio), 1e-9)
            if out["local"]:              # na ruptura do muro, o topo continua andando no patamar
                out["avisos"].append("no patamar da curva ΣMsf o muro parou de andar: a ruptura é de um trecho de solo longe dele, "
                                     "e o FS do muro é maior que este ΣMsf. Veja a figura do mecanismo")
    else:
        out["avisos"].append("a curva ΣMsf não foi lida: confira o patamar no Output")
    ver = {"global": res["FS"] is not None and res["FS"] >= c["FS_g"]}
    if o["u_max"]:
        ver["deslocamento"] = bool(out["fases"]) and abs(out["fases"][-1]["u_topo"]) <= o["u_max"]
    if o["forcas"] == "reprovam":
        ver["forcas"] = bool(out["forcas"] and out["forcas"]["equilibrio"] and out["forcas"]["verificacoes"] and all(out["forcas"]["verificacoes"].values()))
    out["verificacoes"], out["ok"] = ver, all(ver.values())
    return out
