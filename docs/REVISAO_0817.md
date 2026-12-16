# Revisão 0.8.17

## Pinos sobre a malha nominal

A verificação das aberturas do deck considera os desvios individuais também quando as posições dos pinos coincidem com a malha nominal. A posição do fuste pode diferir do centro da nervura. Ao usar a lista com desvios em módulo, confira o sentido de cada um no desenho da fôrma e das fixações.

Considere uma seção hipotética informada por cotas, com fundo de 145 mm, topo de 185 mm e passo de 210 mm. A lista a seguir ilustra um conflito de montagem.

```text
105:0 315:38 525:0
```

O centro da segunda abertura estaria em 277 ou 353 mm. Qualquer escolha deixa apenas 172 mm entre dois centros adjacentes. A sobreposição de 13 mm impede prosseguir com esse detalhamento. Reveja o corte real do deck, os eixos da montagem e as posições dos conectores. O campo de posições permanece disponível para edição. Cotas de ensaio não representam uma ficha de fabricante.

A existência de uma sequência de centros sem sobreposição não atesta a posição real das nervuras. Registre a referência de montagem e confira as distâncias em todas as emendas. Ao reabrir um caso anterior, confronte os dados com o original e refaça as confirmações.

## Cb na construção

Para o método de cargas a meia altura ou momentos de extremidade, com mesas iguais, informe o máximo de momento de cada sinal na combinação e no trecho considerados. Confirme o comprimento destravado e o cortante máximo do modelo de obra. A origem do fator favorável continua obrigatória. Consulte a ABNT NBR 8800:2024, 5.4.2.3 a, e [Engineering Statics, seção 8.5](https://engineeringstatics.org/VM_relations.html).

O controle adicional usa o equilíbrio sem binários intermediários. Considere um pico absoluto em p. Para cada um dos três quartos xi, o módulo do momento dividido pelo pico é pelo menos o maior entre zero e 1 − |V|max × |xi − p| / MSd, com comprimentos em metros. A verificação busca a menor soma desses limites com pesos 3, 4 e 3, cobrindo todas as posições do pico. Substituir essa soma no denominador da expressão de Cb fornece um teto. É uma verificação de consistência dos dados e não um valor recomendado para projeto.

Por exemplo, em Lb de 8 m, com MSd de 135 kN·m e cortante máximo de 6 kN, o teto é 1,165803. Informar Cb de 1,50 gera uma pendência. No perfil soldado do ensaio de 400 × 180 mm, alma de 8 mm, mesas de 12 mm e fy de 345 MPa, mesmo o teto conduz a resistência de apenas 118,06 kN·m. O resultado da construção reprova para essa hipótese. Para o diagrama parabólico do teste, o Cb calculado pelos quartos é 1,010782 e a resistência é 102,36 kN·m.

Um binário intermediário pode produzir um salto no diagrama. Nesse caso, o fechamento exige confirmação específica e referência do equilíbrio e do método. Uma força pontual isolada não explica um salto de momento. O teste não se aplica ao coeficiente C1 de cargas superiores nem ao método da mesa tracionada.

## Flecha de concretagem

Desativar somente a verificação de flecha da concretagem e reativá-la na mesma sessão restaura o deslocamento e o limite como rascunho. Confira novamente a origem. A importação de outro projeto ou a desativação da obra inteira descarta esse rascunho.
