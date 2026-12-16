# Viga Mista 0.8.12

## Conferência de um caso anterior

Ao reabrir um arquivo da 0.8.11 ou anterior, confira os dados com o modelo de origem. As confirmações precisam ser refeitas. Valores que já haviam desaparecido antes do salvamento não podem ser reconstruídos automaticamente. Confira em especial a frequência dos pinos, a largura da nervura, a espessura da chapa, a armadura de costura e as seções com cargas concentradas.

## Momento nulo e contagem de conectores

A soma das resistências dos conectores usa a seção de máximo positivo e a seção adjacente de momento nulo de cada lado. Ver ABNT NBR 8800:2024, Anexo L, p. 205 e L.4.3. Cadastre cada região positiva da combinação em uma linha. A introdução de um zero interno como seção crítica impede o fechamento. Confira a precisão das ordenadas no Robot antes de dividir as regiões.

Por exemplo, para o diagrama de momentos em kN·m de 0, 75, 0, 150 e 0 nas abscissas de 0, 750, 1.500, 3.250 e 6.500 mm, informe as duas regiões no lote.

```csv
combinacao;zero_esq_mm;pico_mm;zero_dir_mm;msd_kNm;vsd_kN
L1;0;750;1500;75;100
L1;1500;3250;6500;150;100
```

Com um pino a cada 100 mm e primeiro eixo a 100 mm, a contagem entre 1.500 e 3.250 mm é de 17. Para um projeto que requeira 21 pinos nesse trecho, a interação completa reprova. Confira também o pico menor.

## Equilíbrio e dados parciais

Na viga biapoiada sem inversão, um momento máximo nulo em todo o vão é incompatível com cortante interno diferente de zero na mesma combinação. Confira o sinal, os extremos e a unidade no modelo. Referência para dM/dx = V em [Engineering Statics, seção 8.5](https://engineeringstatics.org/VM_relations.html).

Erros em linhas do CSV de ELU impedem o fechamento. As outras entradas legíveis continuam em análise. Quando há regiões sobrepostas, a combinação ambígua fica fora do cálculo até revisão. Se houver aspas mal fechadas, o leitor preserva as linhas válidas anteriores ao erro. Um lote incompleto deve ser corrigido por inteiro.

## Serviço, laje e rastreabilidade

Confira a parcela de aço anterior à cura no vão e nos apoios separadamente. Não transporte extremos globais de outra combinação para a seção. Registre a origem de esforços residuais e a sequência de escoramento e desescora.

Na lista de estações, confira a posição transversal de cada pino. Para nervuras perpendiculares com a mesma abertura conhecida a meia altura, cole os pares de abscissa longitudinal e módulo do desvio em milímetros, por exemplo `152,5:0 457,5:10 762,5:4`. Em outras geometrias, confira os detalhes separadamente. O menor QRd governa a interação. O maior importa para a demanda na armadura. Confira a distância física até a borda mesmo quando a largura colaborante for limitada por outra condição.

A memória identifica a revisão do JSON com SHA-256 e registra as posições manuais. Preserve o arquivo original junto com a memória. A contagem da interação completa usa os valores de cálculo de Fhd e QRd antes de arredondar a apresentação.
