# Muro de gravidade · GEO5 2024 Gravity Wall (em desenvolvimento)

Pronto:

* `muro/caso.py`, `muro/calculo.py`: empuxo de Coulomb com cunha de terra, água, subpressão, solo na frente,
  tombamento, deslizamento, tensões na base, capacidade de carga (Vesić) e seções do muro;
* `testes/ref_geo5.py`: compara o cálculo com cinco relatórios reais do Gravity Wall, sem abrir o GEO5;
* `muro/estabilidade.py` (Bishop) e `muro/otimizador.py`: rodam, mas ainda não foram conferidos com outro programa.

Em teste: `muro/geo5/gravity.py`, que leva o caso ao GEO5. A primeira rodada completa parou antes do relatório: o
Gravity Wall fechou com "EAccessViolation in module rtl280.bpl"; a causa ainda não foi achada.

Falta: concluir essa rodada, conferir solo com coesão, δ > 0 e fundação por μ, interface, memória ABNT,
`programa_geo5.py` e `PROGRAMA_GEO5.bat`.
