"""Coerência entre momento e cortante no ELU após a cura e na concretagem.

Pela estática de vigas, sem binários aplicados no intervalo, ΔM = ∫ V dx,
a menos da convenção de sinais. Logo |ΔM| ≤ |V|max Δx. Uma força pontual
altera V, mas não produz salto de M. A condição é necessária. Nos diagramas
tabelados declarados pelo projetista, a estática também fornece o máximo de
|V| daquele trecho. As linhas do lote de interação são outras combinações.

Ver Purdue University, Statics, Review notes, seção 10.
https://www.purdue.edu/freeform/statics/wp-content/uploads/sites/13/2019/12/Review-notesPractice-exam-solutions.pdf#page=11
"""
from itertools import combinations
from math import isfinite, sqrt

from fases import CENTRAL, DIST_SIMPL, TOPO, UNIFORME, cdist_l1


def _pontos(caso, apoios, criticas, internos):
    ze, zd = caso.nulo_esq, caso.fim_positivo
    pontos = [(ze, 0.), (caso.x_max, caso.msd), (zd, 0.)]
    for lado, x, sentido in (("esquerdo", 0., 1), ("direito", caso.vao, -1)):
        apoio = apoios.get(lado, {})
        # No tramo contínuo, não assumir M = 0 para um apoio ainda em branco.
        m = apoio.get("msd")
        if m is not None:
            pontos.append((x, -m))
        elif caso.largura_por_vao:  # biapoiada, inclusive com inversão interna
            pontos.append((x, 0.))
        aco = apoio.get("aco") or {}
        if aco.get("mcl") is not None and aco.get("lb") is not None:
            comp = sentido * aco["lb"]
            # Na análise da mesa livre os extremos podem ter sido reordenados.
            pontos.append((x + comp, aco.get("m_outro", aco.get("m2"))))
            pontos.append((x + comp/2, aco["mcl"]))
    for trecho in internos:
        a, b = trecho["inicio_mm"], trecho["fim_mm"]
        pontos.extend(((a, trecho["momento_inicio_kNm"]), (b, trecho["momento_fim_kNm"]),
                       ((a+b)/2, trecho["mcl"])))
    # A validação da seção crítica sinaliza as ordenadas fora do domínio.
    # Uma seção inválida não elimina a checagem entre os demais pontos.
    pontos.extend((x, m) for x, m in criticas if ze < x < zd and 0 <= m <= caso.msd)
    return sorted({(x, m) for x, m in pontos if m is not None and isfinite(m) and 0 <= x <= caso.vao})


def _numero(valor):
    return f"{valor:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def _diagrama(origem, formula, comprimento, numerador, inferior, erro_comp, v, **dados):
    """M em kN·m, comprimento em mm. Compara o menor V compatível com o
    arredondamento de M e L ao maior V compatível com as três casas em kN.
    Um valor maior pode abranger outros trechos. Nunca se substitui o VSd.
    """
    minimo = 1000*numerador/comprimento
    limite = 1000*inferior/(comprimento+erro_comp)
    erro_v = .0005
    bloqueia = v == 0 or limite > v + erro_v + 1e-9
    mensagem = ""
    if bloqueia:
        mensagem = (f"{origem} • o diagrama exige |VSd| máximo de pelo menos "
                    f"{_numero(minimo)} kN ({formula}). Foram informados {_numero(v)} kN. "
                    "Confira a combinação, os momentos, o comprimento e o cortante do modelo.")
    return dict(origem=origem, formula=formula, comprimento_mm=comprimento,
                v_min_kN=minimo, limite_kN=limite, v_informado_kN=v, tolerancia_v_kN=erro_v,
                bloqueia=bloqueia, mensagem=mensagem, **dados)


def _uniforme_l1(caso, apoios, conv):
    """M(u) = 4 M0 u(1-u) − Me(1-u) − Md u, u = x/L e apoios em módulo.
    A derivada é linear. O maior módulo ocorre em um dos dois extremos.
    """
    me, md = (apoios.get(lado, {}).get("msd") for lado in ("esquerdo", "direito"))
    m0 = cdist_l1(caso.vao, caso.nulo_esq, caso.x_max, caso.fim_positivo, caso.msd,
                  me, md)["m0_kNm"]
    # Para A = Mpos + Me e B = Mpos + Md, 4 M0 + |Me − Md| equivale a
    # 2(max(A,B) + √A √B), crescente nos três momentos. Tomam-se seus
    # limites inferiores (três casas na unidade de entrada) e L + 0,005 mm.
    mp, esq, direita = (max(0., m-.0005*conv) for m in (caso.msd, me, md))
    inferior = 2*(mp+max(esq, direita) + sqrt(mp+esq)*sqrt(mp+direita))
    delta = abs(me-md)
    return _diagrama("Tabela L.1 • carga uniforme", "(4 M0 + |Me − Md|) / L",
                     caso.vao, 4*m0+delta, inferior, .005, caso.vsd,
                     m0_kNm=m0, delta_apoios_kNm=delta)


def conferir_cortante_obra(trecho, v, conv=1.):
    """Somente os diagramas com extremos nulos de SN003b, Tabela 3.2.

    Na seleção explícita, Lb delimita o diagrama simples daquele trecho.
    Sob q, M = q Lb²/8 e V = q Lb/2. Sob P central, M = P Lb/4 e V = P/2.
    Não se infere o vão de execução por Lb em nenhum outro método.
    """
    padrao = trecho.get("diagrama")
    if (trecho["metodo"] != TOPO or trecho["mesa"] != "superior"
            or padrao not in (UNIFORME, CENTRAL) or v is None):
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
    pontos = _pontos(caso, apoios, criticas, internos)
    # As entradas do caso biapoiado têm duas casas e as do contínuo, três.
    # Reserva de meia unidade da última casa por leitura (dois M, dois x, um V).
    passo = .01 if caso.largura_por_vao else .001
    v = caso.vsd
    trechos = []
    critico = None
    conflitos = []
    for i, j in combinations(range(len(pontos)), 2):
        a, ma = pontos[i]
        b, mb = pontos[j]
        dx, dm = b-a, abs(mb-ma)
        if dx == 0:
            if dm > passo + 1e-9:
                conflitos.append(a)
            continue
        # Conferir também pares não adjacentes. Assim, o arredondamento de
        # várias seções próximas não se acumula para encobrir um excesso.
        minimo = 1000*dm/dx
        limite = 1000*max(0., dm-passo)/(dx+passo)
        t = dict(inicio_mm=a, fim_mm=b, delta_m_kNm=dm, v_min_kN=minimo, limite_kN=limite)
        if j == i+1:
            trechos.append(t)
        if critico is None or (limite, minimo) > (critico["limite_kN"], critico["v_min_kN"]):
            critico = t
    # A confirmação em qualquer apoio vale para o tramo inteiro. Sem ela,
    # nem a posição dos zeros nem a simetria do pico provam carga uniforme.
    uniforme = not caso.largura_por_vao and any(
        a.get("mista", {}).get("metodo") == DIST_SIMPL and a["mista"].get("uniforme")
        for a in apoios.values())
    diagrama = None
    if uniforme:
        try:
            diagrama = _uniforme_l1(caso, apoios, conv)
        except ValueError:
            # resultados_apoio já registra a pendência da Tabela L.1. Não
            # extrapolar o método quando faltam apoios ou o diagrama diverge.
            pass
    mensagem = ""
    if diagrama and diagrama["bloqueia"]:
        mensagem = diagrama["mensagem"]
    elif conflitos:
        mensagem = (f"Há momentos diferentes em x = {_numero(conflitos[0])} mm. "
                    "Confira os valores e eventuais saltos no diagrama.")
    elif critico["limite_kN"] > v + passo/2 + 1e-9 or (v == 0 and caso.msd > 0):
        mensagem = (f"Entre x = {_numero(critico['inicio_mm'])} e {_numero(critico['fim_mm'])} mm, "
                    f"|ΔM|/Δx = {_numero(critico['v_min_kN'])} kN supera o cortante máximo "
                    f"informado de {_numero(v)} kN. Confira o maior |VSd| do vão e os momentos "
                    "da mesma combinação. Evite misturar extremos de envoltórias.")
        if not uniforme:
            mensagem += " Se houver binário aplicado, documente o equilíbrio do trecho."
    if uniforme and mensagem:
        mensagem += (" A carga uniforme da Tabela L.1 exclui binários intermediários. "
                     "Para outro diagrama, informe Mcr com distorção.")
    secante = max(t["v_min_kN"] for t in trechos)
    return dict(v_informado_kN=v, v_min_kN=max(secante, diagrama["v_min_kN"] if diagrama else 0.),
                v_secante_kN=secante, diagrama=diagrama, bloqueia=bool(mensagem) and uniforme,
                tolerancia_v_kN=passo/2, critico=critico, pontos=[dict(x_mm=x, m_kNm=m) for x,m in pontos],
                trechos=trechos, exige_justificativa=bool(mensagem) and not uniforme, mensagem=mensagem)
