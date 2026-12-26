"""Servidor local da interface (http://127.0.0.1:porta). Só atende o próprio computador."""
from __future__ import annotations

import json
import math
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import slide_global

from . import caso as C, estabilidade, calculo, fluxo, formas, otimizador, para_slide, terrenos

RAIZ = Path(__file__).resolve().parent.parent
INTERFACE = RAIZ / "interface"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".png": "image/png",
         ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         ".json": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8"}
ESTADO = {"rodando": False, "log": [], "resultado": None, "erro": None}
TRAVA = threading.Lock()
PROGRAMA = {"id": "geo5", "nome": "GEO5"}


def limpo(o):
    """JSON não tem infinito: vira null."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {str(k): limpo(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpo(v) for v in o]
    return o.item() if hasattr(o, "item") else o


def conferir_entrada(caso):
    c = C.normalizar(caso)
    if PROGRAMA["id"] == "plaxis":
        from .plaxis import opcoes
        opcoes.normalizar(caso, c)
    return c


def catalogo():
    """Formas de muro e de terreno, com os campos e o contorno para as figuras dos botões."""
    fs = []
    for k, f in sorted(formas.FORMAS.items()):
        fs.append({"id": k, "nome": f["nome"], "pts": formas.seccao({"forma": k, **formas.demo(k)})["pts"],
                   "campos": [{"id": x, "rotulo": formas.rotulo(k, x), "padrao": formas.demo(k)[x]} for x in f["campos"]]})
    fs.append({"id": "geral", "nome": "Forma geral, por pontos", "pts": [], "campos": []})
    ts = []
    demo = {"d": 2.0, "s": 2.0, "x1": 1.0, "x2": 1.0, "x3": 0.8, "x4": 1.0, "z1": 1.0, "z2": 0.6, "pontos": [[0, 0], [0.6, -0.4], [1.2, -0.2], [1.8, -0.9], [2.6, -0.5]]}
    for k, (nome, campos) in terrenos.FORMAS.items():
        d = {**demo, **({"z2": 1.6} if k == 9 else {})}
        ts.append({"id": k, "nome": nome, "pts": terrenos.rel({"forma": k, **d}),
                   "campos": [{"id": x, "rotulo": terrenos.ROTULOS[x]} for x in campos if x != "pontos"]})
    if PROGRAMA["id"] == "plaxis":
        from .plaxis import opcoes
        return {"formas": fs, "terrenos": ts, "plaxis": opcoes.CAMPOS}
    return {"formas": fs, "terrenos": ts}


def croqui(caso):
    c = C.normalizar(caso)
    s = C.seccao(c["geometria"])
    return {"pts": s["pts"], "face": s["face"], "terreno": c["terreno_pts"], "xt": s["xt"], "zt": s["zt"], "xr": s["xr"], "zr": s["zr"], "B": s["B"],
            "zf": s["zt"] - c["ff"]["h"], "h1": c["h1"], "h2": c["h2"], "q": c["q"], "cotas_muro": formas.cotas(c["geometria"], s), "cotas_terreno": terrenos.cotas(c["terreno"], c["terreno_pts"]), "ff_h": c["ff"]["h"],
            "camadas": [{k: cm[k] for k in ("nome", "z_topo", "z_base")} for cm in c["camadas"]]}


def resumo(caso):
    c = conferir_entrada(caso)
    r = calculo.calcular(c)
    g = estabilidade.calcular(c, r["seccao"])
    from .memoria import NOMES
    return {"ok": bool(r["ok"] and g and g["ok"]), "verificacoes": r["verificacoes"], "avisos": r["avisos"], "instavel": r.get("instavel", False),
            "FS_o": r["FS_o"], "FS_s": r["FS_s"], "FS_b": r["FS_b"], "e_rel": r.get("e_rel"), "R": r.get("R"), "sigma": r.get("sigma"),
            "exigido": {k: c[k] for k in ("FS_o", "FS_s", "FS_b", "FS_g", "e_adm")}, "global": g, "area": r["forcas"][0]["area"],
            "forcas": [{"nome": NOMES[f["nome"]], "Fx": f["Fx"], "Fz": f["Fz"]} for f in r["forcas"]], "secoes": r.get("secoes", []), "resist": r.get("resist")}


def _rodar(d):
    try:
        r = fluxo.executar(d["caso"], geo5=bool(d.get("geo5")), otimizar=bool(d.get("otimizar")), formatos=d.get("formatos") or ("pdf", "docx"), programa=PROGRAMA["id"], senha=d.get("senha"),
                           log=lambda s: ESTADO["log"].append(str(s)))
        base = Path(r["pasta"])
        ESTADO["resultado"] = {"ok": r["ok"], "pasta": r["pasta"], "comparacao": r["comparacao"], "plaxis": r.get("plaxis"),
                               "arquivos": {k: f"/resultados/{base.name}/{Path(v).name}" for k, v in r["arquivos"].items()}}
    except Exception as e:  # noqa: BLE001
        ESTADO["erro"] = str(e)
        if not isinstance(e, C.ErroCaso):
            ESTADO["log"].append(traceback.format_exc())
    finally:
        ESTADO["rodando"] = False


class Tratador(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _enviar(self, b, tipo, cod=200):
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _json(self, obj, cod=200):
        self._enviar(json.dumps(limpo(obj), ensure_ascii=False, default=str).encode("utf-8"), TIPOS[".json"], cod)

    def _local(self):
        """Só pedidos feitos ao próprio endereço local (impede outra página de usar o servidor)."""
        h = (self.headers.get("Host") or "").split(":")[0]
        o = self.headers.get("Origin")
        return h in ("127.0.0.1", "localhost") and (not o or urlparse(o).hostname in ("127.0.0.1", "localhost"))

    def do_GET(self):
        if not self._local():
            return self.send_error(403)
        u = unquote(urlparse(self.path).path)
        if u == "/api/catalogo":
            return self._json(catalogo())
        if u == "/api/exemplos":
            return self._json([{"nome": p.stem, "caso": json.loads(p.read_text(encoding="utf-8"))} for p in sorted((RAIZ / "exemplos").glob("*.json"))])
        if u == "/api/estado":
            return self._json(ESTADO)
        if u == "/slide_global.js":
            return self._enviar(slide_global.tela(), TIPOS[".js"])
        if u in ("/", "/index.html"):
            t = (INTERFACE / "index.html").read_text(encoding="utf-8").replace("{{PROGRAMA}}", PROGRAMA["nome"]).replace("{{ID}}", PROGRAMA["id"])
            return self._enviar(t.encode("utf-8"), TIPOS[".html"])
        raiz, rel = (fluxo.RESULTADOS, u[len("/resultados/"):]) if u.startswith("/resultados/") else (INTERFACE, u.strip("/") or "index.html")
        arq = (raiz / rel).resolve()
        if arq.is_relative_to(raiz.resolve()) and arq.is_file() and arq.suffix in TIPOS:
            return self._enviar(arq.read_bytes(), TIPOS[arq.suffix])
        self.send_error(404)

    def do_POST(self):
        if not self._local():
            return self.send_error(403)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            u = urlparse(self.path).path
            if u == "/api/croqui":
                return self._json(croqui(d["caso"]))
            if u == "/api/calcular":
                return self._json(resumo(d["caso"]))
            if u == "/api/otimizar":
                return self._json(otimizador.buscar(C.normalizar(d["caso"])))
            if u == "/api/slide_global":
                return self._json(slide_global.atender(d, para_slide, fluxo.RESULTADOS))
            if u == "/api/abrir_plaxis" and PROGRAMA["id"] == "plaxis":
                from .plaxis import motor
                try:
                    motor.abrir(d["exe"], d["porta"], motor.ler_senha(d.get("senha")))
                except motor.ErroConexao as e:
                    return self._json({"erro": str(e)}, 400)
                return self._json({"ok": True})
            if u == "/api/executar":
                conferir_entrada(d["caso"])
                with TRAVA:
                    if ESTADO["rodando"]:
                        return self._json({"erro": "Já há um cálculo rodando"}, 409)
                    ESTADO.update(rodando=True, log=[], resultado=None, erro=None)
                threading.Thread(target=_rodar, args=(d,), daemon=True).start()
                return self._json({"ok": True})
        except (C.ErroCaso, KeyError, ValueError, TypeError, ArithmeticError) as e:
            return self._json({"erro": str(e)}, 400)
        self.send_error(404)


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False            # no Windows, True deixaria dois programas na mesma porta


def servir(porta=8796, abrir=True, programa="geo5"):
    PROGRAMA.update({"plaxis": {"id": "plaxis", "nome": "PLAXIS 2D"}}.get(programa, {}))
    for p in range(porta, porta + 20):         # outro programa pode estar usando a porta: tenta a seguinte
        try:
            srv = Servidor(("127.0.0.1", p), Tratador)
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"As portas {porta} a {porta + 19} estão em uso. Rode com --porta outro número.")
    url = f"http://127.0.0.1:{p}/"
    print(f"Muro de gravidade: {url} (feche esta janela para encerrar)", flush=True)
    if abrir:
        webbrowser.open(url)
    srv.serve_forever()
