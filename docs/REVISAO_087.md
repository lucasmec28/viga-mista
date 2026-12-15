# Viga Mista LRO 0.8.7

## Uso e reabertura

Preserve o arquivo original. Ao importar outro número de versão, um JSON sem versão ou com versão desconhecida, o programa recalcula as verificações e as resistências a partir das entradas compatíveis. Os documentos informados no fechamento podem servir de rascunho. Renove as confirmações do modelo, das seções críticas, da origem das flechas, das exceções e dos complementos aplicáveis. A confirmação é uma declaração do usuário, sem autenticação de autoria.

O divisor de flecha, o limite fixo e o vão de referência pertencem ao vínculo selecionado. Ao comparar uma biapoiada com um tramo engastado, confira o critério de serviço de cada alternativa. O arquivo exporta somente a alternativa ativa.

## Coerência da combinação

Considere a ABNT NBR 8800:2024 com Errata 1:2025. As relações de equilíbrio decorrem de dM/dx = V. Consulte [Engineering Statics, 8.5](https://engineeringstatics.org/VM_relations.html).

- **Operação.** Ao confirmar a carga uniforme da Tabela L.1 em um apoio misto, a hipótese vale para todo o tramo. Os valores assinados em M2 e no centro do trecho (MCL) são confrontados com o diagrama da mesma combinação. Confira também as contenções internas. O programa orienta a leitura pelo eixo esquerdo. Para outro carregamento, faça a análise de estabilidade aplicável ao diagrama real. Referências em 5.4.2.4 a e L.2.5.
- **Construção.** No método de 5.4.2.4 a, sem binários intermediários, cada metade do comprimento entre contenções exige um cortante máximo em módulo pelo menos igual a |ΔM| / (Lb/2). Com M em kN·m e Lb em metros, resulta V em kN. Trata-se de um limite inferior. Leia o maior cortante efetivo no modelo. Para descontinuidade por momento externo aplicado, demonstre o equilíbrio, os dois lados do salto e a validade da análise de estabilidade. Registre a combinação e a referência no fechamento. Uma força isolada não justifica salto do diagrama de momento. Referências em 5.4.3 e L.3.
- **Controle de operação.** Vão de 12 m, momentos negativos de −255 kN·m nos extremos e máximo de +85 kN·m a 6 m. O diagrama é M = 4 × 340 × u × (1 − u) − 255, com u = x/12. No trecho direito de 4,8 m, M2 = +71,4 kN·m e MCL = −37,4 kN·m. Uma leitura de −3,4 kN·m impede concluir a verificação.
- **Controle de construção.** Lb de 1,50 m, momentos de −280 kN·m nas extremidades e +200 kN·m no centro. Sem binário, o maior cortante em módulo deve chegar pelo menos a 480 / 0,75 = 640 kN. O exemplo não pode ser encerrado com 100 kN.

## Seção e materiais

A comparação de esbeltez usa as cotas decimais e as relações ao quadrado. A igualdade h/tw = 3,76 √(E/fy) pertence ao domínio plástico aplicável. Em λ = λr, a resistência ao cortante usa o ramo intermediário. Para o soldado de 429,80 mm com mesas de 150 × 9,40 mm, alma de 6 mm e fy de 427,2 MPa, λ = 68,5 e VRd = 482,480 kN. Referências em L.1.1.2, L.2.3.1.1 e 5.4.3.1.1.

Para costura, laço e armadura longitudinal dos apoios, o cálculo automático usa as classes CA-25, CA-50 e CA-60 e as resistências nominais de 250, 500 e 600 MPa. Verifique a classe no projeto e no certificado. Uma resistência fora da lista não é convertida automaticamente para outra classe. Confira a especificação e, se necessário, faça a verificação própria da solução. Referências em 4.6.3.3, L.1.3.4 a L.1.3.7, L.2.4 e ABNT NBR 6118, 8.3.1, com [Emenda 1 de 2026](https://site.abece.com.br/nbr-6118-tem-emenda-publicada-pela-abnt/).

## Serviço, pinos e memórias

No tramo contínuo, as tensões de serviço na região positiva usam a largura efetiva calculada com os zeros da combinação principal de ELU. Confira e referencie sua aplicabilidade à combinação de serviço, inclusive se usar comprimentos simplificados. Se a largura for inadequada, deixe a referência em branco e recalcule externamente o serviço com a seção correta. Mudar os zeros do ELU altera a flexão e a contagem de pinos. Consulte L.1.2 e L.2.2.2.

O cálculo local de L.4.3.1 usa o zero no mesmo lado do pico que a seção crítica. Se o zero geometricamente mais próximo estiver além do pico, o aplicativo destaca o intervalo na tela e na memória. Confira a transferência longitudinal e registre a verificação externa. A referência não libera uma reprovação. O JSON apresenta as posições e a contagem de cada trecho.

O resumo e as tabelas conservam as casas decimais das posições. Por exemplo, um pico em 6.200,40 mm ainda inclui à esquerda uma estação em 6.200,00 mm. Se o pico estiver exatamente em 6.200,00 mm, essa estação deixa de contar. No Word completo, a fração de Ma,Rd evita que o arredondamento para cima de um quociente inteiro crie um conector adicional. A simplificada registra a seção crítica governante do lote.

## Testes

Com Python 3.12 e as dependências de requirements.txt, execute na raiz do repositório.

```sh
python -m unittest discover -s tests -v
```

Os casos são sintéticos. A conferência do modelo, das combinações e dos detalhes construtivos permanece sob responsabilidade do projetista.
