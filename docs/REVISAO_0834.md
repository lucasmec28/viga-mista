# Revisão 0.8.34

## Leitura no limite do comprimento destravado

A conferência do diagrama no método da mesa tracionada usa o extremo de Lb e o ponto médio do trecho. Uma diferença na última casa da representação binária podia excluir a leitura no extremo do intervalo direito. A revisão calcula as coordenadas das leituras e das contenções a partir dos mesmos decimais, antes de converter o resultado para ponto flutuante.

Em um vão de 9.150,2 mm com Lb direito de 3.500 mm, a primeira contenção fica em 5.650,2 mm. Considere a seguinte sequência desde o apoio esquerdo.

| Posição (mm) | Momento (kN·m) |
| --- | --- |
| 5.650,2 | 0 |
| 7.400,2 | −100 |
| 9.150,2 | −150 |

Os cortantes médios crescem de −57,143 para −28,571 kN. Para a hipótese declarada de forças descendentes sem binário intermediário, é preciso revisar o diagrama. O app volta a exigir a justificativa. Confira a combinação, os sinais e a posição das contenções. Se houver salto de momento, verifique a aplicabilidade do método e documente a ação.

Com −50 kN·m na leitura central, os cortantes médios decrescem e a mesma verificação não pede justificativa. Os [testes automatizados](../tests/test_extremos_lb_0834.py) comparam os dois diagramas em 100 vãos com incrementos de 0,01 mm, nos dois sentidos.
