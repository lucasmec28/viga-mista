"""Desenhos parametrizados em milímetros. As figuras são comuns ao app e às memórias."""
from io import BytesIO
from threading import Lock

from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle

from calculo import largura_meia_altura
from formatacao import decimal_br

ACO="#285368"
LAJE="#bed1ce"
PINO="#ad5422"
TEXTO="#213b46"
TRACO="#47756d"
TRAVA = Lock()


def n(v):
    decimais=1 if abs(v-round(v,1))<1e-8 else 2
    return f"{v:,.{decimais}f}".replace(",","_").replace(".",",").replace("_",".")


def png(fig):
    out=BytesIO()
    with TRAVA:
        fig.savefig(out,format="png",dpi=145,facecolor="white",bbox_inches="tight",pad_inches=.12)
    return out.getvalue()


def cota_v(ax,x,y0,y1,origem,rotulo,alinha="left"):
    """Linhas de extensão e traços nas extremidades funcionam também para vãos curtos."""
    cor="#344e59"
    ax.plot([x,x],[y0,y1],lw=.8,color=cor)
    for y in (y0,y1):
        ax.plot([origem,x],[y,y],lw=.55,ls=":",color=cor)
        ax.plot(x,y,marker=(2,0,130),ms=7,color=cor,mew=1)
    ax.annotate(rotulo,(x,(y0+y1)/2),xytext=(4 if alinha=="left" else -4,0),
                textcoords="offset points",va="center",ha=alinha,fontsize=8,color=cor,
                bbox=dict(facecolor="white",alpha=.91,edgecolor="none",pad=.5))


def cota_h(ax,x0,x1,y,base,rotulo):
    for x in (x0,x1):
        ax.plot([x,x],[base,y],lw=.6,ls=":",color=TEXTO)
        ax.plot(x,y,marker=(2,0,130),ms=7,color=TEXTO,mew=1)
    ax.plot([x0,x1],[y,y],color=TEXTO,lw=.8)
    ax.annotate(rotulo,((x0+x1)/2,y),xytext=(0,-3),textcoords="offset points",
                ha="center",va="top",fontsize=8,color=TEXTO)


def _pinos(ax,c,eixos):
    """A cabeça é ilustrativa. A ocupação na mesa é medida pelas faces dos fustes."""
    for x in eixos:
        ax.add_patch(Rectangle((x-c.diametro/2,0),c.diametro,c.altura_pino,facecolor=PINO))
        ax.add_patch(Rectangle((x-.8*c.diametro,c.altura_pino-.3*c.diametro),1.6*c.diametro,.3*c.diametro,facecolor=PINO))


def _eixos(c):
    return [(c.desvio_mesa or 0.)+(i-(c.pinos_linha-1)/2)*c.afast_transv for i in range(c.pinos_linha)]


def _meias_larguras(c):
    # Só as cotas conhecidas definem o trapézio. As demais são esquemáticas.
    return ((c.fundo_livre or c.bf_nervura)/2, (c.topo_livre or c.bf_nervura)/2)


def secao(c,largura_definida=True,bordas_mm=(None,None)):
    """Recorte da laje física. Uma borda desconhecida não coincide com o limite de flexão."""
    p=c.perfil
    fig=Figure(figsize=(8.5,4.1),layout="constrained")
    ax,dados=fig.subplots(1,2,gridspec_kw={"width_ratios":[3.4,1]})
    hf,topo=c.hf,c.altura_laje
    # Recorte em escala junto à viga. A largura efetiva integral é cotada no quadro.
    largura_aco=max(p.bf,p.bi)
    janela=max(largura_aco*.9,p.d*.70,*(min(v,p.d*1.1) for v in bordas_mm if v is not None))
    limite=c.base_largura/8 if largura_definida else janela
    be=min(limite,c.largura_esq)
    bd=min(limite,c.largura_dir)
    fis_e,fis_d=(janela if v is None else min(v,janela) for v in bordas_mm)
    xe,xd=-fis_e,fis_d
    ax.set_aspect("equal")
    ax.axis("off")
    dados.axis("off")
    for x,y,w,h in [(-p.bi/2,-p.d,p.bi,p.ti),(-p.tw/2,-p.d+p.ti,p.tw,p.hw),(-p.bf/2,-p.tf,p.bf,p.tf)]:
        ax.add_patch(Rectangle((x,y),w,h,facecolor=ACO,edgecolor=ACO))
    if topo>hf:
        ax.add_patch(Rectangle((xe,hf),xd-xe,topo-hf,facecolor=LAJE,edgecolor=TRACO,lw=1))
    if c.paralelo:
        baixo,alto=_meias_larguras(c)
        centro=(c.desvio_mesa or 0.)-(c.desvio_stud or 0.)
        nervura=Polygon([(centro-alto,hf),(centro-baixo,0),(centro+baixo,0),(centro+alto,hf)],facecolor="#e9efeb",edgecolor=TRACO,lw=1,
                        ls="-" if c.fundo_livre and c.topo_livre else "--")
        ax.add_patch(nervura)
        nervura.set_clip_path(Rectangle((xe,0),xd-xe,hf,transform=ax.transData))
    elif xd>xe:
        ax.add_patch(Rectangle((xe,0),xd-xe,hf,facecolor="#e9efeb",edgecolor=TRACO,lw=1))
    # A posição real dentro da mesa e a geometria da cabeça dependem do detalhe de montagem.
    _pinos(ax,c,_eixos(c))
    if largura_definida and be+bd>0:
        ax.plot([-min(fis_e,be),min(fis_d,bd)],[topo,topo],color="#0063b1",lw=3,solid_capstyle="butt")
    for x,dist in zip((xe,xd),bordas_mm):
        if dist is not None and dist <= janela:
            ax.plot([x,x],[hf if c.paralelo else 0,topo],color=TRACO,lw=1.6)
        else:
            # A extremidade do recorte é apenas uma continuação da laje.
            ax.plot([x,x],[hf if c.paralelo else 0,topo],color="white",lw=2)
    folga=max(p.d,topo)*.12
    xl=min(xe,-largura_aco/2)-folga*.55
    xr=max(xd,largura_aco/2)+folga*.55
    cota_v(ax,xl,-p.d,0,-p.bf/2,"d "+n(p.d),"right")
    cota_v(ax,xl,0,topo,xe,"H "+n(topo),"right")
    cota_v(ax,xr,0,hf,xd,"hF "+n(hf))
    cota_v(ax,xr,hf,topo,xd,"tc "+n(topo-hf))
    ultimo=_eixos(c)[-1]
    xstud=ultimo+c.diametro*.9+folga*.3
    cota_v(ax,xstud,0,c.altura_pino,ultimo+c.diametro/2,"stud "+n(c.altura_pino))
    ax.annotate(f"Ø{c.diametro:g}",(ultimo-c.diametro/2,c.altura_pino*.52),
                xytext=(-24,17),textcoords="offset points",ha="right",size=8,color=PINO,
                arrowprops=dict(arrowstyle="->",lw=.8,color=PINO))
    ax.set_xlim(min(xl-folga*2.1,-xstud),max(xr+folga*2.1,xstud+folga*2.2))
    ax.set_ylim(-p.d*1.08,max(topo,c.altura_pino)+folga)
    dados.text(.0,.96,"SEÇÃO TRANSVERSAL",fontsize=10,weight="bold",color=ACO,va="top")
    cotas=" / ".join(n(v)+" mm" if v is not None else "sem cota" for v in bordas_mm)
    for j,(tit,val) in enumerate([
        ("Eixo à borda física E / D",cotas),
        ("Faixa efetiva E + D · azul",f"{n(be)} + {n(bd)} mm" if largura_definida else "Aguardando pontos de M = 0"),
        ("Mesas b × t (sup. / inf.)",f"{n(p.bf)} × {n(p.tf)} / {n(p.bi)} × {n(p.ti)} mm"),
        ("Alma · espessura",f"{n(p.tw)} mm"),
        ("Laje / nervura / capa",f"{n(topo)} / {n(hf)} / {n(topo-hf)} mm"),
        ("Pinos por estação",f"{c.pinos_linha} × Ø{c.diametro:g} mm  ·  h = {n(c.altura_pino)} mm"),
        ("Largura da nervura bF",f"{decimal_br(c.bf_nervura,1)} mm"),
        ("Projeção / cobrimento",f"{n(c.altura_pino-hf)} / {n(topo-c.altura_pino)} mm"),
        ("Nervuras em relação à viga","Paralelas" if c.paralelo else "Perpendiculares")]):
        y=.86-j*.098
        dados.text(0,y,tit,fontsize=8,color="#536970")
        dados.text(0,y-.052,val,fontsize=9,color=TEXTO)
    fig.text(.02,-.012,"Recorte em mm. Laterais abertas indicam continuidade. H = laje total · hF = nervura · tc = capa · stud = altura soldada.",size=8,color=TEXTO)
    return png(fig)


def longitudinal(c,r):
    fig=Figure(figsize=(8,2.1),layout="constrained")
    ax=fig.subplots()
    ax.axis("off")
    ax.plot([0,c.vao],[0,0],lw=5,color=ACO,solid_capstyle="butt")
    ax.vlines(r["posicoes"],.10,.55,color=PINO,lw=1)
    ax.vlines(c.x_max,-.25,.83,color=TRACO,linestyles="dashed",lw=1.3)
    for x in (0,c.vao):
        if c.largura_por_vao or c.nulo_dir is None:
            ax.plot(x,-.14,marker="^",ms=8,color=ACO)
        else:
            ax.vlines(x,-.28,.32,color=ACO,lw=3)
    if c.nulo_dir is not None:
        for x in (c.nulo_esq,c.fim_positivo):
            ax.vlines(x,-.22,.7,color=ACO,ls=":",lw=1.4)
            ax.annotate(f"M = 0 · {decimal_br(x,1)} mm",(x,.7),xytext=(0,4),textcoords="offset points",ha="center",fontsize=8)
        ax.plot([c.nulo_esq,c.fim_positivo],[-.12,-.12],color=TRACO,lw=2)
    ax.text(c.x_max,.94,"M máximo",ha="center",fontsize=9,color=TRACO)
    ax.text(0,-.48,"A  ·  0 mm",ha="left",fontsize=9)
    ax.text(c.vao,-.48,f"B  ·  {n(c.vao)} mm",ha="right",fontsize=9)
    arranjo = "estações informadas" if c.estacoes_reais else f"passo {decimal_br(c.passo,1)} mm"
    ax.text(.5,-.16,f"{r['ne']} pinos entre o zero esquerdo e M+   ·   {r['nd']} entre M+ e o zero direito   ·   {arranjo}",
            transform=ax.transAxes,ha="center",fontsize=9,color=TEXTO)
    ax.set(xlim=(-.06*c.vao,1.06*c.vao),ylim=(-.60,1.20))
    return png(fig)


def _detalhe_paralelo(c,pitch):
    """Uma nervura sobre a mesa, em corte transversal à viga."""
    fig=Figure(figsize=(8.5,3.4),layout="constrained")
    ax,dados=fig.subplots(1,2,gridspec_kw={"width_ratios":[2.7,1]})
    ax.axis("off")
    dados.axis("off")
    desvio=c.desvio_stud or 0.
    centro_mesa=desvio-(c.desvio_mesa or 0.)
    eixos=[x+centro_mesa for x in _eixos(c)]
    baixo,alto=_meias_larguras(c)
    ocupacao=eixos[-1]-eixos[0]+c.diametro
    altura=max(c.altura_laje,c.altura_pino,c.hf)
    meia_mesa=c.perfil.bf/2
    margem=max(altura,meia_mesa,alto,baixo,ocupacao/2)*.20
    borda=max(baixo,alto,abs(centro_mesa)+meia_mesa,eixos[-1]+c.diametro*.8)+margem
    xs=[-borda,-alto,-baixo,baixo,alto,borda]
    ys=[c.hf,c.hf,0,0,c.hf,c.hf]
    ax.fill_between(xs,ys,c.altura_laje,color=LAJE)
    ax.plot([-borda,borda],[c.altura_laje]*2,color=TRACO,lw=1)
    ax.add_patch(Rectangle((centro_mesa-meia_mesa,-c.perfil.tf),c.perfil.bf,c.perfil.tf,color=ACO))
    if desvio:
        ax.axvline(0,ymin=.24,ymax=.79,color=TRACO,ls=":",lw=.8)
    _pinos(ax,c,eixos)
    ax.plot(xs,ys,color=ACO,lw=1.5,ls="-" if c.fundo_livre and c.topo_livre else "--")
    x=borda+.4*margem
    cota_v(ax,-x,0,c.hf,-baixo,"hF "+n(c.hf),"right")
    cota_v(ax,-x,c.hf,c.altura_laje,-borda,"tc "+n(c.altura_laje-c.hf),"right")
    cota_v(ax,x,c.altura_pino,c.altura_laje,eixos[-1]+.8*c.diametro,"cob. "+n(c.altura_laje-c.altura_pino))
    cota_v(ax,x,c.hf,c.altura_pino,eixos[-1]+.8*c.diametro,"proj. "+n(c.altura_pino-c.hf))
    if c.pinos_linha>1:
        intervalos="2 × " if c.pinos_linha==3 else ""
        cota_h(ax,eixos[0],eixos[-1],altura+1.45*margem,c.altura_pino,
               intervalos+n(c.afast_transv)+" entre eixos")
    y=-c.perfil.tf-.7*margem
    if c.fundo_livre is not None:
        cota_h(ax,-baixo,baixo,y,0,"Fundo livre "+decimal_br(c.fundo_livre,1))
    else:
        ax.text(0,y,"Fundo livre a confirmar",ha="center",va="top",color=PINO,fontsize=9)
    ax.set_aspect("equal",adjustable="box")
    ax.set_xlim(-x-2.9*margem,x+2.9*margem)
    ax.set_ylim(y-1.5*margem,altura+(1.7 if c.pinos_linha>1 else .5)*margem)
    dados.text(0,.98,"NERVURA PARALELA",va="top",weight="bold",fontsize=10,color=ACO)
    for j,(titulo,valor) in enumerate([
        ("Pinos por estação",f"{c.pinos_linha} × Ø{c.diametro:g} mm  ·  h = {n(c.altura_pino)} mm"),
        ("Ocupação dos fustes / desvio",f"{n(ocupacao)} / {n(desvio)} mm") if desvio else ("Ocupação dos fustes",f"{n(ocupacao)} mm"),
        ("Largura da mesa superior",f"{n(c.perfil.bf)} mm"),
        ("Abertura livre no topo",f"{decimal_br(c.topo_livre,1)} mm" if c.topo_livre is not None else "A confirmar"),
        ("bF adotada / passo",f"{decimal_br(c.bf_nervura,1)} / {n(pitch)} mm")]):
        dados.text(0,.82-.15*j,titulo,fontsize=8,color="#536970")
        dados.text(0,.756-.15*j,valor,fontsize=9,color=TEXTO)
    limites=[("fundo",c.fundo_livre),("topo",c.topo_livre),("mesa",c.perfil.bf)]
    conflitos=[local for local,livre in limites if livre is not None and
               ocupacao+2*((c.desvio_mesa or 0.) if local=="mesa" else desvio)>livre+1e-9]
    aviso="Não cabe · "+", ".join(conflitos) if conflitos else "Conferir encaixe e solda"
    dados.text(0,.045,aviso,weight="bold",fontsize=9,color=PINO)
    nota=("Cotas em mm. Desvios representados em módulo à direita. " if c.desvio_stud is not None
          else "Cotas em mm. Grupo centrado para ilustração. ")
    if c.fundo_livre is None or c.topo_livre is None:
        nota+="Tracejado indica geometria parcial. "
    fig.text(.02,-.012,nota+"Confira o encaixe e as folgas de soldagem.",size=8,color=TEXTO)
    return png(fig)


def detalhe_deck(c,passo_nervuras,largura_mh=None,desvio=None):
    """Corte normal às nervuras. No corte longitudinal, os pinos da estação se sobrepõem."""
    if c.paralelo:
        return _detalhe_paralelo(c,passo_nervuras)
    fig=Figure(figsize=(8.5,3.4),layout="constrained")
    ax=fig.subplots()
    ax.axis("off")
    pitch=passo_nervuras
    trapezio = (c.fundo_livre is not None and c.topo_livre is not None
                and 0 < c.fundo_livre < pitch and 0 < c.topo_livre < pitch)
    largura = (c.largura_mh_real or largura_mh or c.bf_nervura)
    if trapezio:
        largura = largura_meia_altura(c.fundo_livre, c.topo_livre)
    representavel=0 < largura < pitch
    meio=largura/2 if representavel else .36*pitch
    # O menor afastamento é desenhado à direita. No modo medido, a posição é ilustrativa.
    x_pino=0
    cotar_emh=False
    if representavel and 0 <= c.emh <= meio-c.diametro/2 and (desvio is None or desvio < meio):
        x_pino=meio-c.diametro/2-c.emh if desvio is None else desvio
        cotar_emh=abs(meio-c.diametro/2-x_pino-c.emh)<1e-7
    alarg=max(0,min(.25*meio,(pitch/2-meio)*.7,meio-abs(x_pino)-c.diametro/2))
    baixo,alto=_meias_larguras(c) if trapezio else (meio-alarg,meio+alarg)
    if not trapezio and c.fundo_livre and 0 < c.fundo_livre < pitch:
        baixo = c.fundo_livre/2
        alto = max(.01, min(pitch/2-.01, 2*meio-baixo))
    esq,dir=-pitch,pitch
    # Um polígono fechado também representa paredes inclinadas para dentro.
    corte=[(esq,0),(esq+baixo,0),(esq+meio,c.hf/2),(esq+alto,c.hf),
           (-alto,c.hf),(-meio,c.hf/2),(-baixo,0),(baixo,0),(meio,c.hf/2),
           (alto,c.hf),(dir-alto,c.hf),(dir-meio,c.hf/2),(dir-baixo,0),(dir,0)]
    xs,ys=zip(*corte)
    ax.add_patch(Polygon(corte+[(dir,c.altura_laje),(esq,c.altura_laje)],facecolor=LAJE))
    ax.plot(xs,ys,color=ACO,lw=2)
    ax.plot(xs,[c.altura_laje]*len(xs),color=TRACO,lw=1)
    ax.add_patch(Rectangle((-baixo,-c.hf*.14),2*baixo,c.hf*.14,color=ACO))
    _pinos(ax,c,[x_pino])
    ax.set_xlim(esq-.30*pitch,dir+.30*pitch)
    ax.set_ylim(-.32*pitch,max(c.altura_laje,c.altura_pino)+.23*pitch)
    ax.set_aspect("equal",adjustable="box")
    cota_v(ax,esq-.04*pitch,0,c.hf,-baixo,"hF "+n(c.hf),"right")
    cota_v(ax,esq-.04*pitch,c.hf,c.altura_laje,esq,"tc "+n(c.altura_laje-c.hf),"right")
    cota_v(ax,dir+.03*pitch,c.altura_pino,c.altura_laje,x_pino+.8*c.diametro,"cob. "+n(c.altura_laje-c.altura_pino))
    cota_v(ax,dir+.03*pitch,c.hf,c.altura_pino,x_pino+.8*c.diametro,"proj. "+n(c.altura_pino-c.hf))
    cota_v(ax,.55*pitch,0,c.altura_pino,x_pino+.8*c.diametro,"stud "+n(c.altura_pino))
    if representavel:
        rotulo = "Abertura em hF/2" if trapezio or c.largura_mh_real is not None else "Larg. adotada hF/2"
        cota_h(ax,-meio,meio,-.115*pitch,c.hf/2,rotulo+" = "+decimal_br(largura,1))
    else:
        ax.text(0,-.13*pitch,"Conferir a largura da nervura em relação ao passo",ha="center",color=PINO,fontsize=9)
    if cotar_emh:
        borda = x_pino+c.diametro/2
        cota_h(ax,borda,meio,c.hf/2,c.hf/2,"")
        ax.annotate("eₘₕ "+decimal_br(c.emh,1),((borda+meio)/2,c.hf/2),xytext=(.59*pitch,.23*c.hf),
                    fontsize=8,color=TEXTO,va="center",ha="left",
                    bbox=dict(facecolor="white",alpha=.96,edgecolor="none",pad=.7),
                    arrowprops=dict(arrowstyle="-",color=TEXTO,lw=.8))
    else:
        ax.text(0,max(c.hf,c.altura_laje,c.altura_pino)+.06*pitch,"eₘₕ informado: "+decimal_br(c.emh,1)+" mm · conferir posição no corte",ha="center",color=PINO,fontsize=8)
    ax.annotate(f"Ø{c.diametro:g}",(x_pino-c.diametro/2,c.altura_pino*.66),xytext=(-26,13),
                textcoords="offset points",fontsize=9,color=PINO,ha="right",
                arrowprops=dict(arrowstyle="->",color=PINO,lw=.8))
    detalhe = (f"Fundo {decimal_br(c.fundo_livre,1)} mm · topo {decimal_br(c.topo_livre,1)} mm. Paredes retas e simétricas."
               if trapezio else "Inclinação da chapa esquemática. Confira o corte de projeto.")
    fig.text(.02,.012,f"Cotas em mm. Passo das nervuras {n(pitch)} mm. "+detalhe,size=8,color=TEXTO)
    return png(fig)
