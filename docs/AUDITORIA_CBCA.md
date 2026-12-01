# Conferência dos conectores e da viga mista biapoiada

Referência de projeto: ABNT NBR 8800:2024, Errata 1:2025. As referências ao Anexo L seguem a numeração corrigida. A comparação usa o Vol. 1, item 2.5, e o Vol. 2, capítulo 5, exemplo 1, parte A, de *Estruturas Mistas*, 2ª edição, CBCA, 2012. Os manuais foram elaborados a partir da edição de 2008.

## Reprodução do exemplo 1A

Viga interna de 7,50 m, seção A soldada de 300 mm, mesas de 140 × 9,5 mm e alma de 4,75 mm. Aço com fy de 350 MPa, laje de 140 mm com nervura de 75 mm, concreto de 20 MPa com Ec de 21.290 MPa e pinos de 19 mm com fu de 415 MPa. Um pino em posição favorável por nervura ocupada. No ensaio numérico, a distribuição uniforme equivalente reproduz 11 conectores por trecho. As coordenadas desse ensaio não são um plano de instalação sobre o deck de passo 274 mm do manual.

| Grandeza | CBCA | Verificador |
| --- | ---: | ---: |
| Largura efetiva total | 1.875 mm | 1.875 mm |
| QRd do pino | 70,7 kN | 70,60 kN |
| Pinos entre apoio e seção de momento máximo | 11 por lado | 11 por lado |
| MRd positivo | 284,91 kN·m | 284,78 kN·m |
| Inércia efetiva de curta duração | 22.697 cm⁴ | 22.679 cm⁴ |
| Inércia efetiva de longa duração | 17.387 cm⁴ | 17.373 cm⁴ |
| Tensão na mesa inferior, combinação rara | 304 MPa | 304,18 MPa |
| VRd do perfil | 254,8 kN | 272,05 kN |
| Grau mínimo de interação para o caso | 48% | 37,96% |

O ensaio usa a área circular do fuste e conserva a precisão intermediária. A diferença relativa em MRd é de 0,05%. A força de compressão do concreto é limitada pela resistência dos conectores do trecho crítico.

**Cortante vertical.** O exemplo do manual usa 281 mm de altura de alma na área resistente. Em 5.4.3.1.1–2 da edição vigente, a área é d × tw = 300 × 4,75 mm². A esbeltez usa a altura livre de 281 mm. Com kv = 5,34 e o perfil no ramo plástico ao cisalhamento, a resistência resulta em 272,05 kN. A laje não participa desse valor (L.3.1).

**Interação parcial.** Para o exemplo, MSd = 270,26 kN·m, construção não escorada, mesas iguais e grau instalado de aproximadamente 61,09%. O item L.2.3.1.1.2 considera o tipo de construção e a razão MSd/MRd. O valor mínimo muda com o caso analisado.

**Borda da laje.** A versão 0.1.0 permitia selecionar a costura de viga interna quando uma faixa positiva de concreto se estendia da viga até uma borda livre. A versão 0.2.0 restringe o cálculo d-d ao caso interno e indica o detalhamento adicional do item L.1.3.7 na borda. Para um pino de 19 mm, conferir 114 mm entre o eixo do pino mais próximo e a extremidade da laje. Abaixo de 300 mm, verificar a armadura em laço e sua ancoragem.

## Alcance

O caso confere a flexão positiva de uma viga de alma compacta, a contagem por trecho, o pino individual, o cisalhamento do perfil, a rigidez e a tensão inferior de serviço. As condições de escoramento, as situações de montagem, a própria laje, a vibração, o controle de fissuras e a armadura de borda exigem verificações de projeto. O relatório registra as verificações executadas e os itens complementares.

[CBCA, volume 1](https://www.jodi.com.br/wp-content/uploads/2021/01/Manual-CBCA-Estruturas-mistas-Vol.-1.pdf) · [CBCA, volume 2](https://www.jodi.com.br/wp-content/uploads/2021/01/Manual-CBCA-Estruturas-mistas-Vol.-2.pdf)
