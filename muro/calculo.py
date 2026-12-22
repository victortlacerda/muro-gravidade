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


def angulo_cunha(phi, beta):
    """Ângulo ϑas do plano da cunha com a horizontal: ϑas = 90° + φ' − ϑa, com ϑa = φ' + ε (plano de ruptura ativo,
    fórmula do GEO5 com α = 0 e δ = β; terreno horizontal dá 45° + φ'/2). A coesão não entra: com c = 5 kPa o GEO5 manteve o
    ângulo do solo sem coesão. Terreno mais íngreme que φ' entra com β = φ', e o plano fica vertical."""
    beta = max(min(beta, phi), -0.9 * phi)               # em -φ' o plano ficaria a φ' e o Ka tenderia a infinito
    s = math.sin(phi - beta)
    M = math.sqrt(s * math.cos(beta) * math.sin(phi + beta) * math.cos(beta))
    return math.pi / 2 - math.atan2(math.cos(phi) * s * math.cos(beta), math.sin(phi) * s * math.cos(beta) + M)


# ------------------------------------------------------------------ perfil atrás do muro
class Atras:
    def __init__(self, c):
        self.c, self.cams = c, c["camadas"]
        self.terreno = c["terreno_pts"]
        t = self.terreno                           # pontos (x, z); o último trecho continua sem fim
        self.trechos, self.degraus = [], []        # degraus: paredes que descem, (x, z da borda, nº do trecho seguinte)
        ant = None                                 # None logo depois de um degrau: aí o trecho é outra reta
        for a, b in zip(t, t[1:]):
            if b[0] - a[0] > 1e-9:
                m = (a[1] - b[1]) / (b[0] - a[0])
                if self.trechos and ant is not None and abs(m - self.trechos[-1][2]) < 1e-6:
                    continue                       # ponto alinhado com o trecho anterior: é a mesma reta
                self.trechos.append((a[0], a[1], m))
                ant = m
            elif b[1] > a[1] + 1e-9:
                self.degraus.append((a[0], a[1], len(self.trechos)))
                ant = None
            elif b[1] < a[1] - 1e-9:               # parede que sobe: talude quase vertical
                self.trechos.append((a[0], a[1], 1e4))
                ant = None
        self.beta = math.atan(self.trechos[0][2])

    def z_terreno(self, x):
        k = max([i for i, t in enumerate(self.trechos) if t[0] <= x + 1e-12] or [0])
        x0, z0, m = self.trechos[k]
        return z0 - m * (x - x0)

    def trecho(self, x):
        return max([i for i, t in enumerate(self.trechos) if t[0] <= x + 1e-9] or [0])

    def z_degrau(self, x, phi, degrau):
        """Profundidade, no paramento em x, da reta a 45° + φ'/2 que sai da borda do degrau. Abaixo dela o empuxo é o do
        terreno de baixo (regra tirada dos resultados do GEO5)."""
        return degrau[1] + (degrau[0] - x) * math.tan(math.pi / 4 + phi / 2)

    def linhas(self, x, phi, z, inc=0.0):
        """Retas do terreno vistas por um paramento cujo topo está em x: [(z0, β, fator de Ka, 'max' | 'min')], com z0 a
        cota em que o prolongamento da reta corta o paramento. inc: dx/dz do paramento inclinado. Trecho mais íngreme que o anterior soma empuxo (envoltória
        pelo maior); menos íngreme limita (pelo menor). β > φ: reta a φ, com Ka·tan β/tan φ (ajuda do GEO5, "Distribution
        of Earth Pressures in case of Broken Terrain"). z: profundidade do ponto, que decide de que lado de cada degrau ele está."""
        out, ant = [], None
        z0r0 = self.z_terreno(x)
        ini, fim = self.trecho(x), len(self.trechos)
        for d in self.degraus:
            if d[2] <= ini:
                continue
            if z > self.z_degrau(x, phi, d):
                ini = d[2]
            else:
                fim = d[2]
                break
        for x0, z0, m in self.trechos[ini:fim]:
            b, f = math.atan(m), 1.0
            if b >= phi - 1e-9:
                f, b = math.tan(b) / math.tan(phi), phi - 1e-6
            b = max(b, -phi)                       # descida mais íngreme que φ: conta como φ (mais empuxo; evita Ka sem sentido)
            x0r, z0r = (x, self.z_terreno(x)) if x0 < x else (x0, z0)
            out.append(((z0r + math.tan(b) * (x0r - x + z0r0 * inc)) / (1 + math.tan(b) * inc), b, f, "ini" if ant is None else "max" if m > ant else "min"))
            ant = m
        return out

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


def x_em(linha, z):
    """x da poligonal (de cima para baixo) na cota z; em degrau horizontal, o ponto de cima."""
    for (x0, z0), (x1, z1) in zip(linha, linha[1:]):
        if z1 > z0 + 1e-12 and z0 - 1e-9 <= z <= z1 + 1e-9:
            return x0 + (min(max(z, z0), z1) - z0) * (x1 - x0) / (z1 - z0)
    return linha[-1][0]


def cunha(c, s, at, canto):
    """Plano da cunha de terra que sobe do canto (vértice do tardoz) até encontrar o tardoz ou o terreno. None se o
    lado do tardoz acima do canto é mais íngreme que o plano (não há cunha). O ângulo sai da fórmula do GEO5 com o β equivalente do
    terreno."""
    tz = s["tardoz"]
    (xa, za), (xb, zb) = tz[canto - 1], tz[canto]
    if xb - xa <= 1e-9 or zb <= at.z_terreno(xb) + 1e-9:      # sem saliência ou acima do terreno
        return None
    cm = camada(at.cams, zb - 1e-6)
    phi = math.radians(cm["phi"])
    th = min(angulo_cunha(phi, at.beta), angulo_cunha(phi, beta_equivalente(at, phi, xb, zb)))
    # o GEO5 decide se há cunha com o terreno junto ao muro (1 caso); o plano adotado também não pode entrar no muro
    if math.atan2(zb - za, xb - xa) >= th - 1e-9:
        return None
    x, zt = tz[canto]
    pts, z = [(x, zt)], zt
    for _ in range(200):
        cm = camada(at.cams, z - 1e-6)
        topo = cm["z_topo"] if cm is not at.cams[0] else -1e9
        b = beta_equivalente(at, math.radians(cm["phi"]), *tz[canto])
        th = angulo_cunha(math.radians(cm["phi"]), b)
        t = math.tan(th)
        cand = []                                     # (altura vencida, tipo); plano: x(h) = x − h/t, z(h) = z − h
        for (x0, z0), (x1, z1) in zip(tz[:canto], tz[1:canto + 1]):
            dx, dz = x1 - x0, z1 - z0
            den = dz / t - dx
            if abs(den) < 1e-12:
                continue
            h = ((x - x0) * dz - (z - z0) * dx) / den
            zi = z - h
            if h > 1e-7 and z1 < zt + 1e-9 and min(z0, z1) - 1e-9 <= zi <= max(z0, z1) + 1e-9 and min(x0, x1) - 1e-9 <= x - h / t <= max(x0, x1) + 1e-9:
                cand.append((h, "tardoz", (x0, z0)))
        for i, (x0, z0, m) in enumerate(at.trechos):
            fim = at.trechos[i + 1][0] if i + 1 < len(at.trechos) else 1e9
            h = (z - z0 + m * (x - x0)) / (1 + m / t)
            if h > 1e-9 and x0 - 1e-9 <= x - h / t <= fim + 1e-9:
                cand.append((h, "terreno", None))
        if topo > -1e8:
            cand.append((z - topo, "camada", None))
        if not cand:
            break
        h, fim, de = min(cand, key=lambda t: t[0])
        x, z = x - h / t, z - h
        if h > 1e-9:
            pts.append((x, z))
        if fim != "camada":
            return {"pts": pts, "fim": fim, "canto": canto, "lado": tz.index(de) if de else None}
    raise ArithmeticError("a cunha de terra não encontrou o muro nem o terreno")


def beta_equivalente(at, phi, x, z):
    """Inclinação única que representa o terreno quebrado no ângulo do plano da cunha que sai de (x, z): a da reta que vai do
    terreno junto ao muro até o ponto em que o raio a 45° + φ'/2, saindo de (x, z) para trás, encontra o terreno. Regra
    deduzida dos relatórios do GEO5 (GEO5.md); com terreno reto é a própria inclinação."""
    x0, z0 = at.terreno[0]
    t = math.tan(math.pi / 4 + phi / 2)
    pts = [tuple(p) for p in at.terreno]
    m = at.trechos[-1][2]
    pts.append((max(pts[-1][0], x) + 1e4, pts[-1][1] - m * (max(pts[-1][0], x) + 1e4 - pts[-1][0])))
    d = lambda p: p[1] - (z - t * (p[0] - x))              # > 0: o ponto está abaixo do raio  # noqa: E731
    for p, q in zip(pts, pts[1:]):
        if q[0] <= x:
            continue
        dp, dq = d(p), d(q)
        if dq >= 0:
            f = 0.0 if dp >= 0 else dp / (dp - dq)
            xe, ze = p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1])
            return math.atan2(z0 - ze, xe - x0) if xe - x0 > 1e-9 else 0.0
    return math.atan(m)


def segmentos(c, s, at):
    """Paramento de cálculo, de cima para baixo: [(x0, z0, x1, z1, 'real' | 'cunha')], e as cunhas de terra."""
    tz, seg, cunhas = s["tardoz"], [], []
    i, fim = len(tz) - 1, tz[-1]                       # sobe o tardoz; fim: ponto de baixo do trecho atual
    while i > 0:
        cu = cunha(c, s, at, i) if fim == tz[i] else None
        if cu is None:
            seg.append((*tz[i - 1], *fim, "real"))
            i, fim = i - 1, tz[i - 1]
            continue
        cunhas.append(cu)
        seg += [(*b, *a, "cunha") for a, b in zip(cu["pts"], cu["pts"][1:])]
        if cu["fim"] == "terreno":
            break
        i, fim = cu["lado"] + 1, cu["pts"][-1]
        if math.dist(fim, tz[i - 1]) < 1e-9:
            i, fim = i - 1, tz[i - 1]
    return seg[::-1], cunhas


def poligono_cunha(s, cu, at):
    tz, (xf, zf) = s["tardoz"], cu["pts"][-1]
    volta = tz[:cu["canto"]] if cu["fim"] == "terreno" else tz[cu["lado"] + 1:cu["canto"]]     # tardoz entre a cunha e o canto
    topo = [(x, z) for x, z in at.terreno if cu["fim"] == "terreno" and 1e-9 < x < xf - 1e-9][::-1]
    pol = cu["pts"] + topo + volta
    return [p for i, p in enumerate(pol) if math.dist(p, pol[i - 1]) > 1e-9]


def pressoes(c, at, seg):
    """Pressões por trecho homogêneo. Cada item tem as tensões nos extremos e as resultantes (coordenadas do GEO5).
    Terreno quebrado: envoltória das pressões de cada reta do terreno (Atras.linhas)."""
    out = []
    xp = next((x0 for x0, z0, x1, z1, t in seg if t == "cunha" and abs(z0 - at.z_terreno(x0)) < 1e-6), 0.0)   # plano que sai no terreno
    for x0, z0, x1, z1, tipo in seg:
        if z1 - z0 < 1e-9:
            continue
        alfa = math.atan2(x1 - x0, z1 - z0)
        inc = (x1 - x0) / (z1 - z0) if tipo == "real" else 0.0      # no plano da cunha o GEO5 mede as retas na vertical do topo
        zq = set(at.quebras(z0, z1))
        for cm in at.cams:
            f = math.radians(cm["phi"])
            zd = [at.z_degrau(xp, f, d) for d in at.degraus]
            zq |= {z for z in zd if z0 + 1e-9 < z < z1 - 1e-9}
            for zz in [z0] + [z + 1e-6 for z in zd]:
                zq |= {L[0] for L in at.linhas(xp, f, zz, inc) if z0 + 1e-9 < L[0] < z1 - 1e-9}
        zq = sorted(zq)
        for a, b in zip(zq[:-1], zq[1:]):
            if b - a < 1e-9:
                continue
            cm = camada(at.cams, (a + b) / 2)
            phi = math.radians(cm["phi"])
            delta = phi if tipo == "cunha" else math.radians(cm["delta"])
            ret = []                                  # por reta do terreno: tensões vertical e horizontal nos extremos
            for zt0, beta, f, modo in at.linhas(xp, phi, (a + b) / 2, inc):
                if (a + b) / 2 < zt0:
                    ret.append((0.0, 0.0, (0.0, 0.0), (0.0, 0.0), zt0, beta, modo))
                    continue
                k1 = ka_coulomb(phi, delta, alfa, beta)
                ka, kac = k1 * f, kac_coulomb(phi, delta, alfa, beta, k1)
                sg = (at.sz(a + 1e-7, zt0), at.sz(b - 1e-7, zt0))
                ret.append((ka, kac, sg, tuple(ka * (v + c["q"]) - 2 * cm["c"] * kac for v in sg), zt0, beta, modo))
            ts = {0.0, 1.0}
            solo = [tuple(v - x[0] * c["q"] for v in x[3]) for x in ret]     # a reta que manda é escolhida só pelo solo, sem q
            for i, r1 in enumerate(ret):
                for j in range(i + 1, len(ret)):
                    d0, d1 = solo[i][0] - solo[j][0], solo[i][1] - solo[j][1]
                    if d0 * d1 < 0:
                        ts.add(d0 / (d0 - d1))
                if r1[3][0] * r1[3][1] < 0:
                    ts.add(-r1[3][0] / (r1[3][1] - r1[3][0]))
            ts = sorted(ts)
            for t0, t1 in zip(ts[:-1], ts[1:]):
                if t1 - t0 < 1e-9:
                    continue
                def em(rr, t, k=3):
                    return rr[k][0] + t * (rr[k][1] - rr[k][0])
                tm, im = (t0 + t1) / 2, 0
                for i in range(1, len(ret)):
                    if (ret[i][6] == "max") == (em(solo, tm, i) > em(solo, tm, im)):
                        im = i
                m = ret[im]
                za, zb = a + t0 * (b - a), a + t1 * (b - a)
                pa, pb = max(em(m, t0), 0.0), max(em(m, t1), 0.0)
                P = (pa + pb) / 2 * (zb - za)
                zc = za + (zb - za) * ((pa + 2 * pb) / (3 * (pa + pb)) if pa + pb > 1e-12 else 0.5)
                out.append({"tipo": tipo, "solo": cm["nome"], "z0": za, "z1": zb, "alfa": math.degrees(alfa),
                            "delta": math.degrees(delta), "beta": math.degrees(m[5]), "zt0": m[4], "Ka": m[0], "Kac": m[1],
                            "sz0": em(m, t0, 2), "sz1": em(m, t1, 2), "p0": pa, "p1": pb, "P": P,
                            "Fx": P * math.cos(alfa + delta), "Fz": P * math.sin(alfa + delta),
                            "x": x0 + (zc - z0) * (x1 - x0) / (z1 - z0), "z": zc, "Pq": m[0] * c["q"] * (zb - za) if P > 0 else 0.0,
                            "reta": (im, m[6], m[5], (x0, z0, cm["nome"]))})
    if at.trechos[at.trecho(xp)][2] > 0 and not at.degraus:
        ligar_bermas(out, c["q"], math.atan(at.trechos[at.trecho(xp)][2]))
    for t in out:
        del t["reta"]
    return out


def ligar_bermas(out, q, b0):
    """Talude, berma e um segundo talude mais suave, com o terreno já subindo no topo do muro (b0): do início da faixa em que
    manda a berma ao fim da faixa em que manda o segundo talude, a tensão do solo é uma linha reta, e a sobrecarga fica com o
    Ka desse talude. Não está na ajuda do GEO5; medido em 2 muros aqui e 3 no de gabião. Com os dois taludes iguais o GEO5
    segue a envoltória comum."""
    faixas = []
    for t in out:
        if faixas and faixas[-1][0]["reta"] == t["reta"]:
            faixas[-1].append(t)
        else:
            faixas.append([t])
    for f, g in zip(faixas, faixas[1:]):
        (i, modo, _, onde), (j, modo2, b, onde2) = f[0]["reta"], g[0]["reta"]
        if not (i > 0 and modo == "min" and j > i and modo2 == "max" and b < b0 - 1e-6 and onde == onde2):
            continue
        a, z2, kq = f[0]["z0"], g[-1]["z1"], g[0]["Ka"] * q
        pa, pb = max(f[0]["p0"] - f[0]["Ka"] * q, 0.0), max(g[-1]["p1"] - kq, 0.0)
        for t in f + g:
            z0, z1 = t["z0"], t["z1"]
            p0, p1 = (kq + pa + (pb - pa) * (z - a) / (z2 - a) for z in (z0, z1))
            P, ang = (p0 + p1) / 2 * (z1 - z0), math.radians(t["alfa"] + t["delta"])
            z = z0 + (z1 - z0) * (p0 + 2 * p1) / (3 * (p0 + p1))
            t.update(p0=p0, p1=p1, P=P, Fx=P * math.cos(ang), Fz=P * math.sin(ang), Pq=kq * (z1 - z0),
                     x=t["x"] + (z - t["z"]) * math.tan(math.radians(t["alfa"])), z=z)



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
    gc = mat["gama_c"]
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
    out = []
    for z in c["juntas"] + [s["z_fuste"]]:
        tz = [p for p in s["tardoz"] if p[1] < z - 1e-9] + [(x_em(s["tardoz"], z), z)]
        fr = [p for p in s["face"] if p[1] < z - 1e-9] + [(x_em(s["face"], z), z)]
        x1, xf = tz[-1][0], fr[-1][0]
        A, xg, zg = area_cg(tz + fr[::-1])
        itens = [(0.0, A * c["gama_muro"], xg, zg)]
        faces = [(*a, *b) for a, b in zip(tz, tz[1:])]
        solo = pressoes(c, at, [(*f, "real") for f in faces])
        itens += [(p["Fx"], p["Fz"], p["x"], p["z"]) for p in solo]
        itens += agua(c, faces, c["h1"], min(c["h2"], z))
        xm = (x1 + xf) / 2
        N, V = sum(i[1] for i in itens), sum(i[0] for i in itens)
        M = sum(i[0] * (z - i[3]) for i in itens) - sum(i[1] * (i[2] - xm) for i in itens)
        nome = "base do fuste" if abs(z - s["z_fuste"]) < 1e-9 else f"junta a {z:.2f} m".replace(".", ",")
        out.append(_tensoes(nome, x1 - xf, N, V, M, r, z=z))
    return out


def ponta(c, s, N, a, r):
    """Ponta da base (projeção k5): balanço carregado pela reação do solo, menos o peso próprio."""
    if not s["ponta"]:
        return None
    k5, k3 = s["ponta"]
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
    seg, cunhas = segmentos(c, s, at)
    itens = []
    for cu in cunhas:
        pol = cu["poligono"] = poligono_cunha(s, cu, at)
        zq = at.quebras(min(p[1] for p in pol), max(p[1] for p in pol))
        for a, b in zip(zq[:-1], zq[1:]):
            f = cortar(cortar(pol, a, True), b, False)
            if len(f) > 2:
                Ac, xc, zc = area_cg(f)
                itens.append((0.0, Ac * at.gama_ef(camada(at.cams, (a + b) / 2), (a + b) / 2), xc, zc))
    if itens:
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
        for cu in cunhas:                      # q sobre a terra que o plano da cunha separa do terreno
            if cu["fim"] == "terreno" and cu["pts"][-1][0] > 1e-9:
                xf, zf = cu["pts"][-1]
                sobre.append((0.0, c["q"] * xf, xf / 2, zf / 2))
        forcas.append(_forca("q", sobre, xt, zt))
    if c["h1"] < s["zr"]:
        faces = [(*a, *b) for a, b in zip(s["tardoz"], s["tardoz"][1:]) if b[1] > a[1] + 1e-9]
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
    r = {"seccao": s, "forcas": forcas, "pressoes": pr, "cunhas": cunhas, "frente": ff, "V": V, "H": H, "N": N, "T": T, "Mres": Mres,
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
    r.update(sig_ret=N / Bef, sig_max=smax, sig_min=smin, e_rel=abs(e) / s["B"], terco_medio=abs(e) <= d / 6)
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
