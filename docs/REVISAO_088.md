# Viga Mista LRO 0.8.8

## Reabertura e escopo

Preserve o JSON de origem e abra uma alternativa por vez. Confirme os esforços de obra e de serviço, os zeros do diagrama, a posição das estações e a existência de seções críticas em cada combinação. As referências de uma versão diferente entram como rascunho. O programa recalcula os resultados. A situação de uma viga pode mudar.

## Posições em carga uniforme confirmada (D01)

Para a aplicação da Tabela L.1 da ABNT NBR 8800:2024 com Errata 1:2025, o diagrama do caso principal deve ser compatível com carga uniforme em todo o tramo. Para o pico positivo Mp e os módulos dos momentos negativos Me e Md, defina a = √(Mp + Me), b = √(Mp + Md) e s = √Mp. A parábola é definida por equilíbrio e pelos momentos nas extremidades. Ver [Engineering Statics, 8.5](https://engineeringstatics.org/VM_relations.html) e NBR 8800, L.2.5.5.

- A partir da esquerda, o pico está em L a/(a + b). Os zeros ficam a L s/(a + b) do pico, um de cada lado.
- Uma leitura que mova uma estação de pinos, uma seção conferida ou uma extremidade para outro lado de um desses limites gera pendência. Isso inclui a passagem de uma posição coincidente para uma posição interna. A margem numérica de coincidência é 0,0000001 mm, a mesma da contagem. Os intervalos entre um zero e o pico excluem os extremos.
- Para leituras sem troca de região, a conferência admite arredondamento da coordenada ao milímetro, do vão a 0,01 mm e dos momentos a três casas na unidade de entrada. O limite superior continua sendo o maior entre 1 mm e 0,001 L. Essas margens são critérios numéricos do programa.
- Em 12 m com Me = 322,40 kN·m, Md = 0 e Mp = 493,675 kN·m, o zero esquerdo está em 1.500 mm. A entrada de 1.490 mm incluiria o pino de 1.497 mm na região positiva. A tela pede correção e identifica a posição. Enquanto os dados forem incompatíveis, use os índices apenas como diagnóstico.
- Para outro diagrama, determine a estabilidade conforme o carregamento efetivo. O CSV de regiões ELU fornece os zeros e o pico por combinação, sem as ações de apoio necessárias para reconstruir cada diagrama. Confira essas coordenadas no modelo.

## Contagem, interação e Estudo (D02 e D03)

O mínimo de pinos para o grau de interação exigido usa o teto de η exigido × Fhd / QRd com as forças de cálculo em kN. O teste é inteiro. A apresentação em porcentagem não muda a decisão. Os dois lados do pico são verificados individualmente, inclusive nas regiões adicionais. Ver NBR 8800, L.2.3.1.1, L.2.4.2 e L.4.3.

O fechamento do aplicativo exige interação completa. No Estudo, ao retirar pinos, MRd varia e pode alterar o mínimo de interação. Por isso a tabela procura o menor número por lado que atende simultaneamente à flexão positiva e à interação, reavaliando os candidatos em estações inteiras. Mantém a seção, a combinação, os pinos por estação e o QRd. No exemplo de W 310 × 38,7 escorado, 12 m, largura efetiva de 1.800 mm e 320 kN·m, são 12 pinos de cada lado no Estudo e 21 para interação completa, com QRd de aproximadamente 76,553 kN.

No JSON, n_estudo é essa recomendação e minimo_pinos é a contagem equivalente ao grau exigido com o arranjo atual. No Estudo, n_estudo vazio indica que mesmo a seção com interação completa não atende à flexão. Recalcule o passo, os recuos, o grupo e a posição dos pinos. Confira a nervura, as seções com cargas concentradas, os limites de espaçamento, a estabilidade, o cortante e o serviço.

## Precisão das memórias e do desenho (D04)

A memória completa usa as forças com precisão suficiente para reproduzir o arredondamento da quantidade. A folga eₘₕ é medida a meia altura da nervura, da borda do fuste até a parede, no sentido da transferência. Para nervuras perpendiculares, 49,9975 mm resulta em Rp de 0,60 e 50 mm em 0,75. Ver NBR 8800, L.4.2.1.3 e Figura L.13. Verifique os dois sentidos e as tolerâncias de montagem no detalhe. O aviso na faixa de 1 mm em torno do limite é uma orientação da interface. Se a dimensão real diferir da nominal, confira o produto e use a menor folga medida conforme o corte.

## Declarações de projeto e fases (D05 e D06)

A declaração de ausência de outras seções críticas acompanha a identificação, o perfil, o vão, as faixas, o vínculo, os esforços e posições principais e o lote ELU. Alterações nesse conjunto exigem nova declaração. Trocar apenas a unidade preserva os esforços. A existência de uma reação de viga secundária, por exemplo, exige verificar a seção da carga concentrada segundo L.4.3.1.

Se a condição indicar esforços relevantes no aço e todos os esforços de concretagem estiverem zerados, sem efeitos pré-cura nos demais campos ativos, o programa emite um aviso mesmo sem usar o conversor por área. Confira a condição construtiva e o modelo, incluindo a desescora. Para manter os zeros no fechamento, confirme a situação e referencie sua justificativa na conciliação das fases. Ver L.1.1.2 g, L.1.2 e L.2.3.2. Uma justificativa não elimina uma reprovação.

## Integração dos diagramas de serviço (D07)

Cada fase cobre o vão inteiro. O leitor usa a mesma abscissa para junções com diferença de até 0,000001 mm dentro da fase. Trechos com essa ordem de comprimento ou menores são rejeitados com identificação da linha. Para um salto, informe o mesmo x no fim de um segmento e no início do seguinte, com os momentos correspondentes em cada face. O cálculo preserva as malhas próprias das fases. Refine a discretização onde o momento varia de forma não linear e compare os resultados até a convergência.
