# Revisão 0.8.28

## Diagnóstico com cortante final ainda em branco

Em um tramo contínuo, a ausência de VSd ocultava uma reprovação demonstrável no apoio de aço isolado. O painel de resultados e o JSON agora conservam o diagnóstico das verificações de flexão disponíveis. A eventual falta de VSd não preenche o campo com zero. O cálculo conclusivo continua exigindo o esforço do modelo.

Quando faltam as posições do diagrama, a análise parcial mantém as resistências de aço que independem dessas posições. Se não é possível calcular a estabilidade, um excesso já conhecido sobre o teto da seção ainda reprova. Para a seção mista, a conferência parcial requer os dados de seção, a geometria dos trechos, a laje e os pinos. Os limites de cortante por equilíbrio continuam independentes da leitura do modelo.

## Exemplo sintético

No modo Estudo, adote W 310 × 38,7 com fy de 345 MPa e vão de 6,50 m. Use o vínculo contínuo com 250 kN·m no apoio esquerdo em módulo e zero no direito. Selecione a contenção contínua da mesa comprimida e identifique o detalhe de contenção. Informe momento positivo de 90 kN·m em x = 4.000 mm, entre zeros de 1.600 e 6.500 mm.

Com VSd em branco, a solicitação de 250 kN·m já excede 193,01 kN·m. O apoio reprova. A mesma reprovação aparece com VSd de 170 kN. No teste de controle com 50 kN·m no apoio e VSd em branco, a fase permanece pendente. Ao elevar somente o momento positivo para 450 kN·m, a flexão mista também pode demonstrar uma reprovação. Ver tests/test_sem_cortante_0828.py.
