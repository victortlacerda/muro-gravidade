"""Compara o cálculo próprio com cinco relatórios reais do GEO5 2024 Gravity Wall (22 h de 21/12/2026).
Valores transcritos dos relatórios. Roda sem o GEO5: python testes/ref_geo5.py"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from muro import calculo, caso as C  # noqa: E402

BASE = {"nome": "ref", "geometria": dict(k1=.6, k2=3.2, k3=.8, k5=.4, k6=.4, s1=5, s2=0, s3=0), "gama_muro": 23, "q": 10,
        "h1": 3, "h2": 6, "R_modo": "informada", "R": 300, "FS_o": 1.5, "FS_s": 1.3, "FS_b": 1.5, "FS_g": 1.5, "e_adm": .333,
        "material": {"tipo": "concreto", "fck": 20, "gama_f": 1.4},
        "camadas": [dict(nome="Aterro", espessura=4, gamma=18, gamma_sat=20, phi=30, c=0, delta=0, E=20, nu=.3),
                    dict(nome="Residual", espessura=10, gamma=19, gamma_sat=20, phi=32, c=10, delta=0, E=40, nu=.3)]}


def var(**k):
    c = copy.deepcopy(BASE)
    c["geometria"].update(k.pop("g", {}))
    c.update(k)
    return c


FF = {"tipo": "at rest", "h": .8, "solo": "Residual"}
# nome: (Fx, Fz) por força; Mres, Movr, Hres, Hact, N, e/d, σ; fuste (N, V)
REFS = {
    "horizontal": (BASE, {"Weight - wall": (0, 105.25), "Weight - earth wedge": (0, 1.95), "Active pressure": (46.67, 20.45),
                          "Water pressure": (5, 0), "q": (13.33, 4.00)}, (165.51, 91.89, 93.45, 65.00, 131.65, .226, 117.71), (67.68, 41.50)),
    "A terreno 1:5": (var(s_terreno=5), {"Weight - earth wedge": (0, 2.65), "Active pressure": (54.67, 25.16), "q": (15.50, 5.10)},
                      (177.53, 106.71, 96.58, 75.17, 138.15, .249, 134.75), (67.68, 47.33)),
    "B base e tardoz inclinados": (var(s_terreno=5, g=dict(s2=20, s3=6)), {"Weight - wall": (0, 138.50), "Weight - earth wedge": (0, 4.53),
                      "Active pressure": (58.79, 38.43), "Water pressure": (6.37, .03), "q": (17.49, 9.47)},
                      (299.45, 118.53, 140.33, 73.01, 194.86, .140, 104.94), (96.78, 56.93)),
    "C frente em repouso": (var(s_terreno=5, g=dict(s2=20, s3=6), ff=FF), {"FF resistance": (-2.86, 0)},
                      (299.45, 117.77, 140.33, 70.16, 194.72, .138, 104.34), (96.78, 56.93)),
    "D água e subpressão": (var(h1=2, h2=3.6, uplift="linear", ff=FF), {"Weight - wall": (0, 97.09), "FF resistance": (-2.52, 0),
                      "Weight - earth wedge": (0, 1.39), "Active pressure": (42.67, 17.81), "Water pressure": (19.20, 0),
                      "Uplift pressure": (0, -16.32), "q": (13.33, 4.00)}, (151.29, 121.82, 70.64, 72.68, 103.97, .361, 183.34), (67.68, 46.63)),
}


def main(tol=0.006):
    ruim = 0
    for nome, (c, fs, gl, fu) in REFS.items():
        r = calculo.calcular(C.normalizar(c))
        F = {f["nome"]: f for f in r["forcas"]}
        st = next(x for x in r["secoes"] if x["nome"] == "base do fuste")
        pares = [(f"{k} F{'xz'[i]}", F[k]["Fxz"[0] + "xz"[i]], v[i]) for k, v in fs.items() for i in (0, 1)]
        pares += list(zip(("Mres", "Movr", "Hres", "Hact", "N", "e/d", "sigma"),
                          (r["Mres"], r["Movr"], r["Hres"], r["T"], r["N"], r["e_rel"], r["sig_ret"]), gl))
        pares += [("fuste N", st["N"], fu[0]), ("fuste V", st["V"], fu[1])]
        print("==", nome)
        for n, a, b in pares:
            lim = max(0.02, tol * abs(b))
            ok = abs(a - b) <= lim
            ruim += not ok
            print(f"  {'ok ' if ok else 'DIF'} {n:26s} app {a:9.3f}  GEO5 {b:9.3f}")
    print("diferenças:", ruim)
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main())
