"""Muro de gravidade: cálculo manual, otimizador, análise no PLAXIS 2D e memória de cálculo.

    python programa_plaxis.py                              interface no navegador (recomendado)
    python programa_plaxis.py --caso x.json                  roda um caso: cálculo manual, PLAXIS e memória
    python programa_plaxis.py --caso x.json --sem-plaxis     só o cálculo manual e a memória
    python programa_plaxis.py --caso x.json --otimizar       procura antes a seção de menor área

O PLAXIS 2D precisa estar aberto com o servidor de scripts; a senha vem de windows\\senha_plaxis.txt ou de PLAXIS_PASSWORD.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--caso")
    ap.add_argument("--sem-plaxis", action="store_true")
    ap.add_argument("--otimizar", action="store_true")
    ap.add_argument("--porta", type=int, default=8797)
    ap.add_argument("--sem-navegador", action="store_true")
    a = ap.parse_args()
    if sys.stdout:
        sys.stdout.reconfigure(errors="replace")   # Σ, γ e φ derrubavam a rodada quando a saída não era UTF-8
    if a.caso:
        from muro import fluxo
        r = fluxo.executar(a.caso, geo5=not a.sem_plaxis, otimizar=a.otimizar, programa="plaxis")
        print("O muro atende a todas as verificações" if r["ok"] else "O muro não atende a todas as verificações")
        return 0 if r["ok"] else 2
    from muro.servidor import servir
    servir(a.porta, abrir=not a.sem_navegador, programa="plaxis")


if __name__ == "__main__":
    sys.exit(main())
