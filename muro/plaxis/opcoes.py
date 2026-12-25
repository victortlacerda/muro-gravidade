"""Entradas que só o programa do PLAXIS usa: conexão, modelo de cálculo e critérios. Cada campo traz o nome que ele tem no
PLAXIS e a explicação; a interface monta a aba PLAXIS a partir desta lista."""
from __future__ import annotations

from ..caso import ErroCaso, _num

# parâmetro do comando mesh = re · 0,06 (Reference Manual 2D, 7.1.1)
MALHAS = {"Very coarse": 0.12, "Coarse": 0.0798, "Medium": 0.06, "Fine": 0.0402, "Very fine": 0.03}
MODELOS = {"MC": ["MC"], "HS": ["HS"], "MC e HS": ["MC", "HS"]}
ROT_MODELO = {"MC": "Mohr-Coulomb", "HS": "Hardening soil"}
APOIO = ("ux fixo", "sem apoio")
CONTA = ("informam", "reprovam")


def C(id_, grupo, rotulo, un, padrao, dica, tipo="num", opcoes=None, minimo=None, maximo=None):
    return {"id": id_, "grupo": grupo, "rotulo": rotulo, "un": un, "padrao": padrao, "dica": dica, "tipo": tipo,
            "opcoes": opcoes, "min": minimo, "max": maximo}


CAMPOS = [
    C("modelos", "Solo (Material sets)", "Modelo do solo (Material model)", "", "MC",
      "Mohr-Coulomb usa um E só. Hardening soil muda a rigidez com a tensão e dá deslocamentos mais realistas. Com os dois, o caso roda duas vezes.",
      "opcao", [["MC", "Mohr-Coulomb"], ["HS", "Hardening soil"], ["MC e HS", "os dois"]]),
    C("c_min", "Solo (Material sets)", "Coesão mínima, terreno plano (c'ref)", "kPa", 0.1,
      "O PLAXIS calcula mal solo com c' = 0. Camada com c' menor que este valor entra com ele.", minimo=0, maximo=5),
    C("c_min_talude", "Solo (Material sets)", "Coesão mínima, terreno inclinado (c'ref)", "kPa", 2.0,
      "Com talude e sobrecarga, aterro com c' ≈ 0 pode não convergir. O valor vem dos testes das cortinas (0,1 e 1 kPa pararam, 2 kPa calculou). "
      "A coesão a mais aumenta um pouco o FS.", minimo=0, maximo=5),
    C("hs_Eoed", "Solo (Material sets)", "Hardening soil: Eoed,ref / E50,ref", "", 1.0, "E50,ref é o E da camada.", minimo=0.1),
    C("hs_Eur", "Solo (Material sets)", "Hardening soil: Eur,ref / E50,ref", "", 3.0, "3 é o valor que o PLAXIS sugere.", minimo=2),
    C("hs_m", "Solo (Material sets)", "Hardening soil: expoente m (power)", "", 0.5, "0,5 em areias; até 1 em argilas moles.", minimo=0, maximo=1),
    C("hs_pref", "Solo (Material sets)", "Hardening soil: pref", "kPa", 100.0, "Tensão de referência dos módulos.", minimo=1),
    C("hs_nuur", "Solo (Material sets)", "Hardening soil: ν'ur", "", 0.2, "Poisson de descarga e recarga.", minimo=0, maximo=0.49),
    C("E_muro", "Muro (Linear elastic, Non-porous)", "Módulo do muro (E'ref)", "GPa", None,
      "Vazio, com concreto: Ecs da NBR 6118 pelo fck (agregado de granito ou gnaisse). Com pedra ou alvenaria, informe.", minimo=0.01),
    C("nu_muro", "Muro (Linear elastic, Non-porous)", "Poisson do muro (ν)", "", 0.2, "NBR 6118: 0,2 para o concreto.", minimo=0, maximo=0.49),
    C("passo", "Construção (Staged construction)", "Altura de cada camada de aterro", "m", 1.0,
      "O aterro atrás do muro sobe em fases desta altura. A última fica com o que sobra.", minimo=0.2),
    C("apoio_degrau", "Construção (Staged construction)", "Degrau vertical no terreno (Line displacement)", "", "ux fixo",
      "Um degrau representa outra parede atrás. Com ux fixo, essa face não anda na horizontal; sem apoio, o solo do degrau pode romper sozinho.",
      "opcao", [["ux fixo", "face com ux fixo"], ["sem apoio", "sem apoio"]]),
    C("malha", "Malha (Mesh)", "Finura da malha (Element distribution)", "", "Fine", "Mais fina é mais precisa e mais lenta.", "opcao",
      [[k, k] for k in MALHAS]),
    C("coarseness", "Malha (Mesh)", "Refino no muro (Coarseness factor)", "", 0.25,
      "Tamanho dos elementos junto ao muro em relação ao resto. 0,25 é o que o PLAXIS usa em estruturas.", minimo=0.03125, maximo=1),
    C("k_lat", "Contorno (Model contour)", "Folga na frente e atrás do muro", "× H", 3.5,
      "Em múltiplos da altura total H. O contorno cresce sozinho para caber o terreno e o círculo crítico do cálculo manual, com mais 1 H de folga.",
      minimo=1),
    C("k_fundo", "Contorno (Model contour)", "Folga abaixo da base", "× H", 2.5, "Também cresce para caber o círculo crítico, com mais 1 H.", minimo=1),
    C("passos", "Cálculo (Numerical control parameters)", "Max steps das fases de obra", "", 1000, "1000 é o padrão do PLAXIS.", "int", minimo=50),
    C("passos_safety", "Cálculo (Numerical control parameters)", "Max steps da fase Safety", "", 100,
      "100 é o padrão do PLAXIS. Se a curva ΣMsf não tiver patamar, o programa avisa: aumente este valor.", "int", minimo=30),
    C("u_max", "Critérios", "Deslocamento horizontal máximo do topo do muro", "mm", None,
      "Conta a partir do início do aterro. Vazio: o deslocamento só é informado.", minimo=0.1),
    C("forcas", "Critérios", "Tombamento, deslizamento e base com as forças do PLAXIS", "", "informam",
      "Os FS mínimos valem para o empuxo ativo. No PLAXIS as forças são as de serviço, com o solo longe da ruptura, e o FS pode sair maior ou menor que o manual.",
      "opcao", [["informam", "só informam"], ["reprovam", "reprovam o muro se não atingirem o mínimo"]]),
    C("porta", "Conexão", "Porta (Remote scripting server)", "", 10000, "A mesma do menu Expert > Configure remote scripting server.", "int", minimo=1),
    C("exe", "Conexão", "Programa PLAXIS 2D Input", "", r"C:\Program Files\Bentley\Plaxis2D\Plaxis2DXInput.exe", "Usado pelo botão Abrir o PLAXIS.", "txt"),
    C("python", "Conexão", "Pasta site-packages do Python do PLAXIS", "",
      r"C:\ProgramData\Seequent\PLAXIS Python Distribution V3\python\Lib\site-packages", "Onde está o pacote plxscripting.", "txt"),
]


def normalizar(entrada, c):
    """Confere os campos do PLAXIS e o Rinter de cada camada; c é o caso já normalizado."""
    o, out = entrada.get("plaxis") or {}, {}
    for f in CAMPOS:
        k, onde = f["id"], "PLAXIS"
        v = o.get(k, f["padrao"])
        if f["tipo"] == "opcao":
            if v not in [x[0] for x in f["opcoes"]]:
                raise ErroCaso(f"{onde}: opção desconhecida em {f['rotulo']}")
        elif f["tipo"] == "txt":
            v = str(v or "")
        elif v in (None, ""):
            if f["padrao"] is not None:
                raise ErroCaso(f"{onde}: falta o valor de {f['rotulo']}")
            v = None
        else:
            v = _num({f["rotulo"]: v}, f["rotulo"], onde, minimo=f["min"])
            if f["max"] is not None and v > f["max"]:
                raise ErroCaso(f"{onde}: {f['rotulo']} tem de ser no máximo {f['max']:g}")
            v = int(v) if f["tipo"] == "int" else v
        out[k] = v
    m = c["material"]
    out["E_origem"] = "informado"
    if out["E_muro"] is None:
        if m["tipo"] != "concreto":
            raise ErroCaso("PLAXIS: informe o módulo do muro (E'ref); só o concreto tem valor calculado pela NBR 6118")
        fck = m["fck"]                       # NBR 6118, 8.2.8, αE = 1,0 (granito e gnaisse)
        if fck <= 50:
            ai, Eci = min(0.8 + 0.2 * fck / 80, 1.0), 5.6 * fck ** 0.5
        else:
            ai, Eci = min(0.8 + 0.2 * fck / 80, 1.0), 21.5 * (fck / 10 + 1.25) ** (1 / 3)
        out["E_muro"], out["E_origem"] = ai * Eci, "NBR 6118, 8.2.8: Ecs = αi·Eci, com αE = 1,0"
    for cm, e in zip(c["camadas"], entrada["camadas"]):
        cm["Rinter"] = _num(e, "Rinter", f"camada {cm['nome']}", positivo=True)
        if cm["Rinter"] > 1:
            raise ErroCaso(f"camada {cm['nome']}: Rinter tem de ficar entre 0 e 1")
        cm["psi"] = max(cm["phi"] - 30.0, 0.0)               # Bolton (1986)
    return out
