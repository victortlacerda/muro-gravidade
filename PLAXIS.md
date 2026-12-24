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
houver limite). FS ao tombamento, ao deslizamento e da base com as forças lidas nas interfaces são informativos por padrão: o muro em
serviço recebe mais empuxo que o ativo. A soma de peso e contatos é conferida; acima de 5 % do peso do muro, a leitura é recusada.

## O que não passa para o PLAXIS

FS ao tombamento, ao deslizamento e da capacidade de carga não são resultados do PLAXIS; o programa calcula com as forças lidas.
As tensões no concreto simples também são verificadas fora dele.

## Testes

```
python testes/plaxis_geometria.py     43 modelos: formas, terrenos e água
python testes/plaxis_forcas.py        FS pelas interfaces contra o cálculo manual
python testes/plaxis_falso.py         programa inteiro com um PLAXIS simulado
```

**Situação: o PLAXIS real ainda não foi testado.**
