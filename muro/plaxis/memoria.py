"""Capítulo do PLAXIS 2D na memória de cálculo: o que o modelo adota, o passo a passo para refazer à mão e os resultados."""
from __future__ import annotations

import math

from ..caso import GAMMA_W
from ..croquis import br
from . import modelo, opcoes

FONTE = "PLAXIS 2D, resultados lidos no Output"
REFS = [
    "BENTLEY SYSTEMS. **PLAXIS 2D 2024.2**: reference manual 2D. [S. l.]: Bentley Systems, 2024.",
    "BENTLEY SYSTEMS. **PLAXIS 2D 2024.2**: material models manual. [S. l.]: Bentley Systems, 2024.",
    "BOLTON, M. D. The strength and dilatancy of sands. **Géotechnique**, London, v. 36, n. 1, p. 65-78, 1986.",
]
CONTATO = {"profile": "φ′ e c′ do solo sob a base (Rinter = 1)", "angle": "ângulo ψ e adesão informados", "mu": "coeficiente μ e adesão informados"}


def sim(b):
    return "atende" if b else "não atende"


def fs(v):
    return "sem ação" if math.isinf(v) else br(v)


def resumo(c, o, rods):
    """Linhas para o quadro de resultados do começo da memória."""
    out = []
    for v in rods:
        suf = f" ({v['modelo']})" if len(rods) > 1 else ""
        if v["erro"]:
            out.append(["PLAXIS 2D" + suf, "não calculou", "–", "não atende"])
            continue
        out.append(["PLAXIS 2D: ΣMsf da fase Safety" + suf, br(v["FS"]), "≥ " + br(c["FS_g"]), sim(v["verificacoes"]["global"])])
        if o["u_max"] and v["fases"]:
            out.append(["PLAXIS 2D: deslocamento do topo (mm)" + suf, br(v["fases"][-1]["u_topo"], 1), "≤ " + br(o["u_max"], 1), sim(v["verificacoes"]["deslocamento"])])
    return out


def _passos(c, o, m):
    x0, y0, x1, y1 = m["contorno"]
    pt = lambda p: f"({br(p[0])}; {br(p[1])})"  # noqa: E731
    out = [["File > New project", "Model: Plane strain; Elements: 15-Noded; unidades kN, m e day; " f"γwater = {br(GAMMA_W, 0)} kN/m³"],
           ["Project properties > Contour", f"xmin = {br(x0)}; xmax = {br(x1)}; ymin = {br(y0)}; ymax = {br(y1)}"],
           ["Show materials > Soil and interfaces", "um material por camada, mais o Contato_da_base e o Muro (tabelas de materiais)"],
           ["Structures > Create soil polygon", "o muro: " + ", ".join(pt(p) for p in m["muro"])],
           ["Structures > Create soil polygon", f"{len(m['regioes'])} blocos de solo: terreno até a base e aterro em camadas (figura do modelo)"],
           ["Structures > Create interface", "em todo o contorno do muro que toca o solo; Material mode = Custom, com o material da camada, e o Contato_da_base na base"]]
    if m["trechos_q"]:
        out.append(["Structures > Create line load", f"sobre o terreno atrás do muro: qy,start,ref = {br(-m['q'], 1)} kN/m/m"])
    if m["q_frente"] > 0:
        out.append(["Structures > Create line load", f"na frente, em y = {br(m['yf'])} m: qy,start,ref = {br(-m['q_frente'], 1)} kN/m/m"])
    if m["apoios"]:
        out.append(["Structures > Create line displacement", "na face do degrau do terreno: Displacement x = Fixed; Displacement y = Free"])
    for rot, na in (("durante a obra", m["na_inicial"]), ("final", m["na_final"])):
        if na:
            out.append(["Flow conditions > Create water level", f"NA {rot}: " + ", ".join(pt(p) for p in na)])
    out += [["Mesh", f"Coarseness factor do muro = {br(m['coarseness'], 3).rstrip('0').rstrip(',')}; Generate mesh, Element distribution = {o['malha']}"],
            ["Staged construction > Initial phase", f"Calculation type = K0 procedure; ativo só o solo abaixo de y = {br(m['y0'])} m"]]
    for ident, que, txt in modelo.fases(m):
        ex = "; Reset displacements to zero" if que in (0, "safety") else ""
        ex += "; ativa também a carga na frente" if que == 0 and m["q_frente"] > 0 else ""
        out.append([f"Add phase: {ident}", f"{'Calculation type = Safety' if que == 'safety' else 'Calculation type = Plastic'}: {(txt[0].lower() + txt[1:]).removeprefix('safety: ')}{ex}"])
    return out + [["Calculate", f"Max steps = {m['passos']} nas fases de obra e {m['passos_safety']} na Safety"],
                  ["View calculation results", "Deformations > Total displacements |u|; na Safety, Incremental displacements |Δu|; duplo clique na interface para as tensões"]]


def capitulo(d, c, o, r, g, rods, figs):
    m = rods[0]["m"]
    d.h(1, "Análise no PLAXIS 2D")
    d.p("O muro e o terreno foram calculados por elementos finitos no PLAXIS 2D, em deformação plana. O modelo segue a obra: o terreno até a cota da "
        "base, o muro, o aterro em camadas, a sobrecarga e a água. No fim, a fase Safety reduz c′ e tan φ′ do solo e das interfaces até a ruptura; o fator dessa redução é o ΣMsf.")
    d.eq(r"\Sigma M_{sf}=\frac{\tan\varphi'}{\tan\varphi'_{red}}=\frac{c'}{c'_{red}}")
    d.h(2, "Modelo")
    base = "Rinter = " + "; ".join(f"{br(s['Rinter'])} em {s['nome']}" for s in m["solos"])
    it = ["O muro é um bloco de solo com material Linear elastic, Non-porous: tem peso e rigidez, não rompe. As tensões no concreto são verificadas à parte.",
          f"Módulo do muro E′ref = {br(m['concreto']['E'] / 1e6)} GPa ({o['E_origem']}) e ν = {br(m['concreto']['nu'])}.",
          f"Contato do muro com o solo por interfaces. No tardoz e na frente, {base}. Na base: {CONTATO[m['contato_base']]}.",
          "Dilatância ψ = φ′ − 30°, sem valor negativo (Bolton, 1986).",
          f"O aterro atrás do muro ocupa toda a largura do modelo e sobe em camadas de {br(o['passo'])} m."]
    if any(s["c"] > s["c_dado"] for s in m["solos"]):
        it.append(f"Coesão mínima de {br(m['c_min'])} kPa em " + ", ".join(s["nome"] for s in m["solos"] if s["c"] > s["c_dado"])
                  + ", para o cálculo convergir junto à superfície. Ela aumenta um pouco o FS.")
    if m["frente_real"]:
        it.append("O solo da frente entra como solo e segura o muro só com o que ele mobiliza; não há escolha entre repouso e passivo.")
    elif m["q_frente"] > 0:
        it.append(f"O solo da frente não conta como apoio: entra só como peso, uma Line load de {br(m['q_frente'], 1)} kPa no nível da base.")
    if m["na_final"]:
        it.append("A linha do nível d'água passa por baixo do muro, da frente para trás. A subpressão sempre age no PLAXIS, mesmo quando o cálculo manual não a considera.")
    if m["apoios"]:
        it.append("O degrau vertical do terreno representa outra parede atrás do muro. A face dele não anda na horizontal (Line displacement, ux fixo).")
    d.lista(it)
    H = -m["y0"]
    x0, y0, x1, y1 = m["contorno"]
    d.p(f"Contorno: {br(m['pontos']['pe'][0] - x0, 1)} m na frente, {br(x1, 1)} m atrás e {br(m['y0'] - y0, 1)} m abaixo da base, para H = {br(H)} m. Partiu de {br(o['k_lat'], 1)}·H "
        f"dos lados e {br(o['k_fundo'], 1)}·H abaixo, e cresce se for preciso para passar 1 H do terreno e do círculo crítico do cálculo manual.")
    d.img(figs[0].get("modelo"), "Modelo do PLAXIS 2D")
    hs = any(v["modelo"] == "HS" for v in rods)
    d.tab(["Material", "γunsat", "γsat", "E′ref (MPa)", "ν", "c′ref (kPa)", "φ′ (°)", "ψ (°)", "Rinter"],
          [[s["nome"], br(s["gamma"]), br(s["gamma_sat"]), br(s["E"] / 1000, 1), br(s["nu"]), br(s["c"], 1), br(s["phi"], 1), br(s["psi"], 1), br(s["Rinter"])]
           for s in m["solos"] + [m["contato"]]] + [["Muro", br(m["concreto"]["gamma"]), "–", br(m["concreto"]["E"] / 1000, 0), br(m["concreto"]["nu"]), "–", "–", "–", "–"]],
          "γ em kN/m³. Drainage type: Drained nos solos e Non-porous no muro.", "Materiais no PLAXIS")
    if hs:
        q = m["HS"]
        d.p(f"No Hardening soil: E50,ref = E da camada, Eoed,ref = {br(q['Eoed'])}·E50,ref, Eur,ref = {br(q['Eur'])}·E50,ref, m = {br(q['m'])}, pref = {br(q['pref'], 0)} kPa e ν′ur = {br(q['nuur'])}.")
    d.h(2, "Passo a passo no PLAXIS 2D")
    d.p("O programa manda estes comandos pelo servidor de scripts. A tabela serve para conferir ou refazer o modelo à mão.")
    d.tab(["Onde", "O que fazer"], _passos(c, o, m), titulo="Passo a passo no PLAXIS 2D")
    d.img(figs[0].get("fases"), "Fases de cálculo")
    for v, fg in zip(rods, figs):
        _resultados(d, c, o, r, g, v, fg, len(rods) > 1)


def _por_que(r, F, agua):
    """Diferença entre as forças do PLAXIS e as do cálculo manual, com os números desta rodada."""
    def mais(a, b):
        q = 100 * (a / b - 1) if b else 0
        return "praticamente igual à" if abs(q) < 2 else f"{br(abs(q), 0)} % {'maior' if q > 0 else 'menor'} que a"
    t = (f"Nesta rodada, a força horizontal na base é {br(F['T'], 1)} kN/m, {mais(F['T'], r['T'])} do cálculo manual ({br(r['T'], 1)} kN/m), "
         f"e a normal é {br(F['N'], 1)} kN/m, {mais(F['N'], r['N'])} do cálculo manual ({br(r['N'], 1)} kN/m).")
    if F["N"] > 1.02 * r["N"] and not agua:
        t += " A normal cresce porque o aterro recalca mais que o muro e o puxa para baixo pelo atrito no tardoz."
    return t


def _resultados(d, c, o, r, g, v, fg, varios):
    d.h(2, "Resultados" + (f" com {opcoes.ROT_MODELO[v['modelo']]}" if varios else ""))
    if v["erro"]:
        d.p(f"**O PLAXIS não terminou o cálculo: {v['erro']}.** O modelo não chegou ao equilíbrio e não há FS desta rodada.")
        return
    d.p(f"A fase Safety chegou a ΣMsf = {br(v['FS'])}. Exigido {br(c['FS_g'])}: **{sim(v['verificacoes']['global'])}**."
        + (f" O cálculo manual deu {br(g['FS'])} na estabilidade global (Bishop)." if g else "")
        + " O ΣMsf é o do mecanismo mais crítico, que pode ser a ruptura global, a da fundação ou o deslizamento; a figura do mecanismo mostra qual foi.")
    for a in v["avisos"]:
        d.p("**Aviso:** " + a + ".")
    d.img(fg.get("msf"), "Curva ΣMsf na fase Safety", FONTE)
    for i in v["imagens"]:
        d.img(i["arquivo"], i["legenda"], "PLAXIS 2D (Output), imagem exportada pelo programa")
    if v["fases"]:
        d.p("Deslocamentos do muro. Eles contam a partir do início do aterro; antes disso age só o peso do próprio muro.")
        d.tab(["Fase", "Topo, horizontal", "Pé, horizontal", "Recalque do pé", "Recalque atrás", "Rotação"],
              [[f["nome"].replace("_", " ")] + [br(f[k], 1) for k in ("u_topo", "u_pe", "rec_pe", "rec_tras")] + ["1/" + br(1 / abs(f["rot"]), 0) if abs(f["rot"]) > 1e-5 else "0"] for f in v["fases"]],
              "Em mm; horizontal positivo para a frente. Rotação = diferença entre topo e pé dividida pela altura.", "Deslocamentos do muro", FONTE)
        u = v["fases"][-1]["u_topo"]
        d.p(f"No fim da obra o topo anda {br(u, 1)} mm. " + (f"Limite informado {br(o['u_max'], 1)} mm: **{sim(v['verificacoes']['deslocamento'])}**." if o["u_max"] else "Não foi informado limite de deslocamento."))
        d.img(fg.get("deslocamentos"), "Deslocamentos do muro por fase", FONTE)
        d.img(fg.get("recalque"), "Recalque do terreno atrás do muro no fim da obra", FONTE)
    F = v["forcas"]
    if not F:
        d.p("**Aviso:** as tensões nas interfaces não foram lidas; esta rodada não tem os FS com as forças do PLAXIS.")
        return
    d.h(3, "Verificações com as forças do PLAXIS")
    d.p("O PLAXIS não calcula FS ao tombamento, ao deslizamento nem da base. As tensões lidas nas interfaces, somadas ao longo do contato, dão as forças no muro; "
        "com elas repetem-se as verificações do cálculo manual, com as mesmas definições. "
        "As forças são as de serviço, com o solo ainda longe da ruptura; o ΣMsf, ao contrário, leva solo, contato e base à ruptura ao mesmo tempo.")
    if not F["instavel"]:
        d.p(_por_que(r, F, bool(v["m"]["na_final"] or v["m"]["na_inicial"])))
    d.img(fg.get("contato"), "Tensões nas interfaces do tardoz e da base", FONTE)
    if len(v["m"]["camadas_aterro"]) > 1:
        d.p("Os picos e zeros do gráfico do tardoz, nas divisas das camadas de aterro, são da montagem em camadas: o topo de cada camada fica sem tensão até a camada de cima entrar. "
            "As forças somadas já incluem esses pontos.")
    d.tab(["Força", "Fx (kN/m)", "Fz (kN/m)", "M tombamento", "M resistente"],
          [[f["nome"], br(f["Fx"]), br(f["Fz"]), br(f["Mtomb"]), br(f["Mres"])] for f in F["forcas"]],
          "Fx positivo empurra o muro para a frente; Fz positivo é para baixo. Momentos em kN·m/m, em torno do bordo da frente da base.", "Forças no muro lidas no PLAXIS", FONTE)
    q = F["residuo"]
    d.p(f"Conferência: peso e forças de contato somam {br(q['Fx'])} kN/m na horizontal e {br(q['Fy'])} kN/m na vertical, {br(100 * q['rel'], 1)} % do peso do muro. "
        + ("O bloco está em equilíbrio e a leitura vale." if F["equilibrio"] else "**O bloco não fecha o equilíbrio: não use os FS abaixo.**"))
    if F["instavel"]:
        d.p("**A resultante cai fora da base.**")
        return
    w = F["verificacoes"]
    lin = [["FS ao tombamento", fs(r["FS_o"]), fs(F["FS_o"]), "≥ " + br(c["FS_o"]), sim(w["tombamento"])],
           ["FS ao deslizamento", fs(r["FS_s"]), fs(F["FS_s"]), "≥ " + br(c["FS_s"]), sim(w["deslizamento"])],
           ["Excentricidade e/B", br(r["e_rel"], 3), br(F["e_rel"], 3), "≤ " + br(c["e_adm"], 3), sim(w["excentricidade"])],
           ["Tensão na base (kPa)", br(r["sigma"]), br(F["sigma"]), "–", "–"],
           ["FS da capacidade de carga", fs(r["FS_b"]), fs(F["FS_b"]), "≥ " + br(c["FS_b"]), sim(w["capacidade"])],
           ["Força horizontal na base (kN/m)", br(r["T"]), br(F["T"]), "–", "–"], ["Força normal na base (kN/m)", br(r["N"]), br(F["N"]), "–", "–"]]
    d.tab(["Grandeza", "Cálculo manual", "Com forças do PLAXIS", "Exigido", "PLAXIS"], lin,
          "Estes valores " + ("entram no resultado do muro." if o["forcas"] == "reprovam" else "são informativos: o resultado do muro usa o cálculo manual e o ΣMsf."), "Cálculo manual e PLAXIS", FONTE)
    d.tab(["Seção", "N", "V", "M", "σt (kPa)", "σc (kPa)", "τ (kPa)", "Resultado"],
          [[x["nome"], br(x["N"]), br(x["V"]), br(x["M"]), br(max(x["sig_t"], 0)), br(x["sig_c"]), br(x["tau"]), sim(x["ok"])] for x in F["secoes"]],
          "N e V em kN/m, M em kN·m/m; mesmas tensões resistentes do cálculo manual.", "Tensões nas seções do muro com as forças do PLAXIS", FONTE)
