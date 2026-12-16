# Revisão 0.8.15

## Coordenadas de projeto da fôrma e dos pinos

Informe a posição longitudinal real do pino ou da estação medida a partir do apoio esquerdo. Se o pino estiver deslocado do centro da nervura, registre também o módulo do desvio, em mm, em todas as estações. Exemplo de trecho com duas estações consecutivas no campo de posições

```text
1417,5:45 1632,5:45
```

Para uma fôrma com 305 mm de passo, os centros das duas nervuras podem estar a 1.372,5 e 1.677,5 mm do apoio esquerdo. Um deslocamento de +45 mm na primeira e de −45 mm na segunda aproxima os pinos a 215 mm. Uma abertura superior de 220 mm ainda deixa 85 mm até a próxima abertura. Com fundo de 140 mm, o fuste de 19 mm deixa 15,5 mm livres na face mais próxima. Estes valores ilustram a geometria, sem definir a folga de soldagem do projeto.

O verificador usa as coordenadas reais para o espaçamento dos pinos, as fixações e a contagem em cada região. Confere o passo nominal do deck separadamente. Nas coordenadas de projeto fora da malha, procura uma sequência de centros compatível com as aberturas e os módulos de desvio. Uma lista simples, sem desvios individuais, pressupõe um deslocamento comum. Se os sentidos mudarem, forneça os pares de valores.

Os módulos, sozinhos, não identificam o lado real em que o pino foi instalado. Confira cada centro, cada sentido e as emendas no desenho de montagem e identifique esse detalhe no fechamento. A verificação de existência geométrica não substitui a conferência do projeto. Reabra os arquivos de versões anteriores, revise a lista e refaça as confirmações.
