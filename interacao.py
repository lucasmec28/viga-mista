"""Verificação adicional dos trechos positivos do ELU por combinação."""
import csv
from dataclasses import replace
from io import StringIO
from math import isfinite
from collections import defaultdict
from bisect import bisect_left, bisect_right

MODELO = "combinacao;zero_esq_mm;pico_mm;zero_dir_mm;msd_kNm\n"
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

def por_lado(e, pico, d, ne, nd, q, fhd, minimo):
    from math import ceil
    n_req = max(0, ceil(minimo*fhd/q-1e-10))
    return [dict(lado=lado, inicio_mm=a, fim_mm=b, n=n, minimo_pinos=n_req,
                 eta=min(1.,n*q/fhd), minimo=minimo, atende=n*q/fhd+1e-9>=minimo)
            for lado,a,b,n in (("esquerdo",e,pico,ne),("direito",pico,d,nd))]

def ler_regioes(conteudo, vao):
    """Uma linha por região positiva e combinação; origens em um único tramo."""
    if len(conteudo.encode("utf-8")) > 300_000:
        raise ValueError("A tabela ELU excede 300 kB.")
    leitor = linhas_csv(normalizar_lote(conteudo))
    if next(leitor, (0, []))[1] != MODELO.strip().split(";"):
        raise ValueError("Use as cinco colunas do modelo ELU, separadas por ponto e vírgula.")
    regioes = []
    ordenadas = defaultdict(list)
    for numero, linha in leitor:
        if not any(c.strip() for c in linha):
            continue
        if len(linha)!=5 or len(regioes)>=3000:
            raise ValueError(f"Confira as cinco colunas e o limite de 3.000 regiões. Linha {numero}.")
        comb=linha[0].strip()
        if not comb or len(comb)>80 or any(ord(ch)<32 for ch in comb):
            raise ValueError(f"Identifique a combinação na linha {numero}.")
        try:
            e,p,d,m = (float(s.replace(",", ".")) for s in linha[1:])
        except ValueError as erro:
            raise ValueError(f"Valor numérico inválido na linha {numero}.") from erro
        if not all(map(isfinite,(e,p,d,m))) or not (0<=e<p<d<=vao and 0<m<=1e6):
            raise ValueError(f"Confira zeros, pico, vão e momento positivo (kN·m), linha {numero}.")
        regioes.append((comb,e,p,d,m))
        ordenadas[comb].append((e,d))
    if not regioes:
        raise ValueError("Nenhuma região positiva ELU foi informada.")
    for comb, limites in ordenadas.items():
        limites.sort()
        if any(d>e+TOL for (_,d),(e,_) in zip(limites,limites[1:])):
            raise ValueError(f"Regiões positivas duplicadas ou sobrepostas na combinação {comb}.")
    return regioes

def verificar_lote(caso, regioes):
    """Refaz flexão positiva e interação com os dados de cada região, sem misturar extremos."""
    from calculo import verifica
    linhas = []
    for comb,e,p,d,m in regioes:
        try:
            r=verifica(replace(caso,nulo_esq=e,x_max=p,nulo_dir=d,msd=m))
        except ValueError as erro:
            raise ValueError(f"{comb}, região {e:g}–{d:g} mm: {erro}") from erro
        for trecho in r["interacao_trechos"]:
            linhas.append(dict(combinacao=comb,pico_mm=p,msd_kNm=m,mrd_kNm=r["mrd"],
                               qrd_kN=r["q"], fhd_kN=r["fhd"], b_efetiva_mm=r["b"],
                               b_esq_mm=r["b_esq"], b_dir_mm=r["b_dir"], **trecho))
    return linhas

MODELO_CRITICAS = "combinacao;pico_mm;secao_mm;msd_kNm\n"

def registrar_secao(posicoes, x):
    """Uma única ordenada por abscissa na mesma combinação e região positiva."""
    i = bisect_left(posicoes, x)
    if ((i and x - posicoes[i-1] <= TOL)
            or (i < len(posicoes) and posicoes[i] - x <= TOL)):
        local = f"{x:.7f}".rstrip("0").rstrip(".").replace(".", ",")
        raise ValueError(f"Seção repetida em x = {local} mm. Informe o momento uma única vez "
                         "para esta combinação. Separe combinações diferentes no lote ELU.")
    posicoes.insert(i, x)


def separar_secoes(entradas, pico, maximo):
    """Separa a seção do pico já verificada, sem ocultar duplicações ou conflitos."""
    posicoes, adicionais = [], []
    coincide = False
    for x, m in entradas:
        registrar_secao(posicoes, x)
        if pico is not None and abs(x-pico) <= TOL and maximo is not None:
            if abs(m-maximo) > 1e-6:
                raise ValueError("O momento na seção coincidente precisa ser igual ao do pico.")
            coincide = True
        else:
            adicionais.append((x, m))
    return adicionais, coincide


def criticas_lote(caso, regioes, conteudo, mra):
    """L.4.3.1 com QRd constante; os valores informados são da mesma combinação."""
    from calculo import verifica, secao_critica
    if len(conteudo.encode("utf-8"))>300_000 or not mra or not isfinite(mra) or mra<=0:
        raise ValueError("Informe Ma,Rd para FLA e uma tabela de seções até 300 kB.")
    leitor = linhas_csv(normalizar_lote(conteudo))
    if next(leitor, (0, []))[1]!=MODELO_CRITICAS.strip().split(";"):
        raise ValueError("Use o cabeçalho de seções críticas do lote.")
    mapa={(comb,p):(e,d,m) for comb,e,p,d,m in regioes}
    cache={}
    res=[]
    vistas=defaultdict(list)
    quantidade=0
    for numero, row in leitor:
        if not any(x.strip() for x in row):
            continue
        if len(row)!=4 or quantidade>=3000:
            raise ValueError(f"Linha {numero}: use quatro colunas, até 3.000 seções.")
        comb=row[0].strip()
        try:
            pico,x,msd=(float(x.replace(",",".")) for x in row[1:])
        except ValueError as erro:
            raise ValueError(f"Linha {numero}: coordenadas ou momento inválidos.") from erro
        k=(comb,pico)
        if not all(map(isfinite,(pico,x,msd))) or k not in mapa:
            raise ValueError(f"Linha {numero}: use uma combinação e pico da tabela de regiões positivas.")
        e,d,m=mapa[k]
        if not e<x<d or not 0<=msd<=m:
            raise ValueError(f"Linha {numero}: seção fora da região positiva ou momento incompatível com o pico.")
        try:
            registrar_secao(vistas[k], x)
        except ValueError as erro:
            raise ValueError(f"Linha {numero} • {comb} • {erro}") from erro
        quantidade+=1
        if abs(x-pico)<=TOL:
            if abs(msd-m)>1e-6:
                raise ValueError("O momento na seção coincidente precisa ser igual ao do pico.")
            continue
        if k not in cache:
            c=replace(caso,nulo_esq=e,x_max=pico,nulo_dir=d,msd=m)
            cache[k]=(c,verifica(c))
        req,disp=secao_critica(*cache[k],x,msd,mra)
        res.append(dict(combinacao=comb,pico_mm=pico,secao_mm=x,msd_kNm=msd,requeridos=req,disponiveis=disp))
    if not vistas:
        raise ValueError("Nenhuma seção crítica do lote foi informada.")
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
