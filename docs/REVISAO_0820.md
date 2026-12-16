# Revisão 0.8.20

## Cargas concentradas apenas nas combinações adicionais

Uma viga biapoiada pode receber carga distribuída no caso principal e também ter combinações com cargas concentradas no lote. Marque a opção de cargas concentradas, informe zero seções adicionais no caso principal e preencha os dois CSV. Confira separadamente a ausência de cargas concentradas no caso principal e a cobertura das seções críticas das combinações adicionais. Confira ainda a cobertura do modelo, os demais critérios e as referências externas do projeto. Consulte a ABNT NBR 8800:2024, L.4.3.1.

No caso de ensaio, a viga de 7,20 m recebe 20 kN/m na combinação principal C3. O momento positivo máximo vale 129,60 kN·m e o cortante máximo vale 72 kN. Na combinação C4 a carga uniforme é 10 kN/m, com duas cargas adicionais de 15 kN nos quartos do vão.

### Regiões positivas ELU

```csv
combinacao;zero_esq_mm;pico_mm;zero_dir_mm;msd_kNm;vsd_kN
C4;0;3600;7200;91,8;51
```

### Seções críticas do lote

```csv
combinacao;pico_mm;secao_mm;msd_kNm
C4;3600;1800;75,6
C4;3600;5400;75,6
```

A edição das seções do lote revoga as declarações vinculadas ao CSV. Se faltar a lista, o caso permanece pendente ou reprovado pelos critérios já verificados. Ao importar um arquivo anterior sem o campo de confirmação do caso principal, o aplicativo reabre os dados e solicita nova confirmação. Não inclua uma seção fictícia na combinação principal para tentar fechar o caso.
