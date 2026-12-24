"""plxscripting falso: aceita os comandos que o programa usa e devolve números inventados. Só testa o fluxo, sem o PLAXIS.
TENSOES, se preenchido pelo teste, dá as tensões de cada interface na ordem de criação."""
import math

TENSOES = []


class Obj:
    def __init__(self, nome, **kw):
        self.__dict__.update(Name=nome, **kw)

    def setproperties(self, *a):
        self.__dict__.update(zip(a[::2], a[1::2]))


class Fase(Obj):
    def __init__(self, nome, ident=None):
        super().__init__(nome, Identification=ident or nome, Deform=Obj("Deform"), Reached=Obj("Reached", SumMsf=0.0), Steps=[])


class Input:
    def __init__(self):
        self.zerar()

    def zerar(self):
        self.cont, self.ativos, self.na = {}, {}, {}
        self.Project = Obj("Project")
        self.SoilContour = Obj("SoilContour", initializerectangular=lambda *a: None)
        self.InitialPhase = Fase("InitialPhase", "Initial phase")
        self.Phases = [self.InitialPhase]
        self.Soils, self.Interfaces, self.LineLoads, self.LineDisplacements, self.mats = [], [], [], [], []

    def _n(self, t):
        self.cont[t] = self.cont.get(t, 0) + 1
        return f"{t}_{self.cont[t]}"

    def setproperties(self, *a): pass
    def soilmat(self):
        self.mats.append(Obj(self._n("SoilMat")))
        return self.mats[-1]

    def gotostructures(self): pass
    def gotoflow(self): pass
    def gotomesh(self): pass
    def gotostages(self): pass

    def polygon(self, *p):
        s = Obj(self._n("Soil"), pts=p)
        self.Soils.append(s)
        return [Obj(self._n("Polygon")), s]

    def _linha(self, col, t, a, b):
        o = Obj(self._n(t), a=a, b=b)
        col.append(o)
        return [Obj(self._n("Point")), Obj(self._n("Line")), o]

    def posinterface(self, a, b): return self._linha(self.Interfaces, "PositiveInterface", a, b)
    def lineload(self, a, b): return self._linha(self.LineLoads, "LineLoad", a, b)
    def linedispl(self, a, b): return self._linha(self.LineDisplacements, "LineDisplacement", a, b)
    def waterlevel(self, *p): return Obj(self._n("UserWaterLevel"), pts=p)
    def setglobalwaterlevel(self, w, f): self.na[f.Name] = w.Name
    def mesh(self, f): return "Generated 1 elements"

    def phase(self, ant):
        f = Fase(f"Phase_{len(self.Phases)}")
        self.Phases.append(f)
        return f

    def activate(self, o, f): self.ativos.setdefault(f.Identification, []).append(o.Name)
    def deactivate(self, o, f): self.ativos.setdefault(f.Identification, []).append("-" + o.Name)

    def calculate(self):
        for f in self.Phases:
            f.CalculationResult, f.LogInfo = 1, 0
        assert self.Phases[-1].DeformCalcType == "Safety"
        self.Phases[-1].Reached.SumMsf = 1.62

    def save(self, c): open(c, "w").write("falso")
    def view(self, f): return 10001


_G = Input()


class Servidor:
    def new(self): _G.zerar()
    def save(self, c): open(c, "w").write("falso")


class RT:
    def __init__(self, n=""): self.n = n
    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return RT(f"{self.n}.{k}".strip("."))


class Plot:
    def export(self, arq, *_):
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig = plt.figure(figsize=(4, 2.5))
        fig.text(0.1, 0.5, "imagem falsa do Output")
        fig.savefig(arq)
        plt.close(fig)


class Output:
    def __init__(self, g):
        self.g, self.ResultTypes, self.Plots = g, RT(), [Plot()]
        self.Phases = [Fase(p.Name, f"{p.Identification} [{p.Name}]") for p in g.Phases]
        self.Phases[-1].Steps = [Obj(f"S{i}", Reached=Obj("R", SumMsf=1.62 * (1 - math.exp(-i / 8)) + math.exp(-i / 8))) for i in range(100)]
        self.Interfaces = list(g.Interfaces)

    def getresults(self, *a):
        tipo, k = a[-2].n, [p.Name for p in self.Phases].index(a[-3].Name)
        if tipo.startswith("Interface"):
            d = TENSOES[self.Interfaces.index(a[0])]
            return d[{"X": "x", "Y": "y", "InterfaceTotalNormalStress": "sn", "InterfaceEffectiveNormalStress": "sn_ef", "InterfaceShearStress": "tau"}[tipo.split(".")[1]]]
        pts = [p for s in self.g.Soils for p in s.pts]
        pts += [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for s in self.g.Soils for a, b in zip(s.pts, s.pts[1:])]
        return {"Soil.X": [p[0] for p in pts], "Soil.Y": [p[1] for p in pts], "Soil.Ux": [-0.002 * k * (1 + (p[1] + 4) / 8) for p in pts],
                "Soil.Uy": [-0.003 * k * math.exp(-abs(p[0]) / 6) for p in pts]}[tipo]

    def getsingleresult(self, st, tp, p): return 0.001 * math.exp(int(st.Name[1:]) / 25)


def new_server(host="localhost", port=10000, password=None):
    assert password, "senha obrigatória"
    return Servidor(), _G if port == 10000 else Output(_G)
