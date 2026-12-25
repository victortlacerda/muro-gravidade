"""Figuras da memória do PLAXIS: modelo, fases, deslocamentos, tensões de contato, recalque e curva ΣMsf.
Legenda sempre fora das curvas e o maior valor de cada uma marcado."""
from __future__ import annotations

import math
from pathlib import Path

from ..croquis import AGUA, CONCRETO, SOLOS, TERRA, _salvar, br, np, plt
from ..caso import GAMMA_W
from . import modelo

VERDE, ROXO, LARANJA = "#2e7d32", "#6a1b7a", "#e65100"


def _eixos(ax, x, y):
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    for e in (ax.xaxis, ax.yaxis):
        e.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−"))
    ax.grid(alpha=0.3)


def _marca(ax, x, y, txt, cor, xy=(8, 8)):
    ax.plot(x, y, "o", color=cor, ms=5, zorder=8)
    ax.annotate(txt, (x, y), textcoords="offset points", xytext=xy, fontsize=8.5, color=cor, zorder=9,
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.8, pad=0.6))


def _legenda(ax, y=-0.2, n=2):
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, y), fontsize=8.5, frameon=False, ncol=n)


def _desenhar(ax, m, ate=None, q=True, agua=None, malha=True):
    """Blocos de solo até a etapa 'ate' (None: todos), muro, cargas e NA."""
    for r in m["regioes"]:
        if ate is not None and not (r["etapa"] == "inicial" or r["etapa"] == "muro" and ate >= -1 or isinstance(r["etapa"], int) and r["etapa"] <= ate):
            continue
        ax.add_patch(plt.Polygon(r["pts"], closed=True, facecolor=SOLOS[r["camada"] % len(SOLOS)], edgecolor="#8a6d3b" if malha else "none", lw=0.6))
    if ate is None or ate >= -1:
        ax.add_patch(plt.Polygon(m["muro"], closed=True, facecolor=CONCRETO, edgecolor="black", lw=1.1, zorder=4))
    H = -m["y0"]
    if q and m["q"] > 0:
        for (xa, ya), (xb, yb) in m["retas_q"]:
            for i in range(max(2, int((xb - xa) / (0.18 * H)) + 1)):
                x = xa + (xb - xa) * i / max(1, int((xb - xa) / (0.18 * H)))
                if x <= xb + 1e-9:
                    y = ya + (yb - ya) * (x - xa) / (xb - xa)
                    ax.annotate("", (x, y), (x, y + 0.16 * H), arrowprops=dict(arrowstyle="-|>", color=TERRA, lw=0.7, mutation_scale=6), zorder=6)
    if m["q_frente"] > 0 and (ate is None or ate >= 0):
        a, b = m["x_frente"]
        for x in np.arange(b - 0.03 * H, a, -0.23 * H):
            ax.annotate("", (x, m["yf"]), (x, m["yf"] + 0.12 * H), arrowprops=dict(arrowstyle="-|>", color=LARANJA, lw=0.7, mutation_scale=6), zorder=6)
    if agua:
        ax.plot(*zip(*agua), color=AGUA, lw=1.1, ls=(0, (6, 3)), zorder=6)
    ax.set_aspect("equal")


def modelo_(m, arq):
    xmin, ymin, xmax, ymax = m["contorno"]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.4, 7.6), gridspec_kw={"height_ratios": [1, 1.15]})
    H = -m["y0"]
    for ax in (a1, a2):
        _desenhar(ax, m, agua=m["na_final"] or m["na_inicial"])
        for k in m["contatos"]:
            ax.plot(*zip(k["a"], k["b"]), color={"base": ROXO, "tardoz": VERDE, "frente": LARANJA}[k["onde"]], lw=2.4, zorder=5)
        for k in m["apoios"]:
            ax.plot(*zip(k["a"], k["b"]), color="#0d47a1", lw=3, zorder=5)
    a1.set_xlim(xmin, xmax)
    a1.set_ylim(ymin, ymax + 0.35 * H)
    _eixos(a1, "x (m)", "y (m)")
    a1.grid(False)
    a1.set_title("Model contour e blocos de solo", fontsize=9.5)
    a2.set_xlim(m["pontos"]["pe"][0] - 0.6 * H, max(m["pontos"]["tras"][0], 0) + 0.9 * H)
    a2.set_ylim(m["y0"] - 0.45 * H, 0.35 * H + min(ymax, 0.5 * H))
    _eixos(a2, "x (m)", "y (m)")
    a2.grid(False)
    a2.set_title("Junto ao muro: interfaces e cargas", fontsize=9.5)
    leg = {"base": ("interface da base", ROXO), "tardoz": ("interface do tardoz", VERDE), "frente": ("interface da frente", LARANJA)}
    for q in dict.fromkeys(k["onde"] for k in m["contatos"]):
        a2.plot([], [], color=leg[q][1], lw=2.4, label=leg[q][0])
    if m["q"] > 0:
        a2.plot([], [], color=TERRA, lw=1, label=f"Line load, q = {br(m['q'], 1)} kPa")
    if m["q_frente"] > 0:
        a2.plot([], [], color=LARANJA, lw=1, label=f"Line load na frente, {br(m['q_frente'], 1)} kPa")
    if m["na_final"] or m["na_inicial"]:
        a2.plot([], [], color=AGUA, lw=1.1, ls="--", label="Water level")
    if m["apoios"]:
        a2.plot([], [], color="#0d47a1", lw=3, label="Line displacement (ux fixo)")
    _legenda(a2, -0.16, 3)
    fig.tight_layout()
    return _salvar(fig, arq)


def fases_(m, arq):
    fs = [("Fase inicial", None, "K0 procedure")] + modelo.fases(m)
    nc, H = 3, -m["y0"]
    nl = math.ceil(len(fs) / nc)
    fig, axs = plt.subplots(nl, nc, figsize=(7.6, 2.3 * nl), squeeze=False)
    n = len(m["camadas_aterro"])
    for ax, (ident, que, _) in zip(axs.flat, fs):
        ate = -2 if que is None else -1 if que == "muro" else que if isinstance(que, int) else n
        _desenhar(ax, m, ate, q=que in ("q", "agua", "safety"), malha=False,
                  agua=(m["na_final"] if que in ("agua", "safety") and m["na_final"] else m["na_inicial"]))
        ax.set_xlim(m["pontos"]["pe"][0] - 0.7 * H, 1.6 * H)
        ax.set_ylim(m["y0"] - 0.5 * H, m["contorno"][3] + 0.25 * H)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(ident, fontsize=8.5)
    for ax in axs.flat[len(fs):]:
        ax.axis("off")
    fig.tight_layout()
    return _salvar(fig, arq)


def deslocamentos(v, arq):
    fs = v["fases"]
    x = range(len(fs))
    n1 = sum(f["nome"].endswith("_muro") for f in fs)        # a fase do muro não emenda: os deslocamentos zeram no início do aterro
    fig, ax = plt.subplots(figsize=(6.8, 3.4))
    for k, rot, cor, ls in (("u_topo", "topo do muro, horizontal (+ para a frente)", TERRA, "-"), ("u_pe", "pé do muro, horizontal (+ para a frente)", LARANJA, "-"),
                            ("rec_pe", "recalque do pé", AGUA, "--"), ("rec_tras", "recalque do canto de trás", VERDE, "--")):
        y = [f[k] for f in fs]
        ax.plot(x[n1:], y[n1:], color=cor, ls=ls, marker=".", lw=1.5, label=rot)
        ax.plot(x[:n1], y[:n1], color=cor, ls="none", marker=".")
        if k == "u_topo":
            i = max(x[n1:] or x, key=lambda i: abs(y[i]))
            _marca(ax, i, y[i], f"{br(y[i], 1)} mm", cor, (-14, 9))
    ax.margins(x=0.09, y=0.12)
    ax.set_xticks(list(x), [f["nome"].replace("_", "\n", 1) for f in fs], fontsize=7.5)
    _eixos(ax, "", "deslocamento (mm)")
    ax.xaxis.set_major_formatter(plt.FixedFormatter([f["nome"].replace("_", "\n", 1) for f in fs]))
    _legenda(ax, -0.22)
    return _salvar(fig, arq)


def recalque(v, arq):
    s = v.get("superficie")
    if not s or len(s["x"]) < 3:
        return None
    y = [-1000 * u for u in s["uy"]]
    fig, ax = plt.subplots(figsize=(6.8, 2.9))
    ax.plot(s["x"], y, color=AGUA, lw=1.6)
    i = max(range(len(y)), key=lambda i: abs(y[i]))
    _marca(ax, s["x"][i], y[i], f"{br(y[i], 1)} mm em x = {br(s['x'][i])} m", AGUA, (-100 if s["x"][i] > (s["x"][0] + s["x"][-1]) / 2 else 8, 12))
    ax.margins(y=0.14)
    ax.invert_yaxis()
    _eixos(ax, "distância do topo do tardoz (m)", "recalque (mm)")
    return _salvar(fig, arq)


def contato(v, r, h1, arq):
    """Tensões lidas nas interfaces: horizontal no tardoz (com a do cálculo manual ao lado) e normal na base."""
    F = v["forcas"]
    if not F or not F.get("base"):
        return None
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.8, 4.0))
    ps, zs = [], []
    for t in F["tardoz"]:
        ps += [t["p0"], t["p1"]]
        zs += [t["z0"], t["z1"]]
    a1.plot(ps, zs, color=TERRA, lw=1.5, label="PLAXIS, no tardoz (solo e água)")
    if ps:
        i = max(range(len(ps)), key=lambda i: ps[i])
        _marca(a1, ps[i], zs[i], f"{br(ps[i], 1)} kPa, z = {br(zs[i])} m", TERRA, (8, -3))
    pm, zm = [], []
    for p in r["pressoes"]:
        k = math.cos(math.radians(p["alfa"] + p["delta"])) / math.cos(math.radians(p["alfa"]))
        zq = sorted({p["z0"], p["z1"]} | ({h1} if p["z0"] < h1 < p["z1"] else set()))
        for z in zq:                                     # a leitura do PLAXIS é total: soma aqui a água de trás
            f = (z - p["z0"]) / (p["z1"] - p["z0"]) if p["z1"] > p["z0"] else 0
            pm.append((p["p0"] + (p["p1"] - p["p0"]) * f) * k + GAMMA_W * max(0.0, z - h1))
        zm += zq
    a1.plot(pm, zm, color="#555", lw=1.2, ls="--", label="cálculo manual, empuxo ativo" + (" e água" if zm and max(zm) > h1 else "") + (" no plano da cunha" if r["cunhas"] else ""))
    a1.margins(y=0.09)
    a1.set_xlim(min(0, *ps, *pm) - 0.05 * max(*ps, *pm, 1), 1.75 * max(*ps, *pm, 1))         # folga para o rótulo do máximo
    a1.invert_yaxis()
    _eixos(a1, "tensão horizontal (kPa)", "z (m)")
    _legenda(a1, -0.17, 1)
    b = F["base"]
    a2.plot(b["s"], b["sn_ef"], color=ROXO, lw=1.5, label="tensão normal efetiva σ′n")
    i = max(range(len(b["s"])), key=lambda i: b["sn_ef"][i])
    _marca(a2, b["s"][i], b["sn_ef"][i], f"{br(b['sn_ef'][i], 1)} kPa", ROXO)
    a2.plot(b["s"], b["tau"], color=LARANJA, lw=1.3, label="tensão cisalhante τ")
    if max(b["u"]) > 0.5:
        a2.plot(b["s"], b["u"], color=AGUA, lw=1.3, label="poropressão u")
    a2.margins(x=0.06, y=0.13)
    a2.set_ylim(bottom=min(0, min(b["sn_ef"])))
    _eixos(a2, "distância do bordo da frente da base (m)", "tensão na base (kPa)")
    _legenda(a2, -0.17, 1)
    fig.tight_layout()
    return _salvar(fig, arq)


def msf(v, exigido, arq):
    c = v["curva_msf"]
    if not c:
        return None
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    u, s = c["u_mm"], c["msf"]
    lim = 6 * u[c["patamar"]] if "patamar" in c else u[-1]         # o resto do patamar é reto e só espremeria a subida da curva
    n = max(sum(x <= lim for x in u), c.get("patamar", 0) + 1)
    corta = n < len(u)
    u, s = u[:n], s[:n]
    ax.plot(u, s, color=ROXO, lw=1.6, label="ΣMsf" + (f" (o patamar segue até {br(c['u_mm'][-1] / 1000, 1)} m)" if corta else ""))
    ax.axhline(exigido, color=TERRA, lw=1, ls="--", label=f"mínimo exigido = {br(exigido)}")
    _marca(ax, u[-1], s[-1], f"FS = {br(v['FS'])}", ROXO, (-14, 9))
    ax.margins(x=0.07, y=0.13)
    _eixos(ax, "deslocamento total do topo do muro (mm)", "ΣMsf")
    _legenda(ax, -0.2)
    return _salvar(fig, arq)


def tudo(v, r, c, pasta):
    pasta, k = Path(pasta), v["modelo"]
    out = {"modelo": modelo_(v["m"], pasta / f"fig_plaxis_modelo_{k}.png"), "fases": fases_(v["m"], pasta / f"fig_plaxis_fases_{k}.png")}
    if v.get("erro"):
        return out
    if v["fases"]:
        out["deslocamentos"] = deslocamentos(v, pasta / f"fig_plaxis_deslocamentos_{k}.png")
        out["recalque"] = recalque(v, pasta / f"fig_plaxis_recalque_{k}.png")
    out["contato"] = contato(v, r, c["h1"], pasta / f"fig_plaxis_contato_{k}.png")
    out["msf"] = msf(v, c["FS_g"], pasta / f"fig_plaxis_msf_{k}.png")
    return out
