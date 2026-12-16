"""Ajuda contextual do formulário. As referências do Anexo L seguem a Errata 1:2025."""

import re


_NORMA = "ABNT NBR 8800:2024"
_GERDAU = "Tabela de Bitolas Gerdau, perfis W e HP, desenho da seção e dimensões."
_SN = "NCCI SN003b-EN-EU, equação (1) e Tabela 3.2."
_FLECHA = "B.2.4, B.3.3 e Tabela B.1"
_LACO = "L.1.3.7 e Figura L.3"
_EMH = "L.4.2.1.3 e Figura L.13"
_FLA = "L.4.3.1, 5.4.2 e D.2.2"
_CRITICA = "L.4.3.1"
_RARA = "4.8.7.3.4, L.1.2.3 e L.2.3.2"


def _texto(explicacao, referencia, complemento=None):
    """Conserva a orientação específica da tela e destaca a fonte no fim da ajuda."""
    extra = (complemento or "").strip()
    partes = [explicacao]
    if extra and extra not in explicacao:
        partes.append(extra)
    if referencia[0].isdigit() or referencia[:2] in ("L.", "B.", "D.", "N."):
        referencia = f"{_NORMA}, {referencia}."
    partes.append(f"**Consulte** {referencia}")
    return "\n\n".join(partes)


# Prefixos preservam os textos ao trocar unidade, lado, fase ou número do trecho.
_CAMPOS = (
    # Perfil, seção e laje
    ("Identificação da viga", "Use a identificação da barra ou do tramo, a revisão do modelo e a combinação. Esses dados acompanham a memória.", "4.2 e 4.8.7"),
    ("Perfil de aço", "W e HP são séries de perfis laminados. Em W 310 × 38,7, 310 indica a altura nominal em mm e 38,7 a massa nominal em kg/m. Para um perfil soldado, informe as medidas das três chapas.", _GERDAU),
    ("Altura d (", "Altura total do perfil de aço, da face externa da mesa inferior à face externa da superior. Inclua as duas mesas.", _GERDAU),
    ("Largura da mesa", "A mesa é a chapa horizontal do perfil I. Meça a largura total de uma borda à outra, incluindo a região sobre a alma.", _GERDAU),
    ("Espessura da mesa", "Espessura da chapa horizontal indicada, medida na direção da altura do perfil. A mesa superior recebe a solda dos pinos.", "5.4.2 e L.4.4.1"),
    ("Espessura da alma", "A alma é a chapa vertical que une as mesas. Sua espessura, tw, influencia a esbeltez e a resistência ao cisalhamento.", "5.4.3.1 e Tabela D.1"),
    ("Vão da viga", "Meça L entre os eixos dos apoios do tramo. O vão livre entre faces pode ser menor. O app usa L para obter a largura efetiva e os limites relativos de flecha.", "L.2.2.1 e Tabela B.1"),
    ("Vínculos da viga", "Representam a liberdade de giro e de deslocamento nos apoios após a cura. Use o modelo estrutural para distinguir a viga biapoiada do tramo com momentos negativos nos apoios.", "4.11 e L.1.1.2"),
    ("Critério de fechamento", "Na interação completa, os pinos transferem toda a força necessária entre laje e perfil. A norma também prevê interação parcial sob condições próprias.", "L.1.1.2 e L.2.3.1.1.2"),
    ("Especificação do aço do perfil", "Registre a norma de produto e o grau do aço indicados no projeto. Confira no documento do material a espessura aplicável, as resistências nominais de escoamento e ruptura e os demais requisitos. O app registra a especificação e usa o fy informado pelo projetista.", "4.6.2.2.1 a 4.6.2.2.3"),
    ("fy do perfil", "Resistência nominal ao escoamento do aço do perfil, limitada a 450 MPa. Use a especificação aplicável à espessura. Confira também fu/fy nominal ≥ 1,15 e os demais requisitos do material. Resultados de ensaio não substituem o valor nominal.", "4.6.2.2.1 a 4.6.2.2.3 e 4.9.1"),
    (("Lado esquerdo", "Lado direito"), "Sem laje significa que o concreto termina no eixo da viga. Havendo balanço, selecione a borda livre e meça a cota física. A largura efetiva representa a parte da laje que participa da flexão. A faixa de carga é calculada separadamente.", "L.2.2"),
    ("Eixo a eixo até a viga", "Meça perpendicularmente de eixo a eixo até a viga adjacente. Metade dessa distância é um dos limites da largura efetiva de cada lado.", "L.2.2.1.1 e L.2.2.2"),
    ("Desprezar a colaboração", "Esta opção exclui a largura resistente deste lado na flexão. A borda livre e a faixa tributária permanecem nas posições reais para o detalhamento e as cargas por área.", "L.2.2 e L.1.3.7"),
    ("Eixo até a borda", "Meça do eixo da viga à face livre da laje em balanço. Para detalhar o laço, confira também a distância do pino mais próximo à borda.", "L.2.2.1.1 e L.1.3.7"),
    ("Steel deck", "É a fôrma de aço nervurada incorporada à laje. Selecione o modelo do projeto e confira a geometria na ficha do fabricante. A altura da nervura hF é limitada a 75 mm neste método.", "L.2.6.1, Figura L.11 e Anexo N"),
    ("Espessura nominal da chapa MBP", "Espessura da chapa de aço do deck. A seleção permite consultar a massa por área. Verifique a resistência da fôrma na execução e da laje em serviço.", "4.6.2.7 e Anexo N"),
    ("Altura total da laje", "Meça da face superior da mesa até o topo do concreto estrutural. Desconte a altura da nervura para obter a capa, que deve ter pelo menos 50 mm.", "L.2.6.1 e Figura L.11"),
    ("Nervuras em relação", "As nervuras são os canais da fôrma. Compare a direção dos canais com o eixo longitudinal da viga. Essa escolha altera as regras de fixação e a resistência dos pinos.", "L.2.6.2, L.2.6.3 e L.4.2.1"),
    (("Largura da nervura bF", "Largura bF adotada"), "bF é a largura média livre de uma nervura de concreto, limitada pela abertura livre mínima no topo da fôrma. Confira o mínimo de 50 mm e o acréscimo para grupos em nervuras paralelas.", "L.2.6.1, L.2.6.3 c e Figura L.11"),
    (("Largura livre no fundo", "Largura do fundo", "Largura livre disponível no fundo"), "Meça entre as faces internas das paredes da nervura junto à mesa. Verifique se os fustes cabem nessa faixa e se há espaço para soldar.", "L.2.6, Figura L.11 e L.4.1"),
    ("Largura livre no topo", "Meça a abertura livre mínima entre as paredes no nível superior da fôrma. Essa dimensão limita a largura média bF usada no cálculo.", "L.2.6.1 b e Figura L.11"),
    ("fck", "Resistência característica do concreto à compressão, em MPa. Use a classe indicada no projeto da laje e confira as condições do fabricante do deck.", "4.6.3.1 e 4.9.1.2.2"),
    ("Módulo do concreto Ec", "Ec indica a rigidez do concreto no regime elástico. Se o projeto informar o valor em GPa, multiplique por 1.000 para obter MPa.", "4.6.3.1, L.1.2.1 e L.4.2.1.1"),

    # Pinos com cabeça, bordas e armaduras
    ("Fornecedor", "O stud é um pino com cabeça soldado à viga para transferir cisalhamento entre aço e concreto. A soldagem através da fôrma requer qualificação para cada obra.", "4.6.2.6.1 e L.4.1"),
    ("Comprimento comercial", "Comprimento nominal do pino antes da soldagem. Confirme a perda de altura com o fornecedor e informe a altura final no campo próprio.", "L.4.1 e L.2.6.1 d"),
    ("fu do pino", "Resistência mínima especificada à ruptura por tração do aço do pino, em MPa. Consulte o certificado do lote. A especificação do pino Ø19 em A.5.2 indica 420 MPa. Esse valor de ruptura influencia a resistência do conector.", "A.5.2, 4.6.2.6.1 e L.4.2.1.1"),
    ("Altura do pino após a solda", "Para Ø19, a altura instalada deve ser pelo menos 76 mm e ultrapassar o topo da fôrma em pelo menos 40 mm. Atenda também ao cobrimento sobre a cabeça.", "L.4.1 e L.2.6.1 d"),
    ("Cobrimento superior", "Espessura de concreto entre a face superior da cabeça do pino e o topo da laje. O mínimo é 10 mm. Em ambientes agressivos, confira o limite adicional de durabilidade.", "L.4.1 e L.4.4.3"),
    ("Posição do stud", "A posição dentro da nervura altera o espaço de concreto à frente do pino e o fator de posição Rp. Confira os dois sentidos de cisalhamento no detalhe.", _EMH),
    (("Menor eₘₕ", "Menor emh"), "eₘₕ é a folga no sentido do cisalhamento. Informe a menor medida dos dois lados do fuste no mesmo corte. Seu máximo é metade da abertura em hF/2 descontado o diâmetro, ou seja, (largura − diâmetro)/2. Para cada sentido, Rp vale 0,75 a partir de 50 mm e 0,60 abaixo disso. Confira o diâmetro físico do fuste e a tolerância de montagem, especialmente no limite de 50 mm. A menor resistência controla a interação e a maior pode governar o laço e a costura.", _EMH),
    (("Usar a largura de referência", "Largura livre da nervura na meia altura"), "Meça a abertura entre as faces internas da fôrma em hF/2, no eixo longitudinal da viga. Em um trapézio de paredes retas, ela é a média das aberturas no fundo e no topo. Uma largura conservadora de cálculo pode diferir dessa medida.", _EMH),
    ("Desvio do eixo do stud", "Distância longitudinal entre o eixo do pino e o centro da nervura. A menor folga governa a resistência adotada para a interação. Para laço e costura, adota-se a maior resistência possível. Confira o encaixe do fuste no fundo e no topo da nervura.", _EMH+" e L.4.1"),
    ("Pinos por estação", "Uma estação reúne os pinos na mesma posição ao longo da viga. O número de pinos lado a lado influencia o fator de grupo Rg e o espaço necessário.", "L.4.2.1.2 e L.4.3.4"),
    ("Espaçamento transversal", "Distância entre eixos de pinos vizinhos na mesma estação, perpendicular à viga. Para Ø19, o mínimo é 76 mm. Por critério conservador, o app aplica também nesta direção o máximo de oito vezes a espessura total da laje, limitado a 915 mm para nervuras perpendiculares à viga. Confira o espaço na mesa e na nervura.", "L.4.3.3, L.4.3.4 e L.2.6.3"),
    ("Pino alinhado diretamente", "Marque quando o eixo do pino fica sobre a alma. Fora dessa posição, o diâmetro não pode exceder 2,5 vezes a espessura da mesa. Para Ø19, isso exige pelo menos 7,6 mm de espessura.", "L.4.4.1"),
    ("Espaçamento longitudinal", "Passo entre centros de estações ao longo da viga. Para Ø19 com fôrma incorporada, o mínimo pode ser 76 mm. O máximo é oito vezes a espessura total da laje, limitado ainda a 915 mm nas nervuras perpendiculares.", "L.4.3.3 e L.4.3.4"),
    ("Uma estação a cada", "Com 1, há pinos em cada nervura. Com 2, ocupa-se uma a cada duas nervuras. Confira o intervalo máximo de 450 mm entre as fixações da fôrma à viga.", "L.2.6.2 b e L.4.3.3"),
    (("A fôrma tem fixações", "Maior intervalo real entre fixações"), "Em nervuras perpendiculares, meça o maior intervalo entre fixações consecutivas, incluindo pinos e eventuais soldas tipo tampão ou meios equivalentes. Limite de 450 mm para evitar arrancamento.", "L.2.6.2 b"),
    ("Primeira estação", "Meça do eixo do apoio esquerdo ao eixo da primeira linha de pinos. Para o modelo uniforme do app, o recuo a partir de cada apoio deve caber em um passo. É uma hipótese de cálculo. Confira modulação, transferência local e espaço para soldagem.", "L.4.1, L.4.3 e L.1.3.4 a L.1.3.6"),
    ("Desvio do grupo", "Meça a distância transversal entre o meio dos dois eixos extremos e o eixo de referência indicado. Use a situação mais desfavorável do detalhe.", "L.2.6.3 e L.4.4"),
    ("Folga lateral mínima", "Informe a folga de execução requerida pelo processo de soldagem, a partir da lateral do fuste. Use o procedimento qualificado para a obra e o manual do sistema de solda.", "L.4.1 e L.4.4"),
    ("Posições das estações", "Cole as distâncias reais a partir do apoio esquerdo, em mm. Separe por espaço ou ponto e vírgula. Registre o eixo real dos pinos de cada estação uma única vez. Confira o passo da fôrma entre os centros das nervuras no desenho de montagem. Em nervuras perpendiculares, a lista simples supõe o mesmo deslocamento em todas as estações, inclusive o sentido. Se o desvio ou o lado mudar, informe a abertura e use posição:desvio em mm para cada estação. Com 40 mm em lados opostos, use por exemplo 145:40 275:40. Confira o sentido no desenho. Verifique os extremos de QRd para a interação e a armadura.", "L.4.2.1.3, L.4.3 e L.2.6.2 b"),
    ("Menor distância do eixo do stud", "Meça do eixo do pino extremo à borda livre da laje. Para Ø19, são necessários pelo menos 114 mm. Abaixo de 300 mm também se exige armadura em laço.", _LACO),
    ("Área resistente efetiva do laço", "Some as áreas das pernas ancoradas que resistem à tração no laço. A tração do laço é metade da soma das resistências de cálculo dos pinos envolvidos. Para laços iguais, governa o sentido mais exigente.", _LACO),
    ("fy da armadura em laço", "Resistência característica ao escoamento das barras que envolvem os conectores de borda. Use o aço especificado no detalhamento.", "4.6.3.3 e L.1.3.7"),
    ("Studs abrangidos pelo laço", "Conte apenas os pinos que o laço analisado envolve. Esse número define a força de tração a verificar no laço.", _LACO),
    ("Diâmetro da barra do laço", "Use a bitola real da barra para conferir o espaço vertical. A área efetiva depende de quais pernas estão ancoradas e resistem à tração.", _LACO),
    ("Topo do stud até", "Meça do topo do pino à face superior da barra. Reserve pelo menos 25 mm. Some o diâmetro para localizar a face inferior e confira o espaço na laje.", _LACO),
    ("Referência da verificação de costura", "Identifique o documento, a revisão e o detalhe da armadura de costura, das ancoragens e dos laços aplicáveis.", "L.1.3.4 a L.1.3.7"),
    ("Verificar a armadura de costura", "São barras transversais que resistem ao cisalhamento longitudinal da laje. Na malha uniforme, a seção d-d é verificada dos dois lados de cada pico positivo, incluindo o lote. Confira as regiões negativas, os demais planos e a ancoragem no detalhamento.", "L.1.3.4 a L.1.3.6 e Figura L.2"),
    ("Área superior transversal por plano", "Área de barras superiores efetivamente ancoradas que cruzam cada plano d-d, por metro de viga. Para barras regulares, multiplique a área de uma barra por 1.000 e divida pelo passo em mm.", "L.1.3.5, L.1.3.6 e Figura L.2"),
    ("fy da armadura (", "Resistência característica ao escoamento do aço das barras de costura, em MPa. Confira a classe da barra ou tela do detalhe da laje.", "4.6.3.3 e L.1.3.4"),
    ("Massa específica do concreto", "Massa de concreto por volume, em kg/m³. O cálculo aceita 2.000 a 2.800 kg/m³. O fator que modifica a resistência de costura considera no máximo 2.400 kg/m³.", "L.1.3.4"),

    # Esforços e regiões de momento
    ("Unidade dos momentos", "A unidade altera a exibição dos campos de momento nas duas fases. O aplicativo conserva o esforço em kN·m e converte os valores preenchidos. Os CSV continuam em kN·m.", "3.6"),
    ("Conversão de 1 kgf", "A alteração do fator converte os campos em kgf·m e mantém o esforço. O fator de 9,80665 N por kgf usa a gravidade padrão. Use a aproximação de 10 apenas se ela for coerente com o critério de projeto e os valores de origem.", "3.6"),
    ("Momento positivo máximo", "MSd é o momento solicitante de cálculo da seção composta na combinação última. Informe o pico positivo e use os zeros e a posição desse mesmo diagrama.", "4.8.7.2, L.1.1.4 e L.2.3"),
    ("Cortante máximo", "VSd é a maior força cortante vertical de cálculo em valor absoluto no trecho. Confira os dois apoios e as seções internas da mesma combinação. Sem binário aplicado, |VSd| máximo não pode ficar abaixo de |ΔM|/Δx. Ao confirmar carga uniforme na Tabela L.1, o app também calcula o máximo pelo diagrama dos dois apoios e do pico positivo. O maior entre o esforço informado e o mínimo pelo equilíbrio entra na utilização da alma de aço. Um binário é um momento aplicado que pode provocar um salto no diagrama. Se houver salto, identifique o trecho e confira os dois lados no modelo. Veja também Engineering Statics, seção 8.5.", "5.4.3, L.3 e L.2.5.5, Tabela L.1"),
    (("Primeiro ponto de momento nulo", "Segundo ponto de momento nulo", "Zero esquerdo", "Zero direito"), "Informe a coordenada onde o diagrama de momento chega a zero, em mm desde o apoio esquerdo. Os zeros delimitam a região positiva para a contagem dos pinos. Use a mesma combinação e preserve as casas decimais junto às estações de pinos. Não indicam contenção lateral por si só.", "L.2.2.2 e L.4.3.1"),
    (("Posição do máximo positivo", "Momento máximo no meio do vão", "Distância do apoio esquerdo a M máximo"), "Localize no diagrama a seção de maior momento positivo. A quantidade de pinos é verificada separadamente entre o pico e cada zero adjacente.", "L.2.3 e L.4.3.1"),
    (("A envoltória tem momento negativo", "Referência da verificação em momento negativo"), "Confira se alguma combinação traciona a face superior em um trecho interno. Identifique os zeros do diagrama. Registre o documento, a revisão e o item que verificam o momento negativo em ELU e a estabilidade da mesa comprimida.", "L.1.1.2 d, L.2.4, L.2.5 e 5.4.2"),
    (("Regiões positivas ELU", "Confirmei no modelo que os dados"), "ELU significa estado-limite último. Informe uma linha para cada região entre zeros consecutivos, mesmo quando o momento toca zero sem trocar de sinal. Use a posição e o valor do pico da mesma combinação. Uma envoltória pode juntar extremos incompatíveis. Informe em vsd_kN o maior cortante em módulo do vão. A inclinação média |ΔM|/Δx é um mínimo necessário sem salto no momento (Engineering Statics, 8.5). Um binário é um momento aplicado e requer memória de equilíbrio externa. Confira à parte apoios e ELS.", "4.8.7.2, 5.4.3, L.2.3, L.3 e L.4.3.1"),
    (("Há cargas concentradas", "Confirmei que não há seções críticas", "Número de seções críticas", "Seções com cargas concentradas", "Seções críticas do lote", "Confirmei todas as seções críticas"), "Uma reação de viga secundária é um exemplo de carga concentrada. Para cargas só no lote, informe zero seções no caso principal, preencha o CSV de seções e confira as duas declarações separadamente. Ao alterar a viga ou o lote, confira novamente todas as combinações. Verifique quantos pinos existem entre a seção da carga e o zero adjacente do mesmo lado do pico. Se o momento na seção for zero, separe as regiões e confira a precisão do diagrama.", _CRITICA),
    (("Ma,Rd", "Ma, Rd", "Resistência do aço à FLA"), "Ma,Rd é o momento resistente do perfil isolado para flambagem local da alma (FLA). Esse valor determina quantos conectores devem existir até uma carga concentrada.", _FLA),
    ("Posição da carga intermediária", "Meça desde o eixo do apoio esquerdo até a seção onde a carga atua, dentro da região positiva da combinação.", _CRITICA),
    ("Momento da carga intermediária", "Use o momento solicitante na seção da força concentrada, para a mesma combinação em que foi localizado o pico.", _CRITICA),

    # Construção e estabilidade
    ("Condição construtiva", "A hipótese escorada exige aço praticamente sem solicitação até a retirada das escoras, após o concreto atingir 75% de fck. Escoras pontuais podem deixar momentos relevantes no perfil. Registre o incremento da desescora apenas após a cura.", "L.1.1.2 g e L.2.3.2"),
    ("Conciliação da pré-cura", "Identifique o modelo de obra, suas combinações e o trecho. Explique as parcelas do aço isolado e da desescora e justifique qualquer solicitação residual na hipótese escorada.", "L.1.1.2 g, L.1.2.3 e L.2.3.2"),
    ("Conferir esforços da fase de concretagem", "Antes da cura, confira o aço isolado sob as ações de execução. Use o vão, os apoios temporários e as contenções que existem durante essa fase.", "4.8.7.2.3 e L.2.3.2 a"),
    ("Trechos a verificar", "Registre cada trecho crítico de execução com seu momento e suas contenções. O trecho mais solicitado pode ter maior resistência que outro com menos travamentos.", "5.4.2 e L.2.3.2 a"),
    ("Construção • momento", "Informe o módulo do momento de cálculo no trecho de execução. O positivo comprime a mesa superior e o negativo, a inferior. Use zero se esse sinal não ocorrer no trecho.", "5.4.2 e L.2.3.2 a"),
    ("Construção • máximo |VSd|", "Maior valor absoluto do cortante de cálculo no aço durante a concretagem. Inclua os trechos junto às escoras intermediárias se houver. Nos diagramas tabelados com momentos nulos nas extremidades, confira também o máximo do trecho biapoiado. O comprimento Lb só representa o comprimento desse diagrama nessa hipótese.", "5.4.3 e L.2.3.2 a. Ver também SN003b, Tabela 3.2"),
    ("Condição de estabilidade", "A flambagem lateral com torção (FLT) envolve deslocamento lateral e giro da viga. Escolha o modelo de acordo com a mesa contida, a posição das cargas e o trecho entre travamentos.", "5.4.2.3 a 5.4.2.5 e D.2.1"),
    ("Lb entre contenções", "Lb é o comprimento destravado. Meça entre contenções efetivas para o modo de instabilidade considerado. Uma divisão da barra no Robot ou um apoio apenas vertical pode não conter a mesa.", "4.12.3, 5.4.2.3, 5.4.2.4 e D.2.1"),
    ("Momento na contenção", "Use o momento da mesma combinação nessa abscissa. Valor negativo indica compressão na mesa inferior. O app ordena os extremos por compressão para obter M1 e M2.", "5.4.2.4 a"),
    ("M2 na outra extremidade", "Informe o momento no outro extremo do trecho destravado, a partir do apoio ou extremo já informado. Use sinal negativo se comprimir a mesa livre e positivo se a tracionar. Na fase final, o app toma como M₁ o extremo que mais comprime essa mesa.", "5.4.2.4 a"),
    ("Largura efetiva no ELS", "Parcela da laje que participa da flexão em serviço. Compare os zeros do momento da combinação rara com os do ELU principal ou justifique a distância simplificada. Alterar os zeros do ELU também altera a contagem de pinos.", "L.1.2.1, L.1.2.2 e L.2.2.2"),
    ("Trechos de contagem", "Intervalo entre a seção crítica e o ponto de momento nulo no mesmo lado do máximo. Se a menor distância geométrica cruzar o pico, confira o sentido do fluxo de cisalhamento e os conectores de cada lado.", "L.4.3.1"),
    ("Momento negativo na outra contenção", "Leia em módulo o momento que comprime a mesa inferior na outra extremidade do comprimento destravado. Use a mesma combinação, confira a posição da contenção e compare os dois extremos. Se houver máximos internos negativos, confira também o trecho completo.", "5.4.2.3, D.2.1 e L.1.1.2 d"),
    ("MCL no centro de Lb", "MCL é o momento no meio do trecho destravado. O centro de Lb pode diferir do meio do vão. Leia M1, M2 e MCL com o cortante da mesma combinação e fase. Sem binários intermediários, a variação de momento em cada metade de Lb é a integral do cortante (Engineering Statics, 8.5). Use sinal positivo se houver tração na mesa livre e negativo se houver compressão nela.", "5.4.2.4 a"),
    ("Cb do trecho", "Cb ajusta o momento crítico à forma do diagrama. Com mesas iguais, a expressão de 5.4.2.3 a usa os módulos dos momentos em 1/4, 1/2 e 3/4 de Lb e o máximo do trecho. A faixa algébrica é de 1 a 5. Determine o valor pelo diagrama da combinação. Sem binário intermediário, a variação de momento não supera o cortante máximo vezes a distância. O app usa esse limite para conferir se o pico em Lb é compatível com os momentos nos quartos. Veja também Engineering Statics, seção 8.5.", "5.4.2.3 a 5.4.2.5"),
    ("Diagrama entre contenções", "Escolha o caso que reproduz os vínculos e a posição das cargas no trecho. Os casos simples tabelados do app pressupõem momentos de extremidade nulos.", _SN),
    ("C1 do diagrama", "C1 representa a influência da forma do diagrama de momentos sobre o momento crítico elástico. Use o mesmo esquema de carregamento adotado para C2.", _SN),
    ("C2 do diagrama", "C2 pondera o efeito da altura de aplicação da força transversal em relação ao centro de cisalhamento. Depende do tipo de carregamento e dos vínculos.", _SN),
    ("Altura da linha de carga", "É a distância vertical zg entre o centro de cisalhamento e a linha da carga. Em perfil I duplamente simétrico, a carga aplicada na face superior fica a d/2 desse centro.", _SN),
    ("Mcr elástico", "Mcr é o momento crítico elástico de flambagem lateral com torção. Obtenha-o pela análise de estabilidade do trecho com os vínculos e a posição real das cargas.", "5.4.2.5 e D.2.1"),
    ("MRd do aço incluindo", "Momento resistente de cálculo do aço isolado, limitado ao menor entre Zx e 1,5 Wmín, multiplicado por fy/γa1. Considere os modos aplicáveis de flambagem local da mesa (FLM), da alma (FLA) e lateral com torção (FLT).", "5.4.2 e Anexo D"),
    ("Referência da contenção", "A contenção contínua deve ter rigidez e resistência para impedir o movimento lateral da mesa comprimida durante a fase estudada.", "4.12.3, 5.4.2 e L.2.3.2 a"),
    ("Momento negativo • apoio", "Informe o valor absoluto do momento que comprime a mesa inferior no apoio. Para M₂ e MCL, os sinais são necessários e são informados nos campos próprios.", "L.1.1.2 d e L.2.4"),
    ("Seção resistente • apoio", "Pode-se considerar apenas o perfil de aço no trecho negativo ou incluir a armadura longitudinal tracionada. Para contar com as barras, confira a ancoragem e a interação completa na região negativa.", "L.1.1.2 d, L.2.4 e L.4.3.2"),
    ("Área de armadura efetiva", "Some as áreas das barras longitudinais tracionadas, contínuas e ancoradas dentro da largura efetiva sobre o apoio. Informe a área total em mm². O teste geométrico do app compara a área com a de uma faixa maciça de aço dentro da capa, respeitando a posição do centroide. Confira o cobrimento e os espaçamentos no projeto.", "L.2.2.2, L.2.4.1.2 e L.4.3.2"),
    ("fy da armadura longitudinal", "Resistência característica ao escoamento do aço das barras longitudinais no apoio. Confira a classe indicada no projeto da laje.", "4.6.3.3 e L.2.4.1.2"),
    ("Topo da laje ao eixo", "Meça da face superior do concreto até o centro da armadura longitudinal efetiva. Para uma camada, some meio diâmetro da barra ao cobrimento livre dessa barra.", "L.2.4.1.3 e Figura L.8"),
    ("Estabilidade com distorção", "No momento negativo, a mesa inferior comprimida pode se deslocar lateralmente e deformar a alma. A ligação com a laje e a rigidez da laje influenciam esse modo de instabilidade.", "L.2.5 e Figura L.9"),
    ("Cdist do diagrama", "Cdist considera a distribuição dos momentos na flambagem lateral com distorção. Para carga uniforme, o app calcula o coeficiente da Tabela L.1 a partir do pico e dos momentos dos dois apoios. O campo digitado serve para comparação.", "L.2.5.5, L.2.5.7 e Tabelas L.1 e L.2"),
    ("Mcr com distorção", "Momento crítico elástico do trecho negativo. A análise precisa permitir deformação da alma e representar as restrições da laje e dos conectores.", "L.2.5.3 a L.2.5.5"),

    # Serviço, cargas e verificação
    (("Inserir momentos de serviço", "Confirmei que os momentos positivos"), "Use os incrementos de uma mesma combinação rara de serviço na mesma seção. Com interação completa, a soma das tensões por fase permite verificar as duas mesas, inclusive em Estudo. Com interação parcial, o Estudo verifica apenas a tração inferior na região positiva e requer análise complementar.", _RARA),
    ("Pré-cura no perfil", "Parcela do momento de serviço que o perfil suportou sozinho. Considere os apoios de execução e evite repetir essa parcela nas cargas pós-cura.", _RARA),
    ("Pós-cura de curta duração", "Parcela de curta duração que atua na seção mista. A largura da laje é transformada para o aço com a razão entre os módulos E e Ec.", "L.1.2.1 a L.1.2.3"),
    ("Pós-cura de longa duração", "Inclua os incrementos permanentes e a parcela quase permanente das ações variáveis. O método simplificado usa três vezes a razão modular para representar os efeitos de longa duração.", "L.1.2.1"),
    (("ELS pré-cura no apoio", "ELS pós-cura no apoio"), "Use o incremento assinado no mesmo apoio e na mesma combinação rara. Momento positivo traciona a mesa inferior. O modelo de apoio admite incremento pós-cura negativo ou nulo.", "L.1.2.2.1 e L.1.2.3"),
    (("Verificar flecha durante", "Flecha relativa na concretagem", "Limite de flecha na concretagem"), "Confira a deformação do aço na execução em relação à linha que une os apoios ativos. Considere a geometria de escoramento e o limite especificado para a etapa.", "B.2, B.3.3 e L.2.3.2 a"),
    (("Conferir flecha (ELS)", "Como verificar a flecha", "Flecha relativa compatível"), "ELS significa estado-limite de serviço. A flecha relativa é medida a partir da reta entre os apoios deslocados. Defina a combinação e as parcelas de deslocamento de acordo com o uso.", _FLECHA),
    ("M de carga uniforme", "Informe o momento no meio do vão causado por carga uniforme em todo o vão biapoiado. Para carga linear q, o valor é qL²/8. Separe os incrementos conforme a fase.", "L.1.2 e Figura B.1"),
    ("M de carga concentrada", "Informe o momento produzido por uma força P exatamente no centro do vão biapoiado, igual a PL/4. Para outra posição, use o diagrama ou a flecha do modelo.", "L.1.2 e Figura B.1"),
    ("Inserir cargas por área", "A faixa tributária é a porção da laje que descarrega na viga. Multiplique a carga em kN/m² pela largura dessa faixa em metros para obter kN/m. Confira a direção de transmissão das cargas.", "4.8.1 a 4.8.3 e Anexo N"),
    (("Construção • Permanente", "Operação • Permanente"), "Informe a carga por área que atua de forma permanente na fase indicada. Confira se o peso da estrutura, do deck e do concreto já foi considerado no modelo.", "4.8.2"),
    (("Construção • Sobrecarga", "Operação • Sobrecarga"), "Ação variável distribuída na laje durante a etapa indicada. Confira o valor de projeto para a execução ou para o uso da edificação.", "4.8.3"),
    (("Modelo/revisão e combinação de serviço", "Origem dos diagramas"), "Identifique o modelo, a revisão e a combinação que originaram a flecha ou os diagramas para reproduzir o resultado.", "4.8.7.3 e B.2.4"),
    ("MRd positivo", "Momento fletor resistente de cálculo da região positiva. Depende do perfil, do concreto e da força que os pinos conseguem transferir em cada lado do pico.", "L.2.3"),
    ("QRd por pino", "Resistência de cálculo de um conector ao cisalhamento, limitada pelo aço e pelo concreto. Para a interação usa-se o menor valor entre os sentidos. Para o esforço no laço ou na costura, considera-se o maior valor possível.", "L.4.2.1, L.1.3.4 e L.1.3.7"),
    ("Encaixe do laço na nervura", "Parte do laço fica abaixo da capa contínua. Confira no corte se a barra cabe dentro do concreto, sem atravessar a chapa, e se o cobrimento e a ancoragem são viáveis.", _LACO),
    ("Transferência local e costura", "Com intervalos irregulares ou trechos extremos longos, confira como a força passa do perfil à laje ao longo da viga. O fluxo médio do vão pode ocultar uma solicitação local maior.", "L.1.3.4 a L.1.3.6 e L.4.3.1"),
    ("Utilização máxima da viga", "Maior relação entre solicitação e resistência em flexão ou cortante no ELU final. Até 1,00 o critério atende. A decisão usa os valores antes de arredondar. Perto do limite aparecem casas decimais adicionais. Confira também conectores, construção, serviço e pendências.", "4.7.3, L.2 e L.3"),
    ("Modelo e combinações", "Identifique o relatório que demonstra como as ações foram combinadas na construção e no uso da estrutura.", "4.8.7, 4.10 e 4.11"),
    ("Conectores, costura e ligações", "Indique o documento que demonstra a transferência de forças entre a laje, a viga e seus apoios.", "L.1.3, L.4 e Seção 6"),
    ("Laje e verificações de serviço", "Informe a referência das verificações de funcionamento do piso e de execução da laje.", "B.3 e Anexo N"),
    ("O responsável conferiu", "Registre a confirmação após examinar os documentos indicados. As verificações externas ficam sob responsabilidade do projetista.", "4.2 e 4.5"),
)


def ajuda_campo(rotulo, chave=None, complemento=None):
    """Retorna Markdown compatível com help do Streamlit ou preserva a ajuda local."""
    nome = str(rotulo or "").strip()
    if re.match(r"^(?:Seção|Carga) \d+ • ", nome):
        nome = "Posição da carga intermediária" if "• x " in nome else "Momento da carga intermediária"
    if chave and str(chave).startswith("cargas_area/ativa/"):
        nome = "Inserir cargas por área"
    for prefixos, explicacao, ref in _CAMPOS:
        if nome.startswith(prefixos):
            return _texto(explicacao, ref, complemento)
    return complemento or None


_RESULTADOS = (
    ("MSd e VSd", "Momento e força cortante solicitantes de cálculo da combinação última. Sd indica o efeito de cálculo das ações.", "4.7.3 e 4.8.7.2"),
    ("MRd e VRd", "Resistências de cálculo ao momento e ao cortante. Cada uma deve ser comparada à solicitação correspondente.", "L.2, L.3 e 5.4.3"),
    ("QRd, Rg e Rp", "QRd é a força resistente de um pino. Rg considera o agrupamento de conectores e Rp considera a posição do pino em relação à fôrma.", "L.4.2.1"),
    ("QRd máximo", "A força mobilizada para dimensionar o laço e a costura depende do sentido do cisalhamento. Usa-se o maior QRd possível por pino. A interação adota o menor QRd.", "L.1.3.4, L.1.3.7 e L.4.2.1.3, Figura L.13"),
    ("Fhd", "Força longitudinal necessária para interação completa na região positiva. É limitada pela tração do perfil ou pela compressão da laje, o que for menor.", "L.2.3.1.1.2"),
    ("η e η mínimo", "η mede a fração da força de interação completa que os conectores conseguem transferir. O mínimo para interação parcial depende do caso. O modo Fechamento exige 100% por trecho.", "L.1.1.2 e L.2.3.1.1.2"),
    ("Largura efetiva", "Parcela da largura de laje que trabalha com o perfil na flexão. Em tramos contínuos, a distância entre zeros do momento interfere na largura adotada.", "L.2.2"),
    ("Bloco comprimido", "A letra **a** representa a altura do bloco de concreto considerado comprimido no cálculo do momento resistente positivo.", "L.2.3.1.1 e Figuras L.5 e L.6"),
    ("Ia, Itr e Ief", "Ia é a inércia do perfil isolado. Itr é a da seção transformada para o aço. Ief incorpora o grau de interação para calcular a flecha.", "L.1.2.1 e L.1.2.2"),
    ("I negativa", "Inércia da região de momento negativo. Na seção mista fissurada, o perfil e a armadura longitudinal efetiva trabalham juntos, desprezando o concreto tracionado.", "L.1.2.2.1 e L.2.4"),
    ("FLA, FLM e FLT", "FLA e FLM são as flambagens locais da alma e da mesa. FLT é a flambagem lateral com torção da viga.", "5.4.2 e Tabela D.1"),
    ("Costura d-d", "A armadura transversal ajuda a resistir ao cisalhamento longitudinal na laje. A seção d-d representa duas superfícies de corte ao longo da viga.", "L.1.3.4 a L.1.3.6 e Figura L.2"),
    ("γa1, γc e γcs", "São coeficientes de ponderação das resistências. Aplicam-se, respectivamente, ao aço do perfil para escoamento ou instabilidade, ao concreto e ao conector.", "4.9.2, L.1.1.3 e L.4.2.1.1"),
)


def glossario_resultados():
    """Pares prontos para mostrar como rótulo e dica de leitura."""
    return [(nome, _texto(texto, ref)) for nome, texto, ref in _RESULTADOS]
