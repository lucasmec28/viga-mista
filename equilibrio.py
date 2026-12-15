"""Coerência entre momento e cortante do caso principal de ELU após a cura.

Pela estática de vigas, sem binários aplicados no intervalo, ΔM = ∫ V dx,
a menos da convenção de sinais. Logo |ΔM| ≤ |V|max Δx. Uma força pontual
altera V, mas não produz salto de M. A condição é necessária e não reconstrói
o cortante de projeto. As linhas do lote de interação são outras combinações.

Ver Purdue University, Statics, Review notes, seção 10.
https://www.purdue.edu/freeform/statics/wp-content/uploads/sites/13/2019/12/Review-notesPractice-exam-solutions.pdf#page=11
"""
from itertools import combinations
from math import isfinite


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


def conferir_equilibrio(caso, apoios=None, criticas=(), internos=()):
    """Recebe um Caso já validado e leituras do mesmo diagrama, em mm, kN e kN·m.

    Os momentos de apoio vêm em módulo. As ordenadas nos travamentos já têm
    sinal. Retorna somente dados serializáveis e nunca substitui o VSd adotado.
    """
    pontos = _pontos(caso, apoios or {}, criticas, internos)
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
    mensagem = ""
    if conflitos:
        mensagem = (f"Há momentos diferentes em x = {_numero(conflitos[0])} mm. "
                    "Confira os valores e eventuais saltos no diagrama.")
    elif critico["limite_kN"] > v + passo/2 + 1e-9 or (v == 0 and caso.msd > 0):
        mensagem = (f"Entre x = {_numero(critico['inicio_mm'])} e {_numero(critico['fim_mm'])} mm, "
                    f"|ΔM|/Δx = {_numero(critico['v_min_kN'])} kN supera o cortante máximo "
                    f"informado de {_numero(v)} kN. Confira o maior |VSd| do vão e os momentos "
                    "da mesma combinação. Evite misturar extremos de envoltórias. "
                    "Se houver binário aplicado, documente o equilíbrio do trecho.")
    return dict(v_informado_kN=v, v_min_kN=max(t["v_min_kN"] for t in trechos),
                tolerancia_v_kN=passo/2, critico=critico, pontos=[dict(x_mm=x, m_kNm=m) for x,m in pontos],
                trechos=trechos, exige_justificativa=bool(mensagem), mensagem=mensagem)
