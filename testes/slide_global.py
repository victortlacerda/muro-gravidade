"""Botão "Verificar estabilidade global", sem abrir o Slide: grava os modelos, lê cada arquivo de volta e refaz o Bishop simplificado
só com o que está no arquivo (células, materiais, NA e cargas), no círculo crítico do cálculo manual. Os dois FS têm de bater."""
import copy
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")

import slide_global as SG  # noqa: E402
from muro import formas, para_slide as PS, terrenos  # noqa: E402
from slide_global import abrir, arquivo as A, modelo as M, opcoes  # noqa: E402

BASE = json.loads((RAIZ / "exemplos" / "muro_exemplo.json").read_text(encoding="utf-8"))
TMP = Path(tempfile.mkdtemp(prefix="slide_global_"))


def bishop(l, xc, yc, r, x1, x2, n=1500):
    e = np.linspace(x1, x2, n + 1)
    x, b = (e[1:] + e[:-1]) / 2, (x2 - x1) / n
    yb = yc - np.sqrt(r * r - (x - xc) ** 2)
    zw = np.interp(x, *zip(*l["na"])) if l["na"] else np.full(n, -1e9)
    w, c, tg, inf = np.zeros(n), np.full(n, np.nan), np.full(n, np.nan), np.zeros(n, bool)
    for tri, s in l["celulas"]:
        lo, hi = np.full(n, np.inf), np.full(n, -np.inf)
        for (xa, ya), (xd, yd) in zip(tri, tri[1:] + tri[:1]):
            if abs(xd - xa) < 1e-12:
                continue
            k = (x >= min(xa, xd)) & (x <= max(xa, xd))
            y = ya + (x - xa) * (yd - ya) / (xd - xa)
            lo[k], hi[k] = np.minimum(lo[k], y[k]), np.maximum(hi[k], y[k])
        m = l["materiais"][s]
        gn, gs = float(m["uw"]), float(m.get("uwbwt", m["uw"]))
        a = np.maximum(lo, yb)
        h, sub = np.maximum(hi - a, 0), np.clip(np.minimum(hi, zw) - a, 0, None)
        k = hi > -np.inf
        w[k] += (gn * (h - sub) + gs * sub)[k]
        k = k & (lo <= yb + 1e-9) & (yb <= hi + 1e-9)
        if m["type"] == "3":
            inf |= k & (yb > lo + 1e-3)
        else:
            c[k], tg[k] = float(m["c"]), math.tan(math.radians(float(m["phi"])))
    for f in l["cargas"]:
        beta = math.atan2(f["y2"] - f["y1"], f["x2"] - f["x1"])
        assert abs(math.cos(math.radians(f["ang"]) + 0 - beta)) < 1e-6, "carga não vertical"
        k = (x >= f["x1"]) & (x <= f["x2"])
        w[k] += f["q"] / math.cos(beta)
    sen = (x - xc) / r
    cos = np.sqrt(1 - sen ** 2)
    u = l["gammaw"] * np.maximum(zw - yb, 0)
    F = 1.0
    for _ in range(200):
        N = np.sum((np.nan_to_num(c) * b + np.maximum(w * b - u * b, 0) * np.nan_to_num(tg)) / (cos + sen * np.nan_to_num(tg) / F)) / np.sum(w * b * sen)
        if abs(N - F) < 1e-8:
            break
        F = N
    return F, bool(inf.any())


def rodar(nome, caso, op=None, resp=None, tol=0.02):
    op = opcoes.normalizar(op, PS.campos(caso))
    falta = PS.pendencias(caso, resp or {})
    assert not falta, (nome, falta)
    slim, m = SG.gerar(PS, caso, op, resp or {}, TMP)
    l, g = A.ler(slim), m["circulo"]
    gr = l["grelha"]
    if g and gr:
        assert gr[0] < g["xc"] < gr[2] and gr[1] < g["yc"] < gr[3], (nome, "centro fora da grelha")
    if g:
        assert m["contorno"][0] < g["x1"] and g["x2"] < m["contorno"][2] and g["yc"] - g["r"] > m["contorno"][1], (nome, "círculo fora do modelo")
        F, inf = bishop(l, g["xc"], g["yc"], g["r"], g["x1"], g["x2"])
        dif = F / g["FS"] - 1
        assert not inf, (nome, "o círculo do cálculo manual corta o muro")
        ok = abs(dif) <= tol
        print(f"{'ok  ' if ok else 'ERRO'} {nome:58s} manual {g['FS']:.3f}  arquivo {F:.3f}  {100 * dif:+.2f} %  {'; '.join(m['avisos'])}")
        return ok
    print(f"sem círculo manual: {nome}")
    return True


def com(**k):
    """O Bishop manual usa na frente as camadas do perfil de trás; para comparar, o solo da frente é o da camada nessa cota."""
    c = copy.deepcopy(BASE)
    c["ff"]["solo"] = "Aterro"
    for a, v in k.items():
        c[a] = v
    return c


def main():
    ok = []
    for f in sorted(formas.FORMAS):
        ok.append(rodar(f"forma {f}", com(geometria={"forma": f, **formas.demo(f)}, ff={"tipo": "nao", "h": 0, "f": 0})))
    dt = {"h": 0, "d": 2.0, "s": 2.5, "x1": 1.0, "x2": 2.0, "x3": 0.8, "x4": 2.0, "z1": 0.8, "z2": 0.6}
    for t, (nome, campos) in terrenos.FORMAS.items():
        x = {"forma": t, "h": 0, **{k: dt[k] for k in campos if k != "pontos"}}
        if t == "geral":
            x["pontos"] = "0 0; 1 0; 3 -1.5; 5 -1.5"
        if t == 9:
            x["z2"] = 1.6
        ok.append(rodar(f"terreno {t}: {nome}"[:58], com(terreno=x)))
    ok.append(rodar("terreno 0,5 m abaixo do topo", com(terreno={"forma": 0, "h": 0.5})))
    agua = com(h1=1.5)
    assert [p["id"] for p in PS.pendencias(agua, {})] == ["na_frente"] and PS.pendencias(agua, {})[0]["sugestao"] == 4.0
    ok.append(rodar("água atrás, NA da frente na base", agua, resp={"na_frente": "4,0"}))
    ok.append(rodar("água atrás e na frente", com(h1=1.5, h2=3.5)))
    ok.append(rodar("água abaixo da base", com(h1=5, h2=5.5)))
    ok.append(rodar("sem o solo da frente", com(), {"frente": "não entra"}))
    ok.append(rodar("sobrecarga alta em terreno inclinado", com(q=60, terreno={"forma": 1, "h": 0, "s": 2.5})))
    tres = com(camadas=[{**BASE["camadas"][0], "espessura": 1.3}, {**BASE["camadas"][1], "nome": "Areia", "espessura": 1.9, "c": 0, "phi": 33, "gamma": 17},
                        {**BASE["camadas"][1], "nome": "Argila", "phi": 25, "c": 15, "espessura": 2.1}, BASE["camadas"][1]], h1=2, h2=4.6,
               ff={"tipo": "nao", "h": 0.8, "f": 0, "solo": "Argila"})
    ok.append(rodar("quatro camadas com água", tres))
    # solo da frente com material próprio e sobrecarga na frente (o cálculo manual usa o perfil de trás: só confere o arquivo)
    c = com(ff={"tipo": "nao", "h": 0.8, "f": 12, "solo": "Aterro"})
    op = opcoes.normalizar({}, PS.campos(c))
    m = M.montar(PS.dados(c, op, {}), op)
    assert not m["avisos"] and M.montar(PS.dados(BASE, op, {}), op)["avisos"], "aviso do solo da frente"
    assert M.no_material(m, -6, -3.6) == "S1" and M.no_material(m, -6, -4.4) == "S2" and M.no_material(m, 3, -2) == "S1" and M.no_material(m, -0.5, -2) == "MURO"
    assert any(f["nome"].startswith("Sobrecarga na frente") and f["q"] == 12 and f["x1"] == m["contorno"][0] for f in m["forcas"])
    # NA livre na frente fica acima do terreno
    op = opcoes.normalizar({}, PS.campos(BASE))
    m = M.montar(PS.dados(com(h1=1, h2=2), op, {}), op)
    assert m["geo"]["na_pts"][0] == (m["contorno"][0], -2.0)
    # corpo do muro como Mohr-Coulomb (gabião), sem Infinite Strength
    d = PS.dados(BASE, op, {})
    d["materiais"]["MURO"] = {"nome": "Gabião", "gamma": 17, "gamma_sat": 20, "c": 15, "phi": 40}
    m = M.montar(d, op)
    M.gravar(m, TMP / "gabiao.slim")
    l = A.ler(TMP / "gabiao.slim")
    assert l["materiais"][3]["type"] == "0" and l["materiais"][3]["phi"] == "40" and l["nomes"][2] == "Gabiao"
    # busca não circular: profundidade mínima = solo sobre o canto de trás da base
    op = opcoes.normalizar({"superficie": "nao_circular"}, PS.campos(BASE))
    m = M.montar(PS.dados(BASE, op, {}), op)
    M.gravar(m, TMP / "nc.slim")
    l = A.ler(TMP / "nc.slim")
    assert l["modo"] == 1 and l["prof_min"] == 4.0 and not l["grelha"] and not l["foco"] and l["metodos"] == 511
    # dados que faltam
    c = com(gama_muro=None, FS_g=None, e_adm="")
    c["camadas"][0].update(c="", phi=None, delta=None, E=None, nu="")
    assert [p["id"] for p in PS.pendencias(c, {})] == ["camadas.0.phi", "camadas.0.c", "gama_muro"]
    c["camadas"][0].update(c=0, phi=30)
    c["gama_muro"] = 23
    ok.append(rodar("campos que o Slide não usa vazios", c))
    # pedido da tela, com o Slide trocado por uma função
    chamadas, orig = [], abrir.subprocess.Popen
    abrir.subprocess.Popen = lambda *a, **k: chamadas.append((a, k))
    try:
        exe = TMP / "Slide.exe"
        exe.write_bytes(b"")
        p = SG.atender({"caso": agua}, PS, TMP)
        assert p["pendencias"][0]["id"] == "na_frente" and p["opcoes"]["raios"] == 10
        assert "arquivo" not in SG.atender({"caso": agua, "acao": "abrir"}, PS, TMP) and not chamadas
        r = SG.atender({"caso": agua, "acao": "abrir", "respostas": {"na_frente": 4}, "opcoes": {"exe": str(exe)}}, PS, TMP)
        assert r["aberto"] and chamadas[0][0][0] == [str(exe), r["arquivo"]] and Path(r["arquivo"]).is_file()
        r = SG.atender({"caso": BASE, "acao": "abrir", "opcoes": {"exe": str(TMP / "outro.exe")}}, PS, TMP)
        assert not r["aberto"] and "não achei o Slide" in r["erro_abrir"] and len(chamadas) == 1
        r = SG.atender({"caso": BASE, "acao": "gerar"}, PS, TMP)
        assert not r["aberto"] and len(chamadas) == 1
    finally:
        abrir.subprocess.Popen = orig
    print("Pasta dos modelos:", TMP)
    print("OK" if all(ok) else f"{ok.count(False)} com diferença")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
