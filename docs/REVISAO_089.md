# Revisão 0.8.9

A versão publicada a partir da 0.8.7 incorpora também a [revisão 0.8.8](REVISAO_088.md). Reabra e recalcule os casos anteriores. As referências antigas entram como rascunhos e os resultados armazenados são descartados.

## Combinações adicionais

Na guia Esforços e fases, baixe o cabeçalho do lote e preencha uma linha para cada região positiva. As posições são em mm desde o eixo do apoio esquerdo. Use os esforços da seção composta na mesma combinação. Exemplo didático de duas combinações em um vão de 6.500 mm

```csv
combinacao;zero_esq_mm;pico_mm;zero_dir_mm;msd_kNm;vsd_kN
C1;0;3250;6500;120;90
C2;0;900;6500;350;395
```

A última coluna contém o maior cortante em módulo no vão inteiro. Repita o mesmo valor para as regiões da mesma combinação. Linhas antigas de cinco colunas permitem conferir a interação e a flexão. Para concluir o lote, acrescente a coluna e os cortantes do modelo.

O programa compara a resistência da alma com os máximos fornecidos e confere a variação de momento por comprimento entre zeros, picos e seções críticas válidas. A relação dM/dx = V fornece um limite inferior na ausência de salto de momento. O trecho de C2 entre 0 e 900 mm exige pelo menos 388,89 kN. Para o W 310 × 38,7 com fy de 345 MPa, o programa calcula VRd de 338,35 kN e reprova inclusive com o CSV anterior. Um cortante acima desse limite inferior ainda precisa refletir o diagrama real.

Quando houver um binário externo no interior da região, acrescente a sétima coluna `binario`, preenchida com `sim` nas regiões afetadas e `não` nas demais. A comparação com o cortante informado continua ativa. A demonstração do equilíbrio nos trechos com salto fica a cargo do responsável, que deve registrar a referência e confirmar a hipótese. Uma força concentrada isolada não caracteriza esse salto.

Os resultados aparecem na tabela do lote e no JSON. O índice global e as memórias incluem a combinação de maior solicitação ao corte. Confira em separado as regiões negativas, os apoios e os estados de serviço. O fechamento continua condicionado às demais verificações. Mesmo se faltar o certificado do pino, a reprovação conhecida do cortante permanece em tela e no JSON parcial.

## Apoios e estabilidade

Nos trechos de 5.4.2.4 a, confira se os cortantes médios sucessivos são compatíveis com o sentido declarado das forças. Na hipótese de forças descendentes sem binário, eles não podem aumentar da esquerda para a direita. Ordens incompatíveis exigem revisão da combinação e das seções lidas. Eventual salto de momento requer demonstração do equilíbrio e da aplicabilidade do método.

Para o método de 5.4.2.3 a com diagrama uniforme confirmado pela Tabela L.1, o cálculo usa os momentos nos quartos do trecho destravado e o máximo em módulo. Prevalece o menor Cb entre o valor informado e o obtido do diagrama. Sem a parábola confirmada, documente a origem do fator manual acima de 1. Em caso de geometria ou carregamento fora das hipóteses, use o método de estabilidade aplicável.

## Laje, serviço e memórias

- O trapézio confere a relação entre fundo, meia altura, topo e passo. No cadastro do Polydeck 59S, 58 mm no fundo e 126 mm no topo implicam 92 mm em hF/2. Use a opção de seção especial para paredes não retas e documente o detalhe.
- Flecha manual, momentos e diagramas ficam separados por parcela e vínculo durante a sessão. Confira os limites de cada parcela. O JSON salva o método ativo. A fonte de uma flecha recuperada precisa ser reconfirmada quando a assinatura mudar.
- Os quadros do Word e do PDF preservam os decimais informados de fck, Ec e fu. A verificação e o Estudo aplicam a mesma tolerância numérica na flexão. A contagem inteira de conectores continua estrita.

## Referências de leitura

- ABNT NBR 8800:2024, versão corrigida 2025, 5.4.2.3, 5.4.2.4, 5.4.3, Anexo B, Anexo D e Anexo L, em especial Tabela L.1, L.3, L.4 e Figuras L.11 e L.13.
- [Engineering Statics, seção 8.5](https://engineeringstatics.org/pdf/statics.pdf#page=299) para a relação entre carregamento, cortante e momento.
- [Catálogo Polydeck 59S, p. 2](https://api.aecweb.com.br/cls/catalogos/166/22957/polydeck-59s.pdf#page=2) para o corte da fôrma.

Os testes usam exemplos sintéticos de software. A análise estrutural global, os vínculos, as combinações, os documentos de materiais e o detalhamento pertencem ao projeto.

## Conferência adicional antes da liberação

- O programa confere ambos os extremos de um comprimento destravado que avança até a outra região negativa no método de cargas a meia altura ou superiores. Quando indeterminada, a ordenada no outro extremo deve ser lida no modelo. Se os quartos de Lb coincidirem com os zeros e o centro com o pico, esses dados podem determinar Cb. Confira no modelo a hipótese de um único pico, a posição das contenções, o sentido das cargas e a ausência de saltos não documentados.
- Em seção paralela de paredes retas, a largura média deve caber entre o fundo e o topo admitido pelo passo. A geometria de referência do Polydeck 59S também alimenta a conferência de folgas na meia altura.
- A alteração do caso invalida o aceite de momentos positivos raros nulos. Ao solicitar costura, confira a faixa de massa específica mesmo que a distribuição de conectores exija verificação externa.
- A saída parcial conserva, quando calculáveis, as reprovações de apoios de aço isolado mesmo sem fu do conector. A memória numérica mostra as cotas das estações sem reduzir o número de casas significativas.
- Em ELS, a envoltória de tensões é externa. Para cada seção, combine as parcelas por fase. Compare as tensões das duas mesas ao longo do vão antes de selecionar as seções críticas. A verificação de uma seção isolada não identifica o máximo da viga. Em incrementos negativos, confira o sinal acumulado e a inércia fissurada. O app sinaliza também inércias acima da referência positiva em mais de 1% e exige justificativa para fechar o caso. A triagem não substitui a conferência da inércia negativa. Refine o CSV de serviço até a estabilização do deslocamento.
- Para MRd de projeto, identifique o método externo, sua aplicabilidade e o detalhe das contenções. Para mesas desiguais, confira o domínio da Tabela D.1 e D.2.8 i do Anexo D antes de adotar o método.
