# Muro de gravidade · GEO5 2024 Gravity Wall

Calcula e otimiza muros de gravidade, confere o resultado no GEO5 2024 (módulo Gravity Wall) e gera a memória de cálculo
em ABNT (PDF, Word e HTML).

## Como abrir

Dê dois cliques em `PROGRAMA_GEO5.bat`. A interface abre no navegador. Na primeira vez, instale as bibliotecas:

```
pip install -r requirements.txt
```

O cálculo manual e a memória funcionam sem o GEO5. A conferência precisa do GEO5 2024 instalado; veja [GEO5.md](GEO5.md).

## O que faz

* **Formas de muro**: as 14 do quadro Geometry e a forma por pontos, escolhidas por figura.
* **Terrenos**: as 11 figuras do quadro Terrain.
* **Desenho editável**: as medidas em verde são digitadas direto no desenho da seção; a vista 3D acompanha.
* **Cálculo manual**: empuxo de Coulomb com cunha de terra, água, subpressão, solo na frente, tombamento, deslizamento,
  tensões na base, capacidade de carga (Vesić), concreto simples (NBR 6118) e estabilidade global (Bishop).
* **Otimizador**: varia as medidas escolhidas e lista as seções de menor área que passam em tudo.
* **GEO5 confere**: preenche o Gravity Wall, lê o relatório e compara força por força.

## Conferência com o GEO5

| O que | Situação |
|---|---|
| 5 casos com água, sobrecarga, subpressão e frente em repouso (`testes/ref_geo5.py`) | iguais |
| As 14 formas de muro (`testes/ref_lote.py`) | iguais |
| Terreno plano, inclinado, em bancadas, descendo e com degrau vertical (`testes/ref_lote.py`) | iguais |
| Terreno com trecho mais íngreme que φ ou que desce depois de subir | cálculo manual até 5 % acima, a favor da segurança |
| Coesão, δ > 0, atrito por ψ ou μ, passivo na frente | ainda não comparados |
| Capacidade de carga (Vesić) e Bishop | sem comparação externa |

```
python testes/ref_geo5.py
python testes/ref_lote.py
```
