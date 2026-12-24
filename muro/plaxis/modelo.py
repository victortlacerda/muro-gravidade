"""Muro de gravidade no PLAXIS 2D: geometria, materiais, interfaces, fases e cálculo.

O muro é um bloco de solo com material Linear elastic, Non-porous. Todo contato do muro com o solo tem interface, com material
próprio (Material mode = Custom): Rinter da camada no tardoz e na frente, contato informado na base. As fases seguem a obra:
terreno até a cota da base (K0 procedure, que vale porque essa superfície é horizontal), muro, aterro em camadas, sobrecarga,
água e Safety.

Eixos do modelo: x como no caso (origem no topo do tardoz, positivo para o terrapleno) e y para cima (y = -z).
montar() só faz contas e pode ser testado sem o PLAXIS; MuroPlaxis fala com o programa.
"""
from __future__ import annotations

import json
import math
import os
import time

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ..calculo import Atras, x_em
from ..caso import GAMMA_W, SEM_AGUA, camada, seccao
from . import opcoes
from .api import achar, ativar, desativar, definir, nome_de, opcional, tentar, valor

TOL = 1e-3                                        # m: pontos mais próximos que isso são o mesmo ponto


# ---------------------------------------------------------------------- geometria (sem o PLAXIS)
def _poligonos(g):
    g = g.buffer(-1e-6, join_style="mitre").buffer(1e-6, join_style="mitre")        # tira farpas de espessura zero dos cortes
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-5]


def _area(g):
    """Só a parte com área (os cortes deixam pontos e linhas soltos)."""
    return unary_union(_poligonos(g))


def _pts(p):
    q = [(round(x, 4), round(y, 4)) for x, y in p.exterior.coords[:-1]]
    return [a for i, a in enumerate(q) if math.dist(a, q[i - 1]) > TOL / 2]


def terreno_ate(c, xmax):
    """O último ponto do caso só dá a direção do trecho sem fim: aqui ele vai até o contorno."""
    at = Atras(c)
    q = [(x, -z) for x, z in at.terreno[:-1]] + [(xmax, -float(at.z_terreno(xmax)))]
    out = q[:1]
    for b, d in zip(q[1:], q[2:]):                    # ponto alinhado com os vizinhos some nos blocos: não pode partir a carga
        a = out[-1]
        if abs((b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])) > 1e-6 * math.dist(a, d):
            out.append(b)
    return out + q[-1:]


def contorno(c, o, s, g):
    """Múltiplos de H, com 1 H de folga além do último ponto do terreno e do círculo crítico do cálculo manual."""
    H = max(s["zr"], s["zt"])
    zb = H
    ter = c["terreno_pts"]
    ult = ter[-2][0] if len(ter) > 2 else 0.0            # o último trecho continua sem fim
    x0 = min([s["xt"] - o["k_lat"] * H] + ([g["xa"] - H] if g else []))
    x1 = max([o["k_lat"] * H, ult + H] + ([g["xb"] + H] if g else []))
    fundo = max([zb + o["k_fundo"] * H] + ([g["zc"] + g["R"] + H] if g else []))
    return round(x0, 1), round(-fundo, 1), round(x1, 1)


def niveis(y0, topo, passo):
    """Cotas do topo de cada camada de aterro, de y0 até topo; sobra menor que 1/4 do passo junta com a última."""
    out, y = [], y0
    while y < topo - 1e-6:
        y = min(y + passo, topo)
        if topo - y < 0.25 * passo:
            y = topo
        out.append(round(y, 4))
    return out


def _conformar(polis):
    """Vértices de um polígono que caem sobre o lado de outro entram nele: vizinhos usam os mesmos pontos."""
    nos = []
    for p in polis:
        for i, a in enumerate(p):
            k = next((n for n in nos if math.dist(a, n) < TOL), None)
            if k is None:
                nos.append(a)
            else:
                p[i] = k
    for p in polis:
        novo = []
        for a, b in zip(p, p[1:] + p[:1]):
            L = math.dist(a, b)
            if L < TOL:
                continue
            novo.append(a)
            meio = []
            for n in nos:
                t = ((n[0] - a[0]) * (b[0] - a[0]) + (n[1] - a[1]) * (b[1] - a[1])) / L ** 2
                if TOL / L < t < 1 - TOL / L and abs((n[0] - a[0]) * (b[1] - a[1]) - (n[1] - a[1]) * (b[0] - a[0])) / L < TOL / 2:
                    meio.append((t, n))
            novo += [n for _, n in sorted(meio)]
        p[:] = novo


def partir(a, b, polis):
    """Trecho a-b da superfície partido nos vértices dos blocos de solo que caem sobre ele. Uma Line load que passa ao lado de um
    vértice arredondado fica fora da malha, e o PLAXIS a ignora sem avisar."""
    L = math.dist(a, b)
    nos = {}
    for p in polis:
        for n in p:
            t = ((n[0] - a[0]) * (b[0] - a[0]) + (n[1] - a[1]) * (b[1] - a[1])) / L ** 2
            if -TOL / L < t < 1 + TOL / L and abs((n[0] - a[0]) * (b[1] - a[1]) - (n[1] - a[1]) * (b[0] - a[0])) / L < TOL:
                nos[n] = t
    q = sorted(nos, key=nos.get)
    return list(zip(q, q[1:]))


def agua(c, s, xmin, xmax, y0):
    """Níveis d'água (inicial, final): poligonais (x, y) ou None. Durante a obra o NA fica na cota da base ou abaixo dela."""
    if c["h1"] >= SEM_AGUA:
        return None, None
    h1 = c["h1"]
    h2 = c["h2"] if c["h2"] < SEM_AGUA else max(h1, s["zt"])
    ini = max(h2, -y0)
    # a linha sobe da frente da base até o ponto mais à frente do tardoz que a água alcança
    xs = [x for x, z in s["tardoz"] if z >= h1 - 1e-9] + ([x_em(s["tardoz"], h1)] if h1 < s["zr"] else [])
    xt = max(min(xs), s["xt"] + 0.01) if xs else s["xr"]
    pi = [(xmin, -ini), (xmax, -ini)]
    if abs(h1 - ini) < 1e-9 and abs(h2 - ini) < 1e-9:
        return pi, None
    return pi, [(xmin, -h2), (s["xt"], -h2), (round(xt, 4), -h1), (xmax, -h1)]


def carga_frente(c, s):
    """Solo da frente não considerado como apoio: entra só como peso sobre o terreno, no nível da base."""
    ff = c["ff"]
    if ff["h"] <= 0:
        return ff["f"]
    cm = next(x for x in c["camadas"] if x["nome"] == ff["solo"])
    seco = min(max(c["h2"] - (s["zt"] - ff["h"]), 0.0), ff["h"])
    return cm["gamma"] * seco + (cm["gamma_sat"] - GAMMA_W) * (ff["h"] - seco) + ff["f"]


def montar(c, o, g, modelo="MC", ident="muro"):
    """Tudo o que o modelo precisa, em números. c: caso normalizado; o: opções do PLAXIS; g: círculo crítico manual."""
    s = seccao(c["geometria"])
    xmin, ymin, xmax = contorno(c, o, s, g)
    ter = terreno_ate(c, xmax)
    topo = max(y for _, y in ter)
    muro = Polygon([(x, -z) for x, z in s["pts"]])
    y0 = -max(s["zt"], s["zr"])
    real = c["ff"]["tipo"] != "nao" and c["ff"]["h"] > 0           # solo da frente entra como solo
    yf = -(s["zt"] - c["ff"]["h"]) if real else -s["zt"]
    # perfil completo: frente, face, topo do muro, tardoz até o terreno, terreno
    face = [(x, -z) for x, z in s["face"][::-1] if -z > yf + 1e-9]
    xf = x_em(s["face"], -yf) if real else s["xt"]
    h = c["terreno"]["h"]
    tz = [(x, -z) for x, z in s["tardoz"] if z < h - 1e-9] if h else []
    perfil = Polygon([(xmin, ymin), (xmin, yf), (xf, yf)] + face + (tz or [(0.0, 0.0)]) + ter + [(xmax, ymin)])
    solo = perfil.buffer(0).difference(muro)
    # solo entre a cota mais funda e o fundo inclinado da base: entra junto com o muro
    sob = Polygon([(s["xt"], -s["zt"]), (s["xr"], -s["zr"]), (s["xr"], y0), (s["xt"], y0)]).buffer(0)
    acima = _area(solo.intersection(box(xmin, y0, xmax, topo + 1)))
    sob = _area(_area(sob).intersection(acima))
    if not real:                                                  # frente até o nível do bordo da base
        sob = unary_union([sob] + [p for p in _poligonos(acima.difference(sob)) if p.bounds[0] < xmin + 1e-6])
    aterro = _area(acima.difference(sob))
    nv = niveis(y0, topo, o["passo"])
    faixas = [("inicial", _area(solo.intersection(box(xmin, ymin, xmax, y0)))), ("muro", sob)]
    a = y0
    for k, b in enumerate(nv):
        faixas.append((k, _area(aterro.intersection(box(xmin, a, xmax, b)))))
        a = b
    regs, polis = [], [_pts(muro)]
    cams = c["camadas"]
    for etapa, geo in faixas:
        for i, cm in enumerate(cams):
            ys = topo + 1 if i == 0 else -cm["z_topo"]
            yi = max(-cm["z_base"], ymin)
            if ys <= yi:
                continue
            for p in _poligonos(geo.intersection(box(xmin, yi, xmax, ys))):
                q = _pts(p)
                if len(q) >= 3:
                    regs.append({"camada": i, "etapa": etapa})
                    polis.append(q)
    _conformar(polis)
    for r, p in zip(regs, polis[1:]):
        r["pts"] = p
    etapas = sorted({r["etapa"] for r in regs if isinstance(r["etapa"], int)})
    ren = {k: i for i, k in enumerate(etapas)}                     # camada de aterro vazia não vira fase
    for r in regs:
        r["etapa"] = ren.get(r["etapa"], r["etapa"])
    reg_pol = [(r, Polygon(r["pts"])) for r in regs]

    def vizinha(a, b, lado=1):
        """Região encostada no lado a-b, do lado esquerdo (lado = 1) ou direito."""
        L = math.dist(a, b)
        m = Point((a[0] + b[0]) / 2 - lado * (b[1] - a[1]) / L * 2 * TOL, (a[1] + b[1]) / 2 + lado * (b[0] - a[0]) / L * 2 * TOL)
        return next((r for r, p in reg_pol if p.contains(m)), None)
    # contatos do muro, no sentido horário (o solo fica à esquerda)
    pm = polis[0]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pm, pm[1:] + pm[:1])) > 0:
        pm.reverse()
    base = LineString([(s["xt"], -s["zt"]), (s["xr"], -s["zr"])])
    face_l = LineString([(x, -z) for x, z in s["face"]])
    contatos = []
    for a, b in zip(pm, pm[1:] + pm[:1]):
        r = vizinha(a, b)
        m = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        onde = "base" if base.distance(m) < TOL else "frente" if face_l.distance(m) < TOL else "tardoz"
        if r is not None:
            contatos.append({"a": a, "b": b, "onde": onde, "camada": r["camada"], "etapa": "muro" if onde == "base" else r["etapa"]})
    # degraus verticais do terreno: face com ux fixo, em pedaços iguais aos das camadas de aterro
    apoios = []
    if o["apoio_degrau"] == "ux fixo":
        for (xa, ya), (xb, yb) in zip(ter, ter[1:]):
            if abs(xb - xa) < 1e-9 and abs(ya - yb) > 1e-6:
                for r, p in reg_pol:
                    for a, b in zip(r["pts"], r["pts"][1:] + r["pts"][:1]):
                        if abs(a[0] - xa) < TOL and abs(b[0] - xa) < TOL and min(ya, yb) - TOL <= min(a[1], b[1]) and max(a[1], b[1]) <= max(ya, yb) + TOL:
                            apoios.append({"a": a, "b": b, "etapa": r["etapa"]})
    retas = [(a, b) for a, b in zip(ter, ter[1:]) if b[0] - a[0] > 1e-6]
    trechos = [t for a, b in retas for t in partir(a, b, polis[1:])]
    qf = c["ff"]["f"] if real else carga_frente(c, s)
    na0, na1 = agua(c, s, xmin, xmax, y0)
    plano = all(abs(y - ter[0][1]) < 1e-9 for _, y in ter)
    cmin = o["c_min"] if plano else o["c_min_talude"]
    solos = [{"nome": cm["nome"], "gamma": cm["gamma"], "gamma_sat": cm["gamma_sat"], "c": max(cm["c"], cmin), "c_dado": cm["c"], "phi": cm["phi"],
              "psi": cm["psi"], "E": cm["E"] * 1000, "nu": cm["nu"], "Rinter": cm["Rinter"]} for cm in cams]
    ib = next(k["camada"] for k in contatos if k["onde"] == "base")
    fd = c["fundacao"]
    contato = {**solos[ib], "Rinter": 1.0, "nome": "Contato da base"}
    if fd["tipo"] != "profile":
        contato.update(c=fd["a"], phi=fd["psi"] if fd["tipo"] == "angle" else math.degrees(math.atan(fd["mu"])), psi=0.0)
    n = max(ren.values()) + 1 if ren else 0
    return {"id": ident, "modelo": modelo, "contorno": [xmin, ymin, xmax, round(max(topo, 0.0), 4)], "muro": pm, "area": muro.area,
            "regioes": regs, "contatos": contatos, "apoios": apoios, "terreno": ter, "y0": y0, "yf": yf, "xf": xf, "frente_real": real,
            "camadas_aterro": [max(y for r in regs if r["etapa"] == k for _, y in r["pts"]) for k in range(n)],
            "q": c["q"], "trechos_q": trechos if c["q"] > 0 else [], "retas_q": retas if c["q"] > 0 else [], "q_frente": qf, "x_frente": [xmin, xf if real else s["xt"]],
            "trechos_frente": partir((xmin, yf), (xf if real else s["xt"], yf), polis[1:]) if qf > 0 else [],
            "na_inicial": na0 if na0 and na0[0][1] > ymin else None, "na_final": na1, "plano": plano, "c_min": cmin,
            "solos": solos, "contato": contato, "contato_base": fd["tipo"],
            "concreto": {"gamma": c["gama_muro"], "E": o["E_muro"] * 1e6, "nu": o["nu_muro"]},
            "HS": {k: o["hs_" + k] for k in ("Eoed", "Eur", "m", "pref", "nuur")},
            "malha": opcoes.MALHAS[o["malha"]], "coarseness": o["coarseness"], "passos": o["passos"], "passos_safety": o["passos_safety"],
            "pontos": {"topo": (s["face"][0][0], 0.0), "topo_tras": (0.0, 0.0), "pe": (s["xt"], -s["zt"]), "tras": (s["xr"], -s["zr"])}}


def fases(m):
    """[(identificação, o que acontece)] na ordem do cálculo; a mesma lista vale para o PLAXIS e para a memória."""
    out = [("F01_muro", "muro", "Constrói o muro sobre o terreno, com a interface da base")]
    n = 2
    for k, y in enumerate(m["camadas_aterro"]):
        out.append((f"F{n:02d}_aterro_{k + 1}", k, f"Aterro até y = {round(y, 2) + 0.0:.2f} m".replace(".", ",").replace("-", "−")))
        n += 1
    if m["trechos_q"]:
        out.append((f"F{n:02d}_sobrecarga", "q", "Sobrecarga q sobre o terreno"))
        n += 1
    if m["na_final"]:
        out.append((f"F{n:02d}_agua", "agua", "Nível d'água final atrás e na frente do muro"))
        n += 1
    return out + [(f"F{n:02d}_safety", "safety", "Safety: redução de c' e tan φ' até a ruptura (ΣMsf)")]


# ---------------------------------------------------------------------- conversa com o PLAXIS
class MuroPlaxis:
    def __init__(self, s_i, g_i):
        self.s_i, self.g_i, self.log, self.nomes, self.fases = s_i, g_i, [], {}, []

    def _solo(self, m, ident, hs=None, elastico=False):
        g, log = self.g_i, self.log
        mat = g.soilmat()
        definir(log, mat, "Identification", ident)
        tipo, nome = (1, "Linear Elastic") if elastico else (3, "Hardening soil") if hs else (2, "Mohr-Coulomb")
        tentar(log, "SoilModel", lambda: mat.setproperties("SoilModel", tipo), lambda: mat.setproperties("SoilModel", nome))
        definir(log, mat, "DrainageType", "Non-porous" if elastico else "Drained")
        definir(log, mat, "gammaUnsat", m["gamma"])
        if not elastico:
            definir(log, mat, "gammaSat", m["gamma_sat"])
        if hs:
            definir(log, mat, "E50ref", m["E"], ("E50Ref",))
            definir(log, mat, "EoedRef", m["E"] * hs["Eoed"], ("Eoedref", "EOedRef"))
            definir(log, mat, "EurRef", m["E"] * hs["Eur"], ("Eurref", "EURRef"))
            definir(log, mat, "powerm", hs["m"], ("m", "Powerm"))
            definir(log, mat, "nuUR", hs["nuur"], ("nu_ur", "NuUR", "nuur"))
            definir(log, mat, "pRef", hs["pref"], ("Pref", "pref"))
        else:
            definir(log, mat, "ERef", m["E"], ("Eref",))
            definir(log, mat, "nu", m["nu"])
        if elastico:
            return mat
        definir(log, mat, "cRef", m["c"], ("cref",))
        definir(log, mat, "phi", m["phi"])
        definir(log, mat, "psi", m["psi"])
        if m["Rinter"] < 1:
            definir(log, mat, "InterfaceStrengthDetermination", "Manual", ("InterfaceStrength", "Strength"))
            definir(log, mat, "Rinter", m["Rinter"])
        return mat

    def _material(self, obj, mat, rot):
        tentar(self.log, f"material {rot}", lambda: obj.setproperties("Material", mat), lambda: setattr(obj, "Material", mat))

    def construir(self, m):
        g, log = self.g_i, self.log
        self.s_i.new()
        tentar(log, "plane strain / 15 nós",
               lambda: g.setproperties("ModelType", "Plane strain", "ElementType", "15-Noded"),
               lambda: (setattr(g.Project, "ModelType", "Plane strain"), setattr(g.Project, "ElementType", "15-Noded")))
        tentar(log, "unidades", lambda: g.setproperties("UnitForce", "kN", "UnitLength", "m", "UnitTime", "day", "WaterWeight", GAMMA_W))
        opcional(log, "título", lambda: g.setproperties("Title", m["id"]))
        g.SoilContour.initializerectangular(*m["contorno"])
        hs = m["HS"] if m["modelo"] == "HS" else None
        mats = [self._solo(s, f"{i}_{s['nome']}", hs) for i, s in enumerate(m["solos"], 1)]
        m_base = self._solo(m["contato"], "Contato_da_base", hs)
        m_muro = self._solo(m["concreto"], "Muro", elastico=True)

        g.gotostructures()
        res = g.polygon(*m["muro"])
        muro = achar(res, "Soil")
        self._material(muro, m_muro, "muro")
        pol = opcional(log, "polígono do muro", lambda: achar(res, "Polygon"))
        solos = {}
        for r in m["regioes"]:
            s = achar(g.polygon(*r["pts"]), "Soil")
            self._material(s, mats[r["camada"]], "solo")
            solos.setdefault(r["etapa"], []).append(s)
        ifs = {}
        self.nomes["interfaces"] = []
        for k in m["contatos"]:
            i = achar(g.posinterface(k["a"], k["b"]), "Interface")
            definir(log, i, "MaterialMode", "Custom")
            self._material(i, m_base if k["onde"] == "base" else mats[k["camada"]], "interface")
            ifs.setdefault(k["etapa"], []).append(i)
            self.nomes["interfaces"].append(nome_de(i))
        self.nomes["muro"] = nome_de(muro)

        def carga(a, b, q):
            ln = achar(g.lineload(a, b), "LineLoad")
            tentar(log, "qy", lambda: definir(log, ln, "qy_start", -q, ("qy_start_ref", "qy")))
            return ln
        cq = [carga(a, b, m["q"]) for a, b in m["trechos_q"]]
        cf = [carga(a, b, m["q_frente"]) for a, b in m["trechos_frente"]]
        ap = {}
        for k in m["apoios"]:
            d = achar(tentar(log, "line displacement", lambda k=k: g.linedispl(k["a"], k["b"]), lambda k=k: g.linedisplacement(k["a"], k["b"])), "Displacement")
            definir(log, d, "Displacement_x", "Fixed")
            definir(log, d, "Displacement_y", "Free")
            ap.setdefault(k["etapa"], []).append(d)
        nas = []
        if m["na_inicial"] or m["na_final"]:
            g.gotoflow()
            for pts in (m["na_inicial"], m["na_final"]):
                w = g.waterlevel(*pts) if pts else None
                nas.append(w[0] if isinstance(w, (list, tuple)) else w)

        g.gotomesh()
        if pol is not None:
            opcional(log, "Coarseness factor do muro", lambda: definir(log, pol, "CoarsenessFactor", m["coarseness"]))
        tentar(log, "gerar malha", lambda: g.mesh(m["malha"]))

        g.gotostages()
        fi = g.InitialPhase
        definir(log, fi, "DeformCalcType", "K0 procedure", ("CalculationType",))
        for etapa, lista in solos.items():
            for s in lista:
                (ativar if etapa == "inicial" else desativar)(log, g, s, fi, f"solo {etapa} na fase inicial")
        desativar(log, g, muro, fi, "muro na fase inicial")

        def na(w, f):
            tentar(log, "NA global", lambda: g.setglobalwaterlevel(w, f), lambda: g.Water.GlobalWaterLevel.__setitem__(f, w))
        if nas and nas[0] is not None:
            na(nas[0], fi)
        f = fi
        for ident, que, _ in fases(m):
            f = g.phase(f)
            definir(log, f, "Identification", ident)
            self.fases.append((ident, f))
            if que == "safety":
                definir(log, f, "DeformCalcType", "Safety", ("CalculationType",))
                opcional(log, "passos guardados", lambda f=f: f.setproperties("MaxStepsStored", m["passos_safety"]),
                         lambda f=f: setattr(f, "MaxStepsStored", m["passos_safety"]))
            opcional(log, "Use default iter parameters", lambda f=f: f.Deform.setproperties("UseDefaultIterationParams", False))
            opcional(log, "Max steps", lambda f=f, q=que: f.Deform.setproperties("MaxSteps", m["passos_safety" if q == "safety" else "passos"]))
            if que in (0, "safety"):          # os deslocamentos contam a partir do início do aterro
                tentar(log, "Reset displacements to zero", lambda f=f: f.Deform.setproperties("ResetDisplacementsToZero", True))
            if que == "muro":
                ativar(log, g, muro, f, "muro")
            for grupo, rot in ((solos, "solo"), (ifs, "interface"), (ap, "apoio do degrau")):
                for obj in grupo.get(que, []):
                    ativar(log, g, obj, f, rot)
            if que == 0:
                for ln in cf:
                    ativar(log, g, ln, f, "carga na frente")
            if que == "q":
                for ln in cq:
                    ativar(log, g, ln, f, "sobrecarga")
            if que == "agua":
                na(nas[1], f)
        self.nomes["fases"] = [i for i, _ in self.fases]

    def calcular(self):
        t0 = time.time()
        tentar(self.log, "calcular", lambda: self.g_i.calculate())
        res = []
        for ident, f in [("Fase inicial", self.g_i.InitialPhase)] + self.fases:
            r = {"fase": ident, "resultado": str(valor(getattr(f, "CalculationResult", None)))}
            opcional(self.log, "LogInfo", lambda f=f: r.__setitem__("LogInfo", str(valor(f.LogInfo))))
            if ident.endswith("safety"):
                r["SumMsf"] = opcional(self.log, "SumMsf", lambda f=f: float(valor(f.Reached.SumMsf)))
            res.append(r)
        return res, round(time.time() - t0, 1)


OK = ("1", "OK", "True")


def rodar_caso(s_i, g_i, m, pasta):
    """Monta, calcula e salva. Devolve o dicionário gravado em modelo_info.json."""
    os.makedirs(pasta, exist_ok=True)
    proj = os.path.abspath(os.path.join(pasta, m["id"] + ".p2dx"))
    w = MuroPlaxis(s_i, g_i)
    info = {"id": m["id"], "projeto": proj, "inicio": time.strftime("%d/%m/%Y %H:%M:%S"), "modelo": m, "ok": False}

    def salvar():
        tentar(w.log, "salvar", lambda: g_i.save(proj), lambda: s_i.save(proj))
    try:
        w.construir(m)
        salvar()
        info["fases_calc"], info["t_calc_s"] = w.calcular()
        salvar()
        ruins = [r for r in info["fases_calc"] if r["resultado"] not in OK]
        info["FS"] = info["fases_calc"][-1].get("SumMsf") if not ruins else None
        info["ok"] = not ruins
        if ruins:
            r = ruins[0]
            info["erro"] = f"a fase {r['fase']} não terminou no PLAXIS (LogInfo {r.get('LogInfo')})" + (
                ": o solo rompeu antes de receber toda a carga da fase" if r.get("LogInfo") in ("101", "103", "111") else "")
    except Exception as e:  # noqa: BLE001 - a API levanta tipos variados
        info["erro"] = f"{type(e).__name__}: {e}"[:2000]
    info["nomes"], info["log_api"] = w.nomes, w.log
    with open(os.path.join(pasta, "modelo_info.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=1, default=str)
    return info
