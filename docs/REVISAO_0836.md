# Revisão 0.8.36

## Carga uniforme e verificação independente do cortante

A reconstrução do diagrama de uma carga uniforme declarada em todo o tramo depende dos momentos nos apoios e do pico positivo, com validação dos zeros e da posição do pico. A interpolação do coeficiente de estabilidade Cdist tem um limite adicional. Se a relação Ψ sair do intervalo de 0,50 a 2,50 da Tabela L.1, a verificação de estabilidade continua pendente. O programa conserva os esforços que decorrem do diagrama confirmado.

### Controle com Ψ de 0,36

Em um tramo de 6 m com momentos de −135 kN·m nos apoios, máximo positivo de 240 kN·m a 3 m e zeros a 0,60 e 5,40 m, o momento de referência biapoiado M0 é 375 kN·m. A carga é 83,33 kN/m e o máximo de cortante em módulo é 250 kN. A secante do momento entre o apoio e o primeiro zero fornece somente 225 kN.

Para a seção soldada de altura 240 mm, mesas de 180 × 12 mm, alma de 5 mm e aço de 345 MPa, o resultado do método implementado é VRd de 225,82 kN. Com 225 kN informados, o aplicativo mantém a leitura, pede a revisão do diagrama e reprova a alma pelos 250 kN exigidos. A falta do coeficiente de estabilidade continua sinalizada. Não há extrapolação da tabela.

Se houver forças concentradas ou binários intermediários, reveja a hipótese de carga uniforme. Sem confirmação, o aplicativo não impõe essa parábola.

Consulte os [casos de regressão](../tests/test_uniforme_0836.py) e a [relação entre carga, cortante e momento em Engineering Statics, seção 8.5](https://engineeringstatics.org/VM_relations.html).
