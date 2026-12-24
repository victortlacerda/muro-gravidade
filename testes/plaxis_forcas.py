"""Leitura das forças nas interfaces, sem o PLAXIS: aplica ao muro as tensões do próprio cálculo manual (empuxo, água, frente e a
reação da base que equilibra) e confere se os FS voltam iguais. Vale para os dois sinais possíveis da cisalhante."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plaxis_geometria import caso  # noqa: E402

from muro import calculo  # noqa: E402
from muro.plaxis import modelo as M, resultado as R  # noqa: E402

GW = 10.0


def tensoes(c, m, r, sg):
    """Tensões em cada interface: no tardoz as pressões do cálculo manual mais a água; na base, linear equivalente a N, T e a."""
    s, out = r["seccao"], []
    zw = c["h1"]
    d = s["L"]
    for k in m["contatos"]:
        (xa, ya), (xb, yb) = k["a"], k["b"]
        L = math.dist(k["a"], k["b"])
        t = ((xb - xa) / L, (yb - ya) / L)
        P = {q: [] for q in ("x", "y", "sn", "sn_ef", "tau")}
        for i in range(201):
            x, y = xa + (xb - xa) * i / 200, ya + (yb - ya) * i / 200
            z = -y
            if k["onde"] == "tardoz":
                p = next((q for q in r["pressoes"] if q["z0"] - 1e-9 <= z <= q["z1"] + 1e-9), None)
                v = 0.0 if p is None or p["z1"] - p["z0"] < 1e-9 else p["p0"] + (p["p1"] - p["p0"]) * (z - p["z0"]) / (p["z1"] - p["z0"])
                dl = math.radians(p["delta"]) if p else 0.0
                u = GW * max(z - zw, 0)
                # pressões do cálculo manual são por metro de altura; aqui, por metro de contato
                f = v * abs(t[1])
                ef, ta = f * math.cos(dl), f * math.sin(dl)
                P["tau"].append(sg * ta * (1 if t[1] < 0 else -1))      # empuxo com atrito puxa o muro para baixo
            else:
                q = math.dist((x, y), (s["xt"], -s["zt"]))
                N, a = r["N"], r["a"]
                ef = N / d * (1 + 12 * (a - d / 2) * (q - d / 2) / d ** 2)
                u = 0.0
                if "u" in m:
                    u = m["u"] * q / d + m.get("u0", 0.0)
                P["tau"].append(sg * -r["T"] / d)                       # percurso de trás para a frente; o solo segura para trás
            P["x"].append(x); P["y"].append(y); P["sn_ef"].append(-ef); P["sn"].append(-(ef + u))
        out.append(P)
    return out


def comparar(rot, geo, ter, **k):
    c, o = caso(geo, ter, **k)
    r = calculo.calcular(c)
    m = M.montar(c, o, None)
    if c["h2"] < r["seccao"]["zt"]:
        m["u0"] = GW * (r["seccao"]["zt"] - c["h2"])
    if c["uplift"] == "linear" and c["h1"] < r["seccao"]["zr"]:
        m["u"] = next(f["u"] for f in r["forcas"] if f["nome"] == "Uplift pressure")
    for sg in (1, -1):
        v = R.verificar(c, m, tensoes(c, m, r, sg), r)
        assert v["equilibrio"], f"{rot}: resíduo {v['residuo']}"
        for q in ("FS_o", "FS_s", "FS_b", "e_rel", "N", "T", "Mres", "Movr"):
            assert abs(v[q] - r[q]) <= 5e-3 * abs(r[q]) + 1e-3, f"{rot}: {q} = {v[q]:.4f}, manual {r[q]:.4f}"
        for a, b in zip(v["secoes"], r["secoes"]):
            for q in ("N", "V", "M"):
                # 1 %: com água na frente, o cálculo manual deixa de fora a parcela vertical dela na face inclinada
                assert abs(a[q] - b[q]) <= 1e-2 * abs(b[q]) + 0.05, f"{rot}: {a['nome']} {q} = {a[q]:.3f}, manual {b[q]:.3f}"
    print(f"{rot}: FS {v['FS_o']:.3f} {v['FS_s']:.3f} {v['FS_b']:.3f}, e/B {v['e_rel']:.3f}, resíduo {v['residuo']['rel']:.1e}")


if __name__ == "__main__":
    plano = {"forma": 0, "h": 0}
    com = {"q": 10, "juntas": [1.0]}
    comparar("ponta, sem talão", {"forma": 1, "k1": 0.8, "k2": 3.2, "k3": 0.8, "k5": 0.8, "s1": 5, "s2": 0, "s3": 0}, plano, **com)
    comparar("tardoz inclinado", {"forma": 3, "k1": 0.8, "k2": 3.2, "k3": 0.8, "k8": 1.0, "s1": 3, "s2": 0, "s3": 0}, plano, **com)
    comparar("fundo inclinado", {"forma": 0, "k1": 1.2, "k2": 3.0, "k3": 0.5, "s1": 4, "s2": 10, "s3": 0}, plano, **com)
    d = [{"nome": "Aterro", "espessura": 6, "gamma": 18, "gamma_sat": 20, "phi": 30, "c": 0, "delta": 15, "E": 20, "nu": 0.3, "Rinter": 0.5},
         {"nome": "Solo residual", "gamma": 19, "gamma_sat": 20, "phi": 32, "c": 5, "delta": 10, "E": 40, "nu": 0.3, "Rinter": 0.7}]
    comparar("atrito no tardoz", {"forma": 1, "k1": 1.0, "k2": 3.2, "k3": 0.8, "k5": 0.8, "s1": 5, "s2": 0, "s3": 0}, plano, camadas=d, **com)
    comparar("água e subpressão", {"forma": 1, "k1": 1.5, "k2": 3.2, "k3": 0.8, "k5": 1.0, "s1": 5, "s2": 0, "s3": 0}, plano, h1=2, uplift="linear", **com)
    comparar("água dos dois lados", {"forma": 1, "k1": 1.5, "k2": 3.2, "k3": 0.8, "k5": 1.0, "s1": 5, "s2": 0, "s3": 0}, plano, h1=1.5, h2=2.7, uplift="linear", **com)
    print("OK")
