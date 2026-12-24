"""Fluxo completo: cálculo manual, otimizador, GEO5 e memória."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import calculo, caso as C, conferir, croquis, estabilidade, memoria, otimizador

RAIZ = Path(__file__).resolve().parent.parent
RESULTADOS = RAIZ / "resultados"


def _pasta(nome):
    limpo = re.sub(r"[^\w\-]+", "_", nome, flags=re.UNICODE).strip("_")[:60] or "muro"
    d = RESULTADOS / f"{time.strftime('%Y%m%d_%H%M%S')}_{limpo}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def so_calculo(entrada):
    c = C.normalizar(entrada)
    r = calculo.calcular(c)
    return c, r, estabilidade.calcular(c, r["seccao"])


def executar(entrada, geo5=True, otimizar=False, formatos=("pdf", "docx"), pasta_exe=None, log=print, programa="geo5", senha=None):
    """entrada: caminho de JSON ou dicionário do caso. programa: "geo5" ou "plaxis"; geo5=False faz só o cálculo manual nos dois."""
    if isinstance(entrada, (str, Path)):
        entrada = json.loads(Path(entrada).read_text(encoding="utf-8"))
    c, otim, plx = C.normalizar(entrada), None, None
    if programa == "plaxis":
        from .plaxis import opcoes
        plx = {"o": opcoes.normalizar(entrada, c), "rodadas": [], "figs": []}
    dest = _pasta(c["nome"])
    if otimizar:
        log("Otimizador: calculando as seções")
        otim = otimizador.buscar(c, log=log)
        if not otim["alternativas"]:
            raise C.ErroCaso("otimizador: nenhuma seção das faixas passa em todas as verificações. Reprovas: "
                             + ", ".join(f"{k} {n}" for k, n in sorted(otim["reprovas"].items(), key=lambda t: -t[1])))
        c = C.normalizar({**entrada, "geometria": otim["alternativas"][0]["geometria"]})
        if plx:
            opcoes.normalizar(entrada, c)
        log("Seção adotada: " + ", ".join(f"{k} = {c['geometria'][k]:g}" for k in otim["campos"]))
    (dest / "caso.json").write_text(json.dumps({**c, **({"plaxis": entrada.get("plaxis")} if plx else {})}, ensure_ascii=False, indent=1), encoding="utf-8")
    log("Cálculo manual e estabilidade global")
    r = calculo.calcular(c)
    g = estabilidade.calcular(c, r["seccao"])
    geo = comp = None
    if geo5 and plx:
        from .plaxis import figuras, motor
        if r.get("instavel"):
            raise C.ErroCaso("o muro tomba no cálculo manual; corrija a seção antes de rodar o PLAXIS")
        plx["rodadas"] = motor.rodar(c, plx["o"], r, g, dest / "plaxis", senha, log)
        plx["figs"] = [figuras.tudo(v, r, c, dest) for v in plx["rodadas"]]
    elif geo5:
        from .geo5 import gravity
        geo = gravity.rodar(c, r.get("R"), dest / "geo5", pasta_exe=pasta_exe, log=log)
        comp = conferir.comparar(c, r, geo)
        log("GEO5: confere" if comp["confere"] else "GEO5: resultados conferem; parcelas diferem em " + "; ".join(comp["fora"]) if comp["parcelas"] else "GEO5: diferença em " + "; ".join(comp["fora"]))
    log("Figuras e memória")
    figs = croquis.tudo(c, r, g, dest)
    arqs = memoria.gerar(c, r, g, figs, dest, geo, comp, otim, formatos, log, plx)
    res = {"ok": bool(r["ok"] and g and g["ok"]), "comparacao": comp, "otimizador": otim, "arquivos": arqs, "pasta": str(dest)}
    if plx and plx["rodadas"]:
        res["plaxis"] = [{k: x for k, x in v.items() if k != "m"} for v in plx["rodadas"]]
        res["ok"] = res["ok"] and all(v["ok"] for v in plx["rodadas"])
    (dest / "resultado.json").write_text(json.dumps({**res, "FS": {k: r.get(k) for k in ("FS_o", "FS_s", "FS_b", "e_rel")}, "FS_g": g and g["FS"]},
                                                    ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    log(f"Pronto: {arqs.get('pdf') or arqs['html']}")
    return res
