# Viga Mista LRO 0.8.3

Os exemplos abaixo são ensaios sintéticos da revisão da versão 0.8.2. Os valores servem para reproduzir os testes. As medidas de projeto dependem da geometria e dos esforços da viga analisada.

| Item | Controle incluído | Resultado do ensaio de regressão |
|---|---|---|
| F01 | O laço usa a maior resistência possível do pino nos dois sentidos de cisalhamento. A interação usa a menor. | O laço com 78,54 mm² reprova com 38,28 kN de solicitação e 34,15 kN de resistência. A área efetiva indicada é 88,04 mm². |
| F02 | A menor folga lateral medida em hF/2 respeita a abertura real e o diâmetro do fuste. | Para 92 mm de abertura e pino de 19 mm, o máximo é 36,50 mm. O app recusa 50 mm. Com a folga corrigida, a interação é de 85,64%. |
| F03 | O app verifica o encaixe do fuste no fundo e no topo do corte conhecido. | Para fundo de 58 mm, pino de 19 mm e desvio de 25 mm, há interferência de 5,50 mm. O desvio geométrico máximo é 19,50 mm antes das folgas de execução. |
| F04 | A costura d-d compara ambos os lados das regiões positivas do caso principal e do lote. | Nas duas ordens, o trecho crítico de 3 m exige 357,55 kN/m e resiste a 312,97 kN/m. A seção reprova. |
| F05 | A lista de posições e a distribuição automática usam o mesmo critério de uniformidade. | Um recuo de 2.200 mm com passo de 305 mm exige verificação externa da transferência local e da costura nas duas entradas. |
| F06 | A geometria da borda limita a cota do pino extremo. O encaixe do laço considera a bitola e a face superior da barra. | O app sinaliza a incompatibilidade entre 250 e 300 mm e reprova uma cota de 100 mm abaixo do topo de um pino de 95 mm. |
| F07 | O fechamento exige a especificação do aço. O app conserva o fy digitado e impede o cálculo fora do domínio do perfil. | Com 500 MPa, o cálculo fica pendente. Com 450 MPa, a viga de ensaio reprova em flexão e cortante. |
| F08 | A obra confronta M2 e MCL com a envoltória e verifica os limites aplicáveis a Cb e à resistência externa. | O momento positivo omitido de 250 kN·m supera o teto de 193,01 kN·m. O teste verifica também um perfil de mesas desiguais. |
| F09 | O app confere sinais e presença de esforços na pré-cura, inclusive nos diagramas de serviço. | Com obra zerada e 55 kN·m de pré-cura, o fechamento aguarda correção ou conciliação documentada. |
| F10 | A conversão preserva os momentos físicos das fases, apoios e seções críticas e mantém a unidade própria dos CSV. | Com 10 N/kgf, 400 kN·m equivalem a 40.000 kgf·m. A ida e a volta também foram testadas com 9,80665 N/kgf. |
| F11 | A importação só substitui o caso após a validação. | Quatro arquivos recusados preservam o lote de 500 kN·m, a lista de pinos e as cargas. O teste também cobre o CSV de serviço já confirmado. |
| F12 | As saídas usam a lista de estações instaladas, inclusive com passo decimal. | Para vão de 9.000 mm, primeira estação a 90,4 mm e passo de 207,2 mm, a tela, o JSON e a memória indicam 43 estações e 86 pinos. |

## Como conferir

Com as dependências do projeto instaladas, execute os testes de regressão desta revisão na pasta que contém o arquivo `app.py`.

```bash
python -m unittest discover -s tests -p 'test_*_083.py' -v
```

Para executar todos os testes, use `python -m unittest discover -s tests -v`. Consulte o [escopo de fechamento](FECHAMENTO_NBR8800.md) e as [instruções de importação](../README.md) antes de reemitir uma memória.
