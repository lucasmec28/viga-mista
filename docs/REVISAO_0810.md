# Viga Mista 0.8.10

Esta revisão acumula as alterações das versões [0.8.8](REVISAO_088.md) e [0.8.9](REVISAO_089.md). Reimporte o JSON, confira os campos e refaça os aceites do responsável. Uma verificação antiga pode mudar de situação. As aprovações anteriores e os resultados salvos não substituem o recálculo.

## Cortante após a cura

O app preserva o maior |VSd| do vão informado no modelo. No caso principal e nas combinações do lote, verifica também o limite imposto pelo diagrama. Entre duas seções sem salto de momento, o módulo da diferença dos momentos dividido pela distância é um limite inferior do máximo do cortante. A verificação usa os valores nominais, antes do arredondamento para exibição. A tolerância de leitura de M, V e x é usada no aviso de compatibilidade do diagrama.

Exemplo com W 310 × 38,7 e fy de 345 MPa. Para M de 110 e 160 kN·m a 2.375 e 2.500 mm do apoio, o trecho de 0,125 m requer pelo menos 400 kN. O programa compara também esse valor com VRd de 338,35 kN e mostra utilização de 1,18. Informar apenas 89 kN exige rever o diagrama. Confira a combinação, as unidades, a posição dos pontos e ambos os apoios. Não substitua automaticamente o cortante do modelo pela secante.

Um momento aplicado pode produzir salto no diagrama. Nesse caso identifique a seção, confira as duas faces do salto e documente o equilíbrio. Permanece a comparação de |VSd| com VRd. A hipótese de carregamento uniforme da Tabela L.1 não admite esse salto. Uma força pontual isolada altera V e mantém M contínuo.

## Envoltória opcional de tensões positivas

Em **Esforços e fases**, marque **Inserir momentos de serviço por fase**. Para verificar mais de uma seção abra **Calcular a envoltória de tensões por combinação**. Cole uma linha por estação de cada combinação rara, em mm e kN·m, mesmo se a unidade escolhida para a tela for outra.

```csv
combinacao;x_mm;pre_kNm;curta_kNm;longa_kNm
R1;0;0;0;0
R1;1500;17,8125;0;15
R1;3000;14,25;0;30
R1;3500;8,3125;0;15
R1;4000;0;0;0
```

Use apenas interação completa, seção constante por fase e parcelas positivas ou nulas com zeros nos limites da região positiva do caso. Divida o diagrama a cada força pontual, apoio provisório ou mudança de carga de qualquer fase. Indique início, meio e fim do primeiro trecho e acrescente meio e fim a cada trecho seguinte. O exemplo tem uma mudança em 3.000 mm. Em cada trecho a carga distribuída de cada fase deve ser uniforme ou nula. Três pontos, sozinhos, não comprovam o carregamento.

Em cada mesa, a rotina avalia a tensão nos extremos e no vértice interno da parábola da tensão, usando simultaneamente as parcelas da mesma seção e combinação. Com I soldado de 150 mm, mesas de 100 × 7 mm, alma de 5 mm, laje total de 140 mm sobre fôrma de 50 mm, largura efetiva de 1.000 mm, Ec de 28.000 MPa e fy de 250 MPa, o exemplo alcança 254,999 MPa na mesa inferior a 2.424,316 mm do apoio. A seção do maior momento total, a 3.000 mm, não governa a tensão.

O campo manual vale para a seção fornecida. Verifique externamente a cobertura das combinações, a largura efetiva e as situações fora das hipóteses do CSV, inclusive flexão negativa, inversões de sinal, saltos de momento e cargas variáveis ao longo de um trecho.

## Flecha e seção fissurada

O CSV de flechas usa outro formato. Para a flecha total, o app soma os momentos de aço, curta e longa duração numa malha comum. Localiza os trechos negativos da combinação de serviço e compara a inércia após a cura com a seção de referência do apoio. Em apoio misto, considera o aço e a armadura longitudinal efetiva informada, com sua cota. No método de aço isolado, a referência é a do perfil. Confira a validade física dessa hipótese no modelo.

Transcreva I− em cm⁴ com seis casas decimais, sem separador de milhar, e divida o diagrama nas mudanças de rigidez. A tolerância de transcrição de meia unidade na sexta casa é uma escolha do programa. Divergências de uma referência única impedem fechar pelo CSV. A rotina não altera o arquivo de origem. Para seção variável que o modelo simplificado não representa, informe a flecha de uma análise externa compatível.

Trechos internos isolados, apoios sem uma referência única e parcelas incrementais sem o estado inicial podem exigir uma conferência externa documentada. Um incremento negativo pode corresponder a um descarregamento. Verifique o sinal total. A integração de flecha usa M linear por trecho. Inclua mudanças de carga e refine a discretização até estabilizar a flecha, sobretudo sob cargas distribuídas.

## Referências

- ABNT NBR 8800:2024, Errata 1:2025, itens 5.4.3 e L.3 para o cortante e Tabela L.1 para o diagrama uniforme.
- Anexo L, páginas impressas 195 e 196, títulos L.5.2.1 a L.5.2.3 e remissões L.1.2.1 a L.1.2.3, para homogeneização, inércia efetiva e tensões. Página 208, L.6.3.2 b, referida como L.2.3.2 b, para construção não escorada.
- [Engineering Statics, seção 8.5](https://engineeringstatics.org/VM_relations.html), relações diferenciais e integrais entre carga, cortante e momento. A interpolação e a procura de extremos são procedimentos computacionais.

Os exemplos são controles de software. O responsável precisa validar o modelo, os detalhes, as combinações e a aplicabilidade dos critérios ao projeto.

## Controles complementares da revisão

- Na concretagem, compare também o cortante mínimo deduzido dos diagramas aceitos. As secantes com binário documentado têm tratamento próprio. O esforço informado continua sujeito à resistência da alma. A triagem de equilíbrio usa resolução de momento em kN·m independente da unidade de exibição.
- Na flexão com cargas na meia altura, um pico ou uma seção lida em um dos quartos de Lb limita Cb mesmo que faltem outras leituras. Se o fator digitado superar esse teto, o programa usa 1,00 apenas para diagnóstico e exige correção. O teto isolado não é uma recomendação de Cb. Em trechos de aço que entram na região positiva após a cura, documente a estabilidade do comprimento completo e a atuação da laje. Ver 5.4.2.3 a, L.1.1.2 d e Anexo D.
- Na flambagem lateral com torção e na distorção, comparam-se as potências da esbeltez com os limites antes de extrair a raiz. Mantêm-se as igualdades de 0,4, 1,4 e 1,5 nas respectivas curvas e de tf/tw = 3,5. Ver D.2.1, L.2.5.2 e L.2.5.7.
- Os espaçamentos máximos também são aplicados na direção transversal, por interpretação conservadora de L.4.3.3. Adote no máximo oito vezes a altura total da laje, com teto adicional de 915 mm para nervuras perpendiculares. A posição medida do fuste deve ser possível nos dois lados da nervura antes de escolher Rp. Para Ø19 e folgas de 50 mm dos dois lados, a abertura mínima em hF/2 é 119 mm. Ver L.4.2.1.3.
- A referência de I− é obrigatória quando identificável e os sinais são compatíveis. Quando o momento total e a soma pós-cura têm sinais opostos, confirme a história de fissuração e a rigidez efetivamente usada por fase. O app pede justificativa específica para essas regiões e para tabelas com todas as ordenadas nulas.
- A ficha do [conector HARD](https://hard.com.br/pino-conector-stud-welding/) indica 450 MPa. Verifique o lote, a especificação aplicável e a compatibilidade com A.5.2 antes de adotar esse valor. Registre a referência do certificado no fechamento.
- Para importar JSONs antigos, preserve a identificação dos campos físicos e a conversão de força. O app recusa arquivos incompletos ou incompatíveis para evitar misturar entradas antigas e valores do exemplo. A exibição da flecha perto do limite e a soma das parcelas da faixa tributária preservam a precisão necessária à conferência.
