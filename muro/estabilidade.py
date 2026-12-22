"""Estabilidade global (Bishop simplificado) do conjunto muro + terreno, por círculos que passam por baixo da base.

O círculo é definido pelo centro (xc, zc) e por passar no canto de trás da base, ou abaixo dele (folga t ≥ 0).
A busca começa numa malha grossa em múltiplos da altura total, refina em volta do mínimo e alarga a malha enquanto
o mínimo ficar na borda. O perfil de solo é o mesmo dos dois lados (camadas horizontais)."""
from __future__ import annotations

import math

import numpy as np

from .calculo import Atras
from .caso import GAMMA_W, SEM_AGUA

N_FATIAS = 40


class Global:
    def __init__(self, c, s):
        self.c, self.s = c, s
        self.H = s["zr"]
        self.trechos = Atras(c).trechos
        fins = [t[0] for t in self.trechos[1:]] + [math.inf]
        self.trechos = [(*t, f) for t, f in zip(self.trechos, fins)]
        self.quebra = np.array([t[0] for t in self.trechos[1:]])
        self.zf = s["zt"] - c["ff"]["h"]                     # cota do terreno da frente
        p = s["pts"]
        self.xs = np.array(sorted({x for x, _ in p}))
        self.p = p
        self.bases = np.array([cm["z_base"] for cm in c["camadas"]][:-1])
        self.tg = np.array([math.tan(math.radians(cm["phi"])) for cm in c["camadas"]])
        self.co = np.array([cm["c"] for cm in c["camadas"]])
        self.gn = np.array([cm["gamma"] for cm in c["camadas"]])
        self.gs = np.array([cm["gamma_sat"] for cm in c["camadas"]])

    def z_ter(self, x):
        k = np.searchsorted(self.quebra, x, side="right")
        x0, z0, m = (np.array([t[i] for t in self.trechos])[k] for i in range(3))
        return z0 - m * (x - x0)

    def saida(self, xc, zc, R):
        """Primeiro x, atrás da base, em que o arco sai no terreno."""
        for x0, z0, m, fim in self.trechos:
            if fim <= self.s["xr"]:
                continue
            k = z0 + m * x0 - zc                              # z = zc + k − m·x
            A, B, C = 1 + m * m, -2 * (xc + m * k), xc * xc + k * k - R * R
            D = B * B - 4 * A * C
            if D <= 0:
                continue
            for x in sorted(((-B - math.sqrt(D)) / (2 * A), (-B + math.sqrt(D)) / (2 * A))):
                if max(x0, self.s["xr"]) + 1e-6 < x <= fim and k - m * x >= 0:
                    return x
        return None

    def topo(self, x):
        z = np.where(x < 0, self.zf, self.z_ter(x))
        return np.where((x > self.s["xt"]) & (x < 0), np.minimum(z, self.s["zt"]), z)

    def na(self, x):
        """NA: h1 atrás, h2 na frente (no máximo no terreno), reta sob a base."""
        h2 = max(self.c["h2"], self.zf)
        if self.c["h1"] >= SEM_AGUA and h2 >= SEM_AGUA:
            return np.full_like(x, SEM_AGUA)
        h1 = self.c["h1"] if self.c["h1"] < SEM_AGUA else h2
        h2 = min(h2, 2 * self.H + h1) if h2 >= SEM_AGUA else h2
        t = np.clip((x - self.s["xt"]) / self.s["B"], 0, 1)
        return h2 + (h1 - h2) * t

    def muro(self, x):
        """Topo e fundo do muro na vertical x (nan fora)."""
        a, b = np.full_like(x, np.nan), np.full_like(x, np.nan)
        for (x0, z0), (x1, z1) in zip(self.p, self.p[1:] + self.p[:1]):
            if abs(x1 - x0) < 1e-12:
                continue
            m = (x >= min(x0, x1)) & (x < max(x0, x1))
            z = z0 + (x - x0) * (z1 - z0) / (x1 - x0)
            a = np.where(m, np.fmin(a, z), a)
            b = np.where(m, np.fmax(b, z), b)
        return a, b

    def peso_solo(self, x, za, zb, zw):
        w, ini = np.zeros_like(x), -np.inf
        lim = list(self.bases) + [np.inf]
        for i, fim in enumerate(lim):
            a, b = np.maximum(za, ini), np.minimum(zb, fim)
            h = np.maximum(b - a, 0)
            sub = np.clip(b - np.maximum(a, zw), 0, h)
            w += self.gn[i] * (h - sub) + self.gs[i] * sub
            ini = fim
        return w

    def fs(self, xc, zc, t):
        s = self.s
        R = math.hypot(s["xr"] - xc, s["zr"] + t - zc)
        # extremos: corda com o terreno da frente e o de trás
        d = self.zf - zc
        if R <= abs(d) or d <= 0:
            return None
        xa = xc - math.sqrt(R * R - d * d)
        xb = self.saida(xc, zc, R)
        if xb is None or xa > s["xt"] - 1e-6:
            return None
        if math.hypot(s["xt"] - xc, s["zt"] - zc) > R + 1e-9:          # cortaria a base do muro
            return None
        e = np.linspace(xa, xb, N_FATIAS + 1)
        e = np.unique(np.concatenate([e, self.xs[(self.xs > xa) & (self.xs < xb)], [0.0], self.quebra[self.quebra < xb]]))
        x, b = (e[1:] + e[:-1]) / 2, np.diff(e)
        zs = zc + np.sqrt(np.maximum(R * R - (x - xc) ** 2, 0))
        zw, top = self.na(x), self.topo(x)
        ma, mb = self.muro(x)
        fora = np.isnan(ma)
        # no muro: solo acima (talão ou frente), corpo do muro e solo abaixo da base
        w = np.where(fora, self.peso_solo(x, top, zs, zw), 0.0)
        a2, b2 = np.where(fora, 0, ma), np.where(fora, 0, mb)
        cima = np.where(x < 0, self.zf, self.z_ter(x))
        w += np.where(fora, 0.0, self.peso_solo(x, np.minimum(cima, a2), a2, zw) + (b2 - a2) * self.c["gama_muro"]
                      + self.peso_solo(x, b2, zs, zw))
        w += np.where(x >= max(0.0, -0.0), self.c["q"], 0.0)
        w *= b
        sen = (x - xc) / R                                   # positivo do lado do terrapleno (instabiliza)
        cos = np.sqrt(1 - sen ** 2)
        k = np.searchsorted(self.bases, zs, side="right") if len(self.bases) else np.zeros(len(x), int)
        tg, co = self.tg[k], self.co[k]
        u = GAMMA_W * np.maximum(zs - zw, 0)
        agir = float(np.sum(w * sen))
        if agir <= 0:
            return None
        F = 1.0
        for _ in range(60):
            m = cos + sen * tg / F
            if np.any(m < 0.2):                              # Bishop perde o sentido com mα pequeno
                return None
            Fn = float(np.sum((co * b + np.maximum(w - u * b, 0) * tg) / m)) / agir
            if abs(Fn - F) < 1e-5:
                return Fn, R, xa, xb
            F = Fn
        return None

    def buscar(self):
        H, s = self.H, self.s
        lx, lz, lt = [s["xt"] - 1.5 * H, s["xr"] + 0.5 * H], [-2.0 * H, 0.95 * self.zf], [0.0, 1.0 * H]
        melhor = None
        for _ in range(8):                                   # alarga enquanto o mínimo estiver na borda
            xs, zs, ts = (np.linspace(*lim, n) for lim, n in ((lx, 13), (lz, 13), (lt, 7)))
            melhor = None
            for i, x in enumerate(xs):
                for j, z in enumerate(zs):
                    for k, t in enumerate(ts):
                        r = self.fs(x, z, t)
                        if r and (melhor is None or r[0] < melhor[0]):
                            melhor = (r[0], x, z, t, i, j, k)
            if melhor is None:
                return None
            _, _, _, _, i, j, k = melhor
            borda = False
            if i == 0:
                lx[0] -= H; borda = True
            if i == 12:
                lx[1] += H; borda = True
            if j == 0:
                lz[0] -= 2 * H; borda = True
            if k == 6:
                lt[1] += H; borda = True
            if not borda:
                break
        passo = [xs[1] - xs[0], zs[1] - zs[0], ts[1] - ts[0]]
        F, x, z, t = melhor[:4]
        while passo[0] > 0.01 * H:
            achou = False
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for dt in (-1, 0, 1):
                        a = (x + dx * passo[0], z + dz * passo[1], max(t + dt * passo[2], 0.0))
                        r = self.fs(*a)
                        if r and r[0] < F - 1e-7:
                            F, melhor_, achou = r[0], a, True
            if achou:
                x, z, t = melhor_
            else:
                passo = [p / 2 for p in passo]
        F, R, xa, xb = self.fs(x, z, t)
        return {"FS": F, "xc": x, "zc": z, "R": R, "xa": xa, "xb": xb, "folga": t, "na_borda": borda}


def calcular(c, s):
    r = Global(c, s).buscar()
    if r is None:
        return None
    r["ok"] = r["FS"] >= c["FS_g"]
    return r
