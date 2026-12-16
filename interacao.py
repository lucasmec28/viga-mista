"""Verificação adicional dos trechos positivos do ELU por combinação."""
import csv
from dataclasses import replace
from io import StringIO
from fractions import Fraction
from decimal import Decimal, localcontext
from math import ceil, isfinite, nextafter
from collections import defaultdict
from bisect import bisect_left, bisect_right
from formatacao import decimal_br

MODELO = "combinacao;zero_esq_mm;pico_mm;zero_dir_mm;msd_kNm\n"
MODELO_CORTE = MODELO.rstrip() + ";vsd_kN\n"
MODELO_BINARIO = MODELO_CORTE.rstrip() + ";binario\n"
TOL = 1e-7
REFERENCIA = "L.2.3.1.1.2"

def normalizar_lote(texto):
    """Mesmo CSV na leitura, nas assinaturas e na exportação, inclusive colagens do Excel."""
    inicio, fim = 0, len(texto)
    while inicio < fim and (texto[inicio].isspace() or texto[inicio] == "\ufeff"):
        inicio += 1
    while fim > inicio and (texto[fim-1].isspace() or texto[fim-1] == "\ufeff"):
        fim -= 1
    return texto[inicio:fim]


def linhas_csv(conteudo):
    """Aceita CR, LF e CRLF com a mesma validação nos lotes ELU e no ELS."""
    leitor = csv.reader(StringIO(conteudo.lstrip("\ufeff"), newline=""), delimiter=";", strict=True)
    try:
        for linha in leitor:
            yield leitor.line_num, linha
    except csv.Error as erro:
        raise ValueError(f"CSV inválido na linha {leitor.line_num}. Confira aspas e tamanho dos campos.") from erro


def contar(ordenadas, a, b, grupo):
    return (bisect_left(ordenadas, b-TOL) - bisect_right(ordenadas, a+TOL))*grupo if b-a>2*TOL else 0


def _forca(valor):
    # Valores do núcleo podem conservar a fração anterior à conversão para float.
    if hasattr(valor, "fracao"):
        return valor.fracao
    return Fraction(str(valor))


def minimo_inteiro(fhd, q, minimo=1.):
    """Teto sem tolerância, com os decimais de cálculo das forças em kN."""
    return ceil(Fraction(str(minimo)) * _forca(fhd) / _forca(q))


def operandos_contagem(forca, resistencia):
    """Decimais legíveis que preservam o quociente e o teto na tela e no Word."""
    f, q = _forca(forca), _forca(resistencia)
    razao = f/q
    n = ceil(razao)
    digitos = 6
    while razao != n and round(razao, digitos) in (n-1, n):
        digitos += 1
    alvo = round(razao, digitos)
    # Comparações racionais evitam a falsa igualdade perto de um inteiro.
    # As quantidades calculadas têm magnitude limitada pelos campos da viga.
    with localcontext() as contexto:
        contexto.prec = max(80, digitos+24)
        def dec(x):
            return Decimal(x.numerator)/Decimal(x.denominator)
        for casas in range(2, contexto.prec-8):
            a, b = round(f, casas), round(q, casas)
            if b > 0 and ceil(a/b) == n and round(a/b, digitos) == alvo and (razao != n or a == n*b):
                return dec(a), dec(b), casas, dec(alvo), digitos, razao == n
        # Se houver uma razão inteira entre dízimas, preservar a igualdade.
        if razao == n:
            divisor = dec(q)
            return n*divisor, divisor, contexto.prec-8, dec(alvo), digitos, True
        return dec(f), dec(q), contexto.prec-8, dec(alvo), digitos, False


def resumo_interacao_completa(n_integral, grupo):
    estacoes = (n_integral+grupo-1)//grupo
    texto = f"Interação completa por trecho · mínimo teórico de {n_integral} pinos pelo quociente Fhd/QRd arredondado para cima."
    if grupo > 1:
        texto += f" Com {grupo} pinos por estação, o mínimo corresponde a {estacoes} estações inteiras ({grupo*estacoes} pinos)."
    return texto


def aviso_espaco(c, trechos):
    """Sinaliza restrições demonstradas sem alterar o resultado da verificação."""
    sem_espaco = [t for t in trechos if t.get("minimo_estacoes") is not None
                  and t["minimo_estacoes"] > t["limite_estacoes"]]
    if not sem_espaco:
        return ""
    t = max(sem_espaco, key=lambda t:t["minimo_estacoes"]-t["limite_estacoes"])
    origem = ("nervuras da malha nominal" if not c.paralelo and not c.estacoes_reais
              and c.passo_nervuras is not None else "espaçamento longitudinal mínimo")
    return (f"Trechos sem espaço para o grupo adotado · {len(sem_espaco)}. "
            f"Maior déficit em {t.get('combinacao','Caso principal')}, lado {t['lado']}, "
            f"de {decimal_br(t['inicio_mm'])} a {decimal_br(t['fim_mm'])} mm. "
            f"Estações necessárias · {t['minimo_estacoes']}. Limite pelo arranjo · {t['limite_estacoes']} ({origem}). "
            "Reveja a distribuição e recalcule o QRd, a interação e o detalhamento.")


def por_lado(e, pico, d, ne, nd, q, fhd, minimo, n_estudo=None):
    """Usa a mesma decisão inteira para os dois lados e para o lote ELU."""
    n_req = minimo_inteiro(fhd, q, minimo)
    razao = _forca(q) / _forca(fhd)
    lados = []
    for lado,a,b,n in (("esquerdo",e,pico,ne),("direito",pico,d,nd)):
        exato = min(1, n*razao)
        eta = float(exato)
        # No limite entre dois floats, não exibir igualdade se faltar força.
        if eta == 1 and exato < 1:
            eta = nextafter(1., 0.)
        if eta == minimo and n < n_req:
            eta = nextafter(eta, 0.)
        lados.append(dict(lado=lado, inicio_mm=a, fim_mm=b, n=n, minimo_pinos=n_req,
                          eta=eta, minimo=minimo, atende=n>=n_req, n_estudo=n_estudo))
    return lados

def ler_regioes(conteudo, vao):
    return ler_lote(conteudo, vao)[0]


def avisar_linha(erro, pendencias):
    """Leitura estrita por padrão. A tela pode manter resultados parciais com bloqueio."""
    if pendencias is None:
        raise erro
    if len(pendencias) < 10:
        pendencias.append(str(erro))
    elif len(pendencias) == 10:
        pendencias.append("Há outros erros no CSV. Corrija as linhas indicadas e confira o lote novamente.")


def linhas_diagnosticadas(leitor, pendencias):
    quantidade = 0
    try:
        for numero, linha in leitor:
            if not any(c.strip() for c in linha):
                continue
            quantidade += 1
            if quantidade > 3000:
                raise ValueError(f"Confira o limite de 3.000 linhas de dados. Linha {numero}.")
            yield numero, linha
    except ValueError as erro:
        # Após aspas mal fechadas não é possível identificar com segurança a linha seguinte.
        avisar_linha(erro, pendencias)


def _regiao(numero, linha, campos, vao):
    if len(linha) != len(campos):
        raise ValueError(f"Confira as colunas do cabeçalho. Linha {numero}.")
    comb=linha[0].strip()
    if not comb or len(comb)>80 or any(ord(ch)<32 for ch in comb):
        raise ValueError(f"Identifique a combinação na linha {numero}.")
    try:
        e,p,d,m = (float(s.replace(",", ".")) for s in linha[1:5])
        v = float(linha[5].replace(",", ".")) if len(linha)>5 and linha[5].strip() else None
    except ValueError as erro:
        raise ValueError(f"Valor numérico inválido na linha {numero}.") from erro
    if not all(map(isfinite,(e,p,d,m))) or not (0<=e<p<d<=vao and 0<m<=1e6):
        raise ValueError(f"Confira zeros, pico, vão e momento positivo (kN·m), linha {numero}.")
    if min(p-e, d-p) <= TOL:
        raise ValueError(f"Separe os zeros e o pico em mais de {TOL:g} mm na linha {numero}.")
    if v is not None:
        if not isfinite(v) or not 0<=v<=1e9:
            raise ValueError(f"Use o módulo do cortante máximo em kN na linha {numero}.")
    flag = linha[6].strip().lower() if len(linha) == 7 else ""
    if flag not in ("sim", "não", "nao", ""):
        raise ValueError(f"Na coluna binario use sim ou não. Linha {numero}.")
    return (comb,e,p,d,m), v, flag == "sim"


def ler_lote(conteudo, vao, *, pendencias=None):
    """A lista de pendências, quando fornecida, impede fechar um lote parcial."""
    if len(conteudo.encode("utf-8")) > 300_000:
        raise ValueError("A tabela ELU excede 300 kB.")
    leitor = linhas_csv(normalizar_lote(conteudo))
    campos = next(leitor, (0, []))[1]
    if campos not in [c.strip().split(";") for c in (MODELO, MODELO_CORTE, MODELO_BINARIO)]:
        raise ValueError("Use o cabeçalho do modelo ELU. A sexta coluna é vsd_kN e a sétima, opcional, é binario.")
    regioes, cortes, binarios, continuas = [], {}, set(), set()
    ordenadas = defaultdict(list)
    for numero, linha in linhas_diagnosticadas(leitor, pendencias):
        try:
            regiao, v, salto = _regiao(numero, linha, campos, vao)
        except ValueError as erro:
            avisar_linha(erro, pendencias)
            continue
        comb,e,p,d,m = regiao
        if v is not None:
            if comb in cortes and v != cortes[comb]:
                avisar_linha(ValueError(f"{comb} • repita o mesmo máximo de |VSd| do vão em todas as regiões. Linha {numero}."), pendencias)
                v = max(v, cortes[comb])
            cortes[comb] = v
        # Uma declaração vale apenas para a linha lida, inclusive em um
        # lote com picos coincidentes, ainda em diagnóstico provisório.
        (binarios if salto else continuas).add(regiao)
        regioes.append(regiao)
        ordenadas[comb].append((e,d))
    if not regioes and not pendencias:
        raise ValueError("Nenhuma região positiva ELU foi informada.")
    for comb, limites in ordenadas.items():
        limites.sort()
        if any(d>e+TOL for (_,d),(e,_) in zip(limites,limites[1:])):
            avisar_linha(ValueError(f"Regiões positivas duplicadas ou sobrepostas na combinação {comb}. "
                                    "Verificações provisórias por linha distinta. Corrija o CSV."), pendencias)
    # Flexão, interação e cortante independem de como o projeto resolverá a sobreposição.
    # Não somar esforços nem contar duas vezes uma linha idêntica.
    regioes = list(dict.fromkeys(regioes))
    if binarios & continuas:
        avisar_linha(ValueError("Há declarações conflitantes de binário na mesma região. "
                                "A linha sem salto mantém a verificação provisória por secantes."), pendencias)
        binarios -= continuas
    return regioes, cortes, binarios


def verificar_lote(caso, regioes, *, pendencias=None, incluir_sem_mrd=False):
    """Refaz flexão positiva e interação com os dados de cada região, sem misturar extremos."""
    from calculo import verifica, InteracaoSemFlexao
    linhas = []
    for comb,e,p,d,m in regioes:
        try:
            r=verifica(replace(caso,nulo_esq=e,x_max=p,nulo_dir=d,msd=m),parcial_sem_vsd=True)
        except ValueError as erro:
            avisar_linha(ValueError(f"{comb}, região {e:g}–{d:g} mm • {erro}"), pendencias)
            if not incluir_sem_mrd or not isinstance(erro, InteracaoSemFlexao):
                continue
            r = erro.dados
        for trecho in r["interacao_trechos"]:
            linhas.append(dict(combinacao=comb,pico_mm=p,msd_kNm=m,mrd_kNm=r["mrd"],
                               qrd_kN=r["q"], fhd_kN=r["fhd"], b_efetiva_mm=r["b"],
                               b_esq_mm=r["b_esq"], b_dir_mm=r["b_dir"], **trecho))
    return linhas

MODELO_CRITICAS = "combinacao;pico_mm;secao_mm;msd_kNm\n"


def aviso_zero_interno(x):
    return (f"M = 0 em x = {decimal_br(x, 0)} mm no interior da região positiva. "
            "Confira a precisão do diagrama. Se o zero for real, separe as regiões nesse ponto, "
            "mesmo sem mudança de sinal. Informe cada pico com seus zeros adjacentes e reconte os pinos "
            "(ABNT NBR 8800:2024, Anexo L, p. 205 e L.4.3).")


def registrar_secao(posicoes, x):
    """Uma única ordenada por abscissa na mesma combinação e região positiva."""
    i = bisect_left(posicoes, x)
    if ((i and x - posicoes[i-1] <= TOL)
            or (i < len(posicoes) and posicoes[i] - x <= TOL)):
        local = f"{x:.7f}".rstrip("0").rstrip(".").replace(".", ",")
        raise ValueError(f"Seção repetida em x = {local} mm. Informe o momento uma única vez "
                         "para esta combinação. Separe combinações diferentes no lote ELU.")
    posicoes.insert(i, x)


def _ambiguas(leituras):
    """Não escolher o primeiro momento em caso de conflito na mesma abscissa."""
    pontos = sorted(set(leituras))
    excluir = set()
    for (x, m), (y, n) in zip(pontos, pontos[1:]):
        if y - x <= TOL:
            excluir.update((x, y))
    return excluir


def separar_secoes(entradas, pico, maximo, *, pendencias=None):
    """No diagnóstico parcial conserva seções independentes. Por padrão rejeita erros."""
    posicoes, adicionais, leituras = [], [], []
    coincide = False
    for x, m in entradas:
        leituras.append((x, m))
        try:
            registrar_secao(posicoes, x)
        except ValueError as erro:
            if pendencias is None:
                raise
            pendencias.append(str(erro))
            continue
        if pico is not None and abs(x-pico) <= TOL and maximo is not None:
            if abs(m-maximo) > 1e-6 or (m == 0) != (maximo == 0):
                msg = "O momento na seção coincidente precisa ser igual ao do pico."
                if pendencias is None:
                    raise ValueError(msg)
                pendencias.append(msg)
                continue
            coincide = True
        else:
            adicionais.append((x, m))
    excluir = _ambiguas(leituras)
    return [(x,m) for x,m in adicionais if x not in excluir], coincide and not any(
        abs(x-pico) <= TOL for x in excluir)


def _ler_secao_lote(numero, row, mapa, vistas, pendencias, leituras):
    if len(row)!=4:
        raise ValueError(f"Linha {numero}: use quatro colunas, até 3.000 seções.")
    comb=row[0].strip()
    try:
        pico,x,msd=(float(x.replace(",",".")) for x in row[1:])
    except ValueError as erro:
        raise ValueError(f"Linha {numero}: coordenadas ou momento inválidos.") from erro
    k=(comb,pico)
    if not all(map(isfinite,(pico,x,msd))) or k not in mapa:
        raise ValueError(f"Linha {numero}: use uma combinação e pico da tabela de regiões positivas.")
    if mapa[k] is None:
        raise ValueError(f"Linha {numero} • {comb} • o mesmo pico tem regiões conflitantes. "
                         "Corrija as regiões para identificar a seção crítica.")
    e,d,m=mapa[k]
    if not e<x<d or not 0<=msd<=m:
        raise ValueError(f"Linha {numero}: seção fora da região positiva ou momento incompatível com o pico.")
    if msd == 0:
        avisar_linha(ValueError(f"Linha {numero} • {comb} • {aviso_zero_interno(x)}"), pendencias)
    if min(x-e,d-x) <= TOL:
        raise ValueError(f"Linha {numero} • {comb} • confira a posição coincidente com um limite da região.")
    if abs(x-pico)<=TOL and msd != 0 and abs(msd-m)>1e-6:
        raise ValueError(f"Linha {numero} • {comb} • O momento na seção coincidente precisa ser igual ao do pico.")
    leituras[k].append((x, msd))
    try:
        registrar_secao(vistas[k], x)
    except ValueError as erro:
        raise ValueError(f"Linha {numero} • {comb} • {erro}") from erro
    if abs(x-pico)>TOL:
        return dict(combinacao=comb,pico_mm=pico,secao_mm=x,msd_kNm=msd)


def leituras_lote(regioes, conteudo, *, pendencias=None):
    """Com coleta de pendências, conserva as leituras válidas e o zero interno nas secantes."""
    if len(conteudo.encode("utf-8"))>300_000:
        raise ValueError("Use uma tabela de seções até 300 kB.")
    leitor = linhas_csv(normalizar_lote(conteudo))
    if next(leitor, (0, []))[1]!=MODELO_CRITICAS.strip().split(";"):
        raise ValueError("Use o cabeçalho de seções críticas do lote.")
    mapa = {}
    for comb,e,p,d,m in regioes:
        chave = (comb,p)
        limites = (e,d,m)
        mapa[chave] = limites if mapa.get(chave, limites) == limites else None
    res=[]
    vistas=defaultdict(list)
    leituras=defaultdict(list)
    for numero, row in linhas_diagnosticadas(leitor, pendencias):
        try:
            item = _ler_secao_lote(numero, row, mapa, vistas, pendencias, leituras)
        except ValueError as erro:
            avisar_linha(erro, pendencias)
        else:
            if item is not None:
                res.append(item)
    if not vistas and not pendencias:
        raise ValueError("Nenhuma seção crítica do lote foi informada.")
    excluir = {chave: _ambiguas(pontos) for chave,pontos in leituras.items()}
    return [s for s in res if s["secao_mm"] not in excluir[s["combinacao"],s["pico_mm"]]]


def criticas_lote(caso, regioes, conteudo, mra):
    """L.4.3.1 com QRd constante e leituras da mesma combinação."""
    return verificar_secoes_lote(caso, regioes, leituras_lote(regioes, conteudo), mra)


def verificar_secoes_lote(caso, regioes, leituras, mra, *, pendencias=None):
    """Calcula apenas seções positivas. A leitura nula já gerou pendência na importação."""
    from calculo import verifica, secao_critica
    if not mra or not isfinite(mra) or mra<=0:
        raise ValueError("Informe Ma,Rd para FLA e uma tabela de seções até 300 kB.")
    mapa = {(comb,p):(e,d,m) for comb,e,p,d,m in regioes}
    cache = {}
    res = []
    for item in leituras:
        if item["msd_kNm"] <= 0:
            continue
        k = item["combinacao"],item["pico_mm"]
        try:
            if k not in cache:
                e,d,m = mapa[k]
                c = replace(caso,nulo_esq=e,x_max=k[1],nulo_dir=d,msd=m)
                cache[k] = (c,verifica(c,parcial_sem_vsd=True))
            req,disp = secao_critica(*cache[k],item["secao_mm"],item["msd_kNm"],mra)
        except ValueError as erro:
            avisar_linha(ValueError(f"{k[0]}, seção em {item['secao_mm']:g} mm • {erro}"), pendencias)
            continue
        res.append(dict(item, requeridos=req,disponiveis=disp))
    return res


def trecho_critico(combinacao, e, pico, d, x, req, disp):
    """O zero do ramo analisado não leva a contagem de pinos além do pico."""
    usado, oposto = (e, d) if x < pico else (d, e)
    return dict(combinacao=combinacao, pico_mm=pico, secao_mm=x,
                zero_adotado_mm=usado, zero_oposto_mm=oposto,
                cruza_pico=abs(x-oposto)+TOL < abs(x-usado),
                requeridos=req, disponiveis=disp)


def trechos_lote(regioes, locais):
    limites = {(comb,p):(e,d) for comb,e,p,d,_ in regioes}
    trechos = []
    for local in locais:
        comb, pico = local['combinacao'], local['pico_mm']
        e,d = limites[comb, pico]
        trechos.append(trecho_critico(comb, e, pico, d, local['secao_mm'],
                                      local['requeridos'], local['disponiveis']))
    return trechos
