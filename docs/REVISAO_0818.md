# Revisão 0.8.18

## Colaboração da laje na flexão

A opção de desprezar a colaboração da laje é guardada por lado durante a edição. Ao voltar a uma condição de bordo com distância positiva, confira o aviso e verifique a distância física e a escolha recuperada. A opção não elimina a carga que chega à viga pela faixa tributária. As opções ocultas ficam somente no rascunho da sessão.

No ensaio de borda a 750 mm, a flexão com a colaboração desse lado desprezada conduziu a MRd de 310,47 kN·m para MSd de 337 kN·m. Habilitar a contribuição elevava a resistência para 370,39 kN·m. A simples alternância entre tipos de lado deve preservar a opção original quando se retorna à borda. Reabra casos anteriores e confirme se os lados que deveriam ser desprezados continuam marcados.

## Leitura positiva em trecho com M1 negativo

A verificação de concretagem compara a maior leitura positiva entre a outra extremidade (M2) e o centro (MCL) com a resistência limite conhecida da seção de aço. A tolerância usada para relacionar leituras próximas ao pico positivo não amplia essa resistência. Se a leitura supera a resistência verificada do trecho e ainda não prova a falha da seção, complete a verificação positiva antes de fechar.

No ensaio de perfil soldado simétrico de 420 × 180 mm, mesas de 14 mm, alma de 9 mm e fy de 345 MPa, o teto de seção é de aproximadamente 429,325527 kN·m. O pico positivo lançado foi de 429,32533 kN·m. A leitura de 429,32573 kN·m na outra verificação da obra já ultrapassou o teto. A reprovação deve permanecer nas duas unidades de momento. Consulte a ABNT NBR 8800:2024, 5.4.2 e Anexo D.
