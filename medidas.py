"""Limites geométricos de pré-detalhamento e resistência do perfil para L.4.3.1."""
from math import ceil, floor

from calculo import GA
from fases import propriedades


def limite_fla(p, nome, fy):
    """Teto em kN·m. Só é Ma,Rd automático para seção simétrica com alma compacta."""
    if p.bf == p.bi and p.tf == p.ti:
        zx = propriedades(p, nome)[0]
    else:
        # Perfil soldado. Integral de |y - ypl| dA pela divisão da área em duas metades.
        falta = p.area/2
        y = 0.
        for b, h in ((p.bi, p.ti), (p.tw, p.hw), (p.bf, p.tf)):
            if falta <= b*h:
                y += falta/b
                break
            falta -= b*h
            y += h
        zx = 0.
        for b, inf, sup in ((p.bi, 0., p.ti), (p.tw, p.ti, p.d-p.tf), (p.bf, p.d-p.tf, p.d)):
            zx += b*((sup-y)*abs(sup-y)-(inf-y)*abs(inf-y))/2
    wmin = p.inercia/max(p.yc, p.d-p.yc)
    return min(zx, 1.5*wmin)*fy/(GA*1e6)


def faixa_pino(hf, altura, comercial, cobrimento, diametro=19.):
    """Intervalo da altura instalada e uma referência arredondada, quando couber."""
    minimo = max(4*diametro, hf+40.)
    maximo = min(comercial, altura-max(10., cobrimento))
    sugestao = None
    if minimo <= maximo:
        a, b = ceil(minimo/5), floor(maximo/5)
        sugestao = (minimo+maximo)/2 if b<a else 5*min(b,max(a,round((minimo+maximo)/10)))
    return minimo, maximo, sugestao


def faixa_transversal(mesa, fundo, topo, grupo, diametro=19.):
    if grupo < 2:
        raise ValueError("O espaçamento transversal exige ao menos dois pinos.")
    largura = min(v for v in (mesa, fundo, topo) if v is not None)
    return 4*diametro, (largura-diametro)/(grupo-1)


def limite_borda(cotas, largura_mesa, grupo, afast, alinhado, diametro=19.):
    """Maior distância possível do pino extremo à borda, limitada pela mesa da viga."""
    if not cotas:
        return None
    if alinhado:
        return min(cotas)
    metade = (largura_mesa-diametro)/2
    extensao = (grupo-1)*afast
    teto = min(cotas) + metade - extensao
    if len(cotas) == 2:
        teto = min(teto, (sum(cotas)-extensao)/2)
    return teto


def conferir_folgas(mesa, fundo, grupo, passo, desvio_mesa, desvio_fundo, folga, diametro=19.):
    """Distância entre o contorno do fuste extremo e cada face limitante no plano de solda."""
    ocupacao = diametro + (grupo-1)*passo
    return [(f"Folga lateral de soldagem • {local}",folga,(largura-ocupacao)/2-abs(desvio),
             "mm","Geometria e procedimento de soldagem")
            for local,largura,desvio in (("mesa",mesa,desvio_mesa),("fundo da nervura",fundo,desvio_fundo))]
