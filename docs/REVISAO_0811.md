# Viga Mista 0.8.11

A revisão modifica verificações individuais e a orientação para detalhamento. Ao abrir um caso anterior, confira as dimensões, os esforços, as combinações e as confirmações do responsável. Os resultados antigos não substituem o recálculo. Entradas já perdidas na versão de origem precisam ser recuperadas do modelo ou de uma cópia anterior.

## Estabilidade do perfil nos apoios

Na opção de cargas na meia altura ou momentos de extremidade, os perfis duplamente simétricos usam os módulos de MA, MB e MC em 1/4, 1/2 e 3/4 do comprimento destravado Lb. Mmáx é o maior módulo no trecho. Ver ABNT NBR 8800:2024, 5.4.2.3 a, e as condições de aplicação de 5.4.2.4 e 5.4.2.5.

Sem binário intermediário, a variação do momento é a integral do cortante. Se a secante do apoio ao ponto de momento nulo atinge o máximo de |V|, o momento varia linearmente nesse intervalo. Para Lb contido nele, a rotina calcula as três ordenadas e usa o menor valor entre o Cb informado e o obtido pelo diagrama. A tela e a memória identificam a hipótese e os valores. O momento crítico e a resistência são recalculados.

Em um perfil I soldado de 400 mm, mesas de 170 × 12 mm, alma de 8 mm, fy de 345 MPa, Lb de 5 m, momento de −250 kN·m no apoio, zero no outro extremo e |V| máximo de 50 kN, os módulos no trecho esquerdo são 187,5, 125 e 62,5 kN·m. O Cb calculado é 5/3. Ao informar 3,00, o resultado passa de 271,75 para 226,92 kN·m. O apoio reprova.

Para um diagrama incompleto, cada leitura em p fornece um limite inferior para |M(x)|, dado por |M(p)| − |V|máx · |x − p|. Use x e p em metros para kN e kN·m. Os limites inferiores e os máximos das regiões atravessadas pelo trecho dão um teto para Cb. Se o valor informado o exceder, o app sinaliza a incoerência, adota 1,00 para diagnóstico e solicita revisão. Com 51 kN no exemplo, o teto é 1,689189. Valores abaixo do teto ainda precisam de justificação pelo diagrama real. Não aplique essa dedução através de saltos provocados por momentos concentrados. Ver [Engineering Statics, seção 8.5](https://engineeringstatics.org/VM_relations.html).

## Hipóteses de carga

Ao usar a Tabela L.1 para calcular Cdist, confirme o carregamento uniforme em todo o tramo da combinação principal. Uma força concentrada declarada nessa combinação impede o uso da hipótese, mesmo no pico ou quando a ordenada do momento coincide com a parábola. Para um carregamento distinto, informe o momento crítico elástico com distorção, com a devida memória de cálculo. As forças de outras combinações pertencem ao lote. Se existirem apenas no lote, informe zero seções no caso principal e preencha o CSV do lote. Veja L.2.5 e L.4.3.1.

Quando a parábola é válida e compatível com as ordenadas, a secante de um intervalo é a derivada no ponto médio. Isso evita amplificar arredondamentos de posição ao dividir por uma distância muito curta. No controle com vão de 10 m, momentos de −300 kN·m nos apoios e +200 kN·m no meio, o máximo de |V| é 200 kN. Arredondar o primeiro zero para 1.838 mm com uma contenção em 1.838,02 mm antes produzia uma secante espúria de 1.900 kN. Continuam valendo a verificação do cortante informado e a rejeição de diagramas incompatíveis.

## Entradas durante a sessão

Ao voltar ao perfil manual, o app restaura as seis dimensões. Os momentos de serviço da seção ficam guardados durante a alternância com o CSV de tensões. Confira os dados recuperados quando voltar a exibir os campos de concretagem, de serviço ou do laço de borda. Os esforços de construção não dispensam conferir as contenções e o método de estabilidade de cada trecho.

Esses rascunhos pertencem à sessão e ao caso em edição. Entradas ocultas não participam da verificação nem do arquivo exportado. A importação bem-sucedida de outro caso separa os rascunhos. Verifique os valores ativos antes de exportar.

## Pinos e medidas de projeto

O mínimo teórico pela força transferida e a quantidade correspondente a estações inteiras são apresentados separadamente. Se forem necessários 21 pinos com dois por estação, adote pelo menos 11 estações, totalizando 22 pinos. Confira o espaço e as nervuras disponíveis. Recalcule QRd sempre que alterar o grupo ou a posição. A contagem exclui os limites da região. Para uma lista de projeto válida, a distribuição usa os eixos informados.

As sugestões respeitam a largura útil mínima da nervura e preservam a precisão do cobrimento e da altura instalada. Com laje de 110,03 mm e cobrimento de 10,05 mm, o teto pelo cobrimento é 99,98 mm. Um pino instalado de 100 mm pede ao menos 110,05 mm nessa condição. Confira também espessura da capa, comprimento comercial, perda na soldagem e geometria efetiva. Ver Anexo L, especialmente L.2.6 e L.4.

## Reprodução

Instale os requisitos em Python 3.12. Na raiz do aplicativo, execute `python -m unittest discover -s tests` e `python -m streamlit run app.py`. Os casos sintéticos verificam o comportamento do programa. A validação do modelo estrutural e dos detalhes permanece com o responsável técnico.

## Controles adicionais

Se os dois apoios fizerem referência ao mesmo Lb, as leituras de estabilidade são compartilhadas. Um MCL declarado para a verificação da mesa livre pode determinar a ordenada central na outra verificação. O cálculo usa o máximo e as ordenadas dentro de Lb. Uma secante que esgota o cortante máximo determina as ordenadas do intervalo, inclusive quando Lb passa por uma mudança de sinal. Verifique a estabilidade de todo o trecho e as condições de contenção em cada fase. O ponto de momento nulo por si só não trava o perfil.

Os rascunhos da tela também guardam distâncias até vigas e bordas, posição do pino, espaçamento transversal, posição do pico e seções com cargas concentradas ao ocultar e reexibir os campos no mesmo contexto. As cotas da face inferior da barra do laço são comparadas com a mesa e a capa antes do arredondamento de exibição. A exigência de comprovação do encaixe na nervura depende de a cota estar no intervalo desde zero, inclusive, até a altura da fôrma, exclusive.

Para lotes grandes, use **Exportar caso em JSON** para reabrir o cálculo. Se o documento com resultados exceder 8 MB mesmo compactado, o arquivo de reabertura guarda os campos usados na importação. O app oferece o JSON completo em outro botão, identificado para consulta. O recálculo usa as entradas. Se até as entradas excederem o limite, divida o lote e confira individualmente as combinações governantes.
