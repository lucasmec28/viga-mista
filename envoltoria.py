"""Tensões raras no aço. A rigidez de cada fase é constante na região positiva."""
from math import isfinite

from fechamento import tensoes_elasticas_positivas
from interacao import linhas_csv, normalizar_lote

MODELO = "combinacao;x_mm;pre_kNm;curta_kNm;longa_kNm\n"
AJUDA = ("Para cada mesa, a envoltória procura o maior valor absoluto da tensão somada "
         "na mesma seção e combinação rara. A tensão máxima pode ocorrer entre as estações. "
         "Ver ABNT NBR 8800:2024, L.1.2.1 a L.1.2.3 e L.2.3.2 b. "
         "A interpolação quadrática decorre de dM/dx = V e dV/dx = q para q constante. "
         "Ver Engineering Statics, seção 8.5, Relations between Loading, Shear and Moment.")
ESCOPO = ("A envoltória cobre as combinações raras fornecidas na região positiva, com interação "
          "completa e seção constante por fase. Confirme a largura efetiva, a cobertura das "
          "combinações e a divisão em trechos de carga uniforme ou nula. Verifique à parte "
          "trechos negativos, inversões de sinal, momentos concentrados e cargas não uniformes.")


def _vertice(a, m, b):
    """Com u local entre 0 e 1, f(u) = a + (b-a)u + k u(1-u)."""
    k = 2*((m-a)+(m-b))
    if abs(b-a) < abs(k):
        return (1+(b-a)/k)/2
    return None


def _interpolar(a, m, b, u):
    if u == 0 or u == 1:
        return a if u == 0 else b
    k = 2*((m-a)+(m-b))
    return a*(1-u)+b*u+k*u*(1-u)


def _trechos(pontos):
    for i in range(0, len(pontos)-1, 2):
        yield pontos[i:i+3]


def ler_tensoes(texto, inicio, fim):
    """Cada par de meios-trechos compartilha as três parcelas nas estações."""
    if inicio is None or fim is None or not 0 <= inicio < fim:
        raise ValueError("Defina primeiro os zeros da região positiva do caso principal.")
    if len(texto.encode("utf-8")) > 300_000:
        raise ValueError("A tabela de tensões excede 300 kB.")
    leitor = linhas_csv(normalizar_lote(texto))
    if next(leitor, (0, []))[1] != MODELO.strip().split(";"):
        raise ValueError("Use o cabeçalho do modelo de tensões de serviço em mm e kN·m.")
    combinacoes = {}
    for linha, campos in leitor:
        if not any(s.strip() for s in campos):
            continue
        if len(campos) != 5:
            raise ValueError(f"Informe cinco colunas na linha {linha}.")
        nome = campos[0].strip()
        if not nome or len(nome) > 80 or not nome.isprintable():
            raise ValueError(f"Identifique a combinação na linha {linha}.")
        try:
            x, *momentos = [float(s.replace(",", ".")) for s in campos[1:]]
        except ValueError as erro:
            raise ValueError(f"Confira os números da linha {linha}. Use zero para parcelas ausentes.") from erro
        if not inicio <= x <= fim or any(not 0 <= m <= 1e6 for m in momentos):
            raise ValueError(f"Linha {linha} • use x na região positiva e parcelas de 0 a 10⁶ kN·m.")
        pontos = combinacoes.setdefault(nome, [])
        if pontos and x <= pontos[-1][0]:
            raise ValueError(f"Linha {linha} • ordene x em cada combinação e não repita estações.")
        pontos.append((x, momentos))
    if not combinacoes:
        raise ValueError("Inclua ao menos uma combinação rara.")
    for nome, pontos in combinacoes.items():
        if len(pontos) < 3 or len(pontos)%2 == 0:
            raise ValueError(f"{nome} • informe início, meio e fim do primeiro trecho, depois meio e fim de cada trecho seguinte.")
        if (pontos[0][0], pontos[-1][0]) != (inicio, fim) or any(pontos[0][1]+pontos[-1][1]):
            raise ValueError(f"{nome} • cubra toda a região positiva do caso com momentos nulos nos dois limites.")
        if not any(any(ms) for _, ms in pontos):
            raise ValueError(f"{nome} • a combinação inteira está zerada. Para conferir uma seção nula, use a entrada manual.")
        for (x0, a), (xm, meio), (x1, b) in _trechos(pontos):
            if abs((xm-x0)-(x1-xm)) > 1e-7:
                raise ValueError(f"{nome} • forneça o ponto médio do trecho de {x0:g} a {x1:g} mm.")
            for valores in zip(a, meio, b):
                u = _vertice(*valores)
                if u is not None and _interpolar(*valores, u) < -1e-12*max(valores):
                    raise ValueError(f"{nome} • uma parcela fica negativa entre {x0:g} e {x1:g} mm. Confira os pontos e a divisão dos trechos.")
    return combinacoes


def envoltoria_positiva(c, r, combinacoes):
    """Extremos por mesa sem misturar fases de seções ou combinações diferentes."""
    if r["eta"] != 1:
        raise ValueError("A envoltória das duas mesas exige interação completa. Confira os conectores.")
    criticos = {}
    n = 0
    for nome, pontos in combinacoes.items():
        for (x0, a), (_, meio), (x1, b) in _trechos(pontos):
            n += 1
            tensoes = [tensoes_elasticas_positivas(c, r, m) for m in (a, meio, b)]
            for i, mesa in enumerate(("inferior", "superior")):
                valores = [s[i] for s in tensoes]
                for u in (0., 1., _vertice(*valores)):
                    if u is None:
                        continue
                    # Avaliar os três momentos no MESMO x também no vértice da tensão.
                    ms = [max(0., _interpolar(*v, u)) for v in zip(a, meio, b)]
                    sigma = tensoes_elasticas_positivas(c, r, ms)[i]
                    if not isfinite(sigma):
                        raise ValueError("Tensão fora do intervalo de cálculo. Confira as unidades e a seção.")
                    if mesa not in criticos or abs(sigma) > abs(criticos[mesa]["sigma_MPa"]):
                        criticos[mesa] = dict(combinacao=nome, x_mm=x0+(x1-x0)*u, momentos_kNm=ms,
                                             sigma_MPa=sigma, trecho_mm=[x0, x1], fracao=u,
                                             tensoes_trecho_MPa=valores)
    return dict(combinacoes=len(combinacoes), trechos=n, mesas=criticos)
