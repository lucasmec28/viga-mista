"""Integração de diagramas de serviço externos. x em mm, M em kN·m e I em cm⁴."""
from math import copysign, fsum, isfinite, sqrt, ulp
from collections import defaultdict

from calculo import E
from interacao import linhas_csv

MODELO = "fase;xi_mm;xf_mm;mi_kNm;mf_kNm;ix_cm4\n"
FASES = frozenset(("aco", "curta", "longa"))
LIMITE = 200_000
TOL_MM = 1e-6  # Resolução numérica das junções na mesma fase.


def _unir_trechos(faixa, vao):
    """Fixa os apoios e usa o fim do trecho anterior como início do seguinte."""
    faixa.sort()
    unidos = []
    inicio = 0.
    for j, (a,b,ma,mb,i,numero) in enumerate(faixa):
        fim = vao if j == len(faixa)-1 else b
        if not inicio-TOL_MM <= a <= inicio+TOL_MM or b < fim-TOL_MM:
            raise ValueError("Cada fase informada deve cobrir o mesmo vão inteiro, sem lacunas "
                             f"ou sobreposições. Confira a linha {numero}.")
        # Verificar a largura original e também a obtida ao unir coordenadas.
        if b <= a+TOL_MM or fim <= inicio+TOL_MM:
            raise ValueError(f"Confira o comprimento do trecho na linha {numero}. "
                             "Use mais de 0,000001 mm. Para um salto de momento, use a mesma "
                             "coordenada no fim de um trecho e no início do seguinte.")
        unidos.append((inicio,fim,ma,mb,i))
        inicio = fim
    return unidos


def ler_diagramas(conteudo, vao):
    if len(conteudo.encode("utf-8")) > LIMITE:
        raise ValueError("CSV de diagramas acima de 200 kB.")
    leitor = linhas_csv(conteudo)
    cab = next(leitor, (0, []))[1]
    if cab != MODELO.strip().split(";"):
        raise ValueError("Use o cabeçalho e as unidades do modelo CSV.")
    fases = defaultdict(list)
    for numero, linha in leitor:
        if not linha or all(not campo.strip() for campo in linha):
            continue
        if numero > 3001 or len(linha) != 6:
            raise ValueError("Confira as seis colunas e o limite de 3.000 linhas.")
        fase = linha[0].strip().lower()
        if fase not in FASES:
            raise ValueError("A coluna fase aceita aco, curta ou longa.")
        try:
            a,b,ma,mb,i = [float(v.replace(",",".")) for v in linha[1:]]
        except ValueError as erro:
            raise ValueError(f"Valor ausente ou inválido na linha {numero}.") from erro
        if not all(isfinite(v) for v in (a,b,ma,mb,i)) or not 0<=a<b<=vao or not .01<=i<=1e10 or max(abs(ma),abs(mb))>1e6:
            raise ValueError(f"Trecho ou inércia fora do domínio na linha {numero}.")
        fases[fase].append((a,b,ma,mb,i,numero))
    if not fases:
        raise ValueError("O CSV não contém trechos calculáveis.")
    return {fase:_unir_trechos(faixa,vao) for fase,faixa in fases.items()}

def momentos_apoios(fases):
    """Soma os incrementos assinados em 0+ e L−, independentemente da malha."""
    def soma(indice, coluna):
        valores = [trechos[indice][coluna] for trechos in fases.values()]
        total = fsum(valores)
        # Desprezar apenas o ruído de cancelamento de cada extremidade.
        return 0. if abs(total) <= 8*ulp(max(map(abs, valores), default=0.)) else total

    return {"esquerdo": soma(0, 2), "direito": soma(-1, 3)}


def integrar_diagramas(fases, vao):
    """Flecha relativa à corda. M positivo gera deslocamento positivo para baixo."""
    xs=sorted({x for trechos in fases.values() for a,b,*_ in trechos for x in (a,b)})
    curso={ch:0 for ch in fases}
    coef=[]
    theta=0.
    v=0.
    for a,b in zip(xs,xs[1:]):
        l=b-a
        curv=grad=0.
        for ch,trechos in fases.items():
            j=curso[ch]
            # Em malhas de fases distintas o ponto médio pode arredondar
            # para um dos extremos. Selecione o trecho pela borda esquerda.
            while trechos[j][1]<=a and j+1<len(trechos):
                j+=1
            curso[ch]=j
            xa,xb,ma,mb,i=trechos[j]
            if not xa <= a < b <= xb:
                raise ValueError(f"Confira a continuidade dos trechos da fase {ch}.")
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
        if grad == 0:
            if curv != 0:
                pts.append(-b/curv)
        else:
            d=curv**2-2*grad*b
            if d>=0:
                # Evita subtrair números quase iguais em diagramas quase constantes.
                q=-curv-copysign(sqrt(d),curv)
                if q != 0:
                    pts.extend((q/grad,2*b/q))
        crit.extend((a+x,v+inclinacao*a+b*x+curv*x*x/2+grad*x**3/6)
                    for x in pts if 0<=x<=l)
    x,delta=max(crit,key=lambda p:abs(p[1]))
    return dict(abscissa_mm=x,deslocamento_assinado_mm=delta,flecha_mm=abs(delta))
