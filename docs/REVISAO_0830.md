# Revisão 0.8.30

## Apoio misto com estabilidade incompleta

O apoio com contribuição da armadura ancorada exige a verificação da interação completa na região negativa. Se falta Mcr com distorção ou se a Tabela L.1 não pode ser aplicada, essa pendência não elimina um déficit conhecido de pinos.

O diagnóstico usa a área efetiva e a resistência da armadura para calcular a tração de projeto. Divide a força pela resistência de cálculo de um conector e arredonda para cima. Confere os pinos entre o apoio e o zero de momento adjacente, sem contar os pinos sobre os limites. A seção mista que exceder o teto resistente antes da redução por instabilidade também reprova quando os dados da seção são válidos. A falta de dados de estabilidade não gera resistência final nem permite aprovação. Consulte a ABNT NBR 8800:2024, L.2.4, L.2.5 e L.4.3.

## Ensaios

Na tela, selecione o modo Estudo, a viga contínua padrão de 6,50 m e o apoio esquerdo com armadura. Use 90 kN·m positivos em x = 4,00 m, zeros de 1,20 e 6,50 m, 170 kN de cortante e momentos nos apoios de 100 e 0 kN·m em módulo. Com 1.000 mm² de aço de 500 MPa, centroide a 30 mm e QRd de 76,55276 kN, a interação exige seis pinos. Existem quatro. Em ambas as tentativas, com Mcr de 550 kN·m ou em branco, a tela e o JSON registram a reprovação. A referência de estabilidade continua obrigatória.

A regressão também cobre a troca de lado, o método da Tabela L.1, a ausência da cota do centroide e o limite da seção. As entradas são exemplos sintéticos para testar o comportamento da aplicação.
