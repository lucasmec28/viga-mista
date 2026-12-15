# Viga Mista 0.8.5

## Casos e combinações

**A01 a A03.** O vínculo ativo determina os esforços finais, os desenhos e as verificações. Ao retornar ao vínculo anterior, recupere os dados da sessão e confira os valores. O rascunho de uma alternativa não vale como confirmação técnica. Exporte cada alternativa em um JSON separado. O programa normaliza tabulações nos campos de uma linha e aceita quebras CR, CRLF e LF nos lotes. Um erro de seção intermediária não elimina as verificações válidas do caso principal.

**A06.** Para duas seções na mesma combinação e sem binários no intervalo, a área do diagrama de cortante fornece a diferença entre os momentos. O maior módulo de V deve alcançar pelo menos o valor absoluto de ΔM/Δx. O controle usa as abscissas em mm, converte a distância em m e desconta tolerância de leitura. O quociente não substitui a solicitação do modelo. Por exemplo, 180 kN·m a 0,50 m de um apoio de momento nulo exige no mínimo 360 kN. Um salto de momento imposto exige comprovação da causa e do equilíbrio. Os lotes de interação podem representar outras combinações. Confira seus cortantes e apoios separadamente.

## Deformações e rigidez

**A04 e A05.** Na construção com esforços relevantes no aço, declare a parcela de serviço que permanece no perfil e informe o incremento da desescora na etapa correspondente. Não copie diretamente o momento de ELU no ELS. Se as parcelas de serviço forem nulas e houver indicação de ações de obra, explique a condição nos registros de fechamento.

Para a flecha incremental, a opção de efeito lento integral exige uma carga sustentada anterior na seção mista cuja resposta imediata já ocorreu na etapa de referência. A contribuição é a diferença entre a flecha de longa duração e a imediata para os mesmos momentos. Não repita a carga nas parcelas novas. Um trecho negativo em CSV pode representar flexão negativa ou descarga. Confira a seção ativa e a fissuração em cada etapa. Consulte a ABNT NBR 8800:2024, B.3, Figura B.1, L.1.2 e L.2.3.2.

## Conectores, laje e borda

**A07 a A11.** Verifique o encaixe geométrico do fuste antes das folgas de execução. Um pino sozinho também precisa caber na mesa. Para Ø19, confronte o aço especificado com o Anexo A.5. O valor de ruptura abaixo de 420 MPa impede o fechamento. A recomendação de espessura superior a 7,62 mm para o pino de 3/4 de polegada soldado pelo deck vem do [boletim HARD BT-10-50001, revisão 02, p. 3](https://hard.com.br/wp-content/uploads/2022/06/BT-10-50001-STUD-WELDING-V2.pdf). A exceção normativa para o pino sobre a alma não comprova a qualificação da solda.

Para concreto normal de 20 a 50 MPa com pelo menos 28 dias, a opção de estimativa usa Ec = 0,85 × αe × 5.600 × √fck em MPa, conforme 4.6.3.1. Um valor fornecido pelo projeto permanece ao trocar o fck e exige referência atualizada no fechamento.

Em uma borda com balanço de 310 mm e viga vizinha a 1.200 mm no lado oposto, a faixa tributária é 0,91 m. Marcar a exclusão da colaboração do balanço mantém essa faixa. A opção Sem laje significa que o concreto termina no eixo da viga. Com um stud sobre a alma, a distância seria zero. Observe L.1.3.7 e a Figura L.3.

## Estabilidade

**A12 a A14.** Na entrada de resistência de projeto do aço, o app compara a seção I duplamente simétrica aos limites locais de mesa e alma aplicáveis, conforme Anexo D. Perfis assimétricos e casos fora do domínio exigem a verificação detalhada de projeto. A estabilidade lateral e as condições de montagem precisam constar da análise do trecho.

A simplificação para distorção exige os pressupostos da NBR 8800, L.2.5.5 e L.2.5.7. Para carga uniforme no tramo contínuo, os dois momentos extremos e o pico positivo determinam a parábola. O aplicativo confere as posições dos zeros e do pico, calcula Ψ e interpola a Tabela L.1. O valor manual antigo serve para comparação. Para outros diagramas, use Mcr de análise com distorção. Nos trechos de aço sob carga superior, C2 igual a zero no diagrama geral exige justificativa de análise. Consulte o [NCCI SN003b, equação 2 e Tabela 3.2](https://steelconstruction.info/upload/Wiki-Files/0/0f/SN003b.pdf).

## Reprodução

Use o ambiente indicado em requirements.txt e execute a suíte na raiz do repositório.

```sh
python -m unittest discover -s tests -v
```

Os testes de fechamento usam informações sintéticas. Um resultado favorável na suíte não certifica a análise de uma obra específica.
