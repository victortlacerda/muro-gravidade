"""Lê do PLAXIS 2D Output o que a verificação do muro precisa e grava resultados.json: deslocamentos do muro em cada fase,
tensões nas interfaces e recalque do terreno na última fase de obra, curva ΣMsf da fase Safety e imagens do Output.
Cada leitura falha sozinha e fica registrada em 'faltou'; o resto continua."""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

from .api import conectar, nome_de, opcional, tentar, valor


def _lista(x):
    x = valor(x)
    if isinstance(x, str):                       # objeto inativo na fase: o Output responde com texto
        raise ValueError(f"sem resultado numérico ({x[:60]!r})")
    try:
        return [float(valor(v)) for v in x]
    except TypeError:
        return [float(x)]


def ident(f):
    return str(valor(f.Identification)).split(" [")[0].strip()


def _fim(fase):
    """Último passo da fase. Pedida pela fase, a leitura devolve o passo que estiver carregado no Output, que pode ser outro."""
    ps = list(fase.Steps)
    return ps[-1] if ps else fase


class Leitor:
    def __init__(self, g_o, log):
        self.g, self.log, self.RT = g_o, log, g_o.ResultTypes

    def tipo(self, grupo, *nomes):
        G = getattr(self.RT, grupo)
        return tentar(self.log, f"{grupo}.{nomes[0]}", *[lambda n=n: getattr(G, n) for n in nomes])

    def solo(self, fase, *nomes):
        fim = _fim(fase)
        return [_lista(self.g.getresults(fim, self.tipo("Soil", n), "node")) for n in nomes]

    def interfaces(self, fase, nomes):
        """Pontos de tensão de cada interface do modelo, na ordem em que foram criadas."""
        fase = _fim(fase)
        tipos = {"x": ("X",), "y": ("Y",), "sn": ("InterfaceTotalNormalStress",), "sn_ef": ("InterfaceEffectiveNormalStress",),
                 "tau": ("InterfaceShearStress",)}
        objs = list(self.g.Interfaces)
        out = []
        for base in nomes:
            d = {k: [] for k in tipos}
            for o in [o for o in objs if nome_de(o) == base or nome_de(o).startswith(base + "_")]:
                cols = {k: _lista(tentar(self.log, f"interface {k}", lambda o=o, v=v: self.g.getresults(o, fase, self.tipo("Interface", *v), "node"),
                                         lambda o=o, v=v: self.g.getresults(o, fase, self.tipo("Interface", *v), "stresspoint"))) for k, v in tipos.items()}
                if len({len(c) for c in cols.values()}) != 1:
                    raise ValueError(f"{base}: colunas de tamanhos diferentes")
                for k in d:
                    d[k] += cols[k]
            if not d["x"]:
                raise ValueError(f"{base} não encontrada no Output")
            out.append(d)
        return out


def _mais_perto(X, Y, U, V, p):
    i = min(range(len(X)), key=lambda i: (X[i] - p[0]) ** 2 + (Y[i] - p[1]) ** 2)
    return {"x": X[i], "y": Y[i], "ux": U[i], "uy": V[i], "dist": math.dist((X[i], Y[i]), p)}


def _y_terreno(ter, x):
    for (xa, ya), (xb, yb) in zip(ter, ter[1:]):
        if xb > xa and xa - 1e-6 <= x <= xb + 1e-6:
            return ya + (x - xa) * (yb - ya) / (xb - xa)
    return None


def _guardados(passos, pasta):
    """O Output lista todos os passos, mas só lê os guardados (arquivos data.NNN do projeto)."""
    tem = {int(q.suffix[1:]) for d in Path(pasta).glob("*.p2dxdat") for q in d.glob("data.*") if q.suffix[1:].isdigit()}
    return [s for s in passos if int(str(valor(s.Name)).rsplit("_", 1)[1]) in tem] if tem else passos


def curva_msf(L, fase, p, pasta):
    """ΣMsf × deslocamento total do topo do muro, nos passos guardados da fase Safety."""
    tp, pts, falhas, t0 = L.tipo("Soil", "Utot"), [], 0, time.time()
    todos = list(fase.Steps)
    passos = opcional(L.log, "passos guardados", lambda: _guardados(todos, pasta)) or todos
    # o fim vem primeiro, porque mostra o patamar; os outros vêm espalhados, para a curva ficar inteira se o tempo acabar
    n = max(len(passos) - 6, 0)
    for i in [*range(len(passos) - 1, n - 1, -1), *range(0, n, 3), *range(1, n, 3), *range(2, n, 3)]:
        st = passos[i]
        if falhas >= 5 or time.time() - t0 > 90:
            L.log.append(f"curva ΣMsf: {len(pts)} de {len(passos)} passos lidos")
            break
        try:
            u = float(L.g.getsingleresult(st, tp, p))
            if math.isnan(u):
                raise ValueError("ponto fora do modelo")
            pts.append((i, float(valor(st.Reached.SumMsf)), abs(u) * 1000, str(valor(st.Name))))
            falhas = 0
        except Exception:  # noqa: BLE001 - passo não guardado
            falhas += 1
    pts.sort()
    if len(pts) <= 2:
        return None
    k = len(pts) - 1                      # início do patamar: daí ao fim, o ΣMsf fica a até 1 % do valor final
    while k and abs(pts[k - 1][1] / pts[-1][1] - 1) <= 0.01:
        k -= 1
    return {"msf": [p[1] for p in pts], "u_mm": [p[2] for p in pts], "patamar": k, "passo_patamar": pts[k][3]}


def _escala(L, plot, passo, rt):
    """Escala de cores do valor lido neste passo. A automática guarda a de outra fase e deixa a figura em branco ou toda azul."""
    v = _lista(tentar(L.log, "valores do gráfico", lambda: L.g.getresults(passo, rt, "node", True), lambda: L.g.getresults(passo, rt, "node")))
    a, b = min(v), max(v)
    if a > 0 or a >= -1e-3 * b:           # grandeza sem sinal: a escala parte de zero
        a = 0.0
    if b < 0 or b <= -1e-3 * a:
        b = 0.0
    if b > a:
        q = plot.LegendSettings
        q.Autoscale, q.MinValue, q.MaxValue = False, a, b


def imagens(L, pasta, passo_patamar=None):
    """Desenhos do próprio Output: deslocamentos no fim do aterro e da obra, e o mecanismo da fase Safety no início do patamar,
    porque depois dele o muro anda metros e o desenho perde o sentido."""
    g_o, log = L.g, L.log
    dest = os.path.join(pasta, "figuras")
    os.makedirs(dest, exist_ok=True)
    plot = opcional(log, "gráfico do Output", lambda: g_o.Plots[-1], lambda: list(g_o.Plots)[0])
    if plot is None:
        return []
    fs = [(ident(f), f) for f in g_o.Phases if not ident(f).lower().startswith("initial")]
    obra, seg = [x for x in fs if not x[0].endswith("safety")], [x for x in fs if x[0].endswith("safety")]
    at = [x for x in obra if "_aterro_" in x[0]][-1:]
    pedidos = [(x, ("Utot",), "deslocamento total |u|", "utot") for x in {n: (n, f) for n, f in at + obra[-1:]}.values()]
    if obra:
        pedidos += [(obra[-1], ("SigyyE", "SigmaEffyy", "EffSigyy"), "tensão vertical efetiva σ'yy", "sigyy")]
    if seg:
        pedidos += [(seg[-1], ("dUtot", "IncrementalUtot", "Utot"), "incremento de deslocamento |Δu|: mecanismo de ruptura", "mecanismo"),
                    (seg[-1], ("TotalDeviatoricStrain", "GammaS", "Gamma_s"), "deformação desviadora γs: superfície de ruptura", "gamas")]
    out = []
    for (nome, f), tipos, leg, suf in pedidos:
        arq = os.path.join(dest, f"plaxis_{nome}_{suf}.png")

        passo = _fim(f)
        if seg and f is seg[-1][1]:
            passo = next((s for s in f.Steps if str(valor(s.Name)) == passo_patamar), passo)

        def um():
            tentar(log, "fase do gráfico", lambda: setattr(plot, "Phase", f), lambda: plot.setproperties("Phase", f))
            opcional(log, "passo do gráfico", lambda: setattr(plot, "Step", passo))
            rt = tentar(log, f"resultado {suf}", *[lambda n=n: getattr(g_o.ResultTypes.Soil, n) for n in tipos])
            tentar(log, "resultado do gráfico", lambda: setattr(plot, "ResultType", rt), lambda: plot.setproperties("ResultType", rt))
            opcional(log, "escala de cores", lambda: _escala(L, plot, passo, rt))
            tentar(log, "exportar imagem", lambda: plot.export(arq, 1600, 1000), lambda: plot.export(arq))
            if not os.path.exists(arq):
                raise RuntimeError("o Output não gravou a imagem")
            return arq
        if opcional(log, f"imagem {nome} {suf}", um):
            out.append({"arquivo": arq, "legenda": f"PLAXIS 2D Output, fase {nome}: {leg}"})
    return out


def extrair(g_i, info, senha, pasta, host="localhost"):
    """Com o projeto recém-calculado aberto no Input."""
    m, log = info["modelo"], []
    out = {"FS": info["FS"], "fases": [], "faltou": []}
    g_i.gotostages()
    porta = int(valor(tentar(log, "abrir o Output", lambda: g_i.view(list(g_i.Phases)[-1]))))
    _, g_o = conectar(porta, senha, host)
    L = Leitor(g_o, log)

    def bloco(rot, fn):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            out["faltou"].append(f"{rot}: {type(e).__name__}: {str(e)[:300]}")
            return None
    fs = [(ident(f), f) for f in g_o.Phases]
    obra = [(n, f) for n, f in fs if not n.lower().startswith("initial") and not n.endswith("safety")]
    for n, f in obra:
        def ler():
            X, Y, U, V = L.solo(f, "X", "Y", "Ux", "Uy")
            r = {"nome": n, "muro": {k: _mais_perto(X, Y, U, V, p) for k, p in m["pontos"].items()}}
            if f is obra[-1][1]:
                sup = sorted((x, v) for x, y, v in zip(X, Y, V) if x > 1e-3 and (t := _y_terreno(m["terreno"], x)) is not None and abs(y - t) < 2e-3)
                r["superficie"] = {"x": [x for x, _ in sup], "uy": [v for _, v in sup]}
            return r
        r = bloco(f"deslocamentos da fase {n}", ler)
        if r:
            out["fases"].append(r)
    out["interfaces"] = bloco("tensões nas interfaces", lambda: L.interfaces(obra[-1][1], info["nomes"]["interfaces"]))
    seg = [f for n, f in fs if n.endswith("safety")]
    x, y = m["pontos"]["topo"]
    out["curva_msf"] = bloco("curva ΣMsf", lambda: curva_msf(L, seg[-1], ((x + m["pontos"]["topo_tras"][0]) / 2, y - 0.05), pasta))
    out["imagens"] = bloco("imagens do Output", lambda: imagens(L, pasta, (out["curva_msf"] or {}).get("passo_patamar"))) or []
    out["log_api"] = log
    with open(os.path.join(pasta, "resultados.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    return out
