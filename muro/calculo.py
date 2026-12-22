"""Cálculo próprio do muro de gravidade, com as hipóteses do GEO5 na configuração Brasil.

Empuxo ativo de Coulomb: σa = σz·Ka − 2c'·Kac (sem tração). Quando a base tem talão (k6 > 0) forma-se uma cunha de
terra: o empuxo age no plano que sobe do canto do talão (tardoz virtual, atrito δ = φ') e o peso da cunha entra como
carga; acima do ponto em que o plano encontra o muro, age no tardoz real com δ do solo.

Convenções: Fx > 0 empurra o muro para a frente (instabiliza); Fz > 0 para baixo; x medido do bordo da frente da base
(ponto de giro) e z para baixo a partir do mesmo ponto (como no relatório do GEO5)."""
from __future__ import annotations

import math

from .caso import GAMMA_W, SEM_AGUA, camada, seccao


# ------------------------------------------------------------------ polígonos
def area_cg(p):
    A = Cx = Cz = 0.0
    for (x0, z0), (x1, z1) in zip(p, p[1:] + p[:1]):
        k = x0 * z1 - x1 * z0
        A, Cx, Cz = A + k, Cx + (x0 + x1) * k, Cz + (z0 + z1) * k
    if abs(A) < 1e-12:
        return 0.0, 0.0, 0.0
    return abs(A) / 2, Cx / (3 * A), Cz / (3 * A)


def cortar(p, z, abaixo):
    """Parte do polígono abaixo (z maior) ou acima da horizontal z."""
    s = 1 if abaixo else -1
    out = []
    for (x0, z0), (x1, z1) in zip(p, p[1:] + p[:1]):
        a, b = s * (z0 - z), s * (z1 - z)
        if a >= 0:
            out.append((x0, z0))
        if a * b < 0:
            t = a / (a - b)
            out.append((x0 + t * (x1 - x0), z))
    return out


# ------------------------------------------------------------------ coeficientes
def ka_coulomb(phi, delta, alfa, beta):
    raiz = math.sqrt(max(math.sin(phi + delta) * math.sin(phi - beta) / (math.cos(alfa + delta) * math.cos(alfa - beta)), 0))
    return math.cos(phi - alfa) ** 2 / (math.cos(alfa) ** 2 * math.cos(alfa + delta) * (1 + raiz) ** 2)


def kac_coulomb(phi, delta, alfa, beta, ka):
    if alfa >= math.pi / 4:
        return math.sqrt(ka)
    return math.cos(phi) * math.cos(beta) * (1 + math.tan(alfa) * math.tan(beta)) / (1 + math.sin(phi + delta + alfa - beta))


def angulo_cunha(phi, beta, c=0.0, gama=0.0, h=0.0, q=0.0):
    """Ângulo ϑas do plano da cunha com a horizontal: ϑas = 90° + φ' − ϑa, com ϑa = φ' + ε (plano de ruptura ativo,
    fórmula do GEO5 com α = 0 e δ = β; sem coesão e terreno horizontal dá 45° + φ'/2)."""
    al, de, B = 0.0, beta, 0.0
    if c > 0 and gama * h > 0:
        B = 2 * c * math.cos(al) * math.cos(beta - al) * math.cos(phi) / (
            gama * h * math.cos(beta - al) + 2 * q * math.cos(al) * math.cos(beta) / (gama * h))
    s = math.sin(phi - beta)
    M = math.sqrt((s * math.cos(beta - al) + B) * (math.sin(phi + de) * math.cos(al + de) + B))
    eps = math.atan2(math.cos(phi - al) * s * math.cos(al + de) + B * math.cos(phi - beta - al - de),
                     math.sin(phi - al) * s * math.cos(al + de) + B * math.sin(phi - beta - al - de) + M)
    return math.pi / 2 - eps


# ------------------------------------------------------------------ perfil atrás do muro
class Atras:
    def __init__(self, c):
        self.c, self.cams = c, c["camadas"]
        self.beta = math.atan(1 / c["s_terreno"]) if c["s_terreno"] else 0.0

    def gama_ef(self, cm, z):
        return cm["gamma"] if z < self.c["h1"] - 1e-9 else cm["gamma_sat"] - GAMMA_W

    def sz(self, z, z0=0.0):
        """Tensão vertical efetiva do solo na profundidade z, sem q; z0 é a cota do terreno (negativa se acima do topo)."""
        s = self.cams[0]["gamma"] * max(0.0, min(0.0, z) - z0)
        a0 = max(z0, 0.0)
        for cm in self.cams:
            a, b = max(cm["z_topo"], a0), min(cm["z_base"], z)
            if b > a:
                seco = max(0.0, min(b, self.c["h1"]) - a)
                s += cm["gamma"] * seco + (cm["gamma_sat"] - GAMMA_W) * (b - a - seco)
        return s

    def quebras(self, z0, z1):
        zs = {z0, z1} | {cm["z_base"] for cm in self.cams if z0 < cm["z_base"] < z1} | {z for z in (0.0, self.c["h1"]) if z0 < z < z1}
        return sorted(zs)


def cunha(c, s, at):
    """Plano da cunha de terra: pontos do canto do talão para cima, até o tardoz ou o terreno. None se não há talão."""
    k6, zt = c["geometria"]["k6"], c["geometria"]["k2"]
    if k6 <= 0:
        return None
    pts, x, z = [(s["xr"], zt)], s["xr"], zt
    for _ in range(100):
        cm = camada(at.cams, z - 1e-6)
        topo = cm["z_topo"] if cm is not at.cams[0] else -1e9
        th = angulo_cunha(math.radians(cm["phi"]), at.beta, cm["c"], cm["gamma"], zt, c["q"])
        t = math.tan(th)
        cand = []                                     # (altura vencida, tipo)
        # tardoz: x = d3·z/k2;  plano: x(h) = x − h/t, z(h) = z − h
        m = s["d3"] / zt
        den = 1 / t - m
        if den > 1e-12:
            h = (x - m * z) / den
            if h >= -1e-9:
                cand.append((max(h, 0.0), "tardoz"))
        # terreno: z = −x·tan β
        tb = math.tan(at.beta)
        den = 1 + tb / t
        cand.append(((z + x * tb) / den, "terreno"))
        if topo > -1e8:
            cand.append((z - topo, "camada"))
        h, fim = min(cand)
        x, z = x - h / t, z - h
        if h > 1e-9:
            pts.append((x, z))
        if fim != "camada":
            return {"pts": pts, "fim": fim}
    raise ArithmeticError("a cunha de terra não encontrou o muro nem o terreno")


def segmentos(c, s, at, com_cunha=True):
    """Tardoz de cálculo, de cima para baixo: [(x0, z0, x1, z1, 'real' | 'cunha')]."""
    k2, d3 = c["geometria"]["k2"], s["d3"]
    cu = cunha(c, s, at) if com_cunha else None
    seg = []
    if cu is None:
        seg.append((0.0, 0.0, d3, k2, "real"))
    else:
        xf, zf = cu["pts"][-1]
        if cu["fim"] == "tardoz" and zf > 1e-9:
            seg.append((0.0, 0.0, xf, zf, "real"))
        up = cu["pts"][::-1]
        seg += [(a[0], a[1], b[0], b[1], "cunha") for a, b in zip(up[:-1], up[1:])]
    if com_cunha:
        seg.append((s["xr"], k2, s["xr"], s["zr"], "real"))
    return seg, cu


def pressoes(c, at, seg):
    """Pressões por trecho homogêneo. Cada item tem as tensões nos extremos e as resultantes (coordenadas do GEO5)."""
    out = []
    for x0, z0, x1, z1, tipo in seg:
        if z1 - z0 < 1e-9:
            continue
        alfa = math.atan2(x1 - x0, z1 - z0)
        for a, b in zip(*(lambda q: (q[:-1], q[1:]))(at.quebras(z0, z1))):
            cm = camada(at.cams, (a + b) / 2)
            phi = math.radians(cm["phi"])
            delta = phi if tipo == "cunha" else math.radians(cm["delta"])
            ka = ka_coulomb(phi, delta, alfa, at.beta)
            kac = kac_coulomb(phi, delta, alfa, at.beta, ka)
            e = 1e-7
            sg = [at.sz(a + e), at.sz(b - e)]
            br = [ka * (v + c["q"]) - 2 * cm["c"] * kac for v in sg]
            xa, xb = (x0 + (z - z0) * (x1 - x0) / (z1 - z0) for z in (a, b))
            partes = [(a, br[0], sg[0], b, br[1], sg[1])]
            if br[0] * br[1] < 0:
                t = -br[0] / (br[1] - br[0])
                zm, sm = a + t * (b - a), sg[0] + t * (sg[1] - sg[0])
                partes = [(a, br[0], sg[0], zm, 0.0, sm), (zm, 0.0, sm, b, br[1], sg[1])]
            for za, pa, ga, zb, pb, gb in partes:
                pa, pb = max(pa, 0.0), max(pb, 0.0)
                P = (pa + pb) / 2 * (zb - za)
                zc = za + (zb - za) * ((pa + 2 * pb) / (3 * (pa + pb)) if pa + pb > 1e-12 else 0.5)
                xc = xa + (zc - a) * (xb - xa) / (b - a)
                out.append({"tipo": tipo, "solo": cm["nome"], "z0": za, "z1": zb, "alfa": math.degrees(alfa),
                            "delta": math.degrees(delta), "Ka": ka, "Kac": kac, "sz0": ga, "sz1": gb, "p0": pa, "p1": pb,
                            "P": P, "Fx": P * math.cos(alfa + delta), "Fz": P * math.sin(alfa + delta), "x": xc, "z": zc,
                            "Pq": ka * c["q"] * (zb - za) if P > 0 else 0.0})
    return out


def _forca(nome, itens, xt, zt, **extra):
    """Soma de forças [(Fx, Fz, x, z)] no sistema do ponto de giro."""
    Fx, Fz = sum(i[0] for i in itens), sum(i[1] for i in itens)
    mz = sum(i[0] * (i[3] - zt) for i in itens)
    mx = sum(i[1] * (i[2] - xt) for i in itens)
    return {"nome": nome, "Fx": Fx, "Fz": Fz, "x": mx / Fz if abs(Fz) > 1e-9 else None,
            "z": mz / Fx if abs(Fx) > 1e-9 else None, "Mtomb": -mz, "Mres": mx, **extra}


def agua(c, faces, h1, h2):
    """Pressão d'água líquida (trás menos frente) nas faces [(x0, z0, x1, z1)]."""
    itens = []
    for x0, z0, x1, z1 in faces:
        zs = sorted({z0, z1} | {z for z in (h1, h2) if z0 < z < z1})
        for a, b in zip(zs[:-1], zs[1:]):
            p = [GAMMA_W * (max(z - h1, 0) - max(z - h2, 0)) for z in (a, b)]
            P = (p[0] + p[1]) / 2 * (b - a)
            if P <= 0:
                continue
            zc = a + (b - a) * (p[0] + 2 * p[1]) / (3 * (p[0] + p[1]))
            m = (x1 - x0) / (z1 - z0)
            itens.append((P, P * m, x0 + (zc - z0) * m, zc))
    return itens


def frente(c, s):
    """Resistência do solo na frente (FF resistance), no plano vertical do bordo da frente da base."""
    ff = c["ff"]
    if ff["tipo"] == "nao":
        return None
    cm = next(x for x in c["camadas"] if x["nome"] == ff["solo"])
    phi = math.radians(cm["phi"])
    K0, Kp = 1 - math.sin(phi), math.tan(math.pi / 4 + phi / 2) ** 2
    wp, w0 = {"passive": (1.0, 0.0), "at rest": (0.0, 1.0), "reduced": (1 / 3, 2 / 3)}[ff["tipo"]]
    topo = s["zt"] - ff["h"]
    zs = [topo] + ([c["h2"]] if topo < c["h2"] < s["zt"] else []) + [s["zt"]]
    sv, itens = ff["f"], []
    for a, b in zip(zs[:-1], zs[1:]):
        g = cm["gamma"] if (a + b) / 2 < c["h2"] else cm["gamma_sat"] - GAMMA_W
        s0, s1 = sv, sv + g * (b - a)
        sv = s1
        p = [(wp * Kp + w0 * K0) * v + wp * 2 * cm["c"] * math.sqrt(Kp) for v in (s0, s1)]
        P = (p[0] + p[1]) / 2 * (b - a)
        zc = a + (b - a) * ((p[0] + 2 * p[1]) / (3 * (p[0] + p[1])) if P > 0 else 0.5)
        itens.append((-P, 0.0, s["xt"], zc))
    return {"itens": itens, "K0": K0, "Kp": Kp, "solo": cm["nome"], "wp": wp, "w0": w0}


# ------------------------------------------------------------------ capacidade de carga
def capacidade(c, s, N, T, Bef):
    """Tensão de ruptura (Vesić, 1975), sapata corrida: largura efetiva B' = d − 2e, embutimento h da frente,
    fatores de inclinação da carga e do fundo. Sem fatores de profundidade (a favor da segurança)."""
    cm = camada(c["camadas"], s["zt"] + 1e-6)
    phi, co = math.radians(cm["phi"]), cm["c"]
    Nq = math.exp(math.pi * math.tan(phi)) * math.tan(math.pi / 4 + phi / 2) ** 2
    Nc, Ng = (Nq - 1) / math.tan(phi), 2 * (Nq + 1) * math.tan(phi)
    base = max(1 - T / (N + Bef * co / math.tan(phi)), 0.0) if T > 0 else 1.0
    iq, ig = base ** 2, base ** 3
    ic = iq - (1 - iq) / (Nc * math.tan(phi))
    bq = (1 - s["eta"] * math.tan(phi)) ** 2
    bc = bq - (1 - bq) / (Nc * math.tan(phi))
    ff, zs, q = c["ff"], s["zt"], 0.0
    if ff["h"] > 0:
        sf = next(x for x in c["camadas"] if x["nome"] == ff["solo"])
        seco = min(max(c["h2"] - (zs - ff["h"]), 0.0), ff["h"])
        q = sf["gamma"] * seco + (sf["gamma_sat"] - GAMMA_W) * (ff["h"] - seco)
    dw = c["h2"] - zs
    gsub = cm["gamma_sat"] - GAMMA_W
    gb = gsub if dw <= 0 else (cm["gamma"] if dw >= Bef else gsub + (cm["gamma"] - gsub) * dw / Bef)
    qult = co * Nc * max(ic, 0) * bc + q * Nq * iq * bq + 0.5 * gb * Bef * Ng * ig * bq
    aviso = None
    if cm["z_base"] < s["zr"] + s["B"]:
        aviso = (f"a camada {cm['nome']} termina a menos de uma largura B abaixo da base; a capacidade de carga foi "
                 "calculada como se ela continuasse")
    return {"solo": cm["nome"], "Nc": Nc, "Nq": Nq, "Ng": Ng, "ic": ic, "iq": iq, "ig": ig, "bc": bc, "bq": bq,
            "q": q, "gama": gb, "Bef": Bef, "phi": cm["phi"], "c": co, "R": qult, "aviso": aviso}


# ------------------------------------------------------------------ seções do muro
def resistencias(mat):
    """Tensões resistentes (kPa). Concreto simples: NBR 6118, seção 24 (γc majorado por 1,2)."""
    if mat["tipo"] == "admissiveis":
        return {"sig_c": mat["sig_c"], "sig_t": mat["sig_t"], "tau": mat["tau"], "gama_f": 1.0}
    fck = mat["fck"]
    fctm = 0.3 * fck ** (2 / 3) if fck <= 50 else 2.12 * math.log(1 + 0.11 * fck)
    gc = 1.2 * 1.4
    fcd, fctd = fck / gc, 0.7 * fctm / gc
    return {"sig_c": 850 * fcd, "sig_t": 850 * fctd, "tau": 300 * fctd, "gama_f": mat["gama_f"], "gama_c": gc,
            "fcd": fcd, "fctd": fctd, "fctm": fctm}


def _tensoes(nome, h, N, V, M, r, **extra):
    """Seção retangular h × 1 m. N > 0 comprime; M traciona a face do lado da terra (ou de baixo, na ponta).
    O peso é favorável, então N entra sem majoração na tração e majorado na compressão."""
    gf, W = r["gama_f"], h * h / 6
    st = gf * abs(M) / W - N / h
    sc = gf * (N / h + abs(M) / W)
    tau = 1.5 * gf * abs(V) / h
    ok = {"tracao": st <= r["sig_t"], "compressao": sc <= r["sig_c"], "cisalhamento": tau <= r["tau"]}
    return {"nome": nome, "h": h, "N": N, "V": V, "M": M, "sig_t": st, "sig_c": sc, "tau": tau, "ok": all(ok.values()),
            "oks": ok, **extra}


def juntas(c, s, at, r):
    g, out = c["geometria"], []
    for z in c["juntas"] + [g["k2"]]:
        x1 = s["d3"] * z / g["k2"]
        xf = -g["k1"] - s["d1"] * z / g["k2"]
        pol = [(0, 0), (x1, z), (xf, z), (-g["k1"], 0)]
        A, xg, zg = area_cg(pol)
        W = A * c["gama_muro"]
        itens = [(0.0, W, xg, zg)]
        solo = pressoes(c, at, [(0.0, 0.0, x1, z, "real")])
        itens += [(p["Fx"], p["Fz"], p["x"], p["z"]) for p in solo]
        itens += agua(c, [(0.0, 0.0, x1, z)], c["h1"], min(c["h2"], z))
        xm = (x1 + xf) / 2
        N, V = sum(i[1] for i in itens), sum(i[0] for i in itens)
        M = sum(i[0] * (z - i[3]) for i in itens) - sum(i[1] * (i[2] - xm) for i in itens)
        nome = "base do fuste" if abs(z - g["k2"]) < 1e-9 else f"junta a {z:.2f} m".replace(".", ",")
        out.append(_tensoes(nome, x1 - xf, N, V, M, r, z=z))
    return out


def ponta(c, s, N, a, r):
    """Ponta da base (projeção k5): balanço carregado pela reação do solo, menos o peso próprio."""
    k5, k3 = c["geometria"]["k5"], c["geometria"]["k3"]
    if k5 <= 0:
        return None
    d = s["L"]
    if c["tensao"] == "rectangle":
        L = 2 * a
        p0 = p1 = N / L
    elif a >= d / 3:
        e = d / 2 - a
        L, p0, p1 = d, N / d * (1 + 6 * e / d), N / d * (1 - 6 * e / d)
    else:
        L, p0, p1 = 3 * a, 2 * N / (3 * a), 0.0
    lc = min(k5, L)
    pc = p0 + (p1 - p0) * lc / L
    V = (p0 + pc) / 2 * lc
    xc = lc * (2 * p0 + pc) / (3 * (p0 + pc)) if p0 + pc > 0 else 0       # distância do centro da reação à seção lc
    M = V * (xc + k5 - lc)
    w = c["gama_muro"] * k3
    return _tensoes("ponta da base (k5)", k3, 0.0, V - w * k5, M - w * k5 ** 2 / 2, r, p0=p0, pc=pc)


# ------------------------------------------------------------------ verificação completa
def calcular(c):
    s = seccao(c["geometria"])
    at = Atras(c)
    xt, zt = s["xt"], s["zt"]
    h1 = min(c["h1"], s["zr"])
    h2 = min(c["h2"], zt)                      # NA da frente abaixo da base: a água da frente não age no muro
    forcas = []
    A, xg, zg = area_cg(s["pts"])
    sub = cortar(s["pts"], h2, True) if c["h2"] < s["zr"] else []
    Asub, xs, zs_ = area_cg(sub) if len(sub) > 2 else (0.0, 0.0, 0.0)
    it = [(0.0, A * c["gama_muro"], xg, zg)]
    if Asub > 0:
        it.append((0.0, -Asub * GAMMA_W, xs, zs_))
    forcas.append(_forca("Weight - wall", it, xt, zt, area=A, area_sub=Asub))
    ff = frente(c, s)
    if ff:
        forcas.append(_forca("FF resistance", ff["itens"], xt, zt))
    seg, cu = segmentos(c, s, at)
    if cu:
        pol = cu["pts"] + ([(0.0, 0.0)] if cu["fim"] == "terreno" else []) + ([] if s["d3"] == 0 and c["geometria"]["k6"] == 0 else [(s["d3"], c["geometria"]["k2"])])
        itens, topo = [], min(p[1] for p in pol)
        zq = at.quebras(topo, c["geometria"]["k2"])
        for a, b in zip(zq[:-1], zq[1:]):
            f = cortar(cortar(pol, a, True), b, False)
            if len(f) > 2:
                Ac, xc, zc = area_cg(f)
                itens.append((0.0, Ac * at.gama_ef(camada(at.cams, (a + b) / 2), (a + b) / 2), xc, zc))
        cu["poligono"] = pol
        forcas.append(_forca("Weight - earth wedge", itens, xt, zt))
    pr = pressoes(c, at, seg)
    def comp(p, P):
        k = math.radians(p["alfa"] + p["delta"])
        return P * math.cos(k), P * math.sin(k)
    ativo, sobre = [], []
    for p in pr:
        zq = (p["z0"] + p["z1"]) / 2
        xq = p["x"] + (zq - p["z"]) * math.tan(math.radians(p["alfa"]))
        fx, fz = comp(p, p["Pq"])
        sobre.append((fx, fz, xq, zq))
        ativo += [(p["Fx"], p["Fz"], p["x"], p["z"]), (-fx, -fz, xq, zq)]
    forcas.append(_forca("Active pressure", ativo, xt, zt))
    if c["q"] > 0:
        forcas.append(_forca("q", sobre, xt, zt))
    if c["h1"] < s["zr"]:
        faces = [(0.0, 0.0, s["d3"], c["geometria"]["k2"]), (s["xr"], c["geometria"]["k2"], s["xr"], s["zr"])]
        forcas.append(_forca("Water pressure", agua(c, faces, h1, c["h2"]), xt, zt))
        if c["uplift"] == "linear":
            u = GAMMA_W * (h2 - h1) if c["h2"] < zt else GAMMA_W * (s["zr"] - h1)
            U = u * s["L"] / 2                 # triângulo: zero na frente, máximo atrás
            xu = xt + 2 / 3 * s["B"]
            forcas.append(_forca("Uplift pressure", [(-U * math.sin(s["eta"]), -U * math.cos(s["eta"]), xu,
                                                     zt + (xu - xt) * math.tan(s["eta"]))], xt, zt, u=u))
    V, H = sum(f["Fz"] for f in forcas), sum(f["Fx"] for f in forcas)
    # como no GEO5: forças horizontais e subpressão no momento de tombamento; verticais no resistente
    Movr = sum(f["Mtomb"] for f in forcas) - sum(f["Mres"] for f in forcas if f["nome"] == "Uplift pressure")
    Mres = sum(f["Mres"] for f in forcas if f["nome"] != "Uplift pressure")
    eta, d = s["eta"], s["L"]
    N, T = V * math.cos(eta) + H * math.sin(eta), H * math.cos(eta) - V * math.sin(eta)
    a = (Mres - Movr) / N if N > 0 else 0.0
    e = d / 2 - a
    Bef = 2 * min(a, d - a)
    r = {"seccao": s, "forcas": forcas, "pressoes": pr, "cunha": cu, "frente": ff, "V": V, "H": H, "N": N, "T": T, "Mres": Mres,
         "Movr": Movr, "a": a, "e": e, "d": d, "Bef": Bef, "avisos": []}
    r["FS_o"] = Mres / Movr if Movr > 0 else math.inf
    if N <= 0 or a <= 0:
        r.update(instavel=True, FS_s=0.0, FS_b=0.0, sigma=None, ok=False, verificacoes={})
        r["avisos"].append("A resultante cai fora da base: o muro tomba. As demais verificações não se aplicam.")
        return r
    fd, cmb = c["fundacao"], camada(c["camadas"], zt + 1e-6)
    tg, co = {"profile": lambda: (math.tan(math.radians(cmb["phi"])), cmb["c"]),
              "angle": lambda: (math.tan(math.radians(fd["psi"])), fd["a"]), "mu": lambda: (fd["mu"], fd["a"])}[fd["tipo"]]()
    Hres = N * tg + co * Bef
    r.update(tg=tg, coesao=co, solo_base=cmb["nome"], Hres=Hres, FS_s=Hres / T if T > 0 else math.inf)
    if abs(e) <= d / 6:
        smax, smin = N / d * (1 + 6 * abs(e) / d), N / d * (1 - 6 * abs(e) / d)
    else:
        smax, smin = 2 * N / (3 * (d / 2 - abs(e))), 0.0
    r.update(sig_ret=N / Bef, sig_max=smax, sig_min=smin, e_rel=abs(e) / d, terco_medio=abs(e) <= d / 6)
    r["sigma"] = r["sig_ret"] if c["tensao"] == "rectangle" else smax
    r["capacidade"] = capacidade(c, s, N, max(T, 0.0), Bef)
    r["R"] = c["R"] if c["R_modo"] == "informada" else r["capacidade"]["R"]
    r["FS_b"] = r["R"] / r["sigma"]
    if c["R_modo"] == "calculada" and r["capacidade"]["aviso"]:
        r["avisos"].append(r["capacidade"]["aviso"])
    rs = resistencias(c["material"])
    r["resist"], r["secoes"] = rs, juntas(c, s, at, rs)
    p = ponta(c, s, N, a, rs)
    if p:
        r["secoes"].append(p)
    if c["h1"] < s["zr"] and c["uplift"] != "linear":
        r["avisos"].append("Há água acima do fundo da base e a subpressão não foi considerada.")
    r["verificacoes"] = {"tombamento": r["FS_o"] >= c["FS_o"], "deslizamento": r["FS_s"] >= c["FS_s"],
                         "excentricidade": r["e_rel"] <= c["e_adm"], "capacidade": r["FS_b"] >= c["FS_b"],
                         "secoes": all(x["ok"] for x in r["secoes"])}
    r["ok"] = all(r["verificacoes"].values())
    return r


def sem_agua(c):
    return c["h1"] >= SEM_AGUA
