# Revisão 0.8.27

## Flecha com momento negativo até uma articulação

Considere uma viga de 8 m com momento total e pós-cura variando de −150 kN·m até zero. A extremidade de momento nulo delimita a região, mas não fornece referência de flexão negativa. O programa conserva a referência do outro apoio e compara a inércia do CSV com ela. Se ambos os extremos tiverem momento negativo, permanece a análise das duas referências e das mudanças de seção.

No exemplo de teste, usar 31.443,198010 cm⁴ em lugar de 12.298,137719 cm⁴ reduzia a flecha calculada de 25,038 para 9,793 mm. Antes havia um aviso. Agora a divergência bloqueia o uso dessa entrada. Com a inércia correta, a flecha supera os 22,857 mm do limite L/350 do exemplo. Confira ambos os sentidos. Se a seção variar, confira o modelo externo e a rigidez por região.

## Concretagem com uma leitura pendente

A falta de M2 ou do momento no centro do trecho (MCL) impede o cálculo completo da estabilidade pelo item 5.4.2.4 a. As demais ordenadas conhecidas continuam disponíveis para verificar o limite local do perfil e o cortante mínimo da secante sem binário. Não se atribui resistência de estabilidade ao trecho incompleto.

Em perfil soldado de 300 × 150 mm, mesas de 10 mm e alma de 8 mm, aço de 345 MPa, o MCL de 220 kN·m supera o teto de 185,61 kN·m mesmo com M2 em branco. A tela mantém a reprovação. Informe todas as leituras da combinação e confira a região positiva.

## Pinos e aberturas da fôrma

A tolerância de reconhecimento da malha nominal não se aplica à sobreposição de aberturas. Para dois pinos centrados em x = 105,09 e 314,91 mm, o passo real é 209,82 mm. Uma abertura de 209,85 mm falha tanto na lista simples quanto na lista de desvios nulos.

A lista simples pressupõe deslocamento comum em módulo e sentido, conforme a revisão 0.8.15. A ajuda e o diagnóstico passaram a explicar essa hipótese. Se os desvios mudam de lado, mesmo com o mesmo módulo, use pares como `145:40 275:40 565:40`. As aberturas podem então estar a 210 mm entre centros, com 130 mm entre os dois primeiros pinos. Confira cada sentido, o passo nominal e as emendas no desenho. O programa não deduz o lado real apenas pelo módulo.
