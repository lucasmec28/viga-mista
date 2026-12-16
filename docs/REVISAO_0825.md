# Revisão 0.8.25

## Cortante mínimo em um trecho curto

Sem um salto de momento, a inclinação média em módulo entre duas leituras é um limite inferior para o máximo de cortante em módulo. Consulte [Engineering Statics, 8.5](https://engineeringstatics.org/VM_relations.html) e a ABNT NBR 8800:2024, itens 5.4.3 e L.3. O programa conserva as cotas em mm e os momentos em kN·m como decimais exatos ao calcular as duas diferenças e o quociente. O caso principal e o CSV utilizam a mesma função. A resistência e a tolerância de decisão permanecem as mesmas.

### Exemplo de regressão numérica

No vão de 9.000 mm, o último intervalo vai de 8.999,7 a 9.000 mm. O momento cai de 0,18 kN·m para zero, em 0,3 mm. O limite inferior é 600 kN. O ensaio usa uma seção soldada de 500 mm, mesas de 200 × 12 mm, alma de 8 mm e fy de 275 MPa. O cortante informado e a resistência valem 600 kN.

Na versão anterior a subtração das coordenadas gerava um pequeno excesso fictício e o cortante reprovava. O teste verifica as leituras a partir de ambos os apoios. Na mesma posição, um momento de 0,18001 kN·m ainda leva à reprovação do cortante. Os números são sintéticos e exercitam a fronteira do critério. O atendimento do cortante isolado não determina a situação global da viga.
