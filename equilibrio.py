"""Coerência entre momento e cortante no ELU após a cura e na concretagem.

Pela estática de vigas, sem binários aplicados no intervalo, ΔM = ∫ V dx,
a menos da convenção de sinais. Logo |ΔM| ≤ |V|max Δx. Uma força pontual
altera V, mas não produz salto de M. A condição é necessária. Nos diagramas
tabelados declarados pelo projetista, a estática também fornece o máximo de
|V| daquele trecho. As linhas do lote de interação são outras combinações.

Ver Purdue University, Statics, Review notes, seção 10.
https://www.purdue.edu/freeform/statics/wp-content/uploads/sites/13/2019/12/Review-notesPractice-exam-solutions.pdf#page=11
Engineering Statics, 8.5, https://engineeringstatics.org/VM_relations.html
"""
from itertools import combinations
from math import isfinite, sqrt, ulp

from calculo import estacoes_automaticas, racional, posicao_no_lb
from cortantes import secante_diagrama
from interacao import aviso_zero_interno
from fases import (CENTRAL, CENTRO, DIST_SIMPL, TOPO, TRACIONADA, UNIFORME,
                   PosicaoL1Incompativel, cb_uniforme_l1, momento_uniforme_l1)


def _uniforme_confirmada(apoios):
    # A declaração explícita em qualquer dos apoios vale para o tramo inteiro.
    return any(m.get("metodo") == DIST_SIMPL and m.get("uniforme")
               for m in ((a.get("mista") or {}) for a in apoios.values()))


def controle_cb_l1(lado, dados, apoios, vao, msd):
    """Só a declaração de carga uniforme permite reconstruir a parábola.

    O confronto das posições digitadas com a parábola continua obrigatório
    em cdist_l1, mesmo quando se adota Cb conservador.
    """
    if not dados or dados.get("metodo") != CENTRO or not _uniforme_confirmada(apoios):
        return None
    me, md = (apoios.get(pos, {}).get("msd") for pos in ("esquerdo", "direito"))
    lb, cb = dados.get("lb"), dados.get("cb")
    if None in (me,md,vao,msd,lb,cb) or msd <= 0 or not 0 < lb <= vao:
        return None
    return cb_uniforme_l1(vao, lado, lb, cb, msd, me, md)


def extremo_oposto(lado, dados, apoios, vao, ze, xmax, zd, msd, vsd, conv):
    """Extremo do Lb situado além da segunda mudança de sinal, em kN·m.

    Se a secante alcançar exatamente o limite de |V|, sem salto, V deve ser
    constante nesse intervalo. Fora desse caso não se interpola o diagrama.
    """
    lb = dados.get("lb")
    if (dados.get("metodo") not in (CENTRO,TOPO) or None in (vao,ze,xmax,zd,msd,lb)
            or not 0 < lb <= vao or not 0 <= ze < xmax < zd <= vao):
        return None
    esq = lado == "esquerdo"
    x = posicao_no_lb(vao,lado,lb)
    if not (x > zd if esq else x < ze):
        return None
    outro = "direito" if esq else "esquerdo"
    m = apoios.get(outro,{}).get("msd")
    if lb == vao:
        return x, m, "apoio "+outro
    leitura = ordenada_l1("Extremo de Lb",x,None,apoios,vao,ze,xmax,zd,msd,conv)
    if leitura:
        return x, -leitura["m_esperado_kNm"], "carga uniforme da Tabela L.1"
    ext = vao-zd if esq else ze
    if vsd and m is not None and abs(vsd*ext/1000-m) <= 1e-10:
        return x, m*(1-posicao_no_lb(vao,"direito",lb)/ext), "secante igual ao máximo de |VSd|, sem salto de momento"
    return x, dados.get("m_extremo"), "leitura do modelo"


def _pontos_cb(vao, me, md, ze, xmax, zd, msd, vsd, leituras=()):
    """Leituras da mesma combinação, com sinais, apenas no modelo sem saltos.

    Sem inferir o diagrama se o equilíbrio geral já exigir justificativa
    de um salto. A resolução é a mesma do caso contínuo em kN e kN·m.
    Uma diferença dentro da resolução não pode desligar a conferência.
    """
    if vsd is None or not isfinite(vsd) or vsd <= 0:
        return ()
    pontos = [(0.,-me), (ze,0.), (xmax,msd), (zd,0.), (vao,-md)]
    pontos.extend(leituras)
    pontos = sorted(set(pontos))
    if any(abs(n-m) > (vsd+.0005+1e-9)*(y-x+.001)/1000 + .001
           for (x,m),(y,n) in zip(pontos,pontos[1:])):
        return ()
    return pontos


def cb_do_trecho(lado, dados, apoios, vao, ze, xmax, zd, msd, *, vsd=None, leituras=(), internos=()):
    """Apoios, zeros e pico podem determinar os três quartos de Lb."""
    calculado = controle_cb_l1(lado,dados,apoios,vao,msd)
    if calculado or dados.get("metodo") != CENTRO:
        return calculado
    me, md = (apoios.get(k,{}).get("msd") for k in ("esquerdo","direito"))
    lb = dados.get("lb")
    if (None in (me,md,ze,xmax,zd,msd,lb) or not 0 < lb <= vao
            or not 0 <= ze < xmax < zd <= vao or msd <= 0):
        return None
    a,b = (0.,lb) if lado=="esquerdo" else (posicao_no_lb(vao,lado,lb),vao)
    extras = _leituras(vao,apoios,ze,zd,msd,leituras,internos)
    pares = [(x,m) for _,x,m in extras]
    # A mesma combinação vale para os dois apoios. Um MCL lançado na
    # verificação da mesa livre pode ser o MB do outro extremo.
    pontos = sorted(set([(0.,-me),(ze,0.),(xmax,msd),(zd,0.),(vao,-md)] + pares))
    referencias = _pontos_cb(vao,me,md,ze,xmax,zd,msd,vsd,pares)
    vmax = vsd if referencias else None
    # Um ponto só é determinado no interior de uma secante se a variação
    # total exigir |V| máximo em todo o intervalo. Aceitam-se vários desses
    # intervalos contíguos, mesmo quando Lb atravessa um zero ou o pico.
    def momento(x):
        lidos = {m for pos,m in pontos if abs(x-pos) <= 1e-7}
        if lidos:
            return lidos.pop() if len(lidos)==1 else None
        for (u,mu),(v,mv) in zip(referencias,referencias[1:]):
            if u < x < v and abs(abs(mv-mu)-vmax*(v-u)/1000) <= 1e-10:
                return mu+(mv-mu)*(x-u)/(v-u)
        return None

    xs = [a+lb*i/4 for i in (1,2,3)]
    quartos = [momento(x) for x in xs]
    if None in quartos:
        return None
    ma,mb,mc = map(abs,quartos)
    superior = _limite_momento_cb(a,b,ze,zd,me,msd,md,vmax)
    valores = [abs(m) for x,m in pontos if a <= x <= b]
    valores.extend(abs(m) for m in [momento(a),momento(b)] if m is not None)
    maximo = max(ma,mb,mc,*valores)
    if maximo <= 0 or abs(maximo-superior) > 1e-9:
        return None
    if all(abs(x-pos)<=1e-7 for x,pos in zip(xs,(ze,xmax,zd))):
        fonte = "zeros e pico informados nos quartos de Lb"
    elif any(not any(abs(x-pos)<=1e-7 for pos,_ in pontos) for x in xs):
        fonte = ("momento linear nos intervalos sem binário que atingem "
                 f"|ΔM|/Δx = |VSd| máximo = {_numero(vsd,6)} kN")
    else:
        fonte = "ordenadas do mesmo diagrama nos quartos de Lb, incluindo as leituras de estabilidade"
    cb = 12.5*maximo/(2.5*maximo+3*ma+4*mb+3*mc)
    return dict(inicio_mm=a, fim_mm=b, ma_kNm=ma, mb_kNm=mb, mc_kNm=mc,
                mmax_kNm=maximo, cb_calculado=cb, cb_informado=dados["cb"],
                cb_adotado=min(cb,dados["cb"]), vsd_kN=vmax, fonte=fonte)


def _limite_momento_cb(a, b, ze, zd, me, msd, md, vsd):
    """Máximo possível por região interceptada, restringindo o pico a Lb.

    De cada zero, |M(x)| não pode ultrapassar |V|max vezes a distância.
    A maior distância válida, lado a lado, limita toda a parte de Lb
    dentro de cada região. Na região positiva valem ambos os zeros.
    """
    if vsd is not None:
        me = min(me, vsd*max(0.,ze-a)/1000)
        md = min(md, vsd*max(0.,b-zd)/1000)
        msd = min(msd, vsd*max(0.,min(b-ze,zd-a))/1000)
    return max(msd if a < zd and b > ze else 0., me if a < ze else 0., md if b > zd else 0.)


def _minimo_relativo_cb(a, lb, ze, zd, me, msd, md, v, referencias, pisos, mmax):
    """Limite inferior de (3|MA|+4|MB|+3|MC|)/Mmax sem salto de momento.

    Dividir Lb nos quartos e nos zeros. Se o pico M ocorrer em uma dessas
    faixas, a distância até i não passa de Di, a maior até suas duas bordas.
    Portanto |Mi| >= max(piso_i, M - V Di), com Di em metros. Para uma
    faixa, a soma dividida por M é linear por partes em 1/M. Seu mínimo
    ocorre num extremo ou em M = piso_i + V Di. Tomar o menor entre
    todas as faixas não presume a posição do pico nem a forma do diagrama.
    """
    b = a+lb
    xs = [a+i*lb/4 for i in (1,2,3)]
    pesos = (3,4,3)
    divisao = sorted({a,b,*xs,*(x for x in (ze,zd) if a<x<b)})
    conhecido = max([*pisos,*(abs(m) for x,m in referencias if a<=x<=b)])
    if conhecido<=0 or conhecido>mmax:
        return None
    menor = None
    for u,w in zip(divisao,divisao[1:]):
        cap = min(mmax,_limite_momento_cb(u,w,ze,zd,me,msd,md,v))
        if cap < conhecido:
            continue
        perdas = [v*max(abs(x-u),abs(x-w))/1000 for x in xs]
        quebras = [m+d for m,d in zip(pisos,perdas) if conhecido < m+d < cap]
        for pico in (conhecido,cap,*quebras):
            s = sum(p*max(m,pico-d) for p,m,d in zip(pesos,pisos,perdas))
            razao = s/pico
            if menor is None or razao < menor["razao"]:
                menor = dict(razao=razao, soma_kNm=s, pico_kNm=pico,
                             inicio_mm=u, fim_mm=w, variacoes_kNm=perdas)
    return menor


def limite_cb_parcial(lado, dados, apoios, vao, ze, xmax, zd, msd, leituras=(), *, vsd=None, internos=()):
    """Teto necessário de Cb por 5.4.2.3 a, sem inventar ordenadas.

    O modelo tem máximos negativos nos apoios. Os máximos em módulo das
    regiões alcançadas limitam superiormente o do trecho. Como a expressão é crescente em
    Mmáx e decrescente nas ordenadas em módulo, omitir as desconhecidas
    apenas dá um teto. Esse teto não é um fator de projeto.
    """
    if dados.get("metodo") != CENTRO or dados.get("cb",1.) <= 1:
        return None
    me, md = (apoios.get(k,{}).get("msd") for k in ("esquerdo","direito"))
    lb = dados.get("lb")
    if (None in (me,md,ze,xmax,zd,msd,lb) or not 0 < lb <= vao
            or not 0 <= ze < xmax < zd <= vao or msd <= 0):
        return None
    a = 0. if lado == "esquerdo" else posicao_no_lb(vao,lado,lb)
    pares = [(x,m) for _,x,m in _leituras(vao,apoios,ze,zd,msd,leituras,internos)]
    pontos = [(xmax,msd)] + [(x,abs(m)) for x,m in pares]
    # A hipótese do formulário é que os máximos negativos ocorram nos
    # apoios. Não usar, p.ex., o momento do apoio oposto para inflar o
    # limite de um trecho inteiramente contido na primeira região.
    referencias = _pontos_cb(vao,me,md,ze,xmax,zd,msd,vsd,pares)
    mmax = _limite_momento_cb(a,a+lb,ze,zd,me,msd,md,vsd if referencias else None)
    if not mmax:
        return None
    conhecidos, minimos = {}, {}
    parcela = 0.
    for i,(chave,peso) in enumerate((("MA",3),("MB",4),("MC",3)),1):
        x = a+lb*i/4
        for pos,m in pontos:
            if abs(x-pos) <= 1e-7:
                conhecidos[chave]=m
                parcela += peso*m
                break
        else:
            # Da desigualdade triangular, |M(x)| >= |M(p)| − |V|max |x−p|.
            # Só um limite necessário. Não há interpolação entre leituras.
            if referencias:
                minimo = max(abs(m)-vsd*abs(x-pos)/1000 for pos,m in referencias)
                if minimo > 1e-10:
                    minimos[chave] = minimo
                    parcela += peso*minimo
    teto = 12.5*mmax/(2.5*mmax+parcela)
    faixa = None
    if referencias:
        pisos = [conhecidos.get(k,minimos.get(k,0.)) for k in ("MA","MB","MC")]
        candidato = _minimo_relativo_cb(a,lb,ze,zd,me,msd,md,vsd,referencias,pisos,mmax)
        if candidato and candidato["razao"] > parcela/mmax+1e-12:
            faixa = candidato
            teto = 12.5/(2.5+faixa["razao"])
    if dados["cb"] <= teto+1e-12:
        return None
    return dict(cb_informado=dados["cb"], teto=teto, cb_adotado=1., faixa_pico=faixa,
                momentos_conhecidos=conhecidos, soma_ponderada=parcela,
                momentos_minimos=minimos, vsd_kN=vsd,
                maximo_global_kNm=max(me,md,msd), maximo_limite_kNm=mmax,
                inicio_mm=a, fim_mm=a+lb)


def ordenada_l1(local, x, lido, apoios, vao, ze, xmax, zd, msd, conv):
    """Ordenada do mesmo ELU em x (mm desde a esquerda), para carga uniforme.

    Os zeros e o pico informados servem à validação de cdist_l1. Não se ajusta
    a parábola aos zeros arredondados. O cálculo também serve para orientar o
    preenchimento quando a leitura em x ainda não existe.
    """
    if not _uniforme_confirmada(apoios) or not vao or not 0 <= x <= vao:
        return None
    me, md = (apoios.get(lado, {}).get("msd") for lado in ("esquerdo", "direito"))
    try:
        k = 4*float(momento_uniforme_l1(vao, ze, xmax, zd, msd, me, md, conv=conv))
    except ValueError:
        # A própria verificação de Cdist impede o fechamento nesse caso.
        return None
    u = x/vao
    esperado = k*u*(1-u)-me*(1-u)-md*u
    # Limite superior do erro por resolução: 4 M0 cresce com cada um dos três
    # momentos. ±e por momento, ±0,005 mm por vão e ±0,0005 mm por Lb ou x.
    # Para x = L − Lb, a incerteza de L em u = 1 − Lb/L entra uma única vez.
    e = .0005*conv
    def k_limite(erro):
        mp, a, b = (max(0., m+erro) for m in (msd, me, md))
        return (sqrt(mp+a)+sqrt(mp+b))**2
    k_sup = k_limite(e)
    dk = max(k_sup-k, k-k_limite(-e))
    du = .0055/(vao-.005) if vao > .005 else 1.
    # Em [0,1], |dM/du| ≤ 4 M0 + |Me - Md|. Além de dk, reservar e para
    # o termo linear dos apoios e e para a ordenada medida.
    tolerancia = dk*u*(1-u) + 2*e + (k_sup+abs(me-md)+2*e)*du
    return dict(local=local, x_mm=x, m_lido_kNm=lido, m_esperado_kNm=esperado,
                tolerancia_kNm=tolerancia,
                bloqueia=lido is not None and abs(lido-esperado)>tolerancia+1e-9)


def aviso_ordenada(d, conv):
    unid = "kN·m" if conv == 1 else "kgf·m"
    local = d["local"]
    if " em x = " not in local:
        local += f" em x = {_numero(d['x_mm'])} mm"
    return (f"{local} • "
            f"pela carga uniforme da Tabela L.1, o momento esperado é "
            f"{_numero(d['m_esperado_kNm']/conv)} {unid}. "
            f"Leitura de {_numero(d['m_lido_kNm']/conv)} {unid} fora da tolerância "
            f"de {_numero(d['tolerancia_kNm']/conv,6)} {unid}. "
            "Confira no Robot a posição desde o apoio esquerdo, o sinal e a combinação.")


def _leituras(vao, apoios, ze, zd, msd, criticas, internos):
    """Um único conjunto de ordenadas assinadas para o equilíbrio e o Cb."""
    leituras = []
    for lado in ("esquerdo", "direito"):
        apoio = apoios.get(lado, {})
        aco = apoio.get("aco") or {}
        if aco.get("metodo") in (CENTRO,TOPO) and aco.get("m_extremo") is not None:
            extremo = posicao_no_lb(vao,lado,aco["lb"])
            leituras.append((f"Apoio {lado} • extremo de Lb",extremo,-aco["m_extremo"]))
        if aco.get("mcl") is not None and aco.get("lb") is not None:
            # Na análise da mesa livre os extremos podem ter sido reordenados.
            leituras.append((f"Apoio {lado} • M2", posicao_no_lb(vao,lado,aco["lb"]), aco.get("m_outro", aco.get("m2"))))
            leituras.append((f"Apoio {lado} • MCL", posicao_no_lb(vao,lado,aco["lb"],2), aco["mcl"]))
    for trecho in internos:
        a, b = trecho["inicio_mm"], trecho["fim_mm"]
        leituras.extend((("Contenção inicial", a, trecho["momento_inicio_kNm"]),
                         ("Contenção final", b, trecho["momento_fim_kNm"]),
                         ("MCL interno", float((racional(a)+racional(b))/2), trecho["mcl"])))
    # A validação da seção crítica sinaliza as ordenadas fora do domínio.
    # Uma seção inválida não elimina a checagem entre os demais pontos.
    leituras.extend(("Seção crítica", x, m) for x, m in criticas if ze < x < zd and 0 <= m <= msd)
    return [(t,x,m) for t,x,m in leituras if m is not None and isfinite(m) and 0 <= x <= vao]


def _pontos(caso, apoios, criticas, internos):
    ze, zd = caso.nulo_esq, caso.fim_positivo
    pontos = [(ze, 0.), (caso.x_max, caso.msd), (zd, 0.)]
    leituras = _leituras(caso.vao, apoios, ze, zd, caso.msd, criticas, internos)
    for lado, x in (("esquerdo", 0.), ("direito", caso.vao)):
        apoio = apoios.get(lado, {})
        # No tramo contínuo, não assumir M = 0 para um apoio ainda em branco.
        m = apoio.get("msd")
        if m is not None:
            pontos.append((x, -m))
        elif caso.largura_por_vao:  # biapoiada, inclusive com inversão interna
            pontos.append((x, 0.))
    pontos.extend((x, m) for _, x, m in leituras)
    validos = {(x, m) for x, m in pontos if m is not None and isfinite(m) and 0 <= x <= caso.vao}
    return sorted(validos), [(local,x,m) for local,x,m in leituras if (x,m) in validos]


def _numero(valor, casas=3):
    return f"{valor:.{casas}f}".rstrip("0").rstrip(".").replace(".", ",")


def _aumento_cortante(pontos, inicio, fim, erro_m, *, erro_x=.011):
    """Para forças descendentes, sem binários, V não cresce dentro do Lb.

    À esquerda e à direita de cada leitura, as secantes dão os cortantes
    médios. A menor cota superior à esquerda deve cobrir a maior cota
    inferior à direita. Assim testamos todos os trios, mesmo com leituras
    muito próximas, sem acumular a tolerância de arredondamento. As cotas
    usam dois erros de M e de x (até 0,005 mm do vão + 0,0005 mm de Lb
    em cada ponta). Na obra a abscissa do centro é exatamente Lb/2.
    """
    locais = [(x,m) for x,m in pontos if inicio <= x <= fim]
    maior = None
    for b, mb in locais:
        antes = depois = None
        for x, m in locais:
            dx = abs(x-b)
            if dx <= erro_x:
                continue
            if x < b:
                dm = mb-m+erro_m
                topo = 1000*dm/(dx-erro_x if dm >= 0 else dx+erro_x)
                if antes is None or topo < antes[0]:
                    antes = topo, x, 1000*(mb-m)/dx
            else:
                dm = m-mb-erro_m
                base = 1000*dm/(dx+erro_x if dm >= 0 else dx-erro_x)
                if depois is None or base > depois[0]:
                    depois = base, x, 1000*(m-mb)/dx
        if antes is None or depois is None:
            continue
        aumento = depois[0]-antes[0]
        if aumento > 1e-9 and (maior is None or aumento > maior["aumento_min_kN"]):
            maior = dict(inicio_mm=inicio, fim_mm=fim, x_mm=[antes[1], b, depois[1]],
                         v_medios_kN=[antes[2], depois[2]], aumento_min_kN=aumento)
    return maior


def _avisar_aumento(d, obra=False):
    a, b, c = d["x_mm"]
    v1, v2 = d["v_medios_kN"]
    posicoes = ("M1, MCL e M2" if obra else
                f"x = {_numero(a)} / {_numero(b)} / {_numero(c)} mm, desde a esquerda")
    return (f"5.4.2.4 a • entre as seções {posicoes}, o cortante médio cresce de "
            f"{_numero(v1)} para {_numero(v2)} kN. Com forças para baixo e sem binário "
            "intermediário, as inclinações do diagrama de momentos não podem crescer. "
            "Confira Lb, MCL e as demais leituras com sinal na mesma combinação. "
            "Se houver um momento aplicado, demonstre o salto e a validade do método.")


def _aumentos_no_lb(caso, apoios, internos, pontos, erro_m):
    # O sentido das forças é declarado apenas nos trechos de 5.4.2.4 a.
    # Um apoio em outro método ou a região entre dois Lb pode ter forças
    # ascendentes. O extremo M1 reordenado não muda a posição das seções.
    intervalos = set()
    for lado in ("esquerdo", "direito"):
        d = apoios.get(lado, {}).get("aco") or {}
        if d.get("metodo") == TRACIONADA and d.get("lb"):
            lb = d["lb"]
            intervalos.add((0.,lb) if lado == "esquerdo" else (posicao_no_lb(caso.vao,lado,lb),caso.vao))
    intervalos.update((d["inicio_mm"], d["fim_mm"]) for d in internos
                      if d.get("metodo") == TRACIONADA)
    return [d for a,b in sorted(intervalos)
            if (d := _aumento_cortante(pontos, a, b, erro_m)) is not None]


def _diagrama(origem, formula, comprimento, numerador, inferior, erro_comp, v, **dados):
    """M em kN·m, comprimento em mm. Compara o menor V compatível com o
    arredondamento de M e L ao maior V compatível com as três casas em kN.
    Um valor maior pode abranger outros trechos. Nunca se substitui o VSd.
    """
    minimo = 1000*numerador/comprimento
    limite = 1000*inferior/(comprimento+erro_comp)
    erro_v = .0005
    bloqueia = v is not None and ((v == 0 and numerador > 0) or limite > v + erro_v + 1e-9)
    mensagem = ""
    if bloqueia:
        mensagem = (f"{origem} • o diagrama exige |VSd| máximo de pelo menos "
                    f"{_numero(minimo)} kN ({formula}). Foram informados {_numero(v)} kN. "
                    "Confira a combinação, os momentos, o comprimento e o cortante do modelo.")
    return dict(origem=origem, formula=formula, comprimento_mm=comprimento,
                v_min_kN=minimo, limite_kN=limite, v_informado_kN=v, tolerancia_v_kN=erro_v,
                bloqueia=bloqueia, mensagem=mensagem, **dados)


def _uniforme_l1(caso, apoios, conv, leituras):
    """M(u) = 4 M0 u(1-u) − Me(1-u) − Md u, u = x/L e apoios em módulo.
    A derivada é linear. O maior módulo ocorre em um dos dois extremos.
    """
    me, md = (apoios.get(lado, {}).get("msd") for lado in ("esquerdo", "direito"))
    estacoes = caso.estacoes_reais or estacoes_automaticas(caso.vao, caso.primeira, caso.passo)
    secoes = [x for _,x,_ in leituras]
    for lado in ("esquerdo", "direito"):
        # A primeira contenção limita a região ainda a verificar, mesmo se
        # o método de estabilidade escolhido não pedir leitura de MCL.
        lb = (apoios.get(lado,{}).get("aco") or {}).get("lb")
        if lb is not None:
            secoes.append(posicao_no_lb(caso.vao,lado,lb))
    m0 = float(momento_uniforme_l1(caso.vao, caso.nulo_esq, caso.x_max, caso.fim_positivo,
                                   caso.msd, me, md, estacoes=estacoes, secoes=secoes, conv=conv))
    # Para A = Mpos + Me e B = Mpos + Md, 4 M0 + |Me − Md| equivale a
    # 2(max(A,B) + √A √B), crescente nos três momentos. Tomam-se seus
    # limites inferiores (três casas na unidade de entrada) e L + 0,005 mm.
    mp, esq, direita = (max(0., m-.0005*conv) for m in (caso.msd, me, md))
    inferior = 2*(mp+max(esq, direita) + sqrt(mp+esq)*sqrt(mp+direita))
    delta = abs(me-md)
    # Limite simétrico para alertar sobre uma envoltória maior do que o
    # esforço do tramo sem reduzir o valor informado pelo projetista.
    mp, esq, direita = (m+.0005*conv for m in (caso.msd, me, md))
    superior = 2000*(mp+max(esq,direita)+sqrt(mp+esq)*sqrt(mp+direita))/(caso.vao-.005)
    aviso = ""
    if caso.vsd is not None and caso.vsd > superior + .0005 + 1e-9:
        aviso = (f"O cortante informado de {_numero(caso.vsd)} kN supera o máximo de "
                 f"{_numero(1000*(4*m0+delta)/caso.vao)} kN do diagrama uniforme. "
                 "Confira se a leitura se refere ao mesmo tramo e à mesma combinação. "
                 "A verificação conserva o maior valor informado.")
    return _diagrama("Tabela L.1 • carga uniforme", "(4 M0 + |Me − Md|) / L",
                     caso.vao, 4*m0+delta, inferior, .005, caso.vsd,
                     m0_kNm=m0, delta_apoios_kNm=delta, aviso_superior=aviso)


def teto_cb_obra(trecho, v):
    """Teto necessário em 5.4.2.3 a, Rm = 1, sem binário interno.

    Para um pico absoluto em p, |Mi|/Mp >= máx(0, 1 - V |xi-p| / Mp).
    Como Mp >= MSd, substituir Mp por MSd só diminui esse limite. A soma
    ponderada é linear por partes em p. Avaliar extremidades e quebras
    encontra o menor denominador possível sem presumir a posição do pico.
    """
    if trecho.get("metodo") != CENTRO or trecho.get("cb", 1) <= 1 or v is None:
        return None
    m = racional(trecho["msd"])
    if m <= 0:
        return None
    k = racional(v)*racional(trecho["lb"])/(4000*m)
    pontos = {0, 1, 2, 3, 4}  # abscissa em quartos do comprimento destravado
    if k:
        pontos.update(x for i in (1, 2, 3) for x in (i-1/k, i+1/k) if 0 < x < 4)
    def soma(p):
        return sum(w*max(0, 1-k*abs(p-i)) for i,w in enumerate((3,4,3),1))
    teto = 25/(racional(5)+2*min(map(soma, pontos)))
    return float(teto) if trecho["cb"] > float(teto) else None


def conferir_cortante_obra(trecho, v, conv=1., *, incluir_parcial=False):
    """Limite de equilíbrio entre leituras ou cortante do diagrama tabelado.

    Na seleção explícita, Lb delimita o diagrama simples daquele trecho.
    Sob q, M = q Lb²/8 e V = q Lb/2. Sob P central, M = P Lb/4 e V = P/2.
    Não se infere o vão de execução por Lb em nenhum outro método.
    No formulário parcial, o diagrama permite verificar um mínimo antes
    de receber o pico do modelo, que continua obrigatório.
    """
    if v is None and not incluir_parcial:
        return None
    if trecho["metodo"] == TRACIONADA:
        # M1, MCL e M2 têm sinal e pertencem ao mesmo trecho e combinação.
        # Não se presume que o maior momento positivo informado em outro
        # trecho da obra coincida com o centro deste intervalo.
        m1, mc, m2, lb = (trecho.get(k) for k in ("m1", "mcl", "m2", "lb"))
        if not lb or lb <= 0 or m1 is None:
            return None
        if mc is None or m2 is None:
            if not incluir_parcial or (mc is None and m2 is None):
                return None
            outro, fator, nome = (m2,1,"M2") if mc is None else (mc,2,"MCL")
            dm = float(abs(racional(outro)-racional(m1)))
            formula = ("2 |MCL − M1|" if fator==2 else "|M2 − M1|")+" / Lb"
            return _diagrama("5.4.2.4 a • equilíbrio parcial de M1 a "+nome,
                             formula,lb,fator*dm,fator*max(0.,dm-.001*conv),.0005,v,
                             delta_m_max_kNm=dm,metades=[],parcial=True)
        variacoes = [abs(mc-m1), abs(m2-mc)]
        maior = max(variacoes)
        # ΔM usa duas leituras de momento. Trabalhar com Lb inteiro, para
        # contabilizar só uma vez a incerteza de 0,0005 mm no comprimento.
        eq = _diagrama("5.4.2.4 a • equilíbrio das duas metades de Lb",
                       "2 máx(|MCL − M1|, |M2 − MCL|) / Lb", lb,
                       2*maior, 2*max(0.,maior-.001*conv), .0005, v,
                       delta_m_max_kNm=maior, metades=[2000*dm/lb for dm in variacoes])
        if eq["bloqueia"]:
            eq["mensagem"] = ("Sem binário intermediário, cada metade de Lb exige um "
                              "cortante máximo em módulo de pelo menos "
                              f"{_numero(eq['metades'][0])} kN (M1 a MCL) e "
                              f"{_numero(eq['metades'][1])} kN (MCL a M2), respectivamente. "
                              f"Foram informados {_numero(v)} kN. Confira Lb, M1, MCL, M2 "
                              "e o pico de |VSd| da mesma combinação no Robot.")
        aumento = _aumento_cortante([(0.,m1),(lb/2,mc),(lb,m2)], 0., lb, .001*conv, erro_x=0.)
        if aumento:
            eq.update(aumento_cortante=aumento, bloqueia=True,
                      mensagem=(eq["mensagem"]+" "+_avisar_aumento(aumento, obra=True)).strip())
        return eq
    padrao = trecho.get("diagrama")
    if (trecho["metodo"] != TOPO or trecho["mesa"] != "superior"
            or padrao not in (UNIFORME, CENTRAL)):
        return None
    fator, carga = (4, "carga uniforme") if padrao == UNIFORME else (2, "força central")
    m = trecho["msd"]
    # Tanto o momento na unidade escolhida quanto Lb em mm têm três casas.
    return _diagrama("SN003b, Tabela 3.2 • "+carga, f"{fator} MSd / Lb", trecho["lb"],
                     fator*m, fator*max(0., m-.0005*conv), .0005, v, msd_kNm=m, fator=fator)


def conflito_cargas_l1(apoios, cargas_concentradas):
    """A confirmação de qualquer apoio vale para a combinação principal inteira."""
    if cargas_concentradas and _uniforme_confirmada(apoios):
        return ("Cdist • A carga uniforme da Tabela L.1 é incompatível com a força concentrada "
                "declarada no caso principal, mesmo no pico ou com momento igual ao da parábola. "
                "Confira a combinação. Se houver força concentrada, use Mcr com distorção "
                "para o carregamento real (ABNT NBR 8800, L.2.5).")
    return ""


def conferir_equilibrio(caso, apoios=None, criticas=(), internos=(), *, conv=1.,
                        cargas_concentradas=False):
    """Recebe um Caso já validado e leituras do mesmo diagrama, em mm, kN e kN·m.

    Os momentos de apoio vêm em módulo. As ordenadas nos travamentos já têm
    sinal. As leituras em criticas não identificam o tipo de ação. Declare em
    cargas_concentradas se há força pontual nesta combinação, inclusive no pico.
    Retorna somente dados serializáveis e nunca substitui o VSd adotado.
    """
    apoios = apoios or {}
    pontos, leituras = _pontos(caso, apoios, criticas, internos)
    # Só a declaração de carga uniforme permite reconstruir a parábola.
    uniforme = not caso.largura_por_vao and _uniforme_confirmada(apoios)
    diagrama = None
    posicao_incompativel = ""
    conflito_cargas = conflito_cargas_l1(apoios, cargas_concentradas) if uniforme else ""
    if uniforme:
        try:
            diagrama = _uniforme_l1(caso, apoios, conv, leituras)
        except PosicaoL1Incompativel as erro:
            posicao_incompativel = str(erro)
        except ValueError:
            # resultados_apoio já registra a pendência da Tabela L.1. Não
            # extrapolar o método quando faltam apoios ou o diagrama diverge.
            pass
    divergencias = []
    if diagrama:
        ordenadas = [ordenada_l1(local, x, lido, apoios, caso.vao, caso.nulo_esq, caso.x_max,
                                 caso.fim_positivo, caso.msd, conv) for local,x,lido in leituras]
        diagrama["ordenadas"] = [d for d in ordenadas if d is not None]
        divergencias = [d for d in diagrama["ordenadas"] if d["bloqueia"]]
        diagrama["secantes_parabola"] = not (divergencias or conflito_cargas)
        delta = apoios["esquerdo"]["msd"] - apoios["direito"]["msd"]
    # As entradas do caso biapoiado têm duas casas e as do contínuo, três.
    # Reserva de meia unidade da última casa por leitura (dois M, dois x, um V).
    passo = .01 if caso.largura_por_vao else .001
    erro_m = passo*conv
    v = caso.vsd
    trechos = []
    critico = None
    conflitos = []
    # Diferenças residuais de representação de coordenadas calculadas
    # (subtração e ponto médio) não constituem um trecho de viga.
    erro_binario = 4*ulp(float(caso.vao))
    maior_secante = 0.
    for i, j in combinations(range(len(pontos)), 2):
        a, ma = pontos[i]
        b, mb = pontos[j]
        dx, dm = b-a, abs(mb-ma)
        if dx <= erro_binario:
            if dm > erro_m + 1e-9:
                conflitos.append(a)
            continue
        # Conferir também pares não adjacentes. Assim, o arredondamento de
        # várias seções próximas não se acumula para encobrir um excesso.
        if diagrama and diagrama["secantes_parabola"]:
            # O zero pode vir arredondado ao mm e a contenção a 0,001 mm.
            # Na parábola validada, a secante é a derivada no ponto médio.
            # Evita dividir diferenças de leituras arredondadas por dx ínfimo.
            minimo = 1000*abs(4*diagrama["m0_kNm"]*(1-(a+b)/caso.vao) + delta)/caso.vao
            dm = minimo*dx/1000
        else:
            dx,dm,minimo = secante_diagrama(a,ma,b,mb)
        limite = 1000*max(0., dm-erro_m)/(dx+passo)
        maior_secante = max(maior_secante, minimo)
        t = dict(inicio_mm=a, fim_mm=b, delta_m_kNm=dm, v_min_kN=minimo, limite_kN=limite)
        if j == i+1:
            trechos.append(t)
        if critico is None or (limite, minimo) > (critico["limite_kN"], critico["v_min_kN"]):
            critico = t
    mensagem = ""
    if diagrama and diagrama["bloqueia"]:
        mensagem = diagrama["mensagem"]
    elif conflitos:
        mensagem = (f"Há momentos diferentes em x = {_numero(conflitos[0])} mm. "
                    "Confira os valores e eventuais saltos no diagrama.")
    elif v is None:
        mensagem = "Informe o cortante máximo do vão na mesma combinação."
    elif critico["limite_kN"] > v + passo/2 + 1e-9 or (v == 0 and caso.msd > 0):
        mensagem = (f"Entre x = {_numero(critico['inicio_mm'])} e {_numero(critico['fim_mm'])} mm, "
                    f"|ΔM|/Δx = {_numero(critico['v_min_kN'])} kN supera o cortante máximo "
                    f"informado de {_numero(v)} kN. Confira o maior |VSd| do vão e os momentos "
                    "da mesma combinação. Evite misturar extremos de envoltórias.")
        if not uniforme:
            mensagem += " Se houver binário aplicado, documente o equilíbrio do trecho."
    if divergencias:
        mensagem = (mensagem+" "+aviso_ordenada(divergencias[0],conv)).strip()
        if len(divergencias)>1:
            mensagem += f" Total de leituras incompatíveis: {len(divergencias)}."
        diagrama.update(bloqueia=True, mensagem=mensagem)
    if posicao_incompativel:
        mensagem = posicao_incompativel
    if conflito_cargas:
        mensagem = (conflito_cargas+" "+mensagem).strip()
        if diagrama:
            diagrama.update(bloqueia=True, mensagem=mensagem)
    elif uniforme and mensagem and not posicao_incompativel:
        mensagem += (" A carga uniforme da Tabela L.1 exclui binários intermediários. "
                     "Para outro diagrama, informe Mcr com distorção.")
    # Com carga uniforme declarada, a parábola exata já conferiu cada
    # ordenada e o diagrama não admite a exceção de um binário intermediário.
    aumentos = [] if uniforme else _aumentos_no_lb(caso, apoios, internos, pontos, erro_m)
    if aumentos:
        mensagem = (mensagem+" "+_avisar_aumento(aumentos[0])).strip()
        if len(aumentos) > 1:
            mensagem += f" Total de trechos incompatíveis com 5.4.2.4 a: {len(aumentos)}."
    # No tramo contínuo, a ausência de leituras não equivale a dois zeros.
    apoios_nulos = caso.largura_por_vao or all(
        apoios.get(lado, {}).get("msd") == 0 for lado in ("esquerdo", "direito"))
    pico_nulo = (apoios_nulos and caso.nulo_esq == 0 and caso.fim_positivo == caso.vao
                 and caso.msd == 0 and v is not None and v > 0)
    if pico_nulo:
        vinculo = "na biapoiada" if caso.largura_por_vao else "no tramo contínuo com momentos nulos nos dois apoios"
        mensagem = (f"Momento positivo máximo nulo e |VSd| maior que zero {vinculo}. "
                    "Sem inversão, M é nulo em todo o vão e dM/dx = V exige V nulo. "
                    "Um binário com salto de momento também contradiz esse diagrama. "
                    "Confira a combinação, a precisão dos esforços e os limites da região positiva. "
                    + mensagem).strip()
    # Um binário pode justificar um salto, mas não valida a contagem além de um zero.
    zeros = [x for local,x,m in leituras if local == "Seção crítica" and m == 0]
    if zeros:
        mensagem = (aviso_zero_interno(zeros[0])+" "+mensagem).strip()
    bloqueia = pico_nulo or bool(zeros) or (bool(mensagem) and uniforme)
    secante = maior_secante
    return dict(v_informado_kN=v, v_min_kN=max(secante, diagrama["v_min_kN"] if diagrama else 0.),
                v_secante_kN=secante, diagrama=diagrama, bloqueia=bloqueia,
                tolerancia_v_kN=passo/2, critico=critico, pontos=[dict(x_mm=x, m_kNm=m) for x,m in pontos],
                trechos=trechos, aumentos_cortante=aumentos, cargas_concentradas=bool(cargas_concentradas),
                exige_justificativa=bool(mensagem) and not bloqueia, mensagem=mensagem)
