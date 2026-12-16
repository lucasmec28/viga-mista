# Revisão 0.8.19

## Limite da seção de aço com estabilidade pendente

Na fase de construção e nos apoios verificados com o perfil de aço isolado, o aplicativo compara o momento solicitante com o limite local conhecido da seção mesmo durante o preenchimento. O limite é o maior valor admissível pelas verificações locais implementadas. Quando aplicável, considera também a flambagem local da mesa e da alma. Consulte a ABNT NBR 8800:2024, 5.4.2 e Anexo D.

Se a solicitação já ultrapassa esse limite, o resultado é REPROVADO e a tela conserva a lista de dados que ainda faltam. Abaixo desse limite, o preenchimento incompleto continua PENDENTE. A resistência efetiva exige a verificação das condições de estabilidade e de carregamento do trecho.

No exemplo de viga soldada 450 × 200 mm com alma de 10 mm, mesas de 14 mm, fy de 345 MPa e vão de 9,60 m, uma carga de cálculo uniforme de 52 kN/m produz 599,04 kN·m em uma viga biapoiada. O limite da seção de aço é de 522,52 kN·m. O resultado reprova mesmo antes de informar a altura da aplicação da carga. Completar esse dado continua necessário para obter a resistência do trecho.

Ao reabrir um arquivo anterior, confira o perfil, as contenções e as combinações de obra antes de refazer as confirmações. Para apoio que recebe contribuição da armadura longitudinal, use o método de seção mista com os dados correspondentes.
