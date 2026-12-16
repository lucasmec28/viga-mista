# Viga Mista 0.8.13

## Regiões e seções críticas do ELU

Ao desmarcar cargas concentradas e voltar à opção, o formulário recupera o CSV de seções críticas do lote da sessão. O vínculo, os dados do caso e o lote devem corresponder. A recuperação não dispensa a revisão das combinações e das confirmações. O importador rejeita um arquivo com seções críticas do lote quando o campo está inativo.

A análise estrita continua rejeitando repetições e sobreposições. Na tela, um lote inconsistente impede o fechamento, mas os resultados parciais conservam as solicitações independentes. Cada região distinta participa uma única vez do diagnóstico. Um mesmo pico em regiões conflitantes impede associar as seções críticas desse pico. Corrija o CSV antes de usar os resultados.

- Duas linhas idênticas com cortante de 999 kN mantêm a reprovação da alma com resistência de 204,545 kN.
- Uma região que excede o domínio implementado para a linha neutra plástica mantém a pendência desse trecho. A verificação de outra combinação continua indicando 350 kN·m solicitantes para 307,902 kN·m resistentes, independentemente da ordem das linhas.
- No caso L4, a seção a 1.500 mm volta a registrar 12 pinos disponíveis para 25 necessários ao reativar a opção.

## Momentos nulos

No tramo contínuo com momentos nulos nos dois apoios, zeros nas extremidades e máximo nulo em toda a região positiva, confira se o cortante da mesma combinação também é nulo. A checagem de obra distingue campos em branco de zeros informados para os dois sinais em todos os trechos. A razão é a relação de equilíbrio dM/dx = V, indicada em [Engineering Statics, seção 8.5](https://engineeringstatics.org/VM_relations.html). A regra não exige que as envoltórias de pico ocorram na mesma posição.
