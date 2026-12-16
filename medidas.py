"""Limites geométricos de pré-detalhamento e resistência do perfil para L.4.3.1."""
from math import ceil, floor, isfinite
import re

from calculo import espacamento_maximo, racional, ValorCalculado
from fases import limite_fla
from fechamento import posicoes_reais


def estacoes_com_desvios(texto, vao):
    """Aceita a lista original ou pares x:desvio em mm, na mesma seção de nervura."""
    if ":" not in texto:
        return posicoes_reais(texto, vao), None
    pares = []
    for item in re.split(r"[;\s]+", texto.strip()):
        if not item:
            continue
        try:
            x, d = (float(v.replace(",", ".")) for v in item.split(":"))
        except ValueError as erro:
            raise ValueError("Informe x:desvio em todas as estações, por exemplo 152,5:0 457,5:10.") from erro
        if not isfinite(d) or d < 0:
            raise ValueError("O desvio do stud em cada estação deve ser um módulo finito e não negativo.")
        pares.append((x, d))
    # A mesma validação da lista simples rejeita duplicatas e coordenadas fora do vão.
    eixos = posicoes_reais(" ".join(str(x) for x, _ in pares), vao)
    return eixos, tuple(d for _, d in sorted(pares))


def faixa_pino(hf, altura, comercial, cobrimento, diametro=19.):
    """Intervalo da altura instalada e uma referência arredondada, quando couber."""
    minimo = max(4*racional(diametro), racional(hf)+40)
    maximo = min(racional(comercial), racional(altura)-max(10, racional(cobrimento)))
    sugestao = None
    if minimo <= maximo:
        a, b = ceil(minimo/5), floor(maximo/5)
        # Se a faixa for estreita, manter a sugestão dentro dela mesmo num
        # campo com resolução de 0,01 mm.
        if b<a:
            sugestao = ValorCalculado(max(minimo, racional(floor((minimo+maximo)*50))/100))
        else:
            sugestao = 5*min(b,max(a,round((minimo+maximo)/10)))
    return ValorCalculado(minimo), ValorCalculado(maximo), sugestao


def altura_minima_laje(hf, instalado, cobrimento):
    return ValorCalculado(max(racional(hf)+50, racional(instalado)+max(10, racional(cobrimento))))


def faixa_transversal(mesa, fundo, topo, grupo, diametro=19., *,
                      desvio_mesa=None, desvio_fundo=None, folga=None,
                      altura_laje=None, paralelo=True):
    """Sem a altura da laje, retorna apenas a faixa geométrica.

    Com a altura, aplica também o teto entre eixos. A abertura da nervura
    limita o afastamento transversal somente nas nervuras paralelas à viga.
    """
    if grupo < 2:
        raise ValueError("O espaçamento transversal exige ao menos dois pinos.")
    limites = [(mesa, desvio_mesa, folga)]
    if paralelo:
        limites.extend([(fundo, desvio_fundo, folga), (topo, desvio_fundo, 0.)])
    largura = min(racional(v) - 2*(abs(racional(d or 0)) + racional(f or 0))
                  for v,d,f in limites if v is not None)
    maximo = ValorCalculado((largura-racional(diametro))/(grupo-1))
    if altura_laje is not None:
        maximo = min(maximo, espacamento_maximo(altura_laje, paralelo))
    return 4*diametro, maximo


def faixa_borda(cotas, largura_mesa, grupo, afast, alinhado, diametro=19.,
                *, desvio_mesa=None, folga=0.):
    """Faixa possível da menor distância das bordas conhecidas ao pino extremo.

    O desvio informado é o maior módulo medido ao longo da viga. Consideram-se
    ambos os sentidos, inclusive para duas bordas à mesma distância da alma.
    """
    if not cotas:
        return None
    meio = (grupo-1)*afast/2
    maximo = (largura_mesa-diametro)/2 - meio - folga
    if alinhado:
        desvio_mesa = 0.
    d = maximo if desvio_mesa is None else min(desvio_mesa, maximo)
    inferior = min(cotas)-meio-d
    superior = min(cotas)-meio+d
    if len(cotas) == 2:
        # A melhor posição equilibra as duas distâncias, salvo quando um
        # desvio medido obriga o grupo a passar desse ponto em alguma estação.
        superior = min(superior, sum(cotas)/2-meio)
        if desvio_mesa is not None:
            superior = min(superior, max(cotas)-meio-d)
    return inferior, superior


def limite_borda(cotas, largura_mesa, grupo, afast, alinhado, diametro=19.):
    faixa = faixa_borda(cotas, largura_mesa, grupo, afast, alinhado, diametro)
    return faixa[1] if faixa else None


def conferir_folgas(mesa, fundo, grupo, passo, desvio_mesa, desvio_fundo, folga, diametro=19.):
    """Distância entre o contorno do fuste extremo e cada face limitante no plano de solda."""
    ocupacao = diametro + (grupo-1)*passo
    return [(f"Folga lateral de soldagem • {local}",folga,(largura-ocupacao)/2-abs(desvio),
             "mm","Geometria e procedimento de soldagem")
            for local,largura,desvio in (("mesa",mesa,desvio_mesa),("fundo da nervura",fundo,desvio_fundo))]
