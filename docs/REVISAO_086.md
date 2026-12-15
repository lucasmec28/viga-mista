# Viga Mista LRO 0.8.6

## Reabertura de casos

O aplicativo recalcula as verificações a partir das entradas. Ao importar um JSON anterior, confira o detalhamento da borda, os diagramas e as regiões do lote. As referências gravadas para o fechamento podem ser usadas como rascunho. As confirmações de outra versão devem ser revistas. Para avaliar a mudança, guarde o original e exporte uma nova cópia.

## Conectores, laço e seção

**B01.** Para nervuras transversais, meça a distância livre da face do fuste à parede da nervura em hF/2 no sentido do cisalhamento. Ao informar a menor das duas folgas, confira também a abertura nessa altura. A partir de 50 mm, inclusive, o coeficiente de posição Rp vale 0,75 naquele sentido. Abaixo desse limite vale 0,60. O aplicativo compara as cotas decimais sem arredondar previamente. A menor resistência entra na interação e a maior entra na demanda da armadura. A quantificação da costura ainda considera a força transferível pelo trecho.

Para um trapézio com fundo de 95 mm, topo de 120,2 mm, pino Ø19 e menor folga de 38,6 mm, a folga oposta mede 50 mm. Informar o desvio de 5,7 mm deve produzir as mesmas forças. No ensaio com dois pinos envolvidos pelo laço, fu de 450 MPa, fck de 30 MPa e Ec de 27.000 MPa, a tração de cálculo é 76,55 kN. A área requerida para fy de 500 MPa é aproximadamente 176,07 mm². O detalhe exige, ainda, conferência do cobrimento, da posição, da ancoragem e da soldagem.

**B06 e B07.** A resistência automática à flambagem local da alma de perfis simétricos conserva a precisão usada na contagem de pinos. No caso com 20 pinos, Ma,Rd de 90,80 e pico de 140,80 kN·m, as seções com 115,79, 115,80 e 115,81 kN·m exigem, respectivamente, 10, 10 e 11 pinos. A razão das áreas das mesas do perfil soldado também é calculada com as cotas decimais. O limite de três vezes admite a igualdade.

Referências na ABNT NBR 8800:2024 com Errata 1:2025, itens L.1.3.7, L.2.3.1.1.2, L.4.2.1.3, Figura L.13 e L.4.3.1.

## Coerência dos esforços

**B02.** A origem de VSd continua sendo o modelo. No tramo contínuo, se a hipótese de carga uniforme da Tabela L.1 foi confirmada e é compatível com o diagrama, o app usa também a derivada de M. Com Me e Md dados pelos módulos dos momentos negativos dos apoios, u = x/L e M0 igual ao máximo do vão biapoiado sob a mesma carga, tem-se

    M(u) = 4 M0 u (1 − u) − Me (1 − u) − Md u
    |V|max = (4 M0 + |Me − Md|) / L

Para M em kN·m e L em metros, V resulta em kN. No ensaio de 3 m com extremos de −200 e pico de +100 kN·m, M0 é 300 kN·m. Uma entrada de 330 kN fica pendente. Ao informar os 400 kN correspondentes, o perfil do ensaio reprova com VRd de 361,31 kN. Para uma carga com binário intermediário, use um modelo de distorção compatível com o diagrama real.

Na concretagem, os diagramas tabelados de momentos extremos nulos exigem que o comprimento entre contenções corresponda ao trecho biapoiado declarado. O máximo é 4 MSd/Lb para carga uniforme e 2 MSd/Lb para força central. Não use esses casos se os momentos de extremidade forem diferentes de zero ou se as condições reais forem outras. A tolerância de leitura considera a resolução dos campos. A checagem geral entre seções permanece disponível para outros diagramas.

Referências em 5.4.3, L.2.5.5, L.3 e Tabela L.1 da NBR 8800, [Engineering Statics, seção 8.5](https://engineeringstatics.org/pdf/statics.pdf#page=299) e [NCCI SN003b, Tabela 3.2](https://steelconstruction.info/upload/Wiki-Files/0/0f/SN003b.pdf).

## Registros e memória

- **B03.** A memória completa considera a colaboração adotada na flexão. O balanço físico continua na faixa de carga. Ao optar pela exclusão, confira a hipótese de projeto e o grau de interação associado à largura adotada.
- **B04.** O lote de regiões positivas e as suas seções críticas passam pelo mesmo tratamento antes do cálculo, da assinatura e da gravação. Se houver erro de leitura, corrija o lote antes de confirmar a cobertura e o fechamento.
- **B05.** Uma massa específica fora da faixa de 2.000 a 2.800 kg/m³ deixa a costura pendente. Permanecem visíveis as outras verificações calculadas e suas reprovações.
- **B08.** A interface, o JSON e as memórias aumentam a precisão de exibição nos limites. O cálculo continua usando os valores antes do arredondamento de apresentação.
- **B09.** Na região positiva com interação completa, Estudo e Fechamento verificam ambas as mesas do aço em serviço. Com interação parcial, o Estudo estima a tração inferior e pede a conferência complementar. Referências em L.1.2.3 e L.2.3.2.

## Testes

Instale as dependências em ambiente Python 3.12 e execute na raiz do repositório.

```sh
python -m unittest discover -s tests -v
```

Os casos de ensaio são sintéticos. Eles não validam as hipóteses do modelo, a execução ou os detalhes de uma obra específica.
