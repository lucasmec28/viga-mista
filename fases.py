"""Resistência do perfil isolado e da seção fissurada. Comprimentos em mm, momentos em kN·m."""
from itertools import product
from math import inf, isfinite, isqrt, nextafter, pi, sqrt

from calculo import (E, GA, posicao_no_lb, ValorCalculado, alma_compacta, esbeltez_ate, racional,
                     tensao_bloco_concreto, validar_fy_perfil)
from propriedades_gerdau import TORSOES
from materiais import validar_fy_armadura
from interacao import TOL, minimo_inteiro

G = 77_000.0
ES_ARMADURA = 210_000.0  # MPa, NBR 6118, 8.3.5, na ausência de ensaio específico.
CONTINUA = "Mesa comprimida continuamente contida"
CENTRO = "Lb • cargas na meia altura ou momentos de extremidade"
TOPO = "Lb • carga transversal acima da meia altura"
TRACIONADA = "Lb • mesa superior tracionada contida, inferior livre (5.4.2.4 a)"
CRITICO = "Mcr da análise de estabilidade"
EXTERNO = "MRd do perfil verificado no projeto"
METODOS = [CENTRO, TOPO, CONTINUA, CRITICO, EXTERNO]
UNIFORME = "Carga uniforme no vão inteiro, momentos de extremidade nulos"
CENTRAL = "Carga concentrada no meio do vão, momentos de extremidade nulos"
GERAL = "Diagrama e coeficientes do trecho conforme análise de estabilidade"


def positivo(valor, nome):
    if valor is None or not isfinite(valor) or valor <= 0:
        raise ValueError(f"Informe {nome} com valor positivo.")
    return valor


def _zx_simetrico(p, nome):
    """Zx em mm³ pelas cotas das chapas ou pelo valor tabelado em cm³."""
    if nome in TORSOES:
        return racional(TORSOES[nome][0])*1000
    d, b, t, tw = map(racional, (p.d, p.bf, p.tf, p.tw))
    return b*t*(d-t) + tw*(d/2-t)**2


def propriedades(p, nome):
    if p.bf != p.bi or p.tf != p.ti:
        raise ValueError("O cálculo automático exige mesas iguais. Para mesas desiguais, selecione o MRd verificado no projeto.")
    zx = float(_zx_simetrico(p, nome))
    if nome in TORSOES:
        _, iy, it, cw = TORSOES[nome]
        return zx, float(racional(iy)*10000), float(racional(it)*10000), float(racional(cw)*1000000)
    return (zx, p.iy_chapas,
            (2*p.bf*p.tf**3+p.hw*p.tw**3)/3, p.bf**3*p.tf*(p.d-p.tf)**2/24)


def sensibilidade_laminado(c, nome, r, lote=()):
    """Compara o bloco de L.2.3.1.1.1 com a integração a partir de Zx.

    Na alma plana a LNP se desloca u = Ccd/(2 tw fyd) desde a meia altura.
    Apenas a faixa de espessura tw e altura u troca de sinal. A perda no
    momento plástico em torno do centro equivale a fyd tw u². O braço de
    Ccd vai desse centro ao centroide do bloco de concreto. O valor obtido
    serve para avaliar a representação dos raios, sem alterar o MRd adotado.
    """
    if nome not in TORSOES:
        return []
    p, fyd = c.perfil, c.fy/GA
    zx = float(_zx_simetrico(p, nome))

    def comparar(rotulo, pico, msd, mrd, comp, bloco):
        # Para LNP na laje ou na mesa, a parte comprimida não atinge os raios.
        area_alma = (p.area-comp/fyd)/2 - p.bf*p.tf
        if area_alma <= 0:
            return None
        u = comp/(2*p.tw*fyd)
        dados = dict(combinacao=rotulo, pico_mm=pico, MSd_kNm=msd, MRd_adotado_kNm=mrd,
                     yp_adotado_mm=p.tf+area_alma/p.tw, Zx_cm3=zx/1000,
                     MRd_Zx_kNm=None, margem_sensivel=False)
        if u <= p.h_plana/2:
            ref = (fyd*(zx-p.tw*u*u) + comp*(p.d/2+c.altura_laje-bloco/2))/1e6
            dados.update(MRd_Zx_kNm=ref, yp_Zx_mm=p.d/2-u, diferenca_percentual=100*(mrd/ref-1),
                         margem_sensivel=abs(msd-mrd) <= abs(ref-mrd)+1e-9)
        return dados

    principal = comparar("Caso principal", c.x_max, c.msd, r["mrd"], r["eta"]*r["fhd"]*1000, r["bloco"])
    # O lado menos conectado determina Ccd. Examinar todas as regiões, sem
    # limitar a procura à de maior utilização, que pode ter a LNP na laje.
    regioes = {}
    for trecho in lote:
        chave = (trecho["combinacao"], trecho["pico_mm"])
        if chave not in regioes or trecho["eta"] < regioes[chave]["eta"]:
            regioes[chave] = trecho
    critico = None
    maior = None
    for (rotulo, pico), t in regioes.items():
        comp = t["eta"]*t["fhd_kN"]*1000
        bloco = comp/(tensao_bloco_concreto(c.fck)*t["b_efetiva_mm"])
        d = comparar(rotulo, pico, t["msd_kNm"], t["mrd_kNm"], comp, bloco)
        if d:
            # Mostrar primeiro uma eventual mudança de conclusão e, em
            # seguida, a menor folga relativa entre os demais casos do lote.
            ref = d["MRd_Zx_kNm"]
            muda = ref is not None and ((d["MSd_kNm"] > ref+1e-9) != (d["MSd_kNm"] > d["MRd_adotado_kNm"]+1e-9))
            ordem = (muda, d["margem_sensivel"], -abs(1-d["MSd_kNm"]/d["MRd_adotado_kNm"]))
            if maior is None or ordem > maior:
                maior, critico = ordem, d
    return [d for d in (principal, critico) if d]


def limite_fla(p, nome, fy):
    """Teto em kN·m. Só é Ma,Rd automático para seção simétrica com alma compacta."""
    p.validar()
    validar_fy_perfil(fy)
    if p.bf == p.bi and p.tf == p.ti:
        # Na distribuição de L.4.3.1, mesmo um resíduo em Ma,Rd pode mudar o teto.
        zx = _zx_simetrico(p, nome)
        wmin = 2*racional(p.inercia)/racional(p.d)
        ma = min(zx, 3*wmin/2)*racional(fy)/(racional(GA)*1_000_000)
        return ValorCalculado(ma)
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


def _mesa_compacta(p, fy):
    return esbeltez_ate(p.bf, 2*racional(p.tf), fy, .38)


def _mesa_ate_lr(p, nome, fy):
    """D.2.8 f. Comparar λ⁴ para eliminar também a raiz de kc no soldado."""
    lam = racional(p.bf)/(2*racional(p.tf))
    fator = racional(E)/(racional(.70)*racional(fy))
    if nome in TORSOES:
        return lam**2 <= racional(.83)**2*fator
    kc2 = 16*racional(p.tw)/racional(p.h_plana)
    kc2 = min(racional(.76)**2, max(racional(.35)**2, kc2))
    return lam**4 <= racional(.95)**4*fator**2*kc2


def _esbeltez_reduzida(potencia, grau, limite):
    """Compara λ² ou λ⁴ com os limites antes de arredondar a raiz.

    A memória e o dimensionamento selecionam o ramo pela mesma λ. Se a
    conversão para float ocultar de que lado está um valor, registrar o
    vizinho representável daquele lado. Não admitir folga na fronteira.
    """
    lam = sqrt(potencia) if grau == 2 else sqrt(sqrt(potencia))
    for corte in (.4, limite):
        exato = racional(corte)**grau
        if potencia == exato:
            return corte
        if potencia < exato and lam >= corte:
            return nextafter(corte, 0.)
        if potencia > exato and lam <= corte:
            return nextafter(corte, inf)
    return lam


def limites_locais(p, nome, fy):
    """D.2.2, Tabela D.1 e D.2.8. Flexão pelo eixo forte de I/H duplamente simétrico."""
    teto = limite_fla(p, nome, fy)
    if p.bf != p.bi or p.tf != p.ti or not esbeltez_ate(p.h_plana, p.tw, fy, 5.70):
        return dict(teto_aco=teto, criterio_flm="Conferir FLM e FLA na análise externa da seção. "
                    "Teto automático restrito à plastificação e a 1,5 Wmín fy/γa1.")
    w = p.inercia/(p.d/2)
    mpl = propriedades(p, nome)[0]*fy/1e6
    lam = p.bf/(2*p.tf)
    lp = .38*sqrt(E/fy)
    if nome in TORSOES:
        lr = .83*sqrt(E/(.70*fy))
        mcr = .69*E*w/(lam**2*1e6)
    else:
        kc = max(.35, min(.76, 4/sqrt(p.h_plana/p.tw)))  # Tabela 4, nota a
        lr = .95*sqrt(E*kc/(.70*fy))
        mcr = .90*E*kc*w/(lam**2*1e6)
    def interpolar(esbeltez, plastica, residual, mr):
        return (mpl-(mpl-mr)*(esbeltez-plastica)/(residual-plastica))/GA
    if _mesa_compacta(p, fy):
        flm = mpl/GA
    elif _mesa_ate_lr(p, nome, fy):
        flm = interpolar(lam, lp, lr, .70*fy*w/1e6)
    else:
        flm = mcr/GA
    # O domínio até λr da alma já foi confirmado pelas cotas exatas acima.
    fla = mpl/GA if alma_compacta(p, fy) else interpolar(
        p.h_plana/p.tw, 3.76*sqrt(E/fy), 5.70*sqrt(E/fy), fy*w/1e6)
    def fmt(valor):
        return f"{valor:.3f}".replace(".", ",")
    criterio = (f"D.2.2 e Tabela D.1 • FLM com λ = {fmt(lam)}, λp = {fmt(lp)}, λr = {fmt(lr)}. "
                f"Limite por FLA de {fmt(fla)} kN·m.")
    return dict(teto_aco=min(teto,flm,fla), mrd_flm=flm, mrd_fla=fla,
                criterio_flm=criterio)


def resistencia_aco(p, nome, fy, metodo, *, lb=None, cb=1.0, c2=0.0, zg=0.0, mcr=None, mrd=None, m1=None, m2=None, mcl=None, ref_c2=""):
    """FLT pela alternativa de D.2.1. O termo de altura de carga segue NCCI SN003b, k=kw=1."""
    p.validar()
    validar_fy_perfil(fy)
    if metodo == EXTERNO:
        positivo(mrd,"MRd do perfil")
        limites = limites_locais(p,nome,fy)
        teto = limites["teto_aco"]
        if mrd > teto+1e-9:
            valor = f"{teto:.3f}".replace(".", ",")
            modo = ""
            if teto < limite_fla(p,nome,fy):
                modo = " por FLM" if teto == limites["mrd_flm"] else " por FLA"
            raise ValueError(f"MRd informado supera o limite da seção de aço{modo} ({valor} kN·m). "
                             "Confira plastificação, 1,5 Wmín fy/γa1 e instabilidades (5.4.2 e Anexo D).")
        return dict(metodo=metodo, mrd=mrd, **limites)
    zx, iy, it, cw = propriedades(p, nome)
    if not _mesa_compacta(p, fy) or not alma_compacta(p, fy):
        raise ValueError("Mesa ou alma fora do domínio compacto do cálculo automático. Use o MRd de projeto incluindo FLM, FLA e FLT.")
    mpl = zx*fy/1e6
    limite = 1.5*(p.inercia/(p.d/2))*fy/1e6
    dados = dict(metodo=metodo, zx=zx, iy=iy, it=it, cw=cw, mpl=mpl, limite=limite)
    chi = 1.0
    if metodo != CONTINUA:
        if metodo in (CENTRO, TOPO, TRACIONADA):
            if metodo == TRACIONADA:
                if any(v is None or not isfinite(v) for v in (m1,m2,mcl)) or m1 >= 0 or m2 < m1 or mcl < m1:
                    raise ValueError("M1 deve ser negativo e o de maior compressão na mesa livre. Confira M2 e MCL no trecho.")
                cb = 3-2*m2/(3*m1)-8*mcl/(3*(m1+min(0,m2)))
                dados.update(m1=m1,m2=m2,mcl=mcl)
            positivo(lb,"Lb do trecho")
            positivo(cb,"fator do diagrama de momentos")
            # Rm = 1. Com 0 ≤ MA, MB, MC ≤ Mmáx, a expressão de 5.4.2.3 a dá 1 ≤ Cb ≤ 5.
            # Não aplicar essa faixa ao C1 de SN003b ou ao Cb calculado por 5.4.2.4 a.
            if metodo == CENTRO and not 1 <= cb <= 5:
                raise ValueError("Cb fora da faixa de 1 a 5 em 5.4.2.3 a para este perfil de mesas iguais. "
                                 "Confira os momentos a 1/4, 1/2 e 3/4 de Lb e o máximo do mesmo trecho.")
            if metodo in (CENTRO,TRACIONADA):
                c2 = zg = 0.0
            if metodo == TOPO:
                if zg is None or not isfinite(zg) or zg <= 0:
                    face = f"{p.d/2:g}".replace(".", ",")
                    raise ValueError(f"A carga superior requer zg maior que zero. Na face superior, use {face} mm. "
                                     "Se a força passa pelo centro de cisalhamento, escolha a opção de cargas na meia altura. "
                                     "Consulte a Figura 2.1 de SN003b.")
                if c2 is None or not isfinite(c2) or c2 < 0:
                    raise ValueError("O cálculo de carga superior requer C2 não negativo.")
                if c2 == 0:
                    if not isinstance(ref_c2, str) or not ref_c2.strip():
                        raise ValueError("C2 nulo • justifique o efeito da altura da carga e identifique a análise de estabilidade ou informe Mcr.")
                    dados["origem_c2"] = "C2 nulo • " + ref_c2.strip()
            # SN003b, eq. (1), duplamente simétrica. Forma racional evita cancelamento.
            termo = cw/iy+lb**2*G*it/(pi**2*E*iy)
            ex = c2*zg
            mcr = cb*pi**2*E*iy/lb**2*termo/(sqrt(termo+ex**2)+ex)/1e6
            dados.update(lb=lb, cb=cb, c2=c2, zg=zg)
        elif metodo != CRITICO:
            raise ValueError("Selecione o método de estabilidade do trecho.")
        positivo(mcr,"momento crítico elástico")
        mpl_exato = _zx_simetrico(p, nome)*racional(fy)/1_000_000
        lam = _esbeltez_reduzida(mpl_exato/racional(mcr), 2, 1.4)
        chi = 1.0 if lam <= .4 else (1-.49*(lam-.4) if lam <= 1.4 else 1/lam**2)
        dados.update(mcr=mcr, lam=lam)
    dados.update(chi=chi, mrd=min(chi*mpl,limite)/GA)
    return dados


DIST_SIMPL = "Esbeltez simplificada • L.2.5.7"
DIST_MCR = "Mcr com distorção • análise de estabilidade"

# NBR 8800, Tabela L.1. Linhas por razão dos momentos negativos menor/maior.
_RAZOES_L1 = (0., .50, .75, 1.)
_PSI_L1 = (.50, .75, 1., 1.25, 1.50, 1.75, 2., 2.25, 2.50)
_CDIST_L1 = (
    (2.00, 1.78, 1.65, 1.56, 1.50, 1.47, 1.43, 1.36, 1.35),
    (1.96, 1.73, 1.59, 1.50, 1.44, 1.40, 1.37, 1.34, 1.32),
    (1.94, 1.70, 1.56, 1.47, 1.41, 1.37, 1.34, 1.31, 1.29),
    (1.92, 1.67, 1.53, 1.44, 1.38, 1.33, 1.30, 1.27, 1.24),
)


def _interpolar(eixo, valores, x):
    for i, alto in enumerate(eixo[1:]):
        if x <= racional(alto):
            inferior = racional(eixo[i])
            t = (x-inferior)/(racional(alto)-inferior)
            a, b = map(racional, valores[i:i+2])
            return a + t*(b-a)
    raise ValueError("Sem intervalo para interpolação.")


def _momento_biapoiado_l1(mpos, me, md):
    """Conservar a escala do diagrama se o produto sob a raiz for quadrado."""
    a, b = mpos+me, mpos+md
    produto = a*b
    raiz = racional(isqrt(produto.numerator))/isqrt(produto.denominator)
    if raiz**2 != produto:
        raiz = racional(sqrt(produto))
    return (a+b+2*raiz)/4


class PosicaoL1Incompativel(ValueError):
    """O diagrama foi definido, mas as posições não pertencem à mesma combinação."""


def _posicoes_l1(vao, mp, me, md):
    """Zeros e vértice da parábola. Racionalizar as raízes próximas aos apoios."""
    a, b, s = sqrt(mp+me), sqrt(mp+md), sqrt(mp)
    escala = vao/(a+b)
    ze = escala*me/(a+s) if me else 0.
    zd = vao-escala*md/(b+s) if md else vao
    return ze, escala*a, zd


def cb_uniforme_l1(vao, lado, lb, cb, mp, me, md):
    """5.4.2.3 a, Rm = 1, sob a carga uniforme declarada da Tabela L.1.

    Os módulos de MA, MB e MC são tomados desde o extremo esquerdo do Lb
    físico. O máximo em módulo está numa ponta ou no vértice, se interno.
    Um fator manual menor é conservado. Nunca arredondar antes de calcular Mcr.
    """
    if lado not in ("esquerdo", "direito") or not 0 < lb <= vao:
        raise ValueError("Cb • confira o apoio e o comprimento destravado dentro do vão.")
    inicio, fim = (0.,lb) if lado == "esquerdo" else (posicao_no_lb(vao,lado,lb),vao)
    k = (sqrt(mp+me)+sqrt(mp+md))**2
    def modulo(x):
        u = x/vao
        return abs(k*u*(1-u)-me*(1-u)-md*u)
    ma, mb, mc = [modulo(inicio+lb*i/4) for i in (1,2,3)]
    pico = _posicoes_l1(vao,mp,me,md)[1]
    maximo = max(modulo(inicio), modulo(fim), mp if inicio <= pico <= fim else 0.)
    calculado = max(1., 12.5*maximo/(2.5*maximo+3*ma+4*mb+3*mc))
    return dict(inicio_mm=inicio, fim_mm=fim, ma_kNm=ma, mb_kNm=mb, mc_kNm=mc,
                mmax_kNm=maximo, cb_calculado=calculado, cb_informado=cb, cb_adotado=min(cb,calculado))


def _validar_posicoes_l1(vao, lidas, momentos, estacoes, secoes, conv):
    exatas = _posicoes_l1(vao, *momentos)
    def lado(x, limite):
        # Mesmos intervalos abertos da contagem positiva e negativa.
        return -1 if x < limite-TOL else 1 if x > limite+TOL else 0
    def mm(x):
        return f"{x:.9f}".rstrip("0").rstrip(".").replace(".", ",")
    indicacao = ("Tabela L.1 • para carga uniforme, os zeros e o pico seriam "
                 + " / ".join(map(mm, exatas)) + " mm (zero, pico, zero). ")
    conferir = ("Confira a combinação e as posições desde o apoio esquerdo. "
                "Para outro diagrama, informe Mcr com distorção.")
    # Uma estação coincidente não vale para nenhum dos dois lados. Conferir
    # a identidade de cada estação mesmo quando a contagem total não muda.
    for lido, exato in zip(lidas, exatas):
        if lido == exato:
            continue
        for tipo, pontos in (("estação de pinos", estacoes), ("seção", secoes),
                             ("extremidade do vão", (0., vao))):
            for x in pontos:
                if lado(x, lido) != lado(x, exato):
                    raise PosicaoL1Incompativel(
                        indicacao+f"A posição de {mm(lido)} mm muda a classificação da "
                        f"{tipo} em x = {mm(x)} mm. "+conferir)
    # Admitir leitura ao mm e arredondamento dos momentos a três casas na
    # unidade de entrada. Zeros são monotônicos em cada momento. Para o pico,
    # a razão (Mp + Me)/(Mp + Md) atinge os extremos nos vértices da caixa.
    # Em todos os casos preservar o teto geométrico e a ordem das seções.
    erro = max(abs(a-b) for a,b in zip(lidas,exatas))
    tolerancia = .5 + .005 + 1e-9  # posição ao mm, vão a 0,01 mm e ruído numérico
    if erro <= tolerancia:
        return
    e = .0005*conv
    cantos = product(*[(max(0.,m-e), m+e) for m in momentos])
    limites = [_posicoes_l1(vao,*v) for v in cantos if any(v)]
    if (erro > max(1.,.001*vao)+1e-9 or any(
            not min(valores)-tolerancia <= x <= max(valores)+tolerancia
            for x, valores in zip(lidas,zip(*limites)))):
        raise PosicaoL1Incompativel(indicacao+conferir)


def momento_uniforme_l1(vao, ze, pico, zd, mpos, me, md, *, estacoes=(), secoes=(), conv=1.):
    """Carga uniforme em todo o tramo e extremos não positivos. Momentos em módulo.

    Com u = x/L, M(u) = Mpos - 4 M0 (u - upico)². Os valores nos extremos
    fornecem M0 do tramo biapoiado e upico sem depender de uma carga adicional.
    """
    if any(v is None or not isfinite(v) for v in (vao, ze, pico, zd, mpos, me, md)):
        raise ValueError("Cdist • informe os zeros, o pico positivo e os momentos dos dois apoios.")
    if min(me,md) < 0 or max(me,md) <= 0 or mpos <= 0 or not 0 <= ze < pico < zd <= vao:
        raise ValueError("Tabela L.1 • confira os momentos nos apoios e a região de momento positivo.")
    _validar_posicoes_l1(vao, (ze,pico,zd), (mpos,me,md), estacoes, secoes, conv)
    return _momento_biapoiado_l1(*map(racional, (mpos, me, md)))


def cdist_l1(vao, ze, pico, zd, mpos, me, md, *, estacoes=(), secoes=(), conv=1.):
    """A faixa da tabela restringe Cdist, sem alterar a estática do tramo."""
    m0 = momento_uniforme_l1(vao, ze, pico, zd, mpos, me, md,
                            estacoes=estacoes, secoes=secoes, conv=conv)
    esq, direita = map(racional, (me, md))
    psi = max(esq,direita)/m0
    razao = min(esq,direita)/max(esq,direita)
    if not _PSI_L1[0]-1e-9 <= psi <= _PSI_L1[-1]+1e-9:
        raise ValueError("Tabela L.1 • Ψ fora do intervalo de 0,50 a 2,50. Use Mcr com distorção.")
    psi = min(racional(_PSI_L1[-1]), max(racional(_PSI_L1[0]), psi))
    por_linha = [_interpolar(_PSI_L1, linha, psi) for linha in _CDIST_L1]
    valor = ValorCalculado(_interpolar(_RAZOES_L1, por_linha, razao))
    m0, psi, razao = map(float, (m0, psi, razao))
    info = (f"M0 = {m0:.3f} kN·m, Ψ = {psi:.4f}, razão menor/maior = {razao:.4f}, "
            f"Cdist = {valor:.5f}").replace(".", ",")
    origem = "Tabela L.1 • carga uniforme em viga contínua, interpolação linear de L.2.5.5. " + info
    return dict(cdist=valor, m0_kNm=m0, psi=psi, razao_extremos=razao, origem_cdist=origem)


def secao_fissurada(c, area, cobr_eixo, es=ES_ARMADURA):
    """Seção homogeneizada para E do perfil. Ordenadas a partir da face inferior."""
    positivo(area, "área efetiva e ancorada")
    positivo(es, "módulo de elasticidade da armadura")
    if not 0 < cobr_eixo < c.altura_laje - c.hf:
        raise ValueError("O eixo da armadura deve estar na capa acima das nervuras.")
    # O centroide mais próximo do topo para uma área As em uma faixa b
    # é o de uma lâmina maciça de espessura As/b. O limite da outra face
    # da capa é simétrico. Nem a taxa nem o cobrimento normativos são
    # deduzidos desse teste puramente geométrico.
    if hasattr(c, "largura_esq") and hasattr(c, "largura_dir"):
        b = racional(c.largura_esq) + racional(c.largura_dir)
        capa = racional(c.altura_laje) - racional(c.hf)
        centro = racional(cobr_eixo)
        limite = 2*b*min(centro, capa-centro)
        if racional(area) >= limite:
            largura, eixo, teto = (f"{float(x):.3f}".replace(".", ",") for x in (b, centro, limite))
            raise ValueError(f"A armadura longitudinal não cabe na capa. Com até {largura} mm de largura "
                             f"e centroide a {eixo} mm do topo, o limite geométrico de aço maciço é "
                             f"{teto} mm². Confira área, posição das barras, cobrimento e espaçamento. "
                             "O detalhamento real exige uma área menor.")
    p = c.perfil
    yr = p.d + c.altura_laje - cobr_eixo
    area_eq = (es / E) * area
    y = (p.area * p.yc + area_eq * yr) / (p.area + area_eq)
    ix = p.inercia + p.area * (p.yc - y)**2 + area_eq * (yr - y)**2
    return dict(es=es, area_equiv=area_eq, eixo_armadura=yr, y_neg=y, ineg=ix)


def tracao_armadura(area, fys):
    positivo(area,"área efetiva e ancorada")
    validar_fy_armadura(fys)
    return ValorCalculado(racional(area)*racional(fys)/(racional(1.15)*1000))


def pinos_apoio(c, r, lado, ts_kn):
    """O trecho entre o apoio e o zero adjacente independe da estabilidade."""
    if lado == "esquerdo":
        ini, fim = 0, c.nulo_esq
    elif lado == "direito":
        ini, fim = c.fim_positivo, c.vao
    else:
        raise ValueError("Apoio inválido.")
    n = c.pinos_linha*sum(ini+1e-7 < x < fim-1e-7 for x in r["posicoes"])
    return n, minimo_inteiro(ts_kn,r["q"])


def secao_negativa(c, nome, area, fys, cobr_eixo):
    """L.2.4/L.2.5. Perfil duplamente simétrico, LNP dentro da alma plana."""
    validar_fy_perfil(c.fy)
    p = c.perfil
    p.validar()
    zx, _, _, _ = propriedades(p, nome)
    secao = secao_fissurada(c, area, cobr_eixo)
    fyd = c.fy/GA
    ts_kn = tracao_armadura(area, fys)
    ts = ts_kn*1000
    # L.2.4.1. Em hp, o deslocamento da LNP depende da armadura de tração.
    # Conservar as frações até verificar a posição da LNP e a compacidade.
    h = racional(p.h_plana)
    uk = racional(area)*racional(fys)/(2*racional(p.tw)*racional(c.fy))
    u = uk*racional(GA)/racional(1.15)
    if (max(u, uk) > h/2 or not esbeltez_ate(h+2*u, p.tw, c.fy, 3.76)
            or not _mesa_compacta(p, c.fy)):
        raise ValueError("A seção negativa está fora do domínio implementado de L.2.4.1. Confira a compacidade e a posição da linha neutra na alma plana.")
    desloc, desloc_k, hp = float(u), float(uk), float(h+2*u)
    braco = p.d/2+c.altura_laje-cobr_eixo
    msec = (fyd*(zx-p.tw*desloc**2)+ts*braco)/1e6
    braco_k = racional(p.d)/2+racional(c.altura_laje)-racional(cobr_eixo)
    mcar_exato = (racional(c.fy)*(_zx_simetrico(p, nome)-racional(p.tw)*uk**2)
                  + racional(area)*racional(fys)*braco_k)/1_000_000
    mcar = float(mcar_exato)
    dados = dict(area=area, fys=fys, cobr_eixo=cobr_eixo, zx=zx, ts=ts_kn,
                 desloc=desloc, desloc_k=desloc_k, hp=hp, braco=braco, msec=msec, mcar=mcar)
    return dados, secao, mcar_exato


def negativo_misto(c, r, nome, lado, area, fys, cobr_eixo, metodo, *, cdist=None, mcr=None):
    """Acrescenta a estabilidade com distorção ao limite da seção mista."""
    dados, secao, mcar_exato = secao_negativa(c,nome,area,fys,cobr_eixo)
    p = c.perfil
    if metodo == DIST_SIMPL:
        positivo(cdist,"Cdist da tabela aplicável ao diagrama")
        if not 1 <= cdist <= 2:
            raise ValueError("Confira Cdist nas tabelas L.1/L.2 para análise elástica de viga contínua (1,00 a 2,00).")
        tf, tw, bf = map(racional, (p.tf, p.tw, p.bf))
        if 2*tf > 7*tw:
            raise ValueError("tf/tw > 3,5. Use o Mcr da análise de estabilidade com distorção.")
        ho = racional(p.d)-tf
        lam4 = (4+tw*ho/(bf*tf))**2*(racional(c.fy)/(racional(E)*racional(cdist)))**2*(ho/tw)**3*tf/bf
        lam = _esbeltez_reduzida(lam4, 4, 1.5)
        dados.update(cdist=cdist)
    elif metodo == DIST_MCR:
        positivo(mcr,"Mcr com distorção")
        lam = _esbeltez_reduzida(mcar_exato/racional(mcr), 2, 1.5)
        dados.update(mcr=mcr)
    else:
        raise ValueError("Informe o método de estabilidade da seção mista negativa.")
    chi = 1 if lam <= .4 else (.658**(lam**2) if lam<=1.5 else .877/lam**2)
    n, exigidos = pinos_apoio(c,r,lado,dados["ts"])
    return dict(**dados, **secao, metodo=metodo, lam=lam, chi=chi, mrd=chi*dados["msec"],
                pinos=n, exigidos=exigidos)
