# Muro de gravidade no PLAXIS 2D

Dê dois cliques em `PROGRAMA_PLAXIS.bat`. A tela, os dados, o cálculo manual e o otimizador são os mesmos da versão GEO5; muda a
análise: o programa monta o muro no PLAXIS 2D, calcula as fases da obra e a fase Safety e escreve a memória.

## Preparar

1. `pip install -r requirements.txt` (uma vez).
2. Na aba **PLAXIS**, digite uma senha e clique em **Abrir o PLAXIS**. Ou abra o PLAXIS 2D e ligue o servidor em
   Expert > Configure remote scripting server, com a mesma porta e senha.
3. Para não digitar a senha, copie `windows/senha_plaxis.txt.exemplo` para `windows/senha_plaxis.txt` e troque o conteúdo.
   Esse arquivo não vai para o GitHub.

O programa cria um projeto novo no PLAXIS: salve antes o que estiver aberto.

## O que vai para o PLAXIS

| Item | Como entra |
|---|---|
| Muro (14 formas e por pontos) | Soil polygon com material Linear elastic, Non-porous |
| Contato com o solo | Interface; Material mode = Custom: Rinter da camada no tardoz e na frente, atrito informado na base |
| Aterro | camadas na altura escolhida, em toda a largura atrás do muro |
| Solo da frente | sem apoio: só o peso, em Line load; como apoio: solo de verdade |
| Água | Water level por fase; a subpressão sempre age |
| Sobrecarga | Line load |
| Degrau vertical no terreno | face com ux fixo (Line displacement) ou sem apoio |
| Solo | Mohr-Coulomb, Hardening soil ou os dois |

## Resultado

O muro passa quando o cálculo manual atende a tudo e o ΣMsf da fase Safety atinge o FS global exigido (e o deslocamento do topo, se
houver limite). FS ao tombamento, ao deslizamento e da base com as forças lidas nas interfaces são informativos por padrão: são forças
de serviço, com o solo longe da ruptura. Nos casos testados elas deram FS maiores que os do cálculo manual, porque o aterro recalca e
puxa o muro para baixo. A soma de peso e contatos é conferida; acima de 5 % do peso do muro, a leitura é recusada.

## O que não passa para o PLAXIS

FS ao tombamento, ao deslizamento e da capacidade de carga não são resultados do PLAXIS; o programa calcula com as forças lidas.
As tensões no concreto simples também são verificadas fora dele.

## Testes

```
python testes/plaxis_geometria.py     43 modelos: formas, terrenos e água
python testes/plaxis_forcas.py        FS pelas interfaces contra o cálculo manual
python testes/plaxis_falso.py         programa inteiro com um PLAXIS simulado
```

## Conferido no PLAXIS 2D 2024.2 (25/12/2026)

| Caso | ΣMsf | FS manual: deslizamento | FS com as forças do PLAXIS: deslizamento | Sobra de equilíbrio |
|---|---|---|---|---|
| Exemplo (forma 3, terreno quebrado, q = 10 kPa) | 1,54 | 1,85 | 2,25 | 0,6 % |
| Água atrás a 2,5 m, subpressão linear | 1,48 | 1,59 | 2,07 | 1,0 % |
| O mesmo, Hardening soil | 1,48 | 1,59 | 1,87 | 0,8 % |
| Solo da frente como apoio | 1,57 | 1,92 | 2,82 | 0,8 % |
| Degrau vertical no terreno | 1,92 | 2,80 | 3,27 | 0,9 % |

A subpressão lida (20,55 kN/m) é igual à do cálculo manual. O ΣMsf fica abaixo do FS ao deslizamento porque reduz a resistência do
aterro, do contato e da fundação ao mesmo tempo; o FS manual só compara a força na base com o empuxo. Cada caso leva de 4 a 5 min.

O PLAXIS 2D só aceita uma cópia aberta por vez.
