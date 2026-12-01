"""Desenhos parametrizados em milímetros. As figuras são comuns ao app e às memórias."""
from io import BytesIO
from threading import Lock

from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle

ACO="#285368"
LAJE="#bed1ce"
PINO="#ad5422"
TEXTO="#213b46"
TRACO="#47756d"
TRAVA = Lock()


def n(v):
    return f"{v:,.1f}".replace(",","_").replace(".",",").replace("_",".")


def png(fig):
    out=BytesIO()
    with TRAVA:
        fig.savefig(out,format="png",dpi=145,facecolor="white",bbox_inches="tight",pad_inches=.12)
    return out.getvalue()


def secao(c):
    p=c.perfil
    fig=Figure(figsize=(8,3.65),layout="constrained")
    ax,dados=fig.subplots(1,2,gridspec_kw={"width_ratios":[1.6,1]})
    hf,topo=c.hf,c.altura_laje
    # Recorte em escala junto à viga. A largura efetiva integral é cotada no quadro.
    janela=max(p.bf*.9,p.d*.70)
    be=min(c.vao/8,c.largura_esq)
    bd=min(c.vao/8,c.largura_dir)
    xe,xd=-min(be,janela),min(bd,janela)
    ax.set_aspect("equal")
    ax.axis("off")
    dados.axis("off")
    for x,y,w,h in [(-p.bf/2,-p.d,p.bf,p.tf),(-p.tw/2,-p.d+p.tf,p.tw,p.d-2*p.tf),(-p.bf/2,-p.tf,p.bf,p.tf)]:
        ax.add_patch(Rectangle((x,y),w,h,facecolor=ACO,edgecolor=ACO))
    if topo>hf:
        ax.add_patch(Rectangle((xe,hf),xd-xe,topo-hf,facecolor=LAJE,edgecolor=TRACO,lw=1))
    base_esq=max(xe,-c.bf_nervura/2) if c.paralelo else xe
    base_dir=min(xd,c.bf_nervura/2) if c.paralelo else xd
    if base_dir>base_esq:
        ax.add_patch(Rectangle((base_esq,0),base_dir-base_esq,hf,facecolor="#e9efeb",edgecolor=TRACO,lw=1))
    # A posição real dentro da mesa e a geometria da cabeça dependem do detalhe de montagem.
    for i in range(c.pinos_linha):
        x=(i-(c.pinos_linha-1)/2)*c.afast_transv
        ax.add_patch(Rectangle((x-c.diametro/2,0),c.diametro,c.altura_pino,facecolor=PINO))
        ax.add_patch(Rectangle((x-.8*c.diametro,c.altura_pino-.3*c.diametro),1.6*c.diametro,.3*c.diametro,facecolor=PINO))
    xdim=-max(p.bf/2,-xe)-.09*p.d
    ax.annotate("",(xdim,0),(xdim,-p.d),arrowprops=dict(arrowstyle="<->",color=TEXTO,lw=.9))
    ax.text(xdim-.014*p.d,-p.d/2,n(p.d),rotation=90,va="center",ha="right",fontsize=9,color=TEXTO)
    ax.set_xlim(min(xdim-p.d*.18,-janela),janela+p.d*.03)
    ax.set_ylim(-p.d*1.08,max(topo,c.altura_pino)+.06*p.d)
    dados.text(.0,.96,"SEÇÃO TRANSVERSAL",fontsize=10,weight="bold",color=ACO,va="top")
    for j,(tit,val) in enumerate([
        ("Largura efetiva E + D",f"{n(be)} + {n(bd)} mm"),
        ("Mesa / alma",f"bf {n(p.bf)}   tf {n(p.tf)}   tw {n(p.tw)} mm"),
        ("Laje / nervura / capa",f"{n(topo)} / {n(hf)} / {n(topo-hf)} mm"),
        ("Pinos por estação",f"{c.pinos_linha} × Ø{c.diametro:g} mm  ·  h = {n(c.altura_pino)} mm"),
        ("Nervuras em relação à viga","Paralelas" if c.paralelo else "Perpendiculares")]):
        y=.80-j*.163
        dados.text(0,y,tit,fontsize=8,color="#536970")
        dados.text(0,y-.073,val,fontsize=9,color=TEXTO)
    fig.text(.02,-.012,"Corte local pelo pino. Contorno da nervura e posição transversal dos pinos esquemáticos.",size=8,color=TEXTO)
    return png(fig)


def longitudinal(c,r):
    fig=Figure(figsize=(8,1.8),layout="constrained")
    ax=fig.subplots()
    ax.axis("off")
    ax.plot([0,c.vao],[0,0],lw=5,color=ACO,solid_capstyle="butt")
    ax.vlines(r["posicoes"],.10,.55,color=PINO,lw=1)
    ax.vlines(c.x_max,-.25,.83,color=TRACO,linestyles="dashed",lw=1.3)
    for x in (0,c.vao):
        ax.plot(x,-.14,marker="^",ms=8,color=ACO)
    ax.text(c.x_max,.94,"M máximo",ha="center",fontsize=9,color=TRACO)
    ax.text(0,-.48,"A  ·  0 mm",ha="left",fontsize=9)
    ax.text(c.vao,-.48,f"B  ·  {n(c.vao)} mm",ha="right",fontsize=9)
    ax.text(.5,-.16,f"{r['ne']} pinos à esquerda   ·   {r['nd']} à direita   ·   passo {n(c.passo)} mm",
            transform=ax.transAxes,ha="center",fontsize=9,color=TEXTO)
    ax.set(xlim=(-.06*c.vao,1.06*c.vao),ylim=(-.60,1.20))
    return png(fig)


def detalhe_deck(c,passo_nervuras):
    """Corte normal às nervuras no pino. Inclinações do trapézio são ilustrativas."""
    fig=Figure(figsize=(8,2.15),layout="constrained")
    ax=fig.subplots()
    ax.axis("off")
    pitch=passo_nervuras
    meio=min(c.bf_nervura,pitch*.88)/2
    alarg=min(.25*meio,(pitch/2-meio)*.7)
    baixo,alto=meio-alarg,meio+alarg
    esq,dir=-.84*pitch,.84*pitch
    caminho=[]
    for k in (-1,0,1):
        centro=k*pitch
        caminho.extend([(centro-alto,c.hf),(centro-baixo,0),(centro+baixo,0),(centro+alto,c.hf)])
    # Recorta o desenho ao meio de duas nervuras adjacentes.
    xs,ys=zip(*caminho)
    ax.fill_between(xs,ys,c.altura_laje,color=LAJE)
    ax.plot(xs,ys,color=ACO,lw=2)
    ax.plot(xs,[c.altura_laje]*len(xs),color=TRACO,lw=1)
    ax.add_patch(Rectangle((-baixo,-c.hf*.14),2*baixo,c.hf*.14,color=ACO))
    ax.add_patch(Rectangle((-c.diametro/2,0),c.diametro,c.altura_pino,facecolor=PINO))
    ax.add_patch(Rectangle((-.8*c.diametro,c.altura_pino-.3*c.diametro),1.6*c.diametro,.3*c.diametro,facecolor=PINO))
    ax.set_xlim(esq,dir)
    ax.set_ylim(-c.hf*.70,max(c.altura_laje,c.altura_pino)*1.35)
    ax.set_aspect("equal",adjustable="box")
    ax.text(0,1.02,f"Passo das nervuras {n(pitch)} mm   ·   hF {n(c.hf)} mm   ·   pino instalado {n(c.altura_pino)} mm",
            transform=ax.transAxes,color=TEXTO,fontsize=9)
    ax.text(0,-.03,f"Projeção acima da fôrma {n(c.altura_pino-c.hf)} mm   ·   cobrimento {n(c.altura_laje-c.altura_pino)} mm",
            transform=ax.transAxes,color=TEXTO,fontsize=9)
    return png(fig)
