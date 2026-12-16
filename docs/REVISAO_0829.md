# Revisão 0.8.29

## Nervuras paralelas à viga

A comparação do limite bF/hF = 1,5 agora usa 2 bF e 3 hF com os decimais das entradas. A mesma condição controla o fator Rg e a aplicabilidade para um grupo com mais de um pino. A memória completa usa a razão derivada dessas dimensões. Referência do procedimento implementado no aplicativo, ABNT NBR 8800:2024, L.4.2.1.

O caso que motivou a revisão usa uma altura sintética de 40,2 mm em uma chamada direta ao cálculo. Essa dimensão não está disponível no catálogo do Streamlit. Para bF de 60,3 mm, a divisão em ponto flutuante podia retornar 1,4999999999999998. O verificador aplicava Rg de 0,85 onde a igualdade corresponde a 1,00.

No teste de 8,40 m com pinos de 19 mm e fu de 450 MPa, a resistência de um pino passou de 65,069845 a 76,552759 kN. O número para interação completa passou de 35 a 30 em cada lado do pico. Esse resultado é específico das entradas do teste e não constitui recomendação de montagem. O catálogo permanece o mesmo. A regressão também compara as larguras imediatamente abaixo e acima da igualdade e as alturas oferecidas pela interface.
