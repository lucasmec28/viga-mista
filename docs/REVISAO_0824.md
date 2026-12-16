# Revisão 0.8.24

## Precisão das propriedades de catálogo

A área de 19,4 cm² do W 200 × 15,0 corresponde a 1.940 mm². A de 34,2 cm² do W 200 × 26,6 corresponde a 3.420 mm². Um resíduo numérico alterava a última casa na conversão de 17 das 107 áreas. Os dados de origem do catálogo foram preservados. O programa aplica o fator de conversão à representação decimal das propriedades A, Ix, Zx, Iy, It e Cw.

## Efeito no número inteiro de conectores

A quantidade por trecho é sensível à divisão da força de interação pela resistência do pino quando o resultado está muito próximo de um inteiro. O ensaio explorou essa fronteira com fy de 345 MPa, fck de 40 MPa, Ec de 30.000 MPa, pino de 19 mm, Rg de 1 e Rp de 0,75. Os valores de fu desta tabela são artificiais e servem apenas para reproduzir o efeito. Em projeto, use o certificado aplicável ao lote e confira os demais requisitos da ABNT NBR 8800:2024, Anexo L.

| Perfil | Vão em mm | fu sintético em MPa | Pinos exigidos por lado antes | Pinos exigidos por lado depois |
| --- | ---: | ---: | ---: | ---: |
| W 200 × 15,0 | 4.880 | 447,08471170740177 | 8 | 9 |
| W 200 × 26,6 | 8.540 | 450,3769408068672 | 15 | 14 |

Os dois casos usam uma estação a cada 305 mm e primeiro eixo a 152,5 mm do apoio. As 214 comparações com as bitolas do catálogo e fu de 420 ou 450 MPa não mostraram diferença de contagem. A bateria de regressão verifica as conversões das 107 bitolas contra os valores decimais incorporados ao aplicativo.

## Colagem de referências nas memórias

Ao colar um trecho do Word ou de uma planilha em um campo de referência, o aplicativo converte separadores de controle em espaços. O ensaio usou uma tabulação vertical entre o documento e o número do item em Modelo e combinações. Verifique os acentos e a identificação ao reabrir uma referência. Caso a confirmação de serviço importada contenha caracteres incompatíveis, a origem deve ser confirmada novamente.
