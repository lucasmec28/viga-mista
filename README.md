# Viga mista LRO

Verificador Streamlit em português para viga de piso I com mesas centradas na alma, prismática, biapoiada ou com momentos negativos nos apoios, de alma cheia compacta, com steel deck e pinos de cabeça soldados através da fôrma. ABNT NBR 8800:2024 com a Errata 1 de 25/02/2025. Versão 0.8.36.

## Revisão 0.8.36

A [conferência do cortante com carga uniforme confirmada](docs/REVISAO_0836.md) mantém a parábola do tramo mesmo quando a tabela de estabilidade não fornece Cdist.

## Revisão 0.8.35

O aplicativo verifica as [tensões de serviço nos apoios](docs/REVISAO_0835.md) com os dados da seção e das fases disponíveis mesmo quando o cálculo de estabilidade ainda está incompleto.

## Revisão 0.8.34

A posição da contenção e a leitura de momento usam a mesma coordenada nos dois apoios. Veja a [verificação do diagrama em vãos com casas decimais](docs/REVISAO_0834.md).

## Revisão 0.8.33

Quando a linha neutra plástica entra na mesa inferior, a flexão fica fora do domínio do método. A [verificação de interação completa](docs/REVISAO_0833.md) continua disponível por trecho, inclusive no lote ELU.

## Revisão 0.8.32

A tela mostra as falhas de interação já calculáveis com o cortante em branco. Nos apoios, o Cb unitário usado para diagnóstico deixa o critério pendente quando o resultado depende do diagrama. Veja os [exemplos de decisão parcial](docs/REVISAO_0832.md).

## Revisão 0.8.31

A conferência de Cb considera as posições possíveis do pico no comprimento destravado. A tela preserva a opção da concretagem ao retornar à biapoiada. Veja a [verificação de Cb no trecho que atravessa o zero do momento](docs/REVISAO_0831.md).

## Revisão 0.8.30

O apoio misto preserva a reprovação da interação e o limite já conhecido da seção enquanto os dados da estabilidade estão pendentes. Veja o [caso com quatro pinos para seis exigidos](docs/REVISAO_0830.md).

## Revisão 0.8.29

A razão bF/hF no limite de 1,5 usa as dimensões decimais da nervura paralela. Veja a [conferência do fator de grupo e das alturas de catálogo](docs/REVISAO_0829.md).

## Revisão 0.8.28

O diagnóstico da fase final preserva as reprovações de flexão já demonstráveis enquanto o cortante ainda está em branco. Veja o [exemplo com momento negativo de 250 kN·m](docs/REVISAO_0828.md).

## Revisão 0.8.27

A referência de rigidez negativa permanece ativa até a articulação oposta. A concretagem conserva as reprovações demonstráveis com ordenadas parciais. A lista simples confere o passo real das nervuras. Veja os [exemplos e as instruções para desvios em sentidos opostos](docs/REVISAO_0827.md).

## Revisão 0.8.26

Uma seção repetida mantém a pendência e preserva o diagnóstico das posições independentes. Veja o [exemplo com 4 pinos disponíveis para 19 necessários](docs/REVISAO_0826.md).

## Revisão 0.8.25

O cortante mínimo do caso principal e do lote preserva as diferenças decimais entre leituras próximas. Veja a [verificação de 600 kN nos dois sentidos](docs/REVISAO_0825.md).

## Revisão 0.8.24

A conversão das propriedades geométricas de perfis W e HP preserva os valores decimais da tabela antes do cálculo da interação. As referências coladas recebem tratamento para exportação em Word. Veja os [testes nas 107 bitolas e os casos de fronteira](docs/REVISAO_0824.md).

## Revisão 0.8.23

A comparação da linha neutra com o limite da alma preserva as cotas decimais. O equilíbrio identifica a mesma contenção lida a partir dos dois apoios. Na obra, o aplicativo confere o cortante de diagramas simples mesmo antes de receber a altura da carga. Veja os [exemplos de conferência](docs/REVISAO_0823.md).

## Revisão 0.8.22

Declarações conflitantes de binário no lote mantêm o diagnóstico provisório das linhas sem salto. O aplicativo avisa quando o cortante informado supera o do diagrama uniforme. A sessão preserva a posição do pino único, o fu certificado e os esforços ao alternar trechos de obra. Veja os [casos verificados](docs/REVISAO_0822.md).

## Revisão 0.8.21

O espaçamento transversal é guardado por quantidade de pinos, deck e orientação. Na viga biapoiada, os zeros e a referência da inversão de momento podem ser recuperados na mesma sessão. Veja os [exemplos de troca de hipótese](docs/REVISAO_0821.md).

## Revisão 0.8.20

A viga biapoiada permite confirmar a ausência de cargas concentradas no caso principal e registrar as seções das combinações adicionais no CSV. Confira o [exemplo com duas forças de 15 kN](docs/REVISAO_0820.md).

## Revisão 0.8.19

A verificação do perfil de aço mantém uma reprovação já demonstrada pelo limite da seção mesmo quando ainda faltam informações sobre estabilidade. Confira o [exemplo de construção e apoio](docs/REVISAO_0819.md).

## Revisão 0.8.18

A troca de tipo de borda preserva a escolha de desprezar a colaboração da laje na flexão. O controle das leituras positivas de M2 e MCL na obra verifica a resistência da seção antes de aplicar a tolerância de associação entre leituras. Consulte os [casos de verificação](docs/REVISAO_0818.md).

## Revisão 0.8.17

A verificação da geometria das nervuras também se aplica aos desvios individuais quando os pinos estão sobre a malha nominal. Na concretagem, o app confronta o Cb manual com o cortante e recupera a flecha de serviço durante a edição. Veja os [exemplos de verificação](docs/REVISAO_0817.md).

## Revisão 0.8.16

A contagem de pinos no vão e nos apoios usa as forças com precisão estendida antes de arredondar o quociente para cima. Veja os [controles de fronteira e a orientação de revisão](docs/REVISAO_0816.md).

## Revisão 0.8.15

A lista de pinos com desvios por estação distingue a distância entre os pinos do passo das nervuras da fôrma. Confira o [exemplo com desvios de 45 mm](docs/REVISAO_0815.md) e a orientação para conferir os eixos no desenho de montagem.

## Revisão 0.8.14

Na flecha total de uma viga biapoiada, o aplicativo confere os momentos nos apoios após somar os incrementos de serviço do CSV. A seção fissurada rejeita armadura que não cabe na capa. A sessão recupera as cargas por área quando a opção é reativada. Consulte as [orientações e os exemplos numéricos](docs/REVISAO_0814.md).

## Revisão 0.8.13

As verificações do lote preservam reprovações ao encontrar duplicatas ou uma região fora do domínio de cálculo. O formulário recupera as seções críticas do lote após alternar as cargas concentradas. A conferência de momento nulo com cortante não nulo abrange o tramo contínuo com momentos nulos nos apoios e os dois sinais da construção. Consulte os [casos de controle](docs/REVISAO_0813.md).

## Revisão 0.8.12

O fechamento confere os zeros internos das regiões positivas e mantém as falhas conhecidas ao identificar linhas inválidas no lote. A revisão também trata a recuperação de dados de conectores e costura, a conferência da pré-cura, o desenho da laje e a rastreabilidade do detalhamento na memória. Veja o [exemplo com duas regiões positivas e a orientação para arquivos anteriores](docs/REVISAO_0812.md).

## Revisão 0.8.11

A verificação dos apoios confronta o Cb manual com o equilíbrio entre momento e cortante. A Tabela L.1 exige coerência com a declaração de cargas concentradas. A tela preserva entradas ao alternar o perfil manual, momentos de serviço, concretagem e laços. As sugestões de conectores consideram estações inteiras e as cotas de instalação.

Ao reabrir projetos, confira os dados de origem e reveja as confirmações. Consulte os [exemplos, hipóteses e limites da revisão](docs/REVISAO_0811.md).

## Revisão 0.8.10

O limite de cortante pelo equilíbrio participa da utilização do caso principal e do lote. Para o serviço, a entrada opcional por combinação rara calcula a envoltória de tensões positivas de ambas as mesas com interação completa. A conferência da flecha total usa os zeros do próprio diagrama de serviço e a seção de referência da região negativa quando identificada.

Ao reabrir um JSON, confira os resultados recalculados e as referências do modelo. Veja os [exemplos de entrada, limites e critérios da 0.8.10](docs/REVISAO_0810.md).

## Revisão 0.8.9

As verificações do lote ELU usam o cortante do vão por combinação. Inclua a coluna `vsd_kN` ao reabrir lotes antigos. A revisão confere o diagrama nos apoios, a geometria da nervura e a origem de Cb, conserva os valores de flecha por método e parcela, mantém reprovações de cortante durante o preenchimento e corrige a precisão das memórias e do Estudo.

Consulte os [critérios, exemplos e referências da 0.8.9](docs/REVISAO_089.md).

## Revisão 0.8.8

**Confira as estações próximas dos zeros e do pico do diagrama em cada combinação do Robot.** Uma posição incompatível com a carga uniforme confirmada pode impedir o fechamento. O programa também exige coerência entre a interação e o número inteiro de pinos e recalcula o mínimo de flexão e interação do Estudo.

Revise a declaração de seções críticas ao trocar de combinação ou de viga. Se os esforços antes da cura forem todos nulos, confira a condição construtiva e a referência do modelo. A memória de cálculo, as cotas do pino e a leitura dos diagramas de serviço também foram atualizadas.

Consulte os [critérios e exemplos da 0.8.8](docs/REVISAO_088.md).

## Revisão 0.8.7

**Ao reabrir um arquivo, confira as combinações do Robot, a classe das armaduras e o limite de flecha de cada vínculo.** As confirmações de outro número de versão, de versão ausente ou desconhecida precisam ser renovadas. Exporte cada alternativa em seu próprio arquivo.

O app confere as leituras de momento nos trechos destravados sob a carga uniforme confirmada e compara o cortante de construção com as variações de momento entre contenções. Corrige a decisão nos limites de esbeltez e a precisão das coordenadas e das equações de pinos na memória. Os campos de armadura oferecem CA-25, CA-50 e CA-60. Na viga contínua, confira a largura usada em serviço. Em picos descentrados, verifique os trechos de transferência assinalados.

Consulte os [critérios, exemplos e limites da versão](docs/REVISAO_087.md).

## Revisão 0.8.6

**Ao reabrir um caso anterior, revise o laço de borda, o cortante da mesma combinação e as regiões ELU efetivamente calculadas.** Os resultados são recalculados e podem mudar. Confira os documentos e renove as confirmações de fechamento.

A versão trata o limite de 50 mm das folgas dos pinos, confere os cortantes mínimos de diagramas definidos, preserva as reprovações diante de erros de costura e mantém as larguras adotadas no desenvolvimento da memória Word. O modo Estudo apresenta as duas mesas em serviço quando há interação completa.

Consulte os [critérios, limites e exemplos de cálculo](docs/REVISAO_086.md).

## Revisão 0.8.5

- **Troca de vínculo.** Cada esquema tem um rascunho de esforços e flechas na sessão. Ao mudar de esquema, revise as entradas e refaça as confirmações. O JSON salva o esquema ativo. Se outra versão já substituiu esforços por valores de exemplo, compare o arquivo com o modelo original.
- **Equilíbrio.** A guia Resultados e Robot compara o maior cortante em módulo com as variações de momento por comprimento no caso principal. Revise o cortante e a combinação em caso de divergência. Um binário concentrado exige confirmação específica e demonstração do equilíbrio.
- **Serviço.** Concilie as parcelas mantidas no aço com a concretagem. Na flecha incremental, indique se falta incluir todo o efeito lento de uma carga anterior na seção mista. Para efeito parcialmente desenvolvido, informe o deslocamento externo ou diagramas de incremento apropriados.
- **Geometria e materiais.** Sem laje fixa a borda no eixo. Para um balanço, use Borda livre e informe a distância real. É possível desconsiderar só a largura resistente, mantendo a faixa de carga. Escolha Ec por agregado ou informe o valor de projeto e sua origem. O app verifica o espaço para cada fuste e alerta sobre a especificação dos pinos e o procedimento de solda.
- **Estabilidade.** Nos apoios, o método simplificado calcula Cdist para carga uniforme conforme a Tabela L.1. Casos fora das hipóteses exigem Mcr com distorção. A resistência externa do aço exige referência e respeita os limites locais aplicáveis ao perfil. Para carga superior, justifique C2 nulo na análise geral.

Consulte os [critérios e exemplos da revisão](docs/REVISAO_085.md).

## Revisão 0.8.4

Consulte os [casos de verificação da auditoria](docs/REVISAO_084.md). As mudanças afetam principalmente a estabilidade da mesa inferior após a cura, a geometria dos conectores e os registros de fechamento.

- **Apoios com momento negativo** — Em **Esforços e fases**, meça Lb até a primeira contenção efetiva. Quando a mesa inferior ainda estiver comprimida além dela, abra **Após a cura • estabilidade entre contenções**. Confira os trechos, as posições das outras contenções e as ordenadas assinadas da mesma combinação. A nova verificação entra no índice de utilização da viga e nas memórias. Ao mudar Lb ou o vão, confira as novas abscissas antes de preencher M2 e MCL.
- **Emendas da fôrma** — Em **Conectores**, informe os eixos reais em milímetros desde o apoio esquerdo quando o passo entre painéis variar. Se necessário, marque **Usar coordenadas de projeto fora da malha nominal** e cite o detalhe confirmado no fechamento. Confira o afastamento em relação à parede mais próxima em todo o corte.
- **Flecha** — Selecione **Total** ou **Incremental** conforme o critério de serviço. No segundo caso, informe apenas os incrementos e registre a etapa de referência. O limite fixo e o divisor são guardados separadamente. Para diagramas em CSV, use as inércias em cm⁴ por fase e leia os avisos de compatibilidade.
- **Reabertura dos casos** — Revise os limites antigos de flecha com os registros de projeto. Se a versão anterior já substituiu um limite, o JSON contém só o valor gravado. A 0.8.4 pede confirmação de limites fixos antigos e uma nova conferência das verificações externas ao migrar. Registros desmarcados permanecem pendentes ao editar o caso.

## Ao abrir um caso anterior à versão 0.8.3

Importe o JSON original e confira os avisos antes de exportar a nova memória. O aplicativo recalcula as verificações e identifica a situação do caso na tela, no JSON e nas memórias. Se a importação for recusada, o caso aberto é mantido.

- **Aço do perfil** — Registre a norma e o grau do aço em **Viga e laje** para concluir o fechamento. Confira o fy nominal aplicável à espessura. O app não deduz essa informação da bitola do perfil.
- **Laço de borda** — Informe a bitola e a distância vertical do topo do pino até a **face superior da barra**. A cota antiga é apresentada para conferência porque a face de referência não era explícita.
- **Nervuras perpendiculares** — Se usar a menor folga medida, confira a abertura real a meia altura da nervura. Se a geometria do corte não permitir calculá-la, informe essa largura no detalhe do deck.
- **Obra e operação** — Confira os sinais dos momentos, os trechos entre contenções e as parcelas de pré-cura. Quando aparecer um aviso de incompatibilidade, corrija a entrada ou registre a conciliação com as combinações de origem.
- **Unidades** — A troca de unidade converte os campos de momento. Nos CSV, mantenha as unidades indicadas no cabeçalho. Se já salvou um caso depois de trocar unidades em uma versão anterior, compare os esforços com o modelo de origem. O arquivo pode já trazer um valor alterado.

Veja os [12 pontos da revisão e os respectivos testes](docs/REVISAO_083.md).

## Orientações de uso

Passe o mouse sobre o ícone de interrogação ao lado dos campos para consultar a definição, a unidade e a referência. **Resultados e Robot → Símbolos e referências de cálculo** reúne as grandezas usadas nas verificações.

- **Viga e laje** – Informe a cota da borda livre. Para um único pino no eixo da alma, o app aplica diretamente a menor cota conhecida quando todas as bordas estiverem definidas. Nos outros casos, confira o eixo do pino extremo e o laço aplicável.
- **Conectores** – O app indica a faixa de altura instalada e uma sugestão geométrica arredondada. Confira a perda na soldagem. Abra **Medidas para este arranjo** para consultar os limites de espaçamento e de espessura da mesa. Por critério conservador, o app aplica o máximo de L.4.3.3 entre eixos nas duas direções. Ele vale oito vezes a altura total da laje e fica limitado a 915 mm nas nervuras perpendiculares à viga. A faixa transversal também considera a mesa, a abertura das nervuras paralelas e as folgas informadas.
- **Nervuras paralelas** – Confira a largura livre no fundo, além de bF. Ao informar as cotas do trapézio, o app também verifica eventual estreitamento no topo. Para calcular folgas laterais, informe o desvio do centro do grupo em relação à mesa e à nervura e a folga exigida pelo procedimento de soldagem. Se essa conferência ficar externa, identifique o detalhe no fechamento.
- **Nervuras perpendiculares** – O maior intervalo real entre estações determina a verificação das fixações. Quando houver fixações adicionais, informe o maior intervalo entre todas as fixações consecutivas. O cálculo uniforme de costura d-d requer pelo menos duas estações, passo constante e recuos de até um passo nas duas extremidades. Esse critério delimita o modelo do aplicativo. Fora dele, confira a transferência local e a costura em memória externa mesmo com a opção d-d desativada.
- **Cargas concentradas e apoios** – O app calcula a resistência do aço à FLA para mesas iguais e alma compacta. Para mesas desiguais, forneça a resistência e sua referência. Nos apoios, confira M2 e MCL com sinal no mesmo diagrama, entre contenções efetivas. A inércia fissurada informada para o Robot e as tensões de serviço usam a mesma relação entre módulos.
- **Flecha e arquivos** – Escolha L/divisor ou um limite fixo em mm. O primeiro acompanha o vão. O segundo exige confirmação após mudar o vão ou importar um caso de versão anterior com limite fixo. O último CSV substitui o anterior mesmo antes da confirmação. Ao importar um caso antigo, confira as referências, os dados da fôrma e os diagramas antes de emitir nova memória.
- **Memória completa** – A tela, o resumo e a última equação do Word incluem a flexão que governa o lote. A utilização da viga em ELU não resume a aprovação dos conectores nem do ELS. Verifique o status geral e as pendências.

## Execução

Use Python 3.12 na pasta dos arquivos.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Para publicar no Streamlit Community Cloud, selecione o repositório, a branch `main`, o arquivo `app.py` e Python 3.12. Execute os testes com `python -m unittest discover -s tests -v`.

## Fluxo com o Robot

1. Identifique o perfil, o vão da viga, as distâncias colaborantes e o sentido das nervuras. Informe a altura total da laje e o módulo do concreto do projeto. Confira as propriedades comerciais e a altura do pino após a soldagem.
2. Importe manualmente o momento positivo máximo da combinação normal, sua posição no vão e o cortante em módulo. Com forças concentradas, verifique as seções críticas de cada combinação. Os momentos de serviço referem-se à mesma combinação e seção.
3. No modelo de barras com transferência de cargas unidirecional, use a inércia efetiva apropriada a cada fase e a cada duração. Confira o eixo local forte e aplique o peso próprio uma única vez. Se o modelo contém casca acoplada ao perfil com excentricidade, use na barra a seção de aço e recupere no corte os esforços totais, incluindo o binário dos esforços normais. Confira a recuperação por equilíbrio com as reações e cargas externas.
4. Verifique concretagem, retirada de escoras e estado final com os apoios e incrementos reais. A escora em pontos discretos pode deixar momentos relevantes no aço. A premissa normativa de viga escorada requer solicitação praticamente nula no componente de aço e retirada após o concreto atingir 75% de fck.
5. O índice de utilização máxima de ELU da viga compara flexão positiva, flexão negativa e cortante após a cura. O grau de interação η e os critérios geométricos são exibidos em separado. Consulte os quocientes, as condições geométricas, a rigidez por fase e as verificações complementares. A ficha JSON registra os dados e os resultados do caso.

## Cálculos

- L.2.2 a L.2.3. Largura efetiva por lado e momento plástico resistente positivo para interação completa ou parcial. O bloco no concreto depende da força efetivamente transferida. O grau mínimo depende do próprio momento resistente e do tipo de construção.
- L.4.2 a L.4.4. Menor resistência entre concreto e pino, efeitos de grupo e posição, contagem em cada lado de M máximo, projeção, cobrimento, espaçamentos e checagem de seções intermediárias com forças concentradas.
- L.1.2. Seção homogeneizada com exclusão do concreto tracionado. Rigidez efetiva de curta e longa duração e tensão inferior de serviço por fases. O concreto abaixo do topo da fôrma é desprezado em ambas as orientações.
- L.3 e 5.4.3. Cisalhamento vertical do perfil, considerado sem contribuição de enrijecedores. Na concretagem, o perfil de aço resiste aos esforços do modelo de execução, inclusive quando há escoras pontuais. O resultado combinado fica pendente até o preenchimento das duas fases.
- L.1.3. Opcional para viga interna com nervuras perpendiculares e armadura superior ancorada dos dois lados. A checagem d-d usa as duas superfícies, com a altura da capa como limite inferior da altura equivalente, e despreza contribuições favoráveis de fôrma, armadura longitudinal e área entre planos de corte. A demanda é avaliada separadamente em cada trecho do caso principal e das regiões positivas válidas do CSV. O app indica a combinação e o lado governantes. Uma reprovação desse modelo conservador pode justificar o cálculo com a geometria completa.
- A flecha pode vir do Robot ou dos momentos de serviço no meio do vão, separados por fase e pela origem (carga uniforme no vão ou força concentrada no centro). A flecha calculada soma as parcelas com Ia, Ief de curta duração e Ief de longa duração e usa o limite do projeto. Para o tramo engastado, a flecha vem do modelo por fases. Aberturas e interações com esforço normal ou torção, dimensionamento da laje do Anexo N, vibração, incêndio e fadiga exigem análise específica. A interface identifica as verificações complementares.

## Concretagem e apoios engastados

Em **Viga e laje**, escolha os vínculos da fase final. Em **Esforços e fases**, trabalhe com o diagrama do mesmo tramo e combinação. A opção engastada admite um intervalo positivo e momentos negativos nos apoios, em análise elástica sem redistribuição. A ligação de engaste e o pórtico são verificados no projeto.

- **Concretagem.** Informe o máximo de cada sinal em cada trecho crítico e o cortante. Use zero explícito quando o sinal estiver ausente. Use o Lb entre contenções efetivas no modelo de execução. Para a carga acima do centro de cisalhamento sem contenção, o app permite informar a altura e os coeficientes C1/C2, ou selecionar os dois diagramas simples de SN003b. Um trecho de viga engastada carregado exige coeficientes compatíveis com os momentos de extremidade. O modo de garfos pressupõe k = kw = 1. Para vínculos diferentes, pode-se usar Mcr da análise de estabilidade ou MRd verificado do trecho. A contenção contínua exige eficácia na mesa comprimida para a fase avaliada. Também é possível comparar a flecha relativa de execução com seu próprio limite.
- **Região positiva após a cura.** Os dois pontos de momento nulo determinam Le, a largura colaborante e os intervalos de contagem dos studs até a seção de máximo positivo, segundo L.2.2, L.2.3 e L.4.3.
- **Região negativa após a cura.** Cada apoio aceita o perfil isolado conforme L.1.1.2 d, ou a seção fissurada com a armadura longitudinal efetiva e ancorada. Na opção mista, L.2.4 exige interação completa no trecho negativo e limites de compacidade. A resistência inclui a redução por distorção de L.2.5. O método simplificado usa Cdist do diagrama aplicável e exige mesas contidas lateralmente nos apoios. A alternativa usa Mcr de um modelo com distorção. A implementação plástica abrange perfis duplamente simétricos com linha neutra na alma plana. A opção de aço isolado permite levar em conta a mesa tracionada continuamente contida nas condições de 5.4.2.4 a.
- **Hipóteses de cálculo do aço.** Perfil compacto e duplamente simétrico, flexão no eixo forte, sem furos, D.2.1 e D.2.2. Para o perfil soldado são usadas propriedades de chapas finas. Para os laminados são usadas as constantes tabeladas pela Gerdau. O método permite informar MRd de projeto para outros domínios. O modelo de momento crítico com altura de carga segue a expressão (1) de [NCCI SN003b](https://steelconstruction.info/upload/Wiki-Files/0/0f/SN003b.pdf). A resistência de cálculo e os coeficientes de segurança seguem a NBR 8800.

## Borda, rastreabilidade e flecha

- **Vigas de borda:** o campo de afastamento aparece apenas nesse caso. É medido entre o eixo do stud extremo e a face livre da laje, independentemente da largura colaborante. O app verifica o mínimo de 6 diâmetros. No modo Fechamento, quando o laço é necessário, verifica também sua tração e posição vertical. Confira a ancoragem, a costura e o detalhe de execução.
- **Contenção contínua:** informe o detalhe da contenção da mesa comprimida para calcular por essa opção. O ponto de momento nulo e o engaste do modelo não definem, sozinhos, a contenção. Declare também eventual inversão de momento da viga biapoiada; a verificação numérica dessa inversão fica a cargo da análise do trecho.
- **Flecha informada:** registre o modelo/revisão e a combinação de serviço. O valor fica pendente ao alterar entradas do caso ou ao abrir um arquivo sem a confirmação para aquelas entradas. Os documentos deixam explícito o que não foi verificado. Resultados importados não substituem o cálculo; informações de origem guardadas nos casos R27 são preservadas para consulta.
- **Diagramas por fase (opcional):** carregue CSV em UTF-8, separado por ponto e vírgula, com `fase;xi_mm;xf_mm;mi_kNm;mf_kNm;ix_cm4`. Nomeie as fases `aco`, `curta` e `longa`; as ausentes podem ser omitidas. Para cada fase informada, cubra o mesmo vão inteiro, sem lacunas ou sobreposições. Os momentos são incrementos assinados e a inércia efetiva de cada segmento é informada. O app integra a curvatura e procura a flecha em relação à corda em todo o vão. O momento positivo gera flecha positiva para baixo.
- **Limite do modo CSV:** não resolve as forças, a redistribuição da estrutura ou a troca de vínculos; seus diagramas precisam vir de uma análise por fases coerente, incluindo o efeito da desescora quando houver. Use distribuição suficientemente refinada para carga distribuída. Os arquivos anteriores continuam importáveis e não ganham verificações que não foram feitas.

## Perfis de aço

A seleção inclui as 99 bitolas W e 8 HP da Tabela de Bitolas Gerdau (11/2018); o perfil inicial continua sendo o W 310 × 38,7. Para laminados são usados a área e o Ix tabelados, com os raios de concordância incluídos.

Na entrada manual, informe altura externa, larguras e espessuras de ambas as mesas e espessura da alma. O perfil soldado considera três chapas retangulares de mesmo aço centradas na alma. Calcula área, centroide, Ix, Iy e módulos elásticos nas duas faces. O centroide real entra na flexão e na rigidez. O grau mínimo de interação usa a relação de áreas das mesas de L.2.3.1.1.2. A área da mesa inferior pode chegar a três vezes a da superior. O cálculo plástico abrange linha neutra na capa, na mesa superior ou na alma.

Casos manuais antigos são importados como perfis de mesas iguais e têm as propriedades recalculadas pelas dimensões. O desenho da seção e o detalhe do pino são gerados antes da verificação resistente.

## Catálogos

Na guia Viga e laje, o modelo selecionado preenche bF para a nervura interna padrão. Os valores nominais são 152,5 mm para MF 50, 137 mm para MF 75 e 92 mm para Polydeck 59S. Para MBP SD-50/915 e SD-75/795, os cortes do catálogo cotam o fundo. O app usa respectivamente 134 e 118 mm como limites inferiores conservadores. Emendas, mísulas e detalhes de projeto com geometria diferente admitem medida própria. Para paredes retas o app também calcula a média das aberturas livres da mesma nervura, limitada à abertura do topo (L.2.6.1).

Para o afastamento do stud em hF/2, os modelos MBP usam por padrão a largura conservadora do fundo. O Polydeck 59S, com paredes escalonadas, também adota o fundo de 58 mm para essa finalidade. A medida real de hF/2 pode ser informada na guia Conectores. A importação de casos antigos mantém a largura bF gravada como valor de projeto.

As opções do formulário incluem MBP SD-50 e SD-75, Metform MF 50 e MF 75, Perfilor Polydeck 59S, pinos HARD e CISER de 19 mm e perfis Gerdau. As fontes estão vinculadas à seleção no app e em `catalogos.py`. Para nervuras perpendiculares, o app obtém eₘₕ da largura livre em hF/2 e da posição do stud ou aceita a menor folga medida entre as duas faces, validada pela abertura real nessa altura. Confirme a posição da solda e se bF coincide com a largura real a meia altura. O passo entre nervuras é interno ao módulo. Confira a modulação das emendas, o primeiro pino, a posição transversal e o sentido do cisalhamento. A largura útil da chapa difere da largura média da nervura usada para os conectores.

As tabelas de carga dos fabricantes se destinam à verificação da laje segundo as premissas de cada tabela. Use a geometria e o grau de interação da ligação para verificar a viga. O consumo do SD-50 está sem valores na tabela do folder MBP V3 consultado. O app mantém o carregamento como dado do modelo.

## Referência de verificação

O teste numérico independente usa a viga W460×52 apresentada em [Vigas mistas de aço e concreto pela ABNT NBR 8800:2024](https://lureengenharia.com.br/vigas-mistas-de-aco-e-concreto-pela-abnt-nbr-88002024/). Confira o teste de regressão para valores e tolerâncias. Os demais testes exercitam equilíbrio, domínios, limites e a interface Streamlit.

## Arquivos do caso e memórias de cálculo

Use **Abrir caso em JSON** no início do formulário. **Resultados e Robot → Arquivos do caso** exporta os dados editáveis e permite baixar três memórias em Word. A simplificada reúne os dados e os critérios governantes ou reprovados. A detalhada acrescenta figuras, etapas de cálculo e a tabela de verificações. A completa desenvolve as equações aplicadas ao caso em formato nativo do Word, com expressão simbólica, substituição numérica, resultado e unidade. Os textos usam Times New Roman 12 pt e as tabelas 10 pt. As versões simplificada e detalhada também permitem exportação em PDF. A importação recalcula as verificações atuais. O formato 0.1.0 é recuperado em kN e kN·m e sinaliza os campos cuja origem não constava no arquivo antigo.

As figuras usam os dados do formulário. O corte da viga apresenta a largura efetiva em cada lado, as cotas indicam altura total, capa, nervura e altura instalada do stud. O detalhe do deck mostra também a largura da nervura, o diâmetro, a projeção e o cobrimento do pino e a vista longitudinal reproduz as estações até os apoios. Os desenhos são esquemáticos para fins de cálculo.

A [conferência com o exemplo 1A do CBCA](docs/AUDITORIA_CBCA.md) documenta os resultados e as diferenças de critério frente à NBR 8800:2024.

## Interação mínima dos studs (0.7.0)

O caso principal mostra, nos resultados e na memória, os conectores existentes e mínimos
entre o pico positivo e cada ponto de momento nulo adjacente, com o grau disponível e o
mínimo de L.2.3.1.1.2. Um trecho sem studs reprova o critério, em vez de ocultar os resultados.

Para a mesma viga, use **Esforços e fases → Combinações adicionais • flexão positiva, studs e cortante**
e cole o CSV do modelo: `combinacao;zero_esq_mm;pico_mm;zero_dir_mm;msd_kNm;vsd_kN`.
Importe regiões positivas por combinação, não a envoltória. É uma tabela resumida
preparada a partir dos diagramas, não um importador direto de RTD nem do CSV bruto do Robot.
Use a mesma geometria e a mesma distribuição de studs para todas as combinações do lote.
O lote inclui flexão positiva, interação mínima, costura d-d quando aplicável e selecionada, e seções críticas sob cargas concentradas quando fornecidas em CSV separado.
Verifique os apoios e o ELS por caso. A memória identifica as combinações que governam a flexão, o cortante, a interação e a costura calculada. O JSON guarda os resultados por trecho.
Sem confirmação de cobertura, o resultado não significa aprovação de todo o modelo.

## Fechamento com interação completa (0.8.0)

- Casos novos abrem em **Fechamento**: o app exige ΣQRd ≥ Fhd dos dois lados de cada pico positivo. É uma restrição conservadora do aplicativo para este modo, não uma exigência universal da norma. **Estudo** mantém o diagnóstico com interação parcial e não fecha o projeto. Casos anteriores abrem em Estudo para não trocar a hipótese silenciosamente.
- A largura de uma biapoiada usa L/8 do vão inteiro; os zeros internos só delimitam a região positiva para contar pinos e calcular o mínimo parcial. Em contínuas/semicontínuas, a largura usa a distância entre zeros. Na biapoiada com inversão, informe os zeros da combinação. A inversão e a seção negativa fora dos apoios são verificadas externamente.
- A opção **Posições reais dos studs** substitui a malha regular. O app confere os vãos entre estações; o número por estação e o QRd conservador são constantes. Verifique no detalhe a modulação e a solda em obra, inclusive quando o passo é variável.
- Seções com cargas concentradas podem ser verificadas tanto no caso manual quanto em CSV separado, vinculado à combinação e ao pico. O cálculo adota QRd constante; não extrapola para mudança de seção do perfil ou studs com resistências diferentes.
- Na borda, além do afastamento, o modo Fechamento calcula a tração no laço e verifica o posicionamento vertical quando aplicável. A interação considera a menor resistência direcional do pino. A demanda no laço e na costura considera a maior resistência possível, limitada também pelo concreto. Ancoragem e demais superfícies de costura continuam no detalhamento. O cálculo d-d permanece restrito ao seu domínio.
- Para a combinação rara, o modo Fechamento calcula tensões no aço nas duas mesas da região positiva com interação completa. Nos apoios, quando solicitado, calcula as tensões das mesas e da armadura efetiva se considerada, no modelo fissurado com Es = 210 GPa (NBR 6118, 8.3.5, na falta de valor específico). Não substitui verificação de fissuração, vibração ou combinações não informadas.
- O fechamento documenta referências externas do modelo, laje, detalhamento e condições não calculadas. O app não resolve o pórtico, não define apoios/escoras e não verifica automaticamente toda a laje, todas as superfícies de costura, ancoragem, soldas, ligação, efeitos locais ou todos os esforços do Robot. Referências externas não representam validação desses documentos pelo programa; a seleção e a conferência cabem ao responsável técnico.

## Cargas por área (0.8.1)

Em **Esforços e fases → Cargas por área → cargas lineares**, informe as parcelas uniformes de construção e operação em kN/m². O app reutiliza a geometria de **Viga e laje**. Por lado, toma metade da distância eixo a eixo e limita pela distância à borda, se houver; lado sem laje contribui zero. A largura tributária não depende do vão nem da largura efetiva da seção mista. A tabela calcula q linear = q por área × largura tributária em metros, preserva o sinal e não soma fases, combina, majora ou recalcula esforços. Use apenas para carga de laje que efetivamente descarrega de modo uniforme nessa viga; cargas transferidas por barras secundárias, irregularidades e caminhos distintos exigem a distribuição do modelo. A conversão é registrada no JSON e nas memórias, sem interferir nas verificações nem alterar os campos de versões anteriores.
