# Viga mista LRO

Verificador Streamlit em português para viga de piso I duplamente simétrica, prismática, biapoiada, de alma cheia compacta, com steel deck e pinos de cabeça soldados através da fôrma. ABNT NBR 8800:2024 com a Errata 1 de 25/02/2025. Versão 0.3.0.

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
5. Consulte os quocientes, as condições geométricas, a rigidez por fase e as verificações complementares. A ficha JSON registra os dados e os resultados do caso.

## Cálculos

- L.2.2 a L.2.3. Largura efetiva por lado e momento plástico resistente positivo para interação completa ou parcial. O bloco no concreto depende da força efetivamente transferida. O grau mínimo depende do próprio momento resistente e do tipo de construção.
- L.4.2 a L.4.4. Menor resistência entre concreto e pino, efeitos de grupo e posição, contagem em cada lado de M máximo, projeção, cobrimento, espaçamentos e checagem de seções intermediárias com forças concentradas.
- L.1.2. Seção homogeneizada com exclusão do concreto tracionado. Rigidez efetiva de curta e longa duração e tensão inferior de serviço por fases. O concreto abaixo do topo da fôrma é desprezado em ambas as orientações.
- L.3 e 5.4.3. Cisalhamento vertical do perfil, considerado sem contribuição de enrijecedores. Na fase de construção, o usuário pode confrontar os momentos com as resistências do aço e os travamentos determinados em análise específica.
- L.1.3. Opcional para viga interna com nervuras perpendiculares e armadura superior ancorada dos dois lados. A checagem d-d usa as duas superfícies, com a altura da capa como limite inferior da altura equivalente, e despreza contribuições favoráveis de fôrma, armadura longitudinal e área entre planos de corte. A demanda é avaliada separadamente em cada trecho. Uma reprovação desse modelo conservador pode justificar o cálculo com a geometria completa.
- A comparação de flecha usa o deslocamento relativo fornecido pelo analista. Aberturas, flexão negativa, interações com esforço normal ou torção, dimensionamento da laje do Anexo N, vibração, incêndio e fadiga exigem análise específica. A interface identifica as verificações complementares.

## Catálogos

As opções do formulário incluem MBP SD-50 e SD-75, Metform MF 50 e MF 75, Perfilor Polydeck 59S, pinos HARD e CISER de 19 mm e perfis Gerdau. As fontes estão vinculadas à seleção no app e em `catalogos.py`. O passo entre nervuras é interno ao módulo. Confira a modulação das emendas, o primeiro pino, a posição transversal e o sentido do cisalhamento. A largura útil da chapa difere da largura média da nervura usada para os conectores.

As tabelas de carga dos fabricantes se destinam à verificação da laje segundo as premissas de cada tabela. Use a geometria e o grau de interação da ligação para verificar a viga. O consumo do SD-50 está sem valores na tabela do folder MBP V3 consultado. O app mantém o carregamento como dado do modelo.

## Referência de verificação

O teste numérico independente usa a viga W460×52 apresentada em [Vigas mistas de aço e concreto pela ABNT NBR 8800:2024](https://lureengenharia.com.br/vigas-mistas-de-aco-e-concreto-pela-abnt-nbr-88002024/). Confira o teste de regressão para valores e tolerâncias. Os demais testes exercitam equilíbrio, domínios, limites e a interface Streamlit.

## Arquivos do caso e memórias de cálculo

Use **Abrir caso em JSON** no início do formulário. **Resultados e Robot → Arquivos do caso** exporta os dados editáveis e permite baixar três memórias em Word. A simplificada reúne os dados e os critérios governantes ou reprovados. A detalhada acrescenta figuras, etapas de cálculo e a tabela de verificações. A completa desenvolve as equações aplicadas ao caso em formato nativo do Word, com expressão simbólica, substituição numérica, resultado e unidade. Os textos usam Times New Roman 12 pt e as tabelas 10 pt. As versões simplificada e detalhada também permitem exportação em PDF. A importação recalcula as verificações atuais. O formato 0.1.0 é recuperado em kN e kN·m e sinaliza os campos cuja origem não constava no arquivo antigo.

As figuras usam os dados do formulário. O corte da viga apresenta a largura efetiva em cada lado, as cotas indicam altura total, capa, nervura e altura instalada do stud. O detalhe do deck mostra também a largura da nervura, o diâmetro, a projeção e o cobrimento do pino e a vista longitudinal reproduz as estações até os apoios. Os desenhos são esquemáticos para fins de cálculo.

A [conferência com o exemplo 1A do CBCA](docs/AUDITORIA_CBCA.md) documenta os resultados e as diferenças de critério frente à NBR 8800:2024.
