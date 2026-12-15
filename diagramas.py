"""Integração de diagramas de serviço externos. x em mm, M em kN·m e I em cm⁴."""
import csv
from io import StringIO
from math import isfinite, sqrt
from collections import defaultdict

from calculo import E

MODELO = "fase;xi_mm;xf_mm;mi_kNm;mf_kNm;ix_cm4\n"
FASES = frozenset(("aco", "curta", "longa"))
LIMITE = 200_000

def ler_diagramas(conteudo, vao):
    if len(conteudo.encode("utf-8")) > LIMITE:
        raise ValueError("CSV de diagramas acima de 200 kB.")
    leitor = csv.reader(StringIO(conteudo.lstrip("\ufeff")),delimiter=";")
    cab = next(leitor, [])
    if cab != MODELO.strip().split(";"):
        raise ValueError("Use o cabeçalho e as unidades do modelo CSV.")
    fases = defaultdict(list)
    for linha in leitor:
        if not linha or all(not campo.strip() for campo in linha):
            continue
        if leitor.line_num > 3001 or len(linha) != 6:
            raise ValueError("Confira as seis colunas e o limite de 3.000 linhas.")
        fase = linha[0].strip().lower()
        if fase not in FASES:
            raise ValueError("A coluna fase aceita aco, curta ou longa.")
        try:
            a,b,ma,mb,i = [float(v.replace(",",".")) for v in linha[1:]]
        except ValueError as erro:
            raise ValueError(f"Valor ausente ou inválido na linha {leitor.line_num}.") from erro
        if not all(isfinite(v) for v in (a,b,ma,mb,i)) or not 0<=a<b<=vao or not .01<=i<=1e10 or max(abs(ma),abs(mb))>1e6:
            raise ValueError(f"Trecho ou inércia fora do domínio na linha {leitor.line_num}.")
        # Um gradiente infinito propagaria NaN e o máximo poderia ficar no apoio (0 mm).
        if not isfinite((mb-ma)/(b-a)):
            raise ValueError(f"Confira o comprimento do trecho na linha {leitor.line_num}.")
        fases[fase].append((a,b,ma,mb,i))
    if not fases:
        raise ValueError("O CSV não contém trechos calculáveis.")
    for faixa in fases.values():
        faixa.sort()
        finais = [0.,*(t[1] for t in faixa)]
        if any(abs(t[0]-x)>1e-6 for t,x in zip(faixa,finais)) or abs(finais[-1]-vao)>1e-6:
            raise ValueError("Cada fase informada deve cobrir o mesmo vão inteiro, sem lacunas ou sobreposições.")
    return dict(fases)

def integrar_diagramas(fases, vao):
    """Flecha relativa à corda. M positivo gera deslocamento positivo para baixo."""
    xs=sorted({x for trechos in fases.values() for a,b,*_ in trechos for x in (a,b)})
    curso={ch:0 for ch in fases}
    coef=[]
    theta=0.
    v=0.
    for a,b in zip(xs,xs[1:]):
        l=b-a
        xm=(a+b)/2
        curv=grad=0.
        for ch,trechos in fases.items():
            j=curso[ch]
            while trechos[j][1]<xm and j+1<len(trechos):
                j+=1
            curso[ch]=j
            xa,xb,ma,mb,i=trechos[j]
            f=-100/(E*i)
            m=(mb-ma)/(xb-xa)
            curv+=f*(ma+m*(a-xa))
            grad+=f*m
        coef.append((a,l,v,theta,curv,grad))
        v+=theta*l+curv*l*l/2+grad*l**3/6
        theta+=curv*l+grad*l*l/2
    inclinacao=-v/vao
    crit=[(0.,0.)]
    for a,l,v,theta,curv,grad in coef:
        b=theta+inclinacao
        pts=[0.,l]
        if abs(grad)<1e-18:
            if abs(curv)>1e-18:
                pts.append(-b/curv)
        else:
            d=curv**2-2*grad*b
            if d>=0:
                pts.extend(((-curv+sqrt(d))/grad,(-curv-sqrt(d))/grad))
        crit.extend((a+x,v+inclinacao*a+b*x+curv*x*x/2+grad*x**3/6)
                    for x in pts if 0<=x<=l)
    x,delta=max(crit,key=lambda p:abs(p[1]))
    return dict(abscissa_mm=x,deslocamento_assinado_mm=delta,flecha_mm=abs(delta))
