"""Figuras da memória (PNG, coloridas): seção cotada, empuxos, tensões na base, estabilidade global e vista 3D."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from . import formas  # noqa: E402
from .calculo import Atras  # noqa: E402
from .caso import SEM_AGUA  # noqa: E402

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 10})
SOLOS = ("#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0")
CONCRETO, TERRA, AGUA = "#b8bcc2", "#c62828", "#1565c0"


def br(v, casas=2):
    t = f"{v:.{casas}f}"
    if t.startswith("-") and not t.strip("-0."):
        t = t[1:]                                    # sem "−0,00"
    return t.replace(".", ",").replace("-", "−")


def janela(s, at, folga=1.2):
    H = s["zr"]
    x1 = max(s["xr"], at.terreno[-1][0] if len(at.terreno) > 2 else 0) + folga * H
    return s["xt"] - 0.7 * H, x1, H * 1.35


def linha_terreno(s, at, zf, x0, x1):
    tras = [p for p in at.terreno if p[0] < x1] + [(x1, float(at.z_terreno(x1)))]
    return [(x0, zf)] , tras


def base_desenho(ax, c, s, at, lim=None, nomes=True):
    """Solo por camadas, muro, terreno, NA e sobrecarga. Eixo z para baixo."""
    x0, x1, zb = lim or janela(s, at)
    zf = s["zt"] - c["ff"]["h"]
    tras = [p for p in at.terreno if p[0] < x1] + [(x1, float(at.z_terreno(x1)))]
    # contorno do solo: frente até a face, muro por cima, terreno de trás
    contorno = [(x0, zf), (x_face(s, zf), zf)] + [p for p in s["face"][::-1] if p[1] < zf - 1e-9] + [(0.0, 0.0)] + tras + [(x1, zb), (x0, zb)]
    clip = plt.Polygon(contorno, closed=True, transform=ax.transData, facecolor="none", edgecolor="none")
    ax.add_patch(clip)
    topo = min(z for _, z in tras)
    for i, cm in enumerate(c["camadas"]):
        a, b = (topo if i == 0 else cm["z_topo"]), min(cm["z_base"], zb)
        if a >= zb:
            break
        f = ax.fill_between([x0, x1], a, b, color=SOLOS[i % len(SOLOS)], lw=0, zorder=1)
        f.set_clip_path(clip)
        if i:
            ln, = ax.plot([x0, x1], [a, a], color="#8a6d3b", lw=0.7, zorder=2)
            ln.set_clip_path(clip)
        zc = max(a, 0) + min(b - max(a, 0), 0.9) / 2
        if nomes:
            ax.text(x1 + 0.015 * (x1 - x0), zc, f"{cm['nome']}\nγ = {br(cm['gamma'], 1)}  φ′ = {br(cm['phi'], 1)}°  c′ = {br(cm['c'], 1)}",
                    ha="left", va="center", fontsize=8, zorder=6)
    ax.add_patch(plt.Polygon(s["pts"], closed=True, facecolor=CONCRETO, edgecolor="black", lw=1.3, zorder=4))
    ax.plot([x0, x_face(s, zf)], [zf, zf], color="#5d4037", lw=1.4, zorder=5)
    ax.plot(*zip(*tras), color="#5d4037", lw=1.4, zorder=5)
    for h, a, b in ((c["h1"], x_tardoz(s, c["h1"]), x1), (c["h2"], x0, x_face(s, c["h2"]))):
        if h < min(SEM_AGUA, zb):
            ax.plot([a, b], [h, h], color=AGUA, lw=1.1, ls=(0, (6, 3)), zorder=5)
            xm = b - 0.12 * (x1 - x0) if b == x1 else a + 0.05 * (x1 - x0)
            ax.plot(xm, h - 0.04 * zb, marker="v", color=AGUA, ms=6, zorder=6)
            ax.text(xm, h + 0.02 * zb, "NA " + br(h) + " m", color=AGUA, ha="center", va="top", fontsize=8, zorder=6)
    if c["q"] > 0:
        xs = np.linspace(0.05, x1, 14)
        dz = 0.10 * zb
        ys = np.array([float(at.z_terreno(x)) for x in xs])
        ax.plot(xs, ys - dz, color=TERRA, lw=0.9)
        for x, z in zip(xs, ys):
            ax.annotate("", (x, z - 0.01 * zb), (x, z - dz), arrowprops=dict(arrowstyle="-|>", color=TERRA, lw=0.8, mutation_scale=7))
        ax.text(xs[-4], ys.min() - dz * 1.15, f"q = {br(c['q'], 1)} kPa", color=TERRA, ha="center", va="bottom", fontsize=9)
    ax.set_xlim(x0, x1)
    ax.set_ylim(zb, min(topo, 0) - 0.2 * zb)
    ax.set_aspect("equal")
    ax.axis("off")
    return x0, x1, zb


def x_face(s, z):
    from .calculo import x_em
    return s["face"][-1][0] if z >= s["zt"] else x_em(s["face"], max(z, 0))


def x_tardoz(s, z):
    from .calculo import x_em
    return s["tardoz"][-1][0] if z >= s["zr"] else x_em(s["tardoz"], max(z, 0))


def cota(ax, a, b, txt, vertical=False, des=0.0, fs=9):
    ax.annotate("", a, b, arrowprops=dict(arrowstyle="<->", color="black", lw=0.8, shrinkA=0, shrinkB=0, mutation_scale=8), zorder=8)
    x, z = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    if vertical:
        ax.text(x - 0.02 + des, z, txt, rotation=90, ha="right", va="center", fontsize=fs, zorder=8)
    else:
        ax.text(x, z - 0.02 + des, txt, ha="center", va="bottom", fontsize=fs, zorder=8)


def _salvar(fig, arq):
    fig.savefig(arq, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(arq)


def _cotas_forma(ax, g, s, d):
    """Cotas com o nome do campo do GEO5 (k1 a k9, s1 a s4), nos mesmos lugares do desenho editável da interface."""
    caixa = dict(facecolor="white", edgecolor="none", alpha=0.85, pad=0.8)
    xe, xd = s["xt"] - 1.6 * d, max(x for x, _ in s["pts"]) + (3.4 if "s4" in g else 1.0) * d
    fino = dict(color="black", lw=0.5, zorder=7)
    for q in formas.cotas(g, s):
        (x0, z0), (x1, z1), k = q["a"], q["b"], q["campo"]
        nome = f"{k} = {br(g[k])}"
        if q["tipo"] == "i":
            v = "vertical" if k != "s2" and not g[k] else "horizontal" if not g[k] else f"1:{br(g[k])}" if k == "s2" else f"{br(g[k])}:1"
            if k == "s2":
                ax.text((x0 + x1) / 2, (z0 + z1) / 2 + 0.25 * d, f"{k} {v}", ha="center", va="top", fontsize=7.5, zorder=9)
            else:
                esq = x0 <= s["face"][0][0] + 1e-9 and k == "s1"
                ax.text((x0 + x1) / 2 + (-0.15 if esq else 0.15) * d, (z0 + z1) / 2, f"{k} {v}", ha="right" if esq else "left", va="center",
                        fontsize=7.5, bbox=caixa, zorder=9)
        elif q["tipo"] in ("h", "hb"):
            alto = {"k1": 1.0 if "k7" in g and "k9" in g else 0.45, "k7": 0.35}.get(k, 0.35) * d
            z = z0 + (0.9 * d if k == "k4" else -alto)
            for x in (x0, x1):
                ax.plot([x, x], [z0, z], **fino)
            cota(ax, (x0, z), (x1, z), "", fs=8)
            curta = x1 - x0 < 1.6 * d
            ax.text(x1 + 0.1 * d if curta and k in ("k6", "k7") else x0 - 0.1 * d if curta and k == "k5" else (x0 + x1) / 2, z - (0 if curta and k in ("k5", "k6", "k7") else 0.1 * d), nome,
                    ha="left" if curta and k in ("k6", "k7") else "right" if curta and k == "k5" else "center",
                    va="center" if curta and k in ("k5", "k6", "k7") else "bottom", fontsize=7.5, bbox=caixa, zorder=9)
        else:
            x = xe if q["tipo"] == "v" else xd
            for a, z in ((x0, z0), (x1, z1)):
                ax.plot([a, x], [z, z], **fino)
            cota(ax, (x, z0), (x, z1), "", fs=8)
            ax.text(x + (-0.12 if q["tipo"] == "v" else 0.12) * d, (z0 + z1) / 2, nome, ha="right" if q["tipo"] == "v" else "left", va="center",
                    fontsize=7.5, bbox=caixa, zorder=9)


def secao(c, s, arq):
    """Seção do muro com cotas de todos os vértices (projeções horizontais e verticais)."""
    at = Atras(c)
    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    H, d = s["zr"], 0.09 * s["zr"]
    base_desenho(ax, c, s, at, (s["xt"] - 0.45 * H, s["xr"] + 0.75 * H, 1.5 * H))
    xs = sorted({round(x, 3) for x, _ in s["pts"]})
    zc = max(H, s["zt"]) + 2.1 * d
    if c["geometria"]["forma"] != "geral":
        _cotas_forma(ax, c["geometria"], s, d)
        if c["geometria"]["forma"] != 10:                    # no trapézio, k4 já é a largura da base
            cota(ax, (s["xt"], zc), (s["xr"], zc), f"B = {br(s['B'])} m")
        return _salvar(fig, arq)
    for i, (a, b) in enumerate(zip(xs[:-1], xs[1:])):
        if b - a > 0.02:
            cota(ax, (a, zc), (b, zc), "", fs=8)
            baixo = b - a < 0.16 * H and i % 2              # cotas curtas alternam acima e abaixo da linha
            ax.text((a + b) / 2, zc + (0.15 if baixo else -0.15) * d, br(b - a), ha="center", va="top" if baixo else "bottom", fontsize=8, zorder=8)
    cota(ax, (xs[0], zc + 1.9 * d), (xs[-1], zc + 1.9 * d), f"B = {br(xs[-1] - xs[0])} m")
    for x in xs:
        ax.plot([x, x], [zc - 0.4 * d, zc + 0.3 * d], color="black", lw=0.5, zorder=8)
    zs = sorted({round(z, 3) for _, z in s["face"]})
    xc = s["xt"] - 1.6 * d
    for a, b in zip(zs[:-1], zs[1:]):
        if b - a > 0.02:
            cota(ax, (xc, a), (xc, b), br(b - a), True, fs=8)
    ax.plot(0, 0, "o", color=TERRA, ms=4, zorder=9)
    ax.text(0.03 * H, 0.03 * H, "[0; 0]", color=TERRA, fontsize=8, va="top", zorder=9)
    return _salvar(fig, arq)


def empuxos(c, r, arq):
    """Paramento de cálculo, cunha de terra, diagrama de pressões horizontais e forças."""
    s, at = r["seccao"], Atras(c)
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(9.2, 4.8), gridspec_kw={"width_ratios": [1.35, 1]})
    base_desenho(ax, {**c, "q": 0}, s, at, nomes=False)
    for cu in r["cunhas"]:
        ax.add_patch(plt.Polygon(cu["poligono"], closed=True, facecolor="#ffb74d", edgecolor="#e65100", lw=1.2, alpha=0.75, zorder=4.5))
    H = s["zr"]
    fmax = max(math.hypot(f["Fx"], f["Fz"]) for f in r["forcas"])
    cores = {"Weight - wall": "#212121", "Weight - earth wedge": "#e65100", "Active pressure": TERRA, "q": "#ad1457",
             "Water pressure": AGUA, "Uplift pressure": "#00838f", "FF resistance": "#2e7d32"}
    nomes = {"Weight - wall": "peso do muro", "Weight - earth wedge": "peso da cunha de terra", "Active pressure": "empuxo ativo",
             "q": "empuxo da sobrecarga q", "Water pressure": "água", "Uplift pressure": "subpressão", "FF resistance": "resistência da frente"}
    for f in r["forcas"]:
        m = math.hypot(f["Fx"], f["Fz"])
        if m < 1e-6:
            continue
        x = (f["x"] if f["x"] is not None else 0) + s["xt"]
        z = (f["z"] if f["z"] is not None else -0.45 * H) + s["zt"]
        if f["nome"] in ("Active pressure", "q") and f["x"] is None:
            x = 0
        L = (0.12 + 0.33 * m / fmax) * H
        dx, dz = -f["Fx"] / m * L, f["Fz"] / m * L       # empuxo positivo aponta para a frente (x negativo)
        ax.annotate("", (x, z), (x - dx, z - dz), arrowprops=dict(arrowstyle="-|>", color=cores[f["nome"]], lw=2, mutation_scale=13), zorder=9)
        ax.plot([], [], color=cores[f["nome"]], lw=2, label=f"{nomes[f['nome']]}: Fx = {br(f['Fx'])}, Fz = {br(f['Fz'])} kN/m")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.02), fontsize=8, frameon=False, ncol=1)
    pr = r["pressoes"]
    ax2.plot([0, 0], [0, H], color="black", lw=1)
    zs, ps = [], []
    for p in pr:
        k = math.cos(math.radians(p["alfa"] + p["delta"])) / math.cos(math.radians(p["alfa"]))
        zs += [p["z0"], p["z1"]]
        ps += [p["p0"] * k, p["p1"] * k]
    ax2.fill_betweenx(zs, 0, ps, color="#ef9a9a", alpha=0.6, lw=0)
    ax2.plot(ps, zs, color=TERRA, lw=1.6, label="componente horizontal do empuxo ativo (com q)")
    i = int(np.argmax(ps))
    ax2.plot(ps[i], zs[i], "o", color=TERRA, ms=5)
    ax2.annotate(f"máx. {br(ps[i])} kPa\nz = {br(zs[i])} m", (ps[i], zs[i]), textcoords="offset points", xytext=(9, 12), ha="left", va="center", fontsize=9)
    ax2.set_xlim(0, 1.6 * max(max(ps), 1e-6))
    if c["h1"] < s["zr"]:
        zw = [c["h1"], min(max(c["h2"], c["h1"]), H), H]
        pw = [0, 10 * (zw[1] - zw[0]), 10 * (zw[1] - zw[0])]
        ax2.plot(pw, zw, color=AGUA, lw=1.5, label="água (atrás menos frente)")
    ax2.set_ylim(H * 1.03, min(0, min(zs)) - 0.03 * H)
    ax2.set_xlabel("tensão horizontal (kPa)")
    ax2.set_ylabel("z (m)")
    for e in (ax2.xaxis, ax2.yaxis):
        e.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−"))
    ax2.grid(alpha=0.3)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), fontsize=8, frameon=False)
    return _salvar(fig, arq)


def tensoes_base(c, r, arq):
    s = r["seccao"]
    d, a, N = r["d"], r["a"], r["N"]
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    ax.add_patch(plt.Rectangle((0, -0.12), d, 0.12, facecolor=CONCRETO, edgecolor="black"))
    e = d / 2 - a
    if e >= 0:
        smax, smin, L = r["sig_max"], r["sig_min"], d if r["sig_min"] > 0 else min(3 * a, d)
        xs, ts = [0, L], [smax, smin]
    else:
        L = d if r["sig_min"] > 0 else min(3 * (d - a), d)
        xs, ts = [d - L, d], [r["sig_min"], r["sig_max"]]
    m = max(r["sig_max"], r["sig_ret"])
    k = 0.8 / m
    ax.fill([xs[0], *xs, xs[1]], [0, ts[0] * k, ts[1] * k, 0], color="#90caf9", alpha=0.6, lw=0)
    ax.plot([xs[0], *xs, xs[1]], [0, ts[0] * k, ts[1] * k, 0], color=AGUA, lw=1.4, label=f"linear: σmáx = {br(r['sig_max'])} kPa; σmín = {br(r['sig_min'])} kPa")
    x0 = 0 if e >= 0 else d - r["Bef"]
    ax.plot([x0, x0, x0 + r["Bef"], x0 + r["Bef"]], [0, r["sig_ret"] * k, r["sig_ret"] * k, 0], color=TERRA, lw=1.4, ls="--",
            label=f"retangular (d − 2e = {br(r['Bef'])} m): σ = {br(r['sig_ret'])} kPa")
    ax.annotate("", (a, -0.12), (a, -0.45), arrowprops=dict(arrowstyle="-|>", color="black", lw=2))
    ax.text(a + 0.02 * d, -0.42, f"N = {br(N)} kN/m", fontsize=9)
    ax.axvline(d / 2, color="#777", lw=0.7, ls=":")
    ax.text(d / 2, 0.93, f"e = {br(e)} m   d = {br(d)} m", ha="center", fontsize=9)
    ax.text(0, -0.2, "frente", ha="center", fontsize=8)
    ax.text(d, -0.2, "trás", ha="center", fontsize=8)
    ax.set_xlim(-0.06 * d, 1.06 * d)
    ax.set_ylim(1.02, -0.5)
    ax.axis("off")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.0), fontsize=9, frameon=False)
    return _salvar(fig, arq)


def global_(c, s, g, arq):
    at = Atras(c)
    H = s["zr"]
    lim = (min(g["xa"], s["xt"]) - 0.4 * H, g["xb"] + 0.6 * H, max(g["zc"] + g["R"], H) + 0.25 * H)
    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    base_desenho(ax, c, s, at, lim)
    x = np.linspace(g["xa"], g["xb"], 200)
    z = g["zc"] + np.sqrt(np.maximum(g["R"] ** 2 - (x - g["xc"]) ** 2, 0))
    ax.plot(x, z, color=TERRA, lw=1.8, zorder=7, label=f"círculo crítico: FS = {br(g['FS'])}; centro ({br(g['xc'])}; {br(g['zc'])}) m; R = {br(g['R'])} m")
    for e in np.linspace(g["xa"], g["xb"], 21)[1:-1]:
        zz = g["zc"] + math.sqrt(max(g["R"] ** 2 - (e - g["xc"]) ** 2, 0))
        zt = c_topo(c, s, at, e)
        ax.plot([e, e], [zt, zz], color=TERRA, lw=0.4, zorder=6.5)
    if g["zc"] > ax.get_ylim()[1] - 1.5 * H:
        ax.plot(g["xc"], g["zc"], "+", color=TERRA, ms=9)
        ax.set_ylim(lim[2], min(ax.get_ylim()[1], g["zc"] - 0.2 * H))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.0), fontsize=9, frameon=False)
    return _salvar(fig, arq)


def c_topo(c, s, at, x):
    zf = s["zt"] - c["ff"]["h"]
    solo = float(at.z_terreno(x)) if x > 0 else zf
    muro = [z0 + (x - x0) * (z1 - z0) / (x1 - x0) for (x0, z0), (x1, z1) in zip(s["pts"], s["pts"][1:] + s["pts"][:1])
            if min(x0, x1) <= x <= max(x0, x1) and abs(x1 - x0) > 1e-9]
    return min([solo] + muro)


# ------------------------------------------------------------------ vista 3D
def vista3d(c, s, arq, largura=None, giro=35, altura=24):
    """Corte extrudado em projeção axonométrica, como a vista 3D do GEO5: face do muro em cinza, lados cortados coloridos."""
    at = Atras(c)
    H = s["zr"]
    x0, x1, zb = janela(s, at, 0.8)
    L = largura or 1.4 * H
    a, e = math.radians(giro), math.radians(altura)

    def P(x, z, y):
        return x * math.cos(a) - y * math.sin(a), -z * math.cos(e) - (x * math.sin(a) + y * math.cos(a)) * math.sin(e) * -1

    fig, ax = plt.subplots(figsize=(6.6, 5.0))
    zf = s["zt"] - c["ff"]["h"]
    tras = [p for p in at.terreno if p[0] < x1] + [(x1, float(at.z_terreno(x1)))]
    face = [p for p in s["face"] if p[1] < zf - 1e-9] + [(x_face(s, zf), zf)]
    # superfícies de topo e de frente (visíveis de cima e da frente), da mais funda para a mais próxima
    sup = [("solo", (x0, zf), face[-1])] + [("muro", q, p) for p, q in zip(face, face[1:])] + [("muro", face[0], (0.0, 0.0))]
    sup += [("solo", p, q) for p, q in zip(tras, tras[1:])]
    cores = {"solo": "#efe0a8", "muro": "#c3c6cb"}
    from .calculo import cortar
    for tipo, p, q in sorted(sup, key=lambda t: -(t[1][0] + t[2][0])):
        if tipo == "muro" and abs(p[1] - q[1]) < 1e-9:
            cor = "#d9dbdf"
        else:
            cor = cores[tipo]
        ax.fill(*zip(P(*p, 0), P(*q, 0), P(*q, L), P(*p, L)), facecolor=cor, edgecolor="#d32f2f" if tipo == "muro" else "#8a6d3b", lw=1.2 if tipo == "muro" else 0.7)
    solo = [(x0, zf)] + [face[-1]] + [(0.0, 0.0)] * 0 + face[::-1][1:] + tras + [(x1, zb), (x0, zb)]
    topo = min(z for _, z in tras)
    for i, cm in enumerate(c["camadas"]):
        za, zz = (topo if i == 0 else cm["z_topo"]), min(cm["z_base"], zb)
        if za >= zb:
            break
        f = cortar(cortar(solo, za, True), zz, False)
        if len(f) > 2:
            ax.fill(*zip(*(P(x, z, 0) for x, z in f)), facecolor=SOLOS[i % len(SOLOS)], edgecolor="#8a6d3b", lw=0.7)
    ax.fill(*zip(*(P(x, z, 0) for x, z in s["pts"])), facecolor="#ef5350", edgecolor="#7f0000", lw=1.4)
    for i, (x, z) in enumerate(s["pts"], 1):
        X, Y = P(x, z, 0)
        ax.plot(X, Y, "o", color="#0d1b7a", ms=3.5)
        ax.annotate(str(i), (X, Y), textcoords="offset points", xytext=(5, 4), fontsize=8, color="#0d1b7a")
    X, Y = P(0, 0, 0)
    u = 0.22 * H
    for (xx, zz), n in (((u, 0), "x"), ((0, u), "z")):
        X2, Y2 = P(xx, zz, 0)
        ax.annotate("", (X2, Y2), (X, Y), arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2))
        ax.text(X2, Y2, " " + n, fontsize=9)
    ax.set_aspect("equal")
    ax.axis("off")
    return _salvar(fig, arq)


def tudo(c, r, g, pasta):
    pasta = Path(pasta)
    s = r["seccao"]
    out = {"secao": secao(c, s, pasta / "fig_secao.png"), "3d": vista3d(c, s, pasta / "fig_3d.png")}
    out["empuxos"] = empuxos(c, r, pasta / "fig_empuxos.png")
    if r.get("sigma"):
        out["base"] = tensoes_base(c, r, pasta / "fig_base.png")
    if g:
        out["global"] = global_(c, s, g, pasta / "fig_global.png")
    return out
