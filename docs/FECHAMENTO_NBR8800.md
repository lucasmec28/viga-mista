# Viga Mista LRO 0.8.3 — escopo de fechamento

O cálculo segue a ABNT NBR 8800:2024 (Errata 1:2025), Anexo L, ELU normal. Viga I
prismática de alma cheia compacta, aço e concreto de densidade normal,
steel deck, pinos com cabeça soldados através da fôrma, flexão no eixo
forte e cortante vertical. O modo de fechamento não aprova interação
parcial. A norma admite interação parcial em hipóteses próprias; o modo
Estudo permanece disponível para diagnóstico e não fecha o projeto.

| Verificação | O que o aplicativo faz | O que o responsável confere |
|---|---|---|
| Modelo estrutural | Organiza os esforços por fase e combinação; permite registrar a origem. | Equilíbrio, cobertura de combinações, vínculos, restrições, escoras, desescora, cargas locais, origem dos resultantes e compatibilidade entre rigidez e modelo. |
| Concretagem | Verifica o perfil isolado nos trechos informados, incluindo cortante, flexão e comparação com flecha externa. Confere a coerência dos sinais de M2 e MCL com a envoltória informada e sinaliza discrepâncias entre obra e pré-cura. | Estabilidade, cargas e apoios de montagem, eventuais efeitos locais, ligação da fôrma e critérios de execução. |
| ELU positivo | Largura efetiva conforme o vínculo, plastificação no domínio, resistência ao cortante, resistência dos studs e interação por lado. | Seção, materiais, geometria, esforços concomitantes e combinações. Extremos globais não substituem o diagrama de cada combinação. |
| Pinos e seções críticas | Arranjo uniforme ou lista de posições; contagem por intervalo; espaçamentos; L.4.3.1 em seções declaradas com QRd constante. | Conferir o QRd para todos os pinos, a modulação de cada nervura, solda, a compatibilidade com a chapa e se há seções críticas adicionais. |
| ELU negativo | Perfil isolado ou seção fissurada com armadura efetiva; estabilidade e interação completa nas entradas admitidas. | Continuidade da armadura, resistência/rigidez das ligações, comprovação das contenções, fadiga quando aplicável e trechos negativos não modelados pelo cálculo de apoio. |
| ELS | Flecha por fases, diagramas externos ou valor externo auditável; tensões no aço da região positiva com interação completa; tensões em apoio negativo informado, incluindo armadura quando considerada. | Ações de serviço, posição da seção crítica, valores assinados e incrementais, fissuração, vibração e outras situações fora do domínio indicado. |
| Costura e borda | Costura d-d por trecho do caso principal e do lote no domínio indicado. Verifica afastamento do stud de borda, tração no laço e encaixe vertical quando aplicável. | Demais superfícies de cisalhamento, distribuição local com passo irregular, ancoragem e posição executiva do laço. |
| Laje e fôrma | Confere dimensões para a viga e registra documentação. | Dimensionamento da fôrma e laje (Anexo N), incluindo os critérios aplicáveis à montagem e à operação. |

## Como usar com o Robot

1. Registre o modelo/revisão, identifique o tramo e confirme as fases.
2. Informe a geometria real e, em caso de pinos deslocados ou ausentes, cole
   a lista completa de estações em milímetros. A lista substitui o arranjo
   uniforme. O número por estação é constante. A interação usa o menor QRd
   direcional e a solicitação do laço e da costura usa o maior QRd
   possível. Fora do domínio da distribuição uniforme, documente a
   transferência local e a costura, inclusive nos trechos sem pinos.
3. No ELU, informe os zeros e o pico positivo por combinação. O programa
   mantém L/8 do vão para a largura de vigas biapoiadas, inclusive se a
   região positiva for menor por inversão interna. Em tramos contínuos,
   usa a distância entre os zeros. Nenhuma envoltória substitui os
   diagramas de cada combinação.
4. Onde existirem cargas concentradas, informe cada seção crítica. O
   segundo CSV usa o mesmo identificador e abscissa do pico do CSV de ELU.
   Declare cobertura somente após conferir todos os casos aplicáveis.
5. Complete os esforços de construção, os momentos raros e a flecha.
   Documente os complementos externos em Resultados e Robot. O responsável
   deve confirmar o atendimento; editar entradas ou referências reabre a
   confirmação.
6. Exporte o Word e o JSON. Resultado parcial, área pendente ou referência
   externa jamais equivalem à validação automática do projeto.

## Referências

- ABNT NBR 8800:2024/Errata 1:2025, itens L.1.1, L.1.2, L.1.3,
  L.2.2–L.2.6, L.3, L.4 e Anexo N.
- ABNT NBR 6118, 8.3.5, para o Es de 210 GPa na falta de valor específico.
