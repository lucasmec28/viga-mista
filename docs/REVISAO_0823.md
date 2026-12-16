# Revisão 0.8.23

## Flexão positiva da seção soldada assimétrica

O aplicativo calcula a área do perfil soldado a partir das três chapas com as cotas decimais de entrada. A comparação com o fim da alma usa as forças de cálculo antes do arredondamento da apresentação. O perfil laminado mantém a área de catálogo.

No ensaio com d de 285,4 mm, mesa inferior de 305,86 × 20 mm, mesa superior de 180 × 15 mm e alma de 5,5 mm, a compressão de 510 kN e fy de 275 MPa levam a área comprimida a 4.077,2 mm². A linha neutra fica na interface com a mesa inferior e a resistência é de 408,636 kN·m no caso ensaiado. Aumentando a largura da mesa inferior para 305,87 mm, a linha neutra entra na mesa e continua fora do domínio do modelo. Consulte a ABNT NBR 8800:2024, L.2.3.1.1.

## Contenção comum aos dois trechos de apoio

Em um vão de 8.000 mm, as leituras a 3.200,1 mm pela esquerda e 4.799,9 mm pela direita representam a mesma seção. A diferença residual da conversão numérica dessas cotas não cria um trecho para calcular |ΔM|/Δx. A consistência das duas leituras de momento continua obrigatória. O teste de controle com duas seções efetivamente separadas por 0,001 mm mantém a comparação. Confira o eixo de referência no Robot e o diagrama da mesma combinação. Veja a [relação entre momento e cortante](https://engineeringstatics.org/VM_relations.html).

## Diagrama de obra já definido

Nos dois diagramas simples de carga superior, o momento e o comprimento entre contenções permitem conferir o cortante antes da entrada de zg. Com carga uniforme, momento de 240 kN·m e comprimento de 2 m, o mínimo é 480 kN. O ensaio reprova para VRd de 445,83 kN mesmo quando o usuário ainda não informou a altura da linha de carga. A resistência à flambagem lateral com torção continua pendente até a conclusão dos dados. Use os diagramas tabelados apenas com as condições de contorno e carga indicadas na tela. Veja SN003b, Tabela 3.2, e ABNT NBR 8800:2024, 5.4.3.
