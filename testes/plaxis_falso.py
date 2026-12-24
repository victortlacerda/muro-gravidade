"""Programa inteiro com um PLAXIS falso: monta, calcula, lê, desenha e escreve a memória. Números inventados."""
import copy
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI / "fakes"), str(AQUI)]
from plaxis_forcas import tensoes  # noqa: E402
from plaxis_geometria import BASE, caso  # noqa: E402
from plxscripting import easy  # noqa: E402

from muro import calculo, fluxo  # noqa: E402
from muro.plaxis import modelo  # noqa: E402

e = copy.deepcopy(BASE)
e.update(nome="teste com PLAXIS falso", geometria={"forma": 1, "k1": 1.2, "k2": 3.2, "k3": 0.8, "k5": 0.9, "s1": 5, "s2": 0, "s3": 0},
         terreno={"forma": 0, "h": 0}, h1=2.5, uplift="linear", juntas=[1.5], plaxis={"python": "", "modelos": "MC e HS", "u_max": 30})
c, o = caso(e["geometria"], e["terreno"], h1=2.5, uplift="linear")
r = calculo.calcular(c)
m = modelo.montar(c, o, None)
m["u"] = next(f["u"] for f in r["forcas"] if f["nome"] == "Uplift pressure")
easy.TENSOES[:] = tensoes(c, m, r, -1)
x = fluxo.executar(e, programa="plaxis", senha="teste", formatos=tuple(sys.argv[1:]))
assert len(x["plaxis"]) == 2
for v in x["plaxis"]:
    assert not v["erro"] and not v["faltou"] and v["forcas"]["equilibrio"], v["faltou"]
    assert abs(v["forcas"]["FS_o"] - r["FS_o"]) < 0.02 and v["FS"] == 1.62
g = easy._G
at = {f.Identification: g.ativos.get(f.Identification, []) for f in g.Phases}
assert all(a in sum(at.values(), []) for a in [s.Name for s in g.Soils + g.Interfaces + g.LineLoads]), "algo ficou sem ativar"
html = Path(x["arquivos"]["html"]).read_text(encoding="utf-8")
assert "GEO5" not in html and "Slide" not in html, "a memória do PLAXIS cita outro programa"
print("OK", x["arquivos"])
