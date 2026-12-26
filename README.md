# Muro de gravidade · GEO5 2024 Gravity Wall e PLAXIS 2D

Calcula e otimiza muros de gravidade, confere o resultado no GEO5 2024 (módulo Gravity Wall) e gera a memória de cálculo
em ABNT (PDF, Word e HTML).

## Como abrir

Dê dois cliques em `PROGRAMA_GEO5.bat`. A interface abre no navegador. Na primeira vez, instale as bibliotecas:

```
pip install -r requirements.txt
```

A versão com elementos finitos abre por `PROGRAMA_PLAXIS.bat`; veja [PLAXIS.md](PLAXIS.md).

O cálculo manual e a memória funcionam sem o GEO5. A conferência precisa do GEO5 2024 instalado; veja [GEO5.md](GEO5.md).

## O que faz

* **Formas de muro**: as 14 do quadro Geometry e a forma por pontos, escolhidas por figura.
* **Terrenos**: as 11 figuras do quadro Terrain.
* **Desenho editável**: as medidas em verde são digitadas direto no desenho da seção; a vista 3D acompanha.
* **Cálculo manual**: empuxo de Coulomb com cunha de terra, água, subpressão, solo na frente, tombamento, deslizamento,
  tensões na base, capacidade de carga (Vesić), concreto simples (NBR 6118) e estabilidade global (Bishop).
* **Otimizador**: varia as medidas escolhidas e lista as seções de menor área que passam em tudo.
* **Verificar estabilidade global** (aba Calcular): monta o modelo do Slide 6.0 com a seção, os solos, o nível d'água e as cargas
  do projeto e o abre pronto para calcular. O muro entra como Infinite Strength. O que faltar é perguntado antes. O módulo é a
  pasta `slide_global`, separada do app; veja [slide_global/LEIA.md](slide_global/LEIA.md).
* **GEO5 confere**: preenche o Gravity Wall, lê o relatório e compara força por força.

## Conferência com o GEO5

| O que | Situação |
|---|---|
| 5 casos com água, sobrecarga, subpressão e frente em repouso (`testes/ref_geo5.py`) | iguais |
| As 14 formas de muro (`testes/ref_lote.py`) | iguais |
| Terreno plano, inclinado, em bancadas, descendo e com degrau vertical (`testes/ref_lote.py`) | iguais |
| Terreno com trecho mais íngreme que φ ou que desce depois de subir | cálculo manual até 5 % acima, a favor da segurança |
| Talão com terreno subindo, descendo ou com degrau; tardoz inclinado; muro e terreno por pontos; berma (`testes/ref_quebrado.py`, 18 casos) | FS iguais ou até 5 % abaixo do GEO5; o maior valor acima é 1,5 % |
| Talão longo com o terreno descendo e sobrecarga | FS ao tombamento manual maior (33,7 contra 23,4 no caso medido): o GEO5 usa um braço maior para a sobrecarga. Use o menor |
| Coesão, δ > 0, água e subpressão, atrito μ, passivo e repouso na frente (rodadas completas pelo app) | FS iguais até 1 %; com passivo quase equilibrando o empuxo, FS ao deslizamento 22,3 contra 26,2 |
| Tensão trapezoidal, com coesão e água | igual (1 caso) |
| Capacidade de carga (Vesić) e Bishop | sem comparação externa |

```
python testes/ref_geo5.py
python testes/ref_lote.py
python testes/ref_quebrado.py
python testes/slide_global.py      # modelos do Slide, sem abrir o Slide
```
