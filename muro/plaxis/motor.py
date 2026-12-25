"""Roda o caso no PLAXIS 2D já aberto: conecta, monta, calcula, lê e resume. Um modelo por Material model escolhido."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from . import extrair, modelo, opcoes, resultado

RAIZ = Path(__file__).resolve().parents[2]


class ErroConexao(RuntimeError):
    pass


def ler_senha(senha=None):
    if senha:
        return senha
    if os.environ.get("PLAXIS_PASSWORD"):
        return os.environ["PLAXIS_PASSWORD"]
    arq = RAIZ / "windows" / "senha_plaxis.txt"
    if arq.exists():
        return arq.read_text(encoding="utf-8").strip()
    raise ErroConexao("Falta a senha do servidor de scripts do PLAXIS: digite na aba PLAXIS ou grave em windows\\senha_plaxis.txt")


def conectar(o, senha):
    try:                    # o mplot3d deste Python vem antes: a pasta do PLAXIS traz outro mpl_toolkits
        import mpl_toolkits.mplot3d  # noqa: F401
    except ImportError:
        pass
    if o["python"] and Path(o["python"]).exists() and o["python"] not in sys.path:
        sys.path.append(o["python"])
    from .api import conectar as con
    try:
        s_i, g_i = con(o["porta"], senha)
        try:
            str(g_i.Project)
        except Exception:  # noqa: BLE001 - PLAXIS recém-aberto, sem projeto: o servidor só responde depois do New
            s_i.new()
            str(g_i.Project)
        return s_i, g_i
    except ImportError:
        raise ErroConexao(f"Não achei o pacote plxscripting em {o['python']}") from None
    except Exception as e:  # noqa: BLE001
        raise ErroConexao(f"Não consegui falar com o PLAXIS na porta {o['porta']}: {str(e)[:200]}. Abra o PLAXIS pela aba PLAXIS e "
                          "confira a porta e a senha em Expert > Configure remote scripting server") from None


def abrir(exe, porta, senha):
    """Abre o PLAXIS com o servidor de scripts, fora da árvore deste processo: ele continua se o programa fechar."""
    if not Path(exe).exists():
        raise ErroConexao(f"Não achei o PLAXIS em {exe}")
    r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {Path(exe).name}", "/NH"], capture_output=True, text=True, errors="replace",
                       creationflags=subprocess.CREATE_NO_WINDOW)
    if Path(exe).name.lower() in r.stdout.lower():      # o PLAXIS 2D só aceita uma cópia aberta
        raise ErroConexao("Já há um PLAXIS 2D aberto, e ele só aceita um por vez. Use o que está aberto, com a porta e a senha dele "
                          "(Expert > Configure remote scripting server), ou salve o seu trabalho, feche-o e tente de novo")
    cmd = [exe, f"--AppServerPort={int(porta)}", f"--AppServerPassword={senha}"]
    base = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        return subprocess.Popen(cmd, creationflags=base | subprocess.CREATE_BREAKAWAY_FROM_JOB, close_fds=True)
    except OSError:
        return subprocess.Popen(cmd, creationflags=base, close_fds=True)


def rodar(c, o, r, g, dest, senha=None, log=print):
    """c: caso; o: opções; r: cálculo manual; g: estabilidade global manual. Devolve a lista de rodadas resumidas."""
    senha = ler_senha(senha)
    log(f"Conectando no PLAXIS 2D Input (porta {o['porta']})")
    s_i, g_i = conectar(o, senha)
    out = []
    for mod in opcoes.MODELOS[o["modelos"]]:
        ident = f"muro_{mod}"
        m = modelo.montar(c, o, g, mod, ident)
        pasta = Path(dest) / ident
        log(f"PLAXIS, {opcoes.ROT_MODELO[mod]}: montando o modelo e calculando {len(modelo.fases(m)) + 1} fases")
        t0 = time.time()
        info = modelo.rodar_caso(s_i, g_i, m, str(pasta))
        if not info["ok"]:
            log(f"PLAXIS: {info['erro']}")
            out.append({"modelo": mod, "m": m, "erro": info["erro"], "ok": False, "projeto": info["projeto"], "avisos": [], "imagens": [], "FS": None})
            continue
        log(f"PLAXIS: calculado em {time.time() - t0:.0f} s, ΣMsf = {info['FS']:.3f}; lendo os resultados no Output")
        res = extrair.extrair(g_i, info, senha, str(pasta))
        v = resultado.resumir(c, o, m, info, res, r)
        for f in v["faltou"]:
            log("PLAXIS: não foi lido: " + f)
        out.append({**v, "m": m, "erro": None, "projeto": info["projeto"]})
    return out
