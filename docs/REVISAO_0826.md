# Revisão 0.8.26

## Seções críticas do caso principal e do lote

Com uma carga repetida ou conflitante no pico, o caso principal podia perder todas as outras seções. A pendência impedia a aprovação, mas a falta de pinos e as secantes de pontos independentes podiam desaparecer.

A entrada repetida mantém a pendência. No diagnóstico parcial, leituras idênticas contam uma vez. Observações conflitantes na mesma posição ficam fora do diagnóstico dessa seção até correção, inclusive no CSV de seções do lote. A verificação do pico principal continua usando o máximo declarado. As demais posições seguem para o equilíbrio e, quando há dados suficientes, para a distribuição de pinos. A leitura estrita continua rejeitando repetições.

## Verificação

Com W 250 × 28,4, dois pinos por estação, máximo de 180 kN·m e cortante de 285 kN, inserir 170 kN·m em x = 600 mm e duas leituras de 180 kN·m em x = 3.250 mm. O diagnóstico mostra 19 pinos necessários e 4 disponíveis até 600 mm. O resultado é REPROVADO e a duplicata ainda precisa de correção. A remoção da duplicata preserva a reprovação.

Os testes permutam as linhas no lote e no caso principal e conferem a decisão na interface e no JSON. O caso acima é um ensaio de diagnóstico com dados sintéticos.
