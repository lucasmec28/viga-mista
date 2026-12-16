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
from math import isfinite, sqrt

from calculo import estacoes_automaticas
from fases import (CENTRAL, CENTRO, DIST_SIMPL, TOPO, TRACIONADA, UNIFORME,
                   PosicaoL1Incompativel, cb_uniforme_l1, cdist_l1)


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
    x = lb if esq else vao-lb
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
        return x, m*(1-(vao-lb)/ext), "secante igual ao máximo de |VSd|, sem salto de momento"
    return x, dados.get("m_extremo"), "leitura do modelo"


def cb_do_trecho(lado, dados, apoios, vao, ze, xmax, zd, msd):
    """Apoios, zeros e pico podem determinar os três quartos de Lb."""
    calculado = controle_cb_l1(lado,dados,apoios,vao,msd)
    if calculado or dados.get("metodo") != CENTRO:
        return calculado
    me, md = (apoios.get(k,{}).get("msd") for k in ("esquerdo","direito"))
    lb = dados.get("lb")
    if (None in (me,md,ze,xmax,zd,msd,lb) or not 0 < lb <= vao
            or not 0 <= ze < xmax < zd <= vao or msd <= 0):
        return None
    a,b = (0.,lb) if lado=="esquerdo" else (vao-lb,vao)
    # Sem interpolação. A única trinca de pontos interiores conhecida por
    # construção consiste em zero, máximo positivo e segundo zero.
    if any(abs(a+lb*i/4-x) > 1e-7 for i,x in enumerate((ze,xmax,zd),1)):
        return None
    m = md if lado=="direito" else me
    oposto = (me if lado=="direito" else md) if lb==vao else dados.get("m_extremo")
    if oposto is None:
        return None
    maximo = max(m,oposto,msd)
    cb = 12.5*maximo/(2.5*maximo+4*msd)
    return dict(inicio_mm=a,fim_mm=b,ma_kNm=0.,mb_kNm=msd,mc_kNm=0.,
                mmax_kNm=maximo,cb_calculado=cb,cb_informado=dados["cb"],
                cb_adotado=min(cb,dados["cb"]),fonte="zeros e pico informados nos quartos de Lb")


def limite_cb_parcial(lado, dados, apoios, vao, ze, xmax, zd, msd, leituras=()):
    """Teto necessário de Cb por 5.4.2.3 a, sem inventar ordenadas.

    O modelo tem máximos negativos nos apoios. O máximo global em módulo
    limita superiormente o do trecho. Como a expressão é crescente em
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
    a = 0. if lado == "esquerdo" else vao-lb
    pontos = [(xmax,msd)] + [(x,m) for x,m in leituras if ze<x<zd and 0<=m<=msd]
    mmax = max(me, md, msd)
    conhecidos = {}
    parcela = 0.
    for i,(chave,peso) in enumerate((("MA",3),("MB",4),("MC",3)),1):
        x = a+lb*i/4
        for pos,m in pontos:
            if abs(x-pos) <= 1e-7:
                conhecidos[chave]=m
                parcela += peso*m
                break
    if not parcela:
        return None
    teto = 12.5*mmax/(2.5*mmax+parcela)
    if dados["cb"] <= teto:
        return None
    return dict(cb_informado=dados["cb"], teto=teto, cb_adotado=1.,
                momentos_conhecidos=conhecidos, soma_ponderada=parcela,
                maximo_global_kNm=mmax, inicio_mm=a, fim_mm=a+lb)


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
        k = 4*cdist_l1(vao, ze, xmax, zd, msd, me, md, conv=conv)["m0_kNm"]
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


def _pontos(caso, apoios, criticas, internos):
    ze, zd = caso.nulo_esq, caso.fim_positivo
    pontos = [(ze, 0.), (caso.x_max, caso.msd), (zd, 0.)]
    leituras = []
    for lado, x, sentido in (("esquerdo", 0., 1), ("direito", caso.vao, -1)):
        apoio = apoios.get(lado, {})
        # No tramo contínuo, não assumir M = 0 para um apoio ainda em branco.
        m = apoio.get("msd")
        if m is not None:
            pontos.append((x, -m))
        elif caso.largura_por_vao:  # biapoiada, inclusive com inversão interna
            pontos.append((x, 0.))
        aco = apoio.get("aco") or {}
        if aco.get("metodo") in (CENTRO,TOPO) and aco.get("m_extremo") is not None:
            leituras.append((f"Apoio {lado} • extremo de Lb",x+sentido*aco["lb"],-aco["m_extremo"]))
        if aco.get("mcl") is not None and aco.get("lb") is not None:
            comp = sentido * aco["lb"]
            # Na análise da mesa livre os extremos podem ter sido reordenados.
            leituras.append((f"Apoio {lado} • M2", x + comp, aco.get("m_outro", aco.get("m2"))))
            leituras.append((f"Apoio {lado} • MCL", x + comp/2, aco["mcl"]))
    for trecho in internos:
        a, b = trecho["inicio_mm"], trecho["fim_mm"]
        leituras.extend((("Contenção inicial", a, trecho["momento_inicio_kNm"]),
                         ("Contenção final", b, trecho["momento_fim_kNm"]),
                         ("MCL interno", (a+b)/2, trecho["mcl"])))
    # A validação da seção crítica sinaliza as ordenadas fora do domínio.
    # Uma seção inválida não elimina a checagem entre os demais pontos.
    leituras.extend(("Seção crítica", x, m) for x, m in criticas if ze < x < zd and 0 <= m <= caso.msd)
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
            intervalos.add((0.,lb) if lado == "esquerdo" else (caso.vao-lb,caso.vao))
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
    for lado, origem, sentido in (("esquerdo", 0., 1), ("direito", caso.vao, -1)):
        # A primeira contenção limita a região ainda a verificar, mesmo se
        # o método de estabilidade escolhido não pedir leitura de MCL.
        lb = (apoios.get(lado,{}).get("aco") or {}).get("lb")
        if lb is not None:
            secoes.append(origem+sentido*lb)
    m0 = cdist_l1(caso.vao, caso.nulo_esq, caso.x_max, caso.fim_positivo, caso.msd,
                  me, md, estacoes=estacoes, secoes=secoes, conv=conv)["m0_kNm"]
    # Para A = Mpos + Me e B = Mpos + Md, 4 M0 + |Me − Md| equivale a
    # 2(max(A,B) + √A √B), crescente nos três momentos. Tomam-se seus
    # limites inferiores (três casas na unidade de entrada) e L + 0,005 mm.
    mp, esq, direita = (max(0., m-.0005*conv) for m in (caso.msd, me, md))
    inferior = 2*(mp+max(esq, direita) + sqrt(mp+esq)*sqrt(mp+direita))
    delta = abs(me-md)
    return _diagrama("Tabela L.1 • carga uniforme", "(4 M0 + |Me − Md|) / L",
                     caso.vao, 4*m0+delta, inferior, .005, caso.vsd,
                     m0_kNm=m0, delta_apoios_kNm=delta)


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
        if None in (m1, mc, m2, lb) or lb <= 0:
            return None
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


def conferir_equilibrio(caso, apoios=None, criticas=(), internos=(), *, conv=1.):
    """Recebe um Caso já validado e leituras do mesmo diagrama, em mm, kN e kN·m.

    Os momentos de apoio vêm em módulo. As ordenadas nos travamentos já têm
    sinal. Retorna somente dados serializáveis e nunca substitui o VSd adotado.
    """
    apoios = apoios or {}
    pontos, leituras = _pontos(caso, apoios, criticas, internos)
    # As entradas do caso biapoiado têm duas casas e as do contínuo, três.
    # Reserva de meia unidade da última casa por leitura (dois M, dois x, um V).
    passo = .01 if caso.largura_por_vao else .001
    erro_m = passo*conv
    v = caso.vsd
    trechos = []
    critico = None
    conflitos = []
    for i, j in combinations(range(len(pontos)), 2):
        a, ma = pontos[i]
        b, mb = pontos[j]
        dx, dm = b-a, abs(mb-ma)
        if dx == 0:
            if dm > erro_m + 1e-9:
                conflitos.append(a)
            continue
        # Conferir também pares não adjacentes. Assim, o arredondamento de
        # várias seções próximas não se acumula para encobrir um excesso.
        minimo = 1000*dm/dx
        limite = 1000*max(0., dm-erro_m)/(dx+passo)
        t = dict(inicio_mm=a, fim_mm=b, delta_m_kNm=dm, v_min_kN=minimo, limite_kN=limite)
        if j == i+1:
            trechos.append(t)
        if critico is None or (limite, minimo) > (critico["limite_kN"], critico["v_min_kN"]):
            critico = t
    # A confirmação em qualquer apoio vale para o tramo inteiro. Sem ela,
    # nem a posição dos zeros nem a simetria do pico provam carga uniforme.
    uniforme = not caso.largura_por_vao and _uniforme_confirmada(apoios)
    diagrama = None
    posicao_incompativel = ""
    if uniforme:
        try:
            diagrama = _uniforme_l1(caso, apoios, conv, leituras)
        except PosicaoL1Incompativel as erro:
            posicao_incompativel = str(erro)
        except ValueError:
            # resultados_apoio já registra a pendência da Tabela L.1. Não
            # extrapolar o método quando faltam apoios ou o diagrama diverge.
            pass
    if diagrama:
        ordenadas = [ordenada_l1(local, x, lido, apoios, caso.vao, caso.nulo_esq, caso.x_max,
                                 caso.fim_positivo, caso.msd, conv) for local,x,lido in leituras]
        diagrama["ordenadas"] = [d for d in ordenadas if d is not None]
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
    if diagrama:
        divergencias = [d for d in diagrama["ordenadas"] if d["bloqueia"]]
        if divergencias:
            mensagem = (mensagem+" "+aviso_ordenada(divergencias[0],conv)).strip()
            if len(divergencias)>1:
                mensagem += f" Total de leituras incompatíveis: {len(divergencias)}."
            diagrama.update(bloqueia=True, mensagem=mensagem)
    if posicao_incompativel:
        mensagem = posicao_incompativel
    elif uniforme and mensagem:
        mensagem += (" A carga uniforme da Tabela L.1 exclui binários intermediários. "
                     "Para outro diagrama, informe Mcr com distorção.")
    # Com carga uniforme declarada, a parábola exata já conferiu cada
    # ordenada e o diagrama não admite a exceção de um binário intermediário.
    aumentos = [] if uniforme else _aumentos_no_lb(caso, apoios, internos, pontos, erro_m)
    if aumentos:
        mensagem = (mensagem+" "+_avisar_aumento(aumentos[0])).strip()
        if len(aumentos) > 1:
            mensagem += f" Total de trechos incompatíveis com 5.4.2.4 a: {len(aumentos)}."
    secante = max(t["v_min_kN"] for t in trechos)
    return dict(v_informado_kN=v, v_min_kN=max(secante, diagrama["v_min_kN"] if diagrama else 0.),
                v_secante_kN=secante, diagrama=diagrama, bloqueia=bool(mensagem) and uniforme,
                tolerancia_v_kN=passo/2, critico=critico, pontos=[dict(x_mm=x, m_kNm=m) for x,m in pontos],
                trechos=trechos, aumentos_cortante=aumentos,
                exige_justificativa=bool(mensagem) and not uniforme, mensagem=mensagem)
