"""GEO5 Gravity Wall: leva o caso, calcula e lê o relatório.

1. Sheeting Check: File > Import > GEO5 XML (perfil_xml.py) e Edit > Copy data;
2. Gravity Wall: Edit > Paste data into new project;
3. na tela: Geometry (forma e medidas), Material (peso próprio), Terrain, FF resistance, Foundation, Water (subpressão);
4. Bearing cap. (R e forma do diagrama) e Dimensioning (Wall stem check);
5. File > Print document em texto; o programa confere que o relatório tem a seção e os solos do caso."""
from __future__ import annotations

import re
import time
from pathlib import Path

from pywinauto.controls.hwndwrapper import InvalidWindowHandle

from .. import formas, terrenos
from ..caso import seccao
from . import driver as G
from . import trava
from .perfil_xml import gerar_xml

G.MODULOS.setdefault("gravity_wall", ("GravityWall_5_EN.exe", ".gtz"))
INPUT = {"Geometry": 3, "Material": 4, "Foundation": 8, "Terrain": 9, "Water": 10, "FF resistance": 12}   # posição no menu Input
ANALYSIS = {"Verification": 1, "Bearing cap.": 2, "Dimensioning": 3}
FF_ITEM = {"passive": 0, "at rest": 1, "reduced": 2}


class Tela:
    def __init__(self, g):
        self.g = g

    def quadro(self, nome):
        menu, k = ("%i", INPUT[nome]) if nome in INPUT else ("%a", ANALYSIS[nome])
        if not self.g._menu([menu], self.g._popup_aberto):
            raise G.ErroGeo5(f"O menu do quadro {nome} não abriu")
        self.g.main.type_keys("{DOWN}" * k + "{ENTER}", set_foreground=True)
        t0 = time.time()
        while time.time() - t0 < 15:
            time.sleep(0.4)
            try:
                for c in self.g.main.descendants():
                    if c.class_name().startswith("TSubForm") and c.is_visible() and c.window_text().strip() == nome:
                        time.sleep(0.4)
                        self.sub = c
                        return
            except InvalidWindowHandle:         # o GEO5 recria o quadro enquanto a lista é lida: lê de novo
                continue
        raise G.ErroGeo5(f"O quadro {nome} do Gravity Wall não abriu")

    def _ctrl(self, classe):
        for tentativa in range(5):
            try:
                cs = [c for c in self.sub.descendants() if c.class_name() == classe and c.is_visible()]
                return sorted(cs, key=lambda c: (c.rectangle().top, c.rectangle().left))
            except InvalidWindowHandle:
                if tentativa == 4:
                    raise
                time.sleep(0.4)

    def campos(self, so_ativos=True):
        return [c for c in self._ctrl("TEnvTextInputControl") if c.is_enabled() or not so_ativos]

    def figura(self, k):
        """Botão k da fileira de figuras do alto do quadro (formas do muro, terreno, frente)."""
        bs = [c for c in self._ctrl("TEnvButton") if not c.window_text()]
        y = min(c.rectangle().top for c in bs)
        fila = sorted([c for c in bs if c.rectangle().top - y < 12], key=lambda c: c.rectangle().left)
        fila[k].click()
        time.sleep(1)

    def lista(self, k, item):
        d = self._ctrl("TEnvDropDown")[k]
        d.set_focus()
        time.sleep(0.2)
        for tecla in ["{HOME}"] + ["{DOWN}"] * item:       # uma por vez: com o PC ocupado o GEO5 perde teclas seguidas
            d.type_keys(tecla, set_foreground=False)
            time.sleep(0.3)
        time.sleep(0.5)

    def digitar(self, campo, v):
        """Digita e relê a caixa: com o PC ocupado o GEO5 perde teclas e fica com o valor antigo."""
        for k in range(4):
            campo.click()
            time.sleep(0.15)
            campo.type_keys("{HOME}+{END}{DEL}^a{BACKSPACE}" + f"{v:.2f}".replace(".", ",") + "{TAB}", set_foreground=True)
            time.sleep(0.4)
            try:
                self.erro()
            except G.ErroGeo5:
                self.g.main.type_keys("{ESC}", set_foreground=True)      # desfaz o valor recusado e libera os menus
                if k >= 1:
                    raise
                time.sleep(0.5)
                continue
            x = mostrado(campo)
            if x is None or abs(x - round(v, 2)) < 0.006:
                return
        raise G.ErroGeo5(f"O GEO5 ficou com {x} num campo em que o app digitou {v:.2f}")

    def erro(self):
        m = self.g._visivel("TMsgBox")
        if m is not None:
            txt = " ".join(c.window_text() for c in m.descendants() if c.window_text()).strip()
            self.g._responder(m, ("OK",))
            raise G.ErroGeo5(f"O GEO5 recusou um valor: {txt[:300]}")


def mostrado(campo):
    """Valor que a caixa mostra: o texto fica na moldura (TEnvTextInput) em volta do controle."""
    try:
        return float(campo.parent().window_text().replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _janela(g, titulo, espera=8):
    t0 = time.time()
    while time.time() - t0 < espera:
        for w in g.app.windows():
            try:
                if w.is_visible() and w.window_text().strip() == titulo:
                    return w
            except InvalidWindowHandle:
                pass
        time.sleep(0.2)
    return None


def por_pontos(t, figura, pts):
    """Muro ou terreno por pontos: botão Add, janela New point (x, z), Add de novo para cada ponto."""
    for _ in range(3):
        t.figura(figura)
        add = [b for b in t._ctrl("TEnvButton") if b.window_text().strip("& ") == "Add"]
        if add:
            break
        time.sleep(1)
    else:
        raise G.ErroGeo5("O quadro por pontos do Gravity Wall não abriu")
    add[0].click()
    for x, z in pts:
        w = _janela(t.g, "New point")
        if w is None:
            raise G.ErroGeo5("A janela New point do Gravity Wall não abriu")
        cs = sorted([c for c in w.descendants() if c.class_name() == "TEnvTextInputControl" and c.is_visible()],
                    key=lambda c: (c.rectangle().top // 12, c.rectangle().left))
        for campo, v in zip(cs, (x, z)):
            campo.click()
            for _ in range(4):
                campo.type_keys("{HOME}+{END}{DEL}^a{BACKSPACE}" + f"{v:.2f}".replace(".", ",") + "{TAB}", set_foreground=True)
                time.sleep(0.3)
                x = mostrado(campo)
                if x is None or abs(x - round(v, 2)) < 0.006:
                    break
                campo.click()
            else:
                raise G.ErroGeo5(f"A janela New point ficou com {x} num campo em que o app digitou {v:.2f}")
        [b for b in w.descendants() if b.window_text().strip("& ") == "Add"][0].click()
        time.sleep(0.6)
        t.erro()
    for _ in range(5):                          # com o PC lento o Cancel pode não pegar na primeira vez
        w = _janela(t.g, "New point", 1)
        if w is None:
            break
        [b for b in w.descendants() if b.window_text().strip("& ") == "Cancel"][0].click()
        time.sleep(1)
        time.sleep(0.5)


def _colunas(campos, n=None):
    cols = sorted({x.rectangle().left for x in campos})
    if n and len(cols) != n:
        raise G.ErroGeo5(f"esperava {n} colunas de campos e achei {len(cols)}")
    return [[x for x in campos if x.rectangle().left == cx] for cx in cols]


def geometria(t, ge):
    t.quadro("Geometry")
    if ge["forma"] == "geral":
        return por_pontos(t, 14, ge["pontos"][1:])          # o GEO5 já traz o ponto 1 em (0; 0)
    t.figura(ge["forma"])
    k, k6, sl = _colunas(t.campos(so_ativos=False), 3)
    alvo = {**{f"k{i + 1}": x for i, x in enumerate(k)}, **{f"k{i + 6}": x for i, x in enumerate(k6)}, **{f"s{i + 1}": x for i, x in enumerate(sl)}}
    falta = []
    for nome in formas.FORMAS[ge["forma"]]["campos"]:
        try:
            t.digitar(alvo[nome], ge[nome])
        except G.ErroGeo5:                      # recusado com as outras medidas ainda antigas: tenta de novo no fim
            falta.append(nome)
    for nome in falta:
        t.digitar(alvo[nome], ge[nome])


def terreno(t, te):
    if te["forma"] == 0 and not te["h"]:
        return
    t.quadro("Terrain")
    if te["forma"] == "geral":
        por_pontos(t, 10, te["pontos"][1:])          # o ponto (0; 0) já existe
        if te["h"]:
            t.digitar(t.campos()[-1], te["h"])
        return
    n = 1 + len(terrenos.FORMAS[te["forma"]][1])
    for _ in range(5):                                      # com o PC lento os campos demoram a aparecer
        t.figura(te["forma"])
        cs = t.campos(so_ativos=False)
        if len(cs) >= n:
            break
        time.sleep(1)
    else:
        raise G.ErroGeo5("Os campos do quadro Terrain do Gravity Wall não abriram")
    t.digitar(cs[0], te["h"])
    if te["forma"] in (1, 2, 3):                            # d, v, 1:s, β (de cima para baixo)
        alvo = dict(zip(("d", "v", "s", "beta"), cs[1:]))
    else:
        x, z = _colunas(cs[1:], 2)
        alvo = {**{f"x{i + 1}": q for i, q in enumerate(x)}, **{f"z{i + 1}": q for i, q in enumerate(z)}}
    for nome in terrenos.FORMAS[te["forma"]][1]:
        t.digitar(alvo[nome], te[nome])


def preencher(g, c):
    t = Tela(g)
    geometria(t, c["geometria"])
    t.quadro("Material")
    t.digitar(t.campos()[0], c["gama_muro"])
    terreno(t, c["terreno"])
    if c["ff"]["tipo"] != "nao":
        t.quadro("FF resistance")
        t.figura(1)
        t.lista(0, FF_ITEM[c["ff"]["tipo"]])
        t.lista(1, 1 + [cm["nome"] for cm in c["camadas"]].index(c["ff"]["solo"]))    # a lista começa com "(not assigned)"
        t.digitar(t.campos()[0], c["ff"]["h"])
        t.digitar(t.campos()[1], c["ff"]["f"])
    f = c["fundacao"]
    if f["tipo"] != "profile":
        t.quadro("Foundation")
        t.lista(0, 1)
        t.lista(1, 0 if f["tipo"] == "angle" else 1)
        t.digitar(t.campos()[0], f["psi"] if f["tipo"] == "angle" else f["mu"])
        t.digitar(t.campos()[1], f["a"])
    if c["uplift"] == "linear" and c["h1"] < seccao(c["geometria"])["zr"]:
        t.quadro("Water")
        t.lista(0, 1)
    return t


def rodar(c, R, destino, pasta_exe=None, log=print):
    """c: caso normalizado; R: capacidade de carga última (kPa) usada pelo app, ou None. Devolve os resultados lidos."""
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    s = seccao(c["geometria"])
    xml = gerar_xml(c, s["zr"], destino / "perfil_entrada.xml")
    pasta = {"pasta": pasta_exe} if pasta_exe else {}
    with trava.usar(log):
        sc = G.Geo5("sheeting_check", log=log, **pasta)
        try:
            sc.abrir()
            sc.importar_xml(xml)
            sc.copiar_dados()
        finally:
            sc.fechar()
        g = G.Geo5("gravity_wall", log=log, **pasta)
        fotos = {}

        def foto(nome):
            try:
                from .foto import foto as tirar
                arq = destino / f"geo5_{nome}.png"
                im = tirar(g.main.handle)
                im.crop((8, 8, im.width - 8, im.height - 8)).save(arq)
                fotos[nome] = str(arq)
            except Exception as e:  # noqa: BLE001
                log(f"  (print {nome} não saiu: {e})")
        try:
            g.abrir()
            g.colar_dados_novo()
            log("Preenchendo a seção do muro no Gravity Wall")
            t = preencher(g, c)
            t.quadro("Geometry")
            foto("geometria")
            t.quadro("Terrain")
            foto("terreno")
            t.quadro("Verification")            # Bearing cap. só libera os campos depois desta análise
            t.quadro("Bearing cap.")
            t.lista(0, 0 if c["tensao"] == "rectangle" else 1)
            if R:                               # muro que tomba não tem R; o quadro fica como o GEO5 traz
                for _ in range(20):
                    if t.campos():
                        break
                    time.sleep(0.5)
                t.digitar(t.campos()[0], round(R, 2))
            foto("base")
            t.quadro("Dimensioning")
            t.lista(0, 0)
            foto("fuste")
            t.quadro("Verification")
            foto("verificacao")
            arq = g.exportar_relatorio(destino / "gravity_wall_relatorio.txt")
            try:
                g.salvar_como(destino / "gravity_wall.gtz")
            except Exception as e:  # noqa: BLE001
                log(f"  (projeto do Gravity Wall não salvo: {e})")
        except Exception:
            foto("erro")
            raise
        finally:
            g.fechar()
    txt = G.ler_relatorio(arq)
    r = ler_relatorio(txt)
    r["fotos"], r["relatorio"] = fotos, str(arq)
    conferir_entrada(c, s, r, txt)
    return r


# ------------------------------------------------------------------ relatório
def _f(x):
    return float(x.strip().replace(",", "."))


def _v(rot, txt):
    m = re.search(rot + r"\s*=\s*(-?[\d.,]+)", txt)
    return _f(m.group(1)) if m else None


def _forcas(bloco):
    out = []
    for ln in bloco.splitlines():
        c = ln.split("\t")
        if len(c) >= 6 and re.fullmatch(r"\s*-?[\d,.]+\s*", c[1]):
            out.append({"nome": c[0].strip(), "Fx": _f(c[1]), "z": _f(c[2]), "Fz": _f(c[3]), "x": _f(c[4])})
    return out


def ler_relatorio(txt):
    v = txt.find("\nVerification No.")
    b = txt.find("\nBearing capacity of foundation soil", v)
    d = txt.find("\nDimensioning No.", b)
    if min(v, b, d) < 0:
        raise G.ErroGeo5("O relatório do Gravity Wall veio incompleto (faltam Verification, Bearing capacity ou Dimensioning)")
    vb, bb, db = txt[v:b], txt[b:d], txt[d:]
    m = re.search(r"Geometry of structure\s*\n[^\n]*\n[^\n]*\n(.*?)\nThe origin", txt, re.S)
    pts = [tuple(_f(x) for x in ln.split("\t")[1:3]) for ln in m.group(1).splitlines()] if m else []
    m = re.search(r"Basic soil parameters\s*\n[^\n]*\n[^\n]*\n(.*?)\n(?:All soils|Soil parameters)", txt, re.S)
    solos = [ln.split("\t")[1].strip() for ln in m.group(1).splitlines() if ln.split("\t")[0].strip().isdigit()] if m else []
    sfs = [_f(x) for x in re.findall(r"Safety factor = ([\d.,]+)", vb)]
    r = re.search(r"\n1\t(-?[\d.,]+)\t(-?[\d.,]+)\t(-?[\d.,]+)\t(-?[\d.,]+)\t(-?[\d.,]+)", bb)
    return {"pontos": pts, "solos": solos, "forcas": _forcas(vb), "Mres": _v(r"Mres", vb), "Movr": _v(r"Movr", vb),
            "Hres": _v(r"Hres", vb), "Hact": _v(r"Hact", vb), "FS_o": sfs[0] if sfs else None, "FS_s": sfs[1] if len(sfs) > 1 else None,
            "N": _f(r.group(2)) if r else None, "e_rel": _f(r.group(4)) if r else None, "sigma": _v(r"Max\. stress at footing bottom\s+σ", bb),
            "FS_b": _v(r"Safety factor", bb), "fuste": _forcas(db),
            "req": {"FS_o": _v(r"SFo", txt), "FS_s": _v(r"SFs", txt), "FS_b": _v(r"SFb", txt)}}


def conferir_entrada(c, s, r, txt=""):
    """O relatório tem de ser do caso: mesma seção e mesmos solos (se o Copy data falhar, o GEO5 cola o anterior)."""
    if sorted(set(r["solos"])) != sorted(cm["nome"] for cm in c["camadas"]):
        raise G.ErroGeo5(f"O Gravity Wall recebeu outros solos ({r['solos']})")
    h = c["terreno"]["h"]                       # com o terreno abaixo do topo, o relatório conta z a partir do terreno
    perto = [any(abs(a - x) < 0.0101 and min(abs(b - z), abs(b + h - z)) < 0.0101 for a, b in r["pontos"]) for x, z in s["pts"]]
    if not all(perto):
        raise G.ErroGeo5(f"O Gravity Wall ficou com outra seção: {r['pontos']}")
    if not txt:
        return
    ruim = []
    m = re.search(r"Terrain profile\s*\n(?:Depth[^\n]*\n)?No\.[^\n]*\n[^\n]*\n(.*?)\nOrigin", txt, re.S)
    if m:                                       # terrenos 1:s, plano e com altura são descritos em palavras
        pts = [tuple(_f(x) for x in ln.split("\t")[1:3]) for ln in m.group(1).splitlines()]
        x0, z0 = c["terreno_pts"][0]
        z_em = lambda q, x: next((a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) for a, b in zip(q, q[1:]) if a[0] <= x <= b[0] and b[0] > a[0]), q[-1][1])  # noqa: E731
        meus = [(x - x0, z - z0) for x, z in c["terreno_pts"]]
        if any(abs(z_em(meus, x + 1e-6) - z_em(pts, x + 1e-6)) > 0.02 for x, _ in pts[:-1]):
            ruim.append(f"terreno {pts}")
    elif c["terreno"]["forma"] in (1, 2, 3):
        for rot, k in ((r"slope 1:\s*([\d,]+)", "s"), (r"(?:embankment|excavation) length is ([\d,]+)", "d")):
            m = re.search(rot, txt)
            if m and k in c["terreno"] and abs(_f(m.group(1)) - c["terreno"][k]) > 0.011:
                ruim.append(f"terreno {k} = {m.group(1)}")
    ff, f = c["ff"], c["fundacao"]
    if ff["tipo"] != "nao":
        m = re.search(r"Soil on front face of the structure - ([^\n]+)", txt)
        if not m or m.group(1).strip() != ff["solo"]:
            ruim.append(f"solo da frente {m.group(1).strip() if m else '(nenhum)'}")
        m = re.search(r"Soil thickness in front of structure\s+h\s+=\s+([\d,]+)", txt)
        if not m or abs(_f(m.group(1)) - ff["h"]) > 0.011:
            ruim.append("espessura do solo da frente")
    if f["tipo"] == "mu":
        m = re.search(r"Friction coefficient base-soil\s+μ\s+=\s+([\d,]+)", txt)
        if not m or abs(_f(m.group(1)) - f["mu"]) > 0.006:
            ruim.append("atrito da base μ")
    if ruim:
        raise G.ErroGeo5("O Gravity Wall não recebeu os dados do caso (" + "; ".join(ruim) + "). Rode de novo sem usar o teclado e o mouse.")
