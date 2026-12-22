"""Muro de gravidade: cálculo manual, otimizador, conferência no GEO5 2024 (Gravity Wall) e memória de cálculo.

    python programa_geo5.py                                interface no navegador (recomendado)
    python programa_geo5.py --caso x.json                  roda um caso: cálculo manual, GEO5 e memória
    python programa_geo5.py --caso x.json --sem-geo5       só o cálculo manual e a memória
    python programa_geo5.py --caso x.json --otimizar       procura antes a seção de menor área
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--caso")
    ap.add_argument("--sem-geo5", action="store_true")
    ap.add_argument("--otimizar", action="store_true")
    ap.add_argument("--porta", type=int, default=8796)
    ap.add_argument("--geo5", help="pasta do GEO5 2024 (padrão: Desktop\\GEO5 2024 EN)")
    ap.add_argument("--sem-navegador", action="store_true")
    a = ap.parse_args()
    if a.caso:
        from muro import fluxo
        r = fluxo.executar(a.caso, geo5=not a.sem_geo5, otimizar=a.otimizar, pasta_exe=a.geo5)
        print("O muro atende a todas as verificações" if r["ok"] else "O muro não atende a todas as verificações")
        return 0 if r["ok"] and (not r["comparacao"] or r["comparacao"]["confere"]) else 2
    from muro.servidor import servir
    servir(a.porta, abrir=not a.sem_navegador)


if __name__ == "__main__":
    sys.exit(main())
