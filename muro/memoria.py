"""Memória de cálculo do muro de gravidade (ABNT): dados, critérios, passo a passo, otimizador e conferência no GEO5."""
from __future__ import annotations

import math
import time
from pathlib import Path

from . import formas, terrenos
from .calculo import Atras
from .caso import GAMMA_W, SEM_AGUA, camada
from .croquis import br
from .documento import Documento, para_docx, para_html, para_latex, para_pdf

NOMES = {"Weight - wall": "Peso do muro", "Weight - earth wedge": "Peso da cunha de terra", "Active pressure": "Empuxo ativo",
         "q": "Empuxo da sobrecarga q", "Water pressure": "Água", "Uplift pressure": "Subpressão", "FF resistance": "Resistência da frente"}
FF = {"nao": "não considerada", "passive": "empuxo passivo", "at rest": "empuxo em repouso", "reduced": "1/3 do passivo + 2/3 do repouso"}
REFS = [
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6118**: projeto de estruturas de concreto. Rio de Janeiro: ABNT, 2023.",
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 11682**: estabilidade de encostas. Rio de Janeiro: ABNT, 2009.",
    "BISHOP, A. W. The use of the slip circle in the stability analysis of slopes. **Géotechnique**, London, v. 5, n. 1, p. 7-17, 1955.",
    "COULOMB, C. A. Essai sur une application des règles de maximis et minimis à quelques problèmes de statique, relatifs à l'architecture. "
    "**Mémoires de mathématique et de physique, présentés à l'Académie royale des sciences**, Paris, v. 7, p. 343-382, 1776.",
    "FINE SPOL. S R. O. **GEO5 2024**: online help. Praha: Fine, 2024. Disponível em: https://www.finesoftware.eu/help/geo5/en/.",
    "VESIĆ, A. S. Bearing capacity of shallow foundations. In: WINTERKORN, H. F.; FANG, H. Y. (ed.). **Foundation engineering handbook**. "
    "New York: Van Nostrand Reinhold, 1975. p. 121-147."]


def tx(v, casas=2):
    """Número para dentro de equação (vírgula sem espaço)."""
    return f"{v:.{casas}f}".replace(".", "{,}")


def ok(b):
    return "atende" if b else "não atende"


def fs(v):
    return "sem ação" if math.isinf(v) else br(v)


def documento(c, r, g, figs, geo=None, comp=None, otim=None, plx=None):
    """plx: {"o", "rodadas", "figs"} quando o programa é o do PLAXIS; aí a memória não cita o GEO5."""
    px = plx is not None
    s, at, ge = r["seccao"], Atras(c), c["geometria"]
    d = Documento("Memória de cálculo de muro de gravidade", c["nome"],
                  {"autor": c["autor"], "obra": c["obra"], "data": time.strftime("%d/%m/%Y"), "natureza": c["nome"]})
    v = r["verificacoes"]
    refs = REFS
    if px:
        from .plaxis.memoria import REFS as RPX
        refs = sorted([x for x in REFS if "GEO5" not in x] + (RPX if plx["rodadas"] else []), key=lambda x: x.replace("*", ""))
    # ---------------------------------------------------------------- 1
    d.h(1, "Objetivo e resultado")
    d.p("Esta memória verifica um muro de gravidade ao tombamento, ao deslizamento, à tensão na base, às tensões nas seções do muro e à "
        "estabilidade global. O muro resiste pelo próprio peso, sem armadura. Os cálculos são por metro de muro.")
    lin = []
    if v:
        lin = [["Tombamento", fs(r["FS_o"]), "≥ " + br(c["FS_o"]), ok(v["tombamento"])],
               ["Deslizamento", fs(r["FS_s"]), "≥ " + br(c["FS_s"]), ok(v["deslizamento"])],
               ["Excentricidade e/B", br(r["e_rel"], 3), "≤ " + br(c["e_adm"], 3), ok(v["excentricidade"])],
               ["Capacidade de carga", fs(r["FS_b"]), "≥ " + br(c["FS_b"]), ok(v["capacidade"])],
               ["Tensões nas seções", "ver seção de tensões", "tensões resistentes", ok(v["secoes"])]]
    if g:
        lin.append(["Estabilidade global (Bishop)", br(g["FS"]), "≥ " + br(c["FS_g"]), ok(g["ok"])])
    if px and plx["rodadas"]:
        from .plaxis import memoria as mpx
        lin += mpx.resumo(c, plx["o"], plx["rodadas"])
    d.tab(["Verificação", "Calculado", "Exigido", "Resultado"], lin, titulo="Resumo das verificações")
    tudo = bool(r["ok"] and g and g["ok"]) and (not px or all(v["ok"] for v in plx["rodadas"]))
    d.p("**O muro atende a todas as verificações.**" if tudo else "**O muro não atende a todas as verificações; ver os itens marcados na tabela.**")
    for a in r["avisos"]:
        d.p("**Aviso:** " + a)
    if not g:
        d.p("**Aviso:** a busca da estabilidade global não encontrou círculo válido; esta verificação não foi feita.")
    # ---------------------------------------------------------------- 2
    d.h(1, "Dados")
    d.h(2, "Seção do muro")
    if ge.get("forma") == "geral":
        d.p("Forma geral, dada por pontos" + ("" if px else " (opção “?” do quadro Geometry do GEO5)") + ". Origem no topo do tardoz, x para o terrapleno e z para baixo.")
        d.tab(["Ponto", "x (m)", "z (m)"], [[i, br(x), br(z)] for i, (x, z) in enumerate(s["pts"], 1)], titulo="Pontos da seção")
    else:
        f = formas.FORMAS[ge["forma"]]
        d.p((f"Forma {ge['forma'] + 1}" + ("" if px else " do quadro Geometry do GEO5")) + f": {f['nome'].lower()}. Origem no topo do tardoz, x para o terrapleno e z para baixo.")
        d.tab(["Significado", "Campo", "Valor"], [[formas.rotulo(ge["forma"], k), k, br(ge[k]) + (" m" if k[0] == "k" else "")]
                                                  for k in f["campos"]], titulo="Dimensões da seção")
    d.img(figs.get("secao"), "Seção do muro (cotas em metros)")
    d.img(figs.get("3d"), "Vista 3D do muro e do terreno")
    d.h(2, "Solo")
    d.tab(["Camada", "z (m)", "γ (kN/m³)", "γsat (kN/m³)", "φ′ (°)", "c′ (kPa)", "δ (°)"],
          [[cm["nome"], br(cm["z_topo"]) + (" a " + br(cm["z_base"]) if cm["z_base"] < 1e8 else " em diante"), br(cm["gamma"]), br(cm["gamma_sat"]),
            br(cm["phi"], 1), br(cm["c"], 1), br(cm["delta"], 1)] for cm in c["camadas"]],
          "γ: peso específico natural; γsat: saturado; φ′: ângulo de atrito; c′: coesão; δ: atrito entre o solo e o tardoz.", "Camadas de solo")
    d.h(2, "Terreno, água, sobrecarga e frente")
    it = [f"Terreno atrás do muro{'' if px else ' (quadro Terrain)'}: {terrenos.descricao(c)}.",
          f"Sobrecarga{'' if px else ' (Surcharge)'}: q = {br(c['q'])} kPa em toda a superfície." if c["q"] else "Sem sobrecarga.",
          "Sem nível d'água no trecho do muro." if c["h1"] >= s["zr"] else
          f"Nível d'água{'' if px else ' (Water)'}: h1 = {br(c['h1'])} m atrás" + (f" e h2 = {br(c['h2'])} m na frente" if c["h2"] < SEM_AGUA else ", sem água na frente")
          + ("; subpressão linear" if c["uplift"] == "linear" else "; subpressão não considerada") + ".",
          f"Solo da frente{'' if px else ' (FF resistance)'}: {FF[c['ff']['tipo']]}" + (f", espessura h = {br(c['ff']['h'])} m, camada {c['ff']['solo']}" if c["ff"]["h"] else "") + ".",
          f"Peso específico do muro: {br(c['gama_muro'])} kN/m³."]
    d.lista(it)
    # ---------------------------------------------------------------- 3
    d.h(1, "Critérios")
    d.lista(["Empuxo ativo pela teoria de Coulomb, com coesão e sem tração no solo.",
             "Com talão, forma-se uma cunha de terra apoiada nele: o empuxo age no plano da cunha com atrito δ = φ′ e o peso da cunha entra como carga. "
             "Com terreno quebrado, o ângulo do plano usa a inclinação da reta que vai do terreno junto ao muro até o ponto em que o raio a 45° + φ′/2, saindo do canto do talão, encontra o terreno" + ("" if px else " (regra do GEO5)") + ". A sobrecarga sobre a terra do talão entra como carga vertical.",
             "Terreno quebrado: envoltória dos empuxos de cada reta do terreno prolongada até o muro" + ("" if px else " (GEO5, Distribution of Earth Pressures in case of Broken Terrain)") + ". Atrás de um degrau vertical que desce, o empuxo passa a ser o do terreno de baixo a partir da profundidade em que a reta a 45° + φ′/2, saindo da borda, encontra o paramento.",
             "Tombamento em torno do bordo da frente da base; deslizamento e tensões no plano da base.",
             "Capacidade de carga por Vesić (1975), com largura efetiva d − 2e e carga inclinada." if c["R_modo"] == "calculada" else
             "Capacidade de carga da fundação informada nos dados.",
             "Tensões no muro: concreto simples, NBR 6118, seção 24." if c["material"]["tipo"] == "concreto" else "Tensões no muro: tensões admissíveis informadas.",
             "Estabilidade global por Bishop simplificado (1955), com busca do círculo crítico por baixo da base."])
    d.tab(["Fator", "Mínimo exigido"], [["Tombamento", br(c["FS_o"])], ["Deslizamento", br(c["FS_s"])], ["Capacidade de carga", br(c["FS_b"])],
                                        ["Estabilidade global", br(c["FS_g"])], ["e/B máximo", br(c["e_adm"], 3)]],
          "Valores dos dados de entrada." if px else "Valores dos dados de entrada. A configuração Brasil do GEO5 usa 1,50 no tombamento, 1,30 no deslizamento, 1,50 na base e e/B de 0,333.",
          "Fatores de segurança exigidos")
    # ---------------------------------------------------------------- 4
    d.h(1, "Empuxo ativo")
    d.p("Coeficiente de empuxo ativo de Coulomb, com α a inclinação do paramento em relação à vertical, β a do terreno e δ o atrito no paramento:")
    d.eq(r"K_a=\frac{\cos^2(\varphi'-\alpha)}{\cos^2\alpha\,\cos(\alpha+\delta)\left(1+\sqrt{\frac{\sin(\varphi'+\delta)\,\sin(\varphi'-\beta)}{\cos(\alpha+\delta)\,\cos(\alpha-\beta)}}\right)^2}")
    d.eq(r"\sigma_a=K_a\,(\sigma'_v+q)-2\,c'\,K_{ac}\geq 0")
    for cu in r["cunhas"]:
        x, z = cu["pts"][0]
        d.p(f"O plano da cunha de terra sobe do canto do tardoz ({br(x)}; {br(z)}) m e termina "
            + ("no tardoz" if cu["fim"] == "tardoz" else "no terreno") + f", no ponto ({br(cu['pts'][-1][0])}; {br(cu['pts'][-1][1])}) m.")
    p = max(r["pressoes"], key=lambda q: q["P"], default=None)
    if p:
        d.p(f"Trecho de maior empuxo, {p['solo']}, de z = {br(p['z0'])} a {br(p['z1'])} m (α = {br(p['alfa'])}°, δ = {br(p['delta'])}°, β = {br(p['beta'])}°):")
        for k, z in ((0, "z0"), (1, "z1")):
            cc = camada(c["camadas"], (p["z0"] + p["z1"]) / 2)["c"]
            d.eq(rf"\sigma_a({tx(p[z])})={tx(p['Ka'], 4)}\cdot({tx(p[f'sz{k}'])}+{tx(c['q'])})-2\cdot{tx(cc)}\cdot{tx(p['Kac'], 4)}={tx(p[f'p{k}'])}\ kPa")
        d.eq(rf"P=\frac{{{tx(p['p0'])}+{tx(p['p1'])}}}{{2}}\cdot({tx(p['z1'])}-{tx(p['z0'])})={tx(p['P'])}\ kN/m")
        d.eq(rf"F_x=P\,\cos(\alpha+\delta)={tx(p['Fx'])}\ kN/m\qquad F_z=P\,\sin(\alpha+\delta)={tx(p['Fz'])}\ kN/m")
    d.tab(["Solo", "z (m)", "α (°)", "δ (°)", "β (°)", "Ka", "σ′v (kPa)", "σa (kPa)", "Fx", "Fz"],
          [[q["solo"] + (" (cunha)" if q["tipo"] == "cunha" else ""), f"{br(q['z0'])} a {br(q['z1'])}", br(q["alfa"], 1), br(q["delta"], 1), br(q["beta"], 1),
            br(q["Ka"], 4), f"{br(q['sz0'])} a {br(q['sz1'])}", f"{br(q['p0'])} a {br(q['p1'])}", br(q["Fx"]), br(q["Fz"])] for q in r["pressoes"] if q["P"] > 5e-3],
          "Fx e Fz em kN/m; trechos sem empuxo não aparecem. (cunha): trecho no plano da cunha de terra. σa já inclui a sobrecarga q.", "Empuxo ativo por trecho")
    d.img(figs.get("empuxos"), "Forças no muro e diagrama de tensões horizontais")
    if r["frente"]:
        f = r["frente"]
        d.p(f"Resistência do solo da frente, com K0 = 1 − sen φ′ = {br(f['K0'], 4)} e Kp = tan²(45° + φ′/2) = {br(f['Kp'], 4)}: {br(-sum(i[0] for i in f['itens']))} kN/m.")
    # ---------------------------------------------------------------- 5
    d.h(1, "Estabilidade do muro")
    d.h(2, "Forças")
    d.p("Fx positivo empurra o muro para a frente; Fz positivo é para baixo. Os braços são medidos do bordo da frente da base.")
    d.tab(["Força", "Fx (kN/m)", "Fz (kN/m)", "x (m)", "z (m)", "M tombamento", "M resistente"],
          [[NOMES[f["nome"]] + (" (" + f["nome"] + ")" if f["nome"] != "q" else ""), br(f["Fx"]), br(f["Fz"]), br(f["x"]) if f["x"] is not None else "–",
            br(-f["z"]) if f["z"] is not None else "–", br(f["Mtomb"]), br(f["Mres"])] for f in r["forcas"]]
          + [["Soma", br(r["H"]), br(r["V"]), "", "", br(sum(f["Mtomb"] for f in r["forcas"])), br(sum(f["Mres"] for f in r["forcas"]))]],
          "Momentos em kN·m/m; z é a altura acima do bordo da frente. A subpressão entra no momento de tombamento.", "Forças no muro")
    A = r["forcas"][0]
    d.p(f"Peso do muro: área de {br(A['area'], 3)} m² × {br(c['gama_muro'])} kN/m³"
        + (f", menos {br(A['area_sub'], 3)} m² × {br(GAMMA_W)} kN/m³ de empuxo da água na parte submersa" if A["area_sub"] else "") + f" = {br(A['Fz'])} kN/m.")
    if not r.get("sigma"):
        d.p("**A resultante cai fora da base: o muro tomba. Aumente a base ou o peso e calcule de novo.**")
        d.referencias(refs)
        return d
    d.h(2, "Tombamento")
    d.eq(rf"FS=\frac{{M_{{res}}}}{{M_{{tomb}}}}=\frac{{{tx(r['Mres'])}}}{{{tx(r['Movr'])}}}={tx(r['FS_o']) if not math.isinf(r['FS_o']) else chr(92) + 'infty'}")
    d.p(f"Exigido {br(c['FS_o'])}: **{ok(v['tombamento'])}**.")
    d.h(2, "Deslizamento")
    d.p("Forças normal e tangente ao plano da base, resultante e excentricidade:" if s["eta"] else "Forças na base (fundo horizontal), resultante e excentricidade:")
    if s["eta"]:
        et = math.degrees(s["eta"])
        d.eq(rf"N=V\cos\eta+H\sin\eta={tx(r['V'])}\cos {tx(et)}^\circ+{tx(r['H'])}\sin {tx(et)}^\circ={tx(r['N'])}\ kN/m")
        d.eq(rf"T=H\cos\eta-V\sin\eta={tx(r['T'])}\ kN/m")
    else:
        d.eq(rf"N={tx(r['N'])}\ kN/m\qquad T={tx(r['T'])}\ kN/m")
    d.eq(rf"a=\frac{{M_{{res}}-M_{{tomb}}}}{{N}}={tx(r['a'], 3)}\ m\qquad e=\frac{{d}}{{2}}-a=\frac{{{tx(r['d'], 3)}}}{{2}}-{tx(r['a'], 3)}={tx(r['e'], 3)}\ m")
    orig = {"profile": f"do solo sob a base ({r['solo_base']})", "angle": "ângulo ψ informado", "mu": "coeficiente μ informado"}[c["fundacao"]["tipo"]]
    d.p(f"Atrito no contato {orig}: tangente {br(r['tg'], 4)} e coesão {br(r['coesao'])} kPa.")
    d.eq(rf"H_{{res}}=N\,\tan\varphi+c\,(d-2e)={tx(r['N'])}\cdot{tx(r['tg'], 4)}+{tx(r['coesao'])}\cdot{tx(r['Bef'], 3)}={tx(r['Hres'])}\ kN/m")
    d.eq(rf"FS=\frac{{H_{{res}}}}{{T}}=\frac{{{tx(r['Hres'])}}}{{{tx(r['T'])}}}={tx(r['FS_s'])}" if not math.isinf(r["FS_s"]) else r"FS=\infty")
    d.p(f"Exigido {br(c['FS_s'])}: **{ok(v['deslizamento'])}**.")
    d.h(2, "Tensão na base e capacidade de carga")
    d.eq(rf"\frac{{e}}{{B}}={tx(r['e_rel'], 3)}\qquad \sigma_{{ret}}=\frac{{N}}{{d-2e}}={tx(r['sig_ret'])}\ kPa\qquad \sigma_{{max}}={tx(r['sig_max'])}\ kPa")
    d.p(f"Limite de e/B {br(c['e_adm'], 3)}: **{ok(v['excentricidade'])}**. " + ("A resultante cai no terço médio: a base fica toda comprimida." if r["terco_medio"] else
        "A resultante cai fora do terço médio: parte da base não fica comprimida."))
    d.img(figs.get("base"), "Tensões na base")
    k = r["capacidade"]
    if c["R_modo"] == "calculada":
        d.p(f"Tensão de ruptura por Vesić, camada {k['solo']} (φ′ = {br(k['phi'], 1)}°, c′ = {br(k['c'], 1)} kPa), sapata corrida de largura efetiva B′ = {br(k['Bef'])} m, sem fatores de profundidade:")
        d.eq(r"\sigma_r=c'N_c\,i_c\,b_c+q'N_q\,i_q\,b_q+\frac{1}{2}\gamma B'N_\gamma\,i_\gamma\,b_\gamma")
        d.tab(["Termo", "Coesão (c)", "Embutimento (q)", "Peso (γ)"], [["N", br(k["Nc"]), br(k["Nq"]), br(k["Ng"])], ["i (carga inclinada)", br(k["ic"], 3), br(k["iq"], 3), br(k["ig"], 3)],
              ["b (fundo inclinado)", br(k["bc"], 3), br(k["bq"], 3), br(k["bq"], 3)]], f"q′ = {br(k['q'])} kPa na cota da base; γ = {br(k['gama'])} kN/m³.", "Fatores de capacidade de carga")
        d.eq(rf"\sigma_r={tx(k['R'])}\ kPa")
    else:
        d.p(f"Capacidade de carga informada: R = {br(r['R'])} kPa.")
    d.eq(rf"FS=\frac{{R}}{{\sigma}}=\frac{{{tx(r['R'])}}}{{{tx(r['sigma'])}}}={tx(r['FS_b'])}")
    d.p(f"Exigido {br(c['FS_b'])}: **{ok(v['capacidade'])}**.")
    # ---------------------------------------------------------------- 6
    d.h(1, "Tensões nas seções do muro")
    q = r["resist"]
    if c["material"]["tipo"] == "concreto":
        d.p(f"Concreto simples, fck = {br(c['material']['fck'], 0)} MPa, γc = {br(q['gama_c'])} (1,2 × 1,4 no concreto simples), γf = {br(q['gama_f'])}. Tensões resistentes de cálculo:")
        d.eq(rf"\sigma_{{cRd}}=0{{,}}85\,f_{{cd}}={tx(q['sig_c'] / 1000)}\ MPa")
        d.eq(rf"\sigma_{{ctRd}}=0{{,}}85\,f_{{ctd}}={tx(q['sig_t'] / 1000, 3)}\ MPa\qquad \tau_{{Rd}}=0{{,}}30\,f_{{ctd}}={tx(q['tau'] / 1000, 3)}\ MPa")
    else:
        d.p(f"Tensões admissíveis informadas: compressão {br(q['sig_c'])} kPa, tração {br(q['sig_t'])} kPa, cisalhamento {br(q['tau'])} kPa.")
    d.eq(r"\sigma_t=\gamma_f\,\frac{6M}{h^2}-\frac{N}{h}\qquad \sigma_c=\gamma_f\left(\frac{N}{h}+\frac{6M}{h^2}\right)\qquad \tau=1{,}5\,\frac{\gamma_f V}{h}")
    d.tab(["Seção", "h (m)", "N", "V", "M", "σt (kPa)", "σc (kPa)", "τ (kPa)", "Resultado"],
          [[x["nome"], br(x["h"]), br(x["N"]), br(x["V"]), br(x["M"]), br(max(x["sig_t"], 0)), br(x["sig_c"]), br(x["tau"]), ok(x["ok"])] for x in r["secoes"]],
          f"N e V em kN/m, M em kN·m/m. Limites: tração {br(q['sig_t'])}, compressão {br(q['sig_c'])} e cisalhamento {br(q['tau'])} kPa. O peso é favorável e entra sem majoração na tração.",
          "Tensões nas seções")
    # ---------------------------------------------------------------- 7
    if g:
        d.h(1, "Estabilidade global")
        d.eq(r"FS=\frac{\sum\left[c'b+(W-ub)\tan\varphi'\right]/m_\alpha}{\sum W\sin\alpha}\qquad m_\alpha=\cos\alpha+\frac{\sin\alpha\,\tan\varphi'}{FS}")
        d.p(f"O círculo crítico tem centro ({br(g['xc'])}; {br(g['zc'])}) m, raio {br(g['R'])} m e FS = {br(g['FS'])}. Exigido {br(c['FS_g'])}: **{ok(g['ok'])}**.")
        d.img(figs.get("global"), "Círculo crítico da estabilidade global")
    # ---------------------------------------------------------------- 8
    if otim:
        d.h(1, "Otimizador")
        d.p(f"O otimizador calculou {otim['combinacoes']} seções nas faixas informadas; {otim['passam_muro']} passam nas verificações do muro. "
            "As de menor área que também passam na estabilidade global estão na tabela.")
        cp = list(otim["campos"])
        d.tab(cp + ["Área (m²)", "FS tomb.", "FS desl.", "FS base", "e/B", "FS global"],
              [[br(a["geometria"][x]) for x in cp] + [br(a["area"], 3), br(a["FS_o"]), br(a["FS_s"]), br(a["FS_b"]), br(a["e_rel"], 3), br(a["FS_g"])]
               for a in otim["alternativas"]], titulo="Seções de menor área que atendem")
    # ---------------------------------------------------------------- 9
    if px and plx["rodadas"]:
        mpx.capitulo(d, c, plx["o"], r, g, plx["rodadas"], plx["figs"])
    if geo:
        d.h(1, "Conferência no GEO5")
        d.p("O mesmo caso foi calculado no GEO5 2024, módulo Gravity Wall, configuração Brasil. O programa preenche os quadros do GEO5, roda a análise e lê o relatório.")
        for k_, leg in (("geometria", "Quadro Geometry"), ("terreno", "Quadro Terrain"), ("verificacao", "Quadro Verification"),
                        ("base", "Quadro Bearing cap."), ("fuste", "Quadro Dimensioning")):
            d.img(geo["fotos"].get(k_), f"GEO5 Gravity Wall: {leg}", "GEO5 2024, Fine")
        d.tab(["Grandeza", "Este cálculo", "GEO5", "Diferença"], [[x["nome"], br(x["app"], x["casas"]), br(x["geo5"], x["casas"]), br(x["dif"], 1) + " %"] for x in comp["linhas"]],
              comp["nota"], "Este cálculo × GEO5")
        d.p("**Os dois cálculos conferem dentro da tolerância.**" if comp["confere"] else
            "**A diferença é conhecida neste tipo de terreno e fica a favor da segurança** (ver a nota da tabela)." if comp["conhecida"] else
            "**Os fatores de segurança, os momentos e a tensão na base conferem; algumas parcelas de empuxo diferem** (ver a nota da tabela)." if comp["parcelas"] else "**Há diferença acima da tolerância: " + "; ".join(comp["fora"]) + ".**")
    d.referencias(refs)
    return d


def gerar(c, r, g, figs, pasta, geo=None, comp=None, otim=None, formatos=("pdf", "docx"), log=print, plx=None):
    pasta = Path(pasta)
    d = documento(c, r, g, figs, geo, comp, otim, plx)
    out = {"html": str(para_html(d, pasta / "memoria.html"))}
    if "pdf" in formatos:
        pdf, _ = para_pdf(para_latex(d, pasta / "latex", "memoria"), pasta / "memoria.html", log)
        if pdf:
            alvo = pasta / "memoria.pdf"
            alvo.write_bytes(Path(pdf).read_bytes())
            out["pdf"] = str(alvo)
    if "docx" in formatos:
        w = para_docx(d, pasta / "memoria.docx", log)
        if w:
            out["docx"] = str(w)
    return out
