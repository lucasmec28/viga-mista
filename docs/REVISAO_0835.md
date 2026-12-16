# Revisão 0.8.35

## Tensões de serviço com estabilidade pendente

No fechamento, informe os momentos incrementais com sinal da mesma combinação rara antes e depois da cura. O cálculo de tensões das mesas e da armadura no apoio usa esses momentos e as propriedades da seção. O momento crítico com distorção, Mcr, continua necessário quando escolhido para a verificação de estabilidade.

- No apoio de aço isolado, a verificação de tensões usa o perfil.
- No apoio misto, a seção fissurada só é usada com dados suficientes de armadura e interação completa demonstrada pelos conectores.
- Se a tensão calculada exceder o limite, a reprovação aparece mesmo que a estabilidade ainda esteja pendente. Uma pendência em um apoio não impede o cálculo independente do outro.

## Caso de controle

Considere perfil soldado com altura de 450 mm, mesas de 200 × 14 mm, alma de 9 mm e aço de 345 MPa. Adote laje de 130 mm e armadura ancorada de 800 mm² com eixo a 35 mm do topo, aço de 500 MPa, com 20 pinos disponíveis para 5 exigidos no trecho negativo. Para incrementos de −240 e −300 kN·m, a mesa inferior atinge −355,11 MPa, a superior 315,88 MPa e a armadura 230,43 MPa. A mesa inferior reprova, tanto com Mcr em branco quanto com 6.000 kN·m.

Confira os [testes da verificação e do formulário](../tests/test_els_apoios_0835.py).
