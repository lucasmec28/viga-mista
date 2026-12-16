# Revisão 0.8.32

## Interação com dados parciais

Quando o cortante final ainda está em branco, os critérios independentes dele continuam visíveis. O JSON parcial registra a contagem por trecho. Para interação completa, se a posição do pico e os limites já são conhecidos, a força de interação também pode ser verificada antes de preencher o momento solicitante. Campos em branco continuam pendentes. Nenhum deles assume o valor zero.

Na viga padrão de 6,50 m com momentos negativos nos apoios de 100 kN·m em módulo, adote zeros a 1,00 e 5,50 m e 120 kN·m positivos a 3,25 m. Com 1.229,46 kN a transferir e 76,55 kN por pino, a interação completa requer 17 pinos em cada trecho. Há 8 à esquerda e 7 à direita. A reprovação de ambos os trechos aparece com o cortante em branco e continua visível com 160 kN.

## Cb nos apoios de aço isolado

Se o Cb informado exceder o teto compatível com os esforços, o programa indica a pendência e mostra a resistência com Cb unitário como referência. Quando a demanda supera até a resistência limite, a reprovação permanece. O teto serve para verificar a consistência dos dados. Calcule o Cb pelo diagrama efetivo do trecho ou escolha explicitamente o valor conservador aplicável.

Considere a seção soldada I de altura 400 mm, mesas 200 × 14 mm e alma de 8 mm, aço com fy de 345 MPa e comprimento destravado de 8 m. Para o diagrama simétrico M = −207 + 72x − x² em kN·m, com x em metros a partir do apoio mais próximo, os momentos nos quartos do vão são −67, 65 e −67 kN·m.

| Cb informado | Resultado do critério de flexão do apoio a 207 kN·m |
| --- | --- |
| 1,00 escolhido | Reprovado com 161,11 kN·m |
| 2,1937 pelo diagrama | Atende com 280,24 kN·m |
| 4,90 acima do teto de 2,2393 | Pendente de correção do Cb |

O resultado de um critério isolado não aprova a viga. Os casos automatizados estão em [test_parciais_0832.py](../tests/test_parciais_0832.py).
