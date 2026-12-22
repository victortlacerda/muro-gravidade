"""Compara o cálculo próprio com relatórios do GEO5 2024 Gravity Wall de 22/12/2026, um por forma de muro (f0 a f13) e por
terreno (t2 a t9; @ indica a altura do muro). Os valores estão em ref_lote.json. Roda sem o GEO5: python testes/ref_lote.py"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI)]
from muro import calculo, caso as C, conferir  # noqa: E402
from ref_geo5 import var  # noqa: E402


def main():
    ruim = 0
    for nome, d in json.loads((AQUI / "ref_lote.json").read_text(encoding="utf-8")).items():
        c = C.normalizar({**var(h1=1000, h2=1000, q=0), "geometria": d["geometria"], "terreno": d["terreno"]})
        r = calculo.calcular(c)
        m = conferir.comparar(c, r, {**d["geo5"], "FS_b": None})       # o lote não informou R ao GEO5
        ruim += not (m["confere"] or m["conhecida"])
        print(f"{nome:10s}", "confere" if m["confere"] else ("a favor da segurança  " if m["conhecida"] else "DIFERE  ") + "; ".join(
            f"{x['nome']}: app {x['app']:.2f}, GEO5 {x['geo5']:.2f}" for x in m["linhas"] if not x["ok"]))
    print("casos com diferença:", ruim)
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main())
