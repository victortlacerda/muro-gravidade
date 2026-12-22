# Como o programa conversa com o GEO5 (Gravity Wall)

O GEO5 não tem API. O programa abre os módulos do GEO5 2024 instalados no computador e preenche as telas como uma
pessoa faria, com a biblioteca **pywinauto**.

```
caso (JSON) ──> cálculo manual ──> R (capacidade de carga)
     │
     ├─ perfil_entrada.xml ─> Sheeting Check (File > Import) ─ Edit > Copy data
     │                                                              │
     └─ telas do Gravity Wall <─ Edit > Paste data into new project ┘
              │
              └─ File > Print document (texto) ─> leitura ─> comparação ─> memória
```

O Gravity Wall não importa XML. Por isso solos, perfil, água, sobrecarga e a configuração **Brasil** entram pelo
Sheeting Check e passam pela área de cópia do GEO5. O resto vai direto nas telas:

| Quadro | O que o programa preenche |
|---|---|
| Geometry | a figura da forma do muro e os campos k1 a k9 e s1 a s4 |
| Material | peso específico do muro |
| Terrain | a figura do terreno e os campos d, 1:s, x1 a x4, z1, z2 e h |
| FF resistance | solo da frente: repouso, passivo ou passivo reduzido, espessura e sobrecarga |
| Foundation | atrito na base: pelo solo, por ψ ou por μ |
| Water | subpressão linear |
| Bearing cap. | capacidade de carga R do cálculo manual e forma das tensões na base |
| Dimensioning | verificação do fuste |

Antes de comparar, o programa confere no relatório se a seção e os solos são os do caso.

## Cuidados

* Não use o teclado nem o mouse enquanto o GEO5 trabalha: os menus são acionados pelo teclado.
* Só um programa usa o GEO5 por vez. O arquivo `geo5_testes\GEO5_EM_USO.lock`, na pasta do usuário, guarda a vez.
* O programa só fecha o GEO5 que ele mesmo abriu.
* O GEO5 recusa medida k igual a zero. Para muro sem talão ou sem ponta, escolha a figura correspondente.

## Hipóteses do GEO5 reproduzidas no cálculo manual

* Empuxo ativo de Coulomb, com coesão e sem tração.
* Cunha de terra atrás de talão ou degrau do tardoz, com atrito φ no plano da cunha.
* Terreno quebrado: envoltória das pressões de cada reta do terreno prolongada até o muro. Com trecho mais íngreme que φ ou
  descida depois de subida, o GEO5 dá até 5 % menos que essa regra; o cálculo manual fica a favor da segurança.
* Com sobrecarga, a reta do terreno que manda na envoltória é escolhida só pelo empuxo do solo.
* Talude, berma e um segundo talude mais suave, com o terreno já subindo no topo: a tensão do solo vai em linha reta do início da
  faixa da berma ao fim da faixa do segundo talude, e a sobrecarga usa o Ka deste. Com taludes iguais vale a envoltória.
* Talão com terreno quebrado: o ângulo do plano da cunha sai da fórmula da ajuda com um β equivalente, o da reta que vai do
  terreno junto ao muro até o ponto em que o raio a 45° + φ/2, saindo do canto do talão, encontra o terreno. Deduzido de 7
  relatórios (terreno subindo e descendo); o peso da cunha bate em 0,01 kN/m. A coesão não muda esse ângulo (1 caso, c = 5 kPa).
* Quando o plano da cunha sai no terreno, a sobrecarga sobre a terra do talão entra como outra linha "q", só vertical. Se o terreno
  ali está abaixo do topo, o GEO5 soma essa cota ao braço do empuxo de q (1,60 m em vez de 0,90 m no caso medido); o app não soma.
* Tardoz inclinado: a reta do terreno é prolongada até o próprio tardoz, não até a vertical do topo.
* Bearing cap. só libera os campos depois de abrir Verification. No terreno por pontos o ponto (0; 0) já existe.
* Degrau vertical que desce: abaixo da reta a 45° + φ/2 que sai da borda, o empuxo é o do terreno de baixo.
* Deslizamento: Hres = N·tan φ + c·(d − 2e). Tensão na base: N/(d − 2e).

A tabela do que já foi comparado com o GEO5 está em `README.md`.
