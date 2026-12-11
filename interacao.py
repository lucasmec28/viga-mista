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
    leitor = csv.reader(StringIO(conteudo.lstrip("\ufeff")), delimiter=";")
    if next(leitor, []) != MODELO.strip().split(";"):
        raise ValueError("Use as cinco colunas do modelo ELU, separadas por ponto e vírgula.")
    regioes = []
    ordenadas = defaultdict(list)
    for linha in leitor:
        if not any(c.strip() for c in linha):
            continue
        if len(linha)!=5 or len(regioes)>=3000:
            raise ValueError(f"Confira as cinco colunas e o limite de 3.000 regiões. Linha {leitor.line_num}.")
        comb=linha[0].strip()
        if not comb or len(comb)>80 or any(ord(ch)<32 for ch in comb):
            raise ValueError(f"Identifique a combinação na linha {leitor.line_num}.")
        try:
            e,p,d,m = (float(s.replace(",", ".")) for s in linha[1:])
        except ValueError as erro:
            raise ValueError(f"Valor numérico inválido na linha {leitor.line_num}.") from erro
        if not all(map(isfinite,(e,p,d,m))) or not (0<=e<p<d<=vao and 0<m<=1e6):
            raise ValueError(f"Confira zeros, pico, vão e momento positivo (kN·m), linha {leitor.line_num}.")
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
                               qrd_kN=r["q"], fhd_kN=r["fhd"], b_efetiva_mm=r["b"], **trecho))
    return linhas
