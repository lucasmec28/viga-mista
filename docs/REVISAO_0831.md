# Revisão 0.8.31

## Verificação de Cb com parte das ordenadas conhecidas

A verificação de coerência após a cura considera que o maior momento no comprimento destravado e os momentos nos quartos pertencem ao mesmo diagrama. Usa o caso sem binário intermediário. A força transversal concentrada pode mudar o cortante, mas não provoca salto no momento. Veja a relação entre as grandezas em [Engineering Statics, seção 8.5](https://engineeringstatics.org/VM_relations.html). A expressão de Cb adotada no módulo é a da ABNT NBR 8800:2024, 5.4.2.3 a.

O limite adicional é uma verificação interna de consistência. Dividimos Lb nos quartos e nos zeros do momento. Se o máximo em módulo M ocorre numa faixa, cada ordenada em módulo deve ser pelo menos M menos o cortante máximo vezes a maior distância até as duas extremidades da faixa. Tomamos o maior entre esse piso, zero e os demais limites inferiores conhecidos. A soma com pesos 3, 4 e 3, dividida por M, é linear por partes em 1/M. O menor valor entre as quebras e os extremos de todas as faixas fornece um teto para Cb.

O teto não substitui o cálculo de Cb nem determina a forma do diagrama. Se o Cb informado o exceder, a tela solicita conferência, registra a pendência e usa 1,00 apenas no diagnóstico conservador. A memória distingue as grandezas auxiliares das leituras do modelo. Com binário no trecho, confira os dois lados da descontinuidade e a aplicabilidade da análise específica.

## Exemplo de verificação

No trecho de 6 m junto ao apoio esquerdo de uma viga de 16 m, o momento parte de −75 kN·m e zera em 1,50 m. O pico positivo de 360 kN·m ocorre em 9 m, fora do trecho. Com cortante máximo de 60 kN, o momento no terceiro quarto é de pelo menos 90 kN·m. O teto de Cb é 3,125. O valor de 3,50 antes resultava em 79,25 kN·m de resistência para 75 kN·m solicitantes. Mesmo no teto, a resistência não supera 70,76 kN·m. O ensaio usa perfil soldado de 400 × 90 mm com alma de 6 mm, mesas de 10 mm e aço de 345 MPa.

A regressão confere os dois sentidos do vão e mil verificações com diagramas compatíveis. O escopo complementar de estabilidade de um trecho que atravessa a região positiva permanece obrigatório.

## Alternância do vínculo

A sessão preserva a escolha de conferir ou não a concretagem na viga biapoiada ao retornar do tramo contínuo. No tramo contínuo, a conferência continua obrigatória. O retorno ao vínculo anterior não recupera aprovações de projeto.
