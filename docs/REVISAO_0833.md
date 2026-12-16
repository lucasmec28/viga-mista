# Revisão 0.8.33

## Linha neutra plástica na mesa inferior

O método de flexão positiva implementado abrange a linha neutra na laje, na mesa superior e na alma. Se ela entra na mesa inferior, não há valor calculado de MRd. O usuário deve rever a seção, o diagrama e o arranjo de conectores ou empregar um método que cubra a geometria.

Para a interação completa, o programa já conhece a força a transferir, a resistência de cada conector e o número de pinos em cada trecho. Se faltarem pinos, essa verificação reprova mesmo quando a flexão está pendente. A regra do modo Estudo depende da resistência à flexão e continua sujeita ao seu domínio.

## Exemplo de reprodução

Use o perfil soldado de altura 300 mm, mesa inferior 200 × 20 mm, superior 140 × 10 mm e alma de 6 mm, com aço de 345 MPa. Mantenha o vão de 6,50 m, as vigas adjacentes a 1 m de cada lado, dois pinos por estação, passo de 305 mm e primeira estação a 100 mm. Informe a região positiva sobre o vão todo, com 20 kN·m em x = 300 mm e cortante de 90 kN.

- A força de 1.092,86 kN e o QRd de 65,06985 kN exigem 17 pinos pelo cálculo. Em pares, são 9 estações e 18 pinos por trecho.
- Há 2 pinos à esquerda do pico. A interação é 11,91% e reprova. Confira também o espaço para as estações antes de redistribuir os conectores.
- A área comprimida calculada de 3.302,53 mm² supera os 3.020 mm² da mesa superior mais a alma. A flexão fica pendente.

No lote, o JSON indica MRd nulo para a região fora do domínio. Apenas regiões com resistência definida concorrem para a maior utilização de flexão. A memória separa essas situações. A rotina estrita segue rejeitando o caso incompleto. Para a análise parcial do lote, use a opção incluir_sem_mrd com uma lista de pendências.

Veja os [testes da tela, do JSON e do lote misto](../tests/test_linha_neutra_0833.py).
