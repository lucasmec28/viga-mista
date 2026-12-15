# Viga Mista 0.8.4 | Casos de verificação

Os exemplos abaixo usam dados sintéticos de regressão. Para reavaliar uma viga existente, abra o arquivo de origem e confira o vínculo, o diagrama da combinação, os travamentos e os limites de serviço do projeto. As hipóteses aplicáveis estão no [escopo de fechamento](FECHAMENTO_NBR8800.md).

## Estabilidade após a cura

No caso A01, um W 410 × 38,8 com aço de 345 MPa tem vão de 10 m, mesa superior contida continuamente e contenções efetivas da inferior em 0, 0,50, 9,50 e 10 m. Para o diagrama de teste, com x em metros, M(x) = −200 + 120x − 12x² em kN·m. Os zeros ficam em 2,113 e 7,887 m. O perfil isolado é verificado nas regiões negativas.

| Trecho | Lb | M1 | M2 | MCL | Cb | MRd | Utilização |
|---|---:|---:|---:|---:|---:|---:|---:|
| Apoio esquerdo | 0,50 m | −200 | −143 | −170,75 | 1,196 | 231,09 | 0,87 |
| Entre as contenções | 9,00 m | −143 | −143 | 100 | 3,266 | 105,12 | **1,36** |
| Apoio direito | 0,50 m | −200 | −143 | −170,75 | 1,196 | 231,09 | 0,87 |

O caso reprova no trecho interno. A viga tem uma única região positiva. Os zeros delimitam as regiões do diagrama, e as contenções físicas delimitam os comprimentos de flambagem lateral com torção. A verificação automática usa a ABNT NBR 8800:2024 com Errata 1:2025, 5.4.2.4 a, D.2.1 e L.1.1.2 d, nas hipóteses indicadas na tela. Os trechos fora desse modelo exigem comprovação externa. Ao mudar Lb ou o vão, o formulário descarta as ordenadas dos apoios referentes às posições anteriores.

## Demais correções

| Caso | Ensaio e resultado esperado |
|---|---|
| A02 | Pino Ø19 mm, fundo de 160 mm, topo de 100 mm e desvio de 50 mm. A folga no fundo é de 20,5 mm e a interferência no topo é de 9,5 mm. O desvio máximo geométrico é de 40,5 mm para esse topo. A folga de execução ainda precisa ser conferida. Aberturas incompatíveis com o passo também são sinalizadas. |
| A03 | Abrir o JSON, revogar as confirmações, mudar de 120 para 121 kN·m e voltar. O fechamento continua pendente e a referência editada permanece como rascunho. |
| A04 | Para 8 m de vão e flecha de 18,15 mm, alternar de 15 mm para L/350 e voltar. O limite fixo continua em 15 mm e o resultado local continua reprovado. A importação de limites fixos anteriores pede nova conferência. |
| A05 | Reabrir um caso biapoiado com flecha por momentos e escolher engastada. A edição permanece disponível, com orientação para adotar uma fonte compatível. |
| A06 | A referência da análise externa de momento negativo interno em ELU aparece nos três níveis do Word e nos dois do PDF, separada das verificações de serviço. |
| A07 | Duas seções em x = 1.625 mm na mesma região da combinação são recusadas, mesmo quando coincidem com o pico. Combinações diferentes podem usar a mesma coordenada. |
| A08 | O número de pinos em seções com força concentrada usa aritmética racional sobre os momentos decimais, conforme a expressão de L.4.3.1. Os exemplos manual e CSV exigem 4 e 12 pinos. Acréscimos reais sobre o valor inteiro continuam exigindo o pino seguinte. |
| A09 | Se 500 kN superam a resistência ao cortante de 338,35 kN na construção, a fase final incompleta conserva a reprovação e os valores calculados no JSON. As pendências ficam discriminadas. |

## Conferências que dependem do projeto

| Caso | Conduta |
|---|---|
| R01 | Confirmar a modulação pelo desenho de montagem. No exemplo SD-75/795, três passos internos de 268 mm não coincidem com a largura útil de 795 mm. A lista de teste por painel resulta em 13 e 11 pinos, com interação mínima de 92,98%. Esse exemplo não fixa o passo da emenda do fabricante. |
| R02 | Comparar as inércias do CSV com as referências em cm⁴ de cada fase. Uma diferença superior a 1% nos trechos comparáveis pede revisão e justificativa. Uma desproporção de pelo menos 1.000 vezes deixa o cálculo de flecha pendente. Essas tolerâncias são controles de entrada do aplicativo. A conversão de mm⁴ para cm⁴ é feita dividindo por 10.000. |
| R03 | Para a flecha total, conferir a presença dos incrementos de pré-cura quando já informados nas tensões. No exemplo com 27, 28 e 11 kN·m, a parcela omitida corresponde a 39,28 mm. A opção incremental exige identificar a etapa de referência. |
| R04 | No W 610 × 82,0 do teste, o modelo mantém MRd de 1.007,83 kN·m. A conferência geométrica por Zx, aplicável com linha neutra plástica na parte plana da alma, dá 1.015,78 kN·m. O app avisa se a diferença alcança a margem até a solicitação. A comparação não aumenta a resistência adotada. |
| R05 | Conferir eixo forte, sentido e ponto de aplicação das cargas. O modo de carga superior exige altura positiva em relação ao centro de cisalhamento. Para o W 410 × 38,8 do teste, a face superior fica a 199,5 mm. Diagramas simples com carga descendente e momentos nulos nas extremidades são incompatíveis com momento negativo. |

## Como repetir os testes

Com as dependências de `requirements.txt` instaladas, execute a partir da pasta do aplicativo.

```bash
python -m unittest discover -s tests -p 'test_*_084.py' -v
python -m unittest discover -s tests -v
```

Os testes de interface usam o Streamlit AppTest. As referências e confirmações simuladas não têm validade de projeto. Ver também o [catálogo do deck, p. 10](https://api.aecweb.com.br/cls/catalogos/20206/34402/Folder-Steel-Deck-V3.pdf#page=10), a [tabela Gerdau, p. 30](https://gsn.gerdau.com/sites/gsn_gerdau/files/downloadable_files/Tabela%20V%C3%A3os%20e%20Cargas.pdf#page=30) e o [NCCI SN003b, figura 2.1 e tabela 3.2](https://steelconstruction.info/upload/Wiki-Files/0/0f/SN003b.pdf).
