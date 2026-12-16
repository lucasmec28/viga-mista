# Revisão 0.8.16

## Quantidade inteira de conectores

Nos apoios com armadura, a força de tração e a resistência de um conector eram convertidas para ponto flutuante antes da comparação. Quando a razão entre elas ficava extremamente próxima de um inteiro, essa conversão podia deslocar o resultado em um pino para mais ou para menos.

O cálculo conserva a área de armadura, a resistência do aço e o coeficiente de ponderação como frações dos valores decimais informados. Na resistência do conector usa 60 algarismos significativos para as operações com π e a raiz do produto das propriedades do concreto. No vão, a força de interação e a razão entre as forças também mantêm precisão estendida. Só a quantidade necessária é arredondada para o próximo inteiro quando há uma fração remanescente.

## Controles numéricos

Os ensaios do núcleo usaram pinos de 19 mm, fu de 450 MPa, Rg de 1,00, Rp de 0,75 e armadura CA-50. Os valores longos servem para reproduzir uma fronteira numérica e não são sugestões de detalhamento.

| Área em mm² | Disponíveis | Exigidos antes | Exigidos agora |
| --- | ---: | ---: | ---: |
| 880,3567283430168 | 5 | 5 | 6 |
| 1.056,42807401162 | 6 | 7 | 6 |

As diferenças em força ficaram abaixo de 0,000000000001 kN. Não houve divergência nos controles de ambos os lados com 0,001 mm² de variação. Os efeitos descritos são locais, sem concluir pela aprovação da viga inteira. Para casos anteriores, confirme a geometria, confira a quantidade exigida em cada trecho e atualize a memória após rever as referências externas. Evite refazer a divisão usando os números arredondados da tela.
