"""Equações editáveis do Word. As expressões são internas ao relatório."""
import ast
from dataclasses import dataclass
from fractions import Fraction
from decimal import Decimal
from interacao import minimo_inteiro, operandos_contagem
from math import ceil, sqrt, pi, inf
from operator import add, sub, mul, truediv, pow

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from calculo import ramo_cortante
from cortantes import MINIMO_OBRA, MINIMO_PRINCIPAL
from calculo import (E, GA, GC, GCS, envoltoria_costura, folgas_pino, largura_meia_altura,
                     racional, secao_critica)
from fechamento import atende_criterio
from formatacao import decimal_br

OPERACOES = {ast.Add: add, ast.Sub: sub, ast.Mult: mul, ast.Div: truediv, ast.Pow: pow}
FUNCOES = {"min": min, "max": max, "sqrt": sqrt, "ceil": ceil, "abs": abs}


def _indice(solicitacao, resistencia):
    if resistencia <= 0:
        return inf if solicitacao > resistencia else 0.0
    return solicitacao / resistencia


def utilizacao(linha):
    return _indice(linha[1], linha[2])


def nota_limite(checks):
    """Explica por que uma razão pode ultrapassar 1 na última casa calculada."""
    nomes = [nome for nome,s,d,un,_ in checks if s > d and atende_criterio(s,d,un)]
    if nomes:
        return ("No limite numérico • " + " · ".join(nomes) + ". A diferença entre solicitação "
                "e resistência está dentro da tolerância de cálculo de 10⁻⁹ na unidade indicada. "
                "Considere a reserva nula. O grau de interação e a contagem de pinos permanecem exatos.")


def criterios_elu_viga(checks):
    """Conjunto único de esforços para a tela, o resumo e a última equação."""
    return [item for item in checks if item[0] in ("Momento positivo", "Cortante vertical", MINIMO_PRINCIPAL)
            or item[0].startswith(("Cortante do lote • ", "Cortante mínimo do lote • ", "Momento negativo • apoio", "Momento negativo • trecho", "Momento positivo • "))]


def criterio_governante_viga(checks):
    return max(criterios_elu_viga(checks), key=utilizacao)


def pico_flexao_lote(meta):
    """O resultado de flexão é comum aos dois lados do pico."""
    return meta.get("interacao_lote_flexao") or max(
        (t for t in meta.get("interacao_lote") or [] if t["mrd_kNm"] is not None),
        key=lambda t:t["msd_kNm"]/t["mrd_kNm"], default=None)


def secao_lote_governante(secoes):
    """Mesmo critério para o resumo, a tabela e o desenvolvimento de L.4.3.1."""
    return max(secoes, key=lambda t: _indice(t["requeridos"], t["disponiveis"]), default=None)


def coordenada(x):
    return decimal_br(x, 0).replace(".", "")


def nome_criterio_elu(nome, meta):
    if nome.startswith("Momento positivo • "):
        pico=pico_flexao_lote(meta)
        if pico and nome == "Momento positivo • "+pico["combinacao"]:
            return f"{nome} (pico em x = {coordenada(pico['pico_mm'])} mm)"
    return nome


def costura_calculada(checks):
    """A presença de entradas da armadura por si só não comprova o cálculo d-d."""
    return any(linha[0] == "Costura • seção d-d • fluxo longitudinal" for linha in checks)


def avaliar(no, valores):
    if isinstance(no, ast.Name):
        return valores[no.id]
    if isinstance(no, ast.Constant):
        return no.value
    if isinstance(no, ast.BinOp):
        return OPERACOES[type(no.op)](avaliar(no.left,valores), avaliar(no.right,valores))
    return FUNCOES[no.func.id](*(avaliar(arg,valores) for arg in no.args))


def elemento(tag, *filhos):
    el=OxmlElement("m:"+tag)
    el.extend(filhos)
    return el


def texto(s):
    # Texto literal evita que índices como “lim” sejam interpretados como operadores.
    r=elemento("r",elemento("rPr",elemento("nor")))
    prop=OxmlElement("w:rPr")
    fontes=OxmlElement("w:rFonts")
    for chave in ("ascii","hAnsi","eastAsia","cs"):
        fontes.set(qn("w:"+chave),"Times New Roman")
    tamanho=OxmlElement("w:sz")
    tamanho.set(qn("w:val"),"24")
    prop.extend((fontes,tamanho))
    r.append(prop)
    t=elemento("t")
    t.set(qn("xml:space"),"preserve")
    t.text=str(s)
    r.append(t)
    return r


def numero(x, digitos=7):
    if x==0: return "0"
    return f"{x:.{digitos}g}".replace(".",",").replace("e+","E").replace("e-","E−")


def precisao(a,b):
    digitos=7
    while a!=b and digitos<17 and numero(a,digitos)==numero(b,digitos):
        digitos+=1
    return digitos


def simbolo(nome):
    principal,sep,indice=nome.partition("_")
    if not sep:
        return texto(principal)
    return elemento("sSub",elemento("e",texto(principal)),elemento("sub",texto(indice.replace("_",","))))


def partes(no, valores=None, digitos=7):
    if isinstance(no,ast.Name):
        if valores is None:
            return [simbolo(no.id)]
        valor=valores[no.id]
        if isinstance(valor, Decimal):
            return [texto(format(valor, "f").replace(".", ","))]
        if isinstance(valor, Fraction):
            # Preservar cada operando até aplicar o teto inteiro.
            if racional(float(valor)) == valor:
                return [texto(decimal_br(float(valor), 0).replace(".", ""))]
            return [elemento("f",elemento("num",texto(valor.numerator)),
                             elemento("den",texto(valor.denominator)))]
        # As propriedades de entrada também constam no quadro de materiais.
        # Arredondá-las na substituição pode mudar o teto de Fhd/QRd.
        exato = digitos is None or digitos > 15 or no.id in ("f_ck", "E_c", "f_u", "f_y")
        mostrado=coordenada(valor) if exato else numero(valor,digitos)
        return [texto("("+mostrado+")" if valor<0 else mostrado)]
    if isinstance(no,ast.Constant):
        return [texto(numero(no.value))]
    if isinstance(no,ast.Call):
        args=[partes(x,valores,digitos) for x in no.args]
        nome=no.func.id
        if nome=="sqrt":
            oculto=elemento("degHide")
            oculto.set(qn("m:val"),"1")
            return [elemento("rad",elemento("radPr",oculto),elemento("deg"),elemento("e",*args[0]))]
        if nome=="ceil":
            return [texto("⌈"),*args[0],texto("⌉")]
        if nome=="abs":
            return [texto("|"),*args[0],texto("|")]
        itens=[texto("mín(" if nome=="min" else "máx(")]
        for i,a in enumerate(args):
            if i: itens.append(texto("; "))
            itens.extend(a)
        return itens+[texto(")")]
    e,d=partes(no.left,valores,digitos),partes(no.right,valores,digitos)
    if isinstance(no.op,ast.Div):
        return [elemento("f",elemento("num",*e),elemento("den",*d))]
    if isinstance(no.op,ast.Pow):
        if isinstance(no.left,ast.BinOp):
            e=[texto("("),*e,texto(")")]
        return [elemento("sSup",elemento("e",*e),elemento("sup",*d))]
    if isinstance(no.op,ast.Mult) and isinstance(no.left,ast.BinOp) and isinstance(no.left.op,(ast.Add,ast.Sub)):
        e=[texto("("),*e,texto(")")]
    if isinstance(no.right,ast.BinOp) and isinstance(no.right.op,(ast.Add,ast.Sub)) and isinstance(no.op,(ast.Sub,ast.Mult)):
        d=[texto("("),*d,texto(")")]
    op={ast.Mult:" · ",ast.Sub:" − ",ast.Add:" + "}[type(no.op)]
    return [*e,texto(op),*d]


@dataclass
class Formula:
    nome: str
    expr: ast.AST
    valores: dict
    resultado: float
    unidade: str


def inserir_formula(doc, eq):
    digitos=precisao(eq.resultado,100) if eq.unidade=="%" else 7
    if eq.nome in ("η","η_mín"):
        digitos=precisao(eq.resultado,1)
    if eq.nome=="η":
        digitos=max(digitos,precisao(eq.valores["C_cd"],eq.valores["F_hd"]))
    if eq.nome=="C_cd":
        digitos=precisao(eq.resultado,eq.valores["F_hd"])
    if eq.nome in ("e_E","e_D","e_mh","e_max"):
        digitos=None
    # A escolha do menor entre n·QRd e Fhd usa os mesmos operandos do teto.
    digitos_entrada=None if eq.nome=="C_cd" else digitos
    for numerica in (False,True):
        p=doc.add_paragraph()
        pf=p.paragraph_format
        pf.keep_with_next=not numerica
        pf.keep_together=True
        pf.left_indent=Pt(12)
        pf.space_before=Pt(1)
        pf.space_after=Pt(5 if numerica else 1)
        nos=[simbolo(eq.nome),texto(" = "),*partes(eq.expr,eq.valores if numerica else None,digitos_entrada)]
        if numerica:
            mostrado=coordenada(eq.resultado) if digitos is None else numero(eq.resultado,digitos)
            exato=float(mostrado.replace(",",".").replace("−","-"))==eq.resultado
            nos.extend([texto(" = " if exato else " ≈ "),texto(mostrado),texto(" "+eq.unidade)])
        p._p.append(elemento("oMath",*nos))


def desenvolvimento(c,r,checks,meta):
    p=c.perfil
    blocos=[]
    v=dict(L=c.vao,d=p.d,b_f=p.bf,t_f=p.tf,b_i=p.bi,t_i=p.ti,t_w=p.tw,y_a=p.yc,h=p.h_plana,A_a=p.area,I_a=p.inercia,
           f_y=c.fy,f_ck=c.fck,E_c=c.ec,E=E,γ_a=GA,γ_c=GC,γ_cs=GCS,H=c.altura_laje,h_F=c.hf,
           d_s=c.diametro,h_s=c.altura_pino,f_u=c.fu_pino,π=pi,g=c.pinos_linha,
           x_1=c.primeira,s=c.passo,x_M=c.x_max,M_Sd=c.msd,V_Sd=c.vsd,b_F=c.bf_nervura,
           R_g=r["rg"],R_p=r["rp"],c_p=1. if c.escorada else .85,k_v=5.34)
    def sec(t): blocos.append(("sub",t))
    def nota(t): blocos.append(("p",t))
    def eq(nome,expr,unidade="", *, resultado_exato=None, dados=None):
        arv=ast.parse(expr,mode="eval").body
        origem = v if dados is None else dados
        usados={a.id:origem[a.id] for a in ast.walk(arv) if isinstance(a,ast.Name) and a.id in origem}
        resultado=avaliar(arv,usados) if resultado_exato is None else resultado_exato
        blocos.append(("eq",Formula(nome,arv,usados,resultado,unidade)))
        v[nome]=resultado
        return resultado
    def contagem(nome,forca,unidade):
        # Usar os mesmos decimais em kN do teto da verificação, inclusive quando
        # a sequência de operações do desenvolvimento difere da do cálculo.
        f, q = v[forca], v["Q_Rd"]
        a, b = operandos_contagem(f, q)[:2]
        eq(nome,f"ceil({forca}/Q_Rd)",unidade,dados={forca:a, "Q_Rd":b},
           resultado_exato=minimo_inteiro(f, q))
    sec("Seção efetiva e materiais")
    nota("Dimensões em mm, áreas em mm², inércias em mm⁴ e tensões em MPa. As forças resistentes são apresentadas em kN e os momentos em kN·m. Os valores exibidos são arredondados após o cálculo.")
    linhas=[
        ["Perfil I",f"d = {numero(p.d)} mm, h = {numero(p.h_plana)} mm, mesas superior/inferior = {numero(p.bf)} × {numero(p.tf)} / {numero(p.bi)} × {numero(p.ti)} mm, tw = {numero(p.tw)} mm"],
        ["Aço e concreto",f"E = {numero(E)} MPa, Ec = {decimal_br(c.ec)} MPa, fy = {decimal_br(c.fy,0)} MPa, fck = {decimal_br(c.fck)} MPa"],
        ["Coeficientes de ponderação",f"γa = {numero(GA)}, γc = {numero(GC)}, γcs = {numero(GCS)}"],
        ["Fôrma e capa",f"H = {numero(c.altura_laje)} mm, hF = {numero(c.hf)} mm, bF = {coordenada(c.bf_nervura)} mm"],
        ["Stud após a solda",f"Ø{numero(c.diametro)} mm, hs = {numero(c.altura_pino)} mm, comprimento comercial = {numero(c.comprimento_comercial)} mm, fu = {decimal_br(c.fu_pino)} MPa"]]
    if meta.get("espessura_chapa_mm") is not None:
        linhas.append(["Espessura nominal da fôrma",f"{numero(meta['espessura_chapa_mm'])} mm"])
    blocos.append(("tbl",(["Grandeza","Dados adotados"],linhas,[.29,.71])))
    if p.bf_inferior is not None:
        sec("Propriedades do perfil soldado de três chapas")
        nota("O eixo de referência horizontal passa pela face inferior do aço. Os índices i, w e f indicam mesa inferior, alma e mesa superior. As chapas são centradas na alma.")
        eq("h_w","d-t_i-t_f","mm")
        eq("A_i","b_i*t_i","mm²")
        eq("A_wg","t_w*h_w","mm²")
        eq("A_f","b_f*t_f","mm²")
        eq("A_a","A_i+A_wg+A_f","mm²")
        eq("y_inf","t_i/2","mm")
        eq("y_web","t_i+h_w/2","mm")
        eq("y_sup","d-t_f/2","mm")
        eq("y_a","(A_i*y_inf+A_wg*y_web+A_f*y_sup)/A_a","mm")
        eq("I_inf","b_i*t_i**3/12+A_i*(y_inf-y_a)**2","mm⁴")
        eq("I_web","t_w*h_w**3/12+A_wg*(y_web-y_a)**2","mm⁴")
        eq("I_sup","b_f*t_f**3/12+A_f*(y_sup-y_a)**2","mm⁴")
        eq("I_a","I_inf+I_web+I_sup","mm⁴")
        eq("I_y","(t_i*b_i**3+h_w*t_w**3+t_f*b_f**3)/12","mm⁴")
        eq("W_sup","I_a/(d-y_a)","mm³")
        eq("W_inf","I_a/y_a","mm³")
    else:
        nota("Aa e Ia são propriedades tabeladas do laminado. As mesas iguais situam o centroide na meia altura.")
        eq("y_a","d/2","mm")
    sec("Largura efetiva e resistência dos materiais")
    v.update(x_E=c.nulo_esq,x_D=c.fim_positivo)
    eq("L_pos","x_D-x_E","mm")
    dados=meta.get("formulario",{})
    for lado,tag,lim,adotada in [("esquerdo","E",c.largura_esq,r["b_esq"]),
                                  ("direito","D",c.largura_dir,r["b_dir"])]:
        criterio=dados.get("lado"+lado)
        if adotada == 0:
            motivo = ("sem laje" if criterio=="Sem laje" else "contribuição excluída da flexão")
            nota(f"Lado {lado} com largura colaborante nula · {motivo}. A cota física da borda não acrescenta largura resistente.")
            eq("b_"+tag,"0","mm")
            continue
        base="L/8" if c.largura_por_vao else "L_pos/8"
        limites=[base]
        for prefixo,simb,div,criterios in [("Eixo a eixo até a viga","S","/2",("Viga vizinha","Viga vizinha e borda")),
                                          ("Eixo até a borda","B","",("Borda livre","Viga vizinha e borda"))]:
            campo=f"{prefixo} • {lado} (mm)"
            if criterio in criterios and dados.get(campo) is not None:
                chave=f"{simb}_{tag}"
                v[chave]=dados[campo]
                limites.append(chave+div)
        # Cotas do formulário podem estar inativas. Só desenvolver os limites
        # geométricos se reproduzem a largura do cálculo deste lado.
        expr="min("+",".join(limites)+")"
        if len(limites)==1 or avaliar(ast.parse(expr,mode="eval").body,v)!=adotada:
            v["b_lim_"+tag]=lim
            expr=f"min({base},b_lim_{tag})"
        eq("b_"+tag,expr,"mm")
    eq("b","b_E+b_D","mm")
    eq("t_c","H-h_F","mm")
    nota("No perfil, d é a altura total, h é a altura plana da alma, tw é a espessura da alma e bf e tf são a largura e a espessura da mesa superior. Aa e Ia são a área e a inércia do perfil de aço.")
    eq("λ","h/t_w")
    eq("λ_comp","3.76*sqrt(E/f_y)")
    eq("f_yd","f_y/γ_a","MPa")
    eq("f_cd","f_ck/γ_c","MPa")
    eq("η_c","min(1,(40/f_ck)**(1/3))")
    eq("σ_c","0.85*η_c*f_cd","MPa")
    sec("Conectores de cisalhamento e distribuição")
    razao_bh = float(racional(c.bf_nervura)/racional(c.hf))
    nota(f"Nervuras {'paralelas' if c.paralelo else 'perpendiculares'} à viga, {c.pinos_linha} pino(s) por estação. "
         + (f"bF/hF = {numero(razao_bh,precisao(razao_bh,1.5))}. " if c.paralelo
            else f"Menor distância eₘₕ = {coordenada(c.emh)} mm. ")
         +f"Coeficientes de grupo e posição segundo L.4.2.1: Rg = {numero(r['rg'])} e Rp = {numero(r['rp'])}.")
    pos=meta.get("posição_stud") or {}
    if not c.paralelo and pos.get("w") is not None:
        v.update(b_mh=pos["w"],e_s=pos["eixo"])
        if desvios := meta.get("desvios_estacoes_mm"):
            x = r["posicoes"][desvios.index(max(desvios))]
            nota(f"Para a abertura constante em hF/2, o maior desvio em módulo da lista é {coordenada(v['e_s'])} mm "
                 f"em x = {coordenada(x)} mm. Esse detalhe fornece as folgas extremas nos dois sentidos.")
        nota("A folga é medida da borda do fuste à parede da nervura na metade da altura. Para a interação, adota-se o menor valor dos dois sentidos.")
        esq,direita=folgas_pino(v["b_mh"],v["d_s"],v["e_s"])
        eq("e_E","(b_mh-d_s)/2+e_s","mm",resultado_exato=esq)
        eq("e_D","(b_mh-d_s)/2-e_s","mm",resultado_exato=direita)
        eq("e_mh","min(e_E,e_D)","mm")
    eq("A_cs","π*d_s**2/4","mm²")
    eq("Q_c","A_cs*sqrt(f_ck*E_c)/(2*γ_cs*1000)","kN")
    eq("Q_s","R_g*R_p*A_cs*f_u/(γ_cs*1000)","kN")
    eq("Q_Rd","min(Q_c,Q_s)","kN",resultado_exato=r["q"])
    laco = (meta.get("borda") or {}).get("laco")
    if laco or costura_calculada(checks):
        v["R_p_max"]=r["rp_max"]
        if not c.paralelo and r["emh_max"] is not None:
            v["b_real"] = (largura_meia_altura(c.fundo_livre,c.topo_livre) if None not in (c.fundo_livre,c.topo_livre)
                           else c.largura_mh_real)
            if getattr(c,"desvio_stud",None) is None:
                v["e_mh"]=c.emh
                eq("e_max","b_real-d_s-e_mh","mm",resultado_exato=r["emh_max"])
            else:
                v["e_s"]=c.desvio_stud
                eq("e_max","(b_real-d_s)/2+e_s","mm",resultado_exato=r["emh_max"])
        nota(f"Para a demanda na armadura, a envoltória dos sentidos de cisalhamento usa o maior QRd possível por pino, com Rp = {numero(r['rp_max'])} conforme L.4.2.1.3.")
        eq("Q_s_max","R_g*R_p_max*A_cs*f_u/(γ_cs*1000)","kN")
        eq("Q_max","min(Q_c,Q_s_max)","kN")
    if c.estacoes_reais:
        nota("As estações seguem as posições de projeto informadas. Os intervalos são medidos entre estações consecutivas.")
    else:
        nota(f"Estações em xᵢ = x₁ + (i − 1) · s, com i iniciando em 1 e xᵢ < L. Primeiro centro em {coordenada(c.primeira)} mm, passo de {coordenada(c.passo)} mm e seção de momento máximo em {coordenada(c.x_max)} mm.")
    v["N_E"]=r["ne"]//c.pinos_linha
    v["N_D"]=r["nd"]//c.pinos_linha
    v["N_fora"]=len(r["posicoes"])-v["N_E"]-v["N_D"]
    nota("NE e ND contam as estações entre o pico e o zero de cada lado, excluindo os limites. Nfora inclui as demais estações instaladas, inclusive nos limites e fora da região positiva.")
    eq("N_est","N_E+N_D+N_fora","estações")
    eq("n_E","g*N_E","pinos")
    eq("n_D","g*N_D","pinos")
    eq("n","min(n_E,n_D)","pinos")
    eq("n_total","g*N_est","pinos")
    if laco:
        sec("Armadura em laço de borda • L.1.3.7")
        v.update(n_U=laco["pinos"],f_y_U=laco["fy_MPa"],γ_U=1.15)
        eq("T_Sd_U","0.5*n_U*Q_max","kN")
        eq("A_req_U","T_Sd_U*1000*γ_U/f_y_U","mm²")
        if laco["area_mm2"] is not None:
            v["A_U"]=laco["area_mm2"]
            eq("T_Rd_U","A_U*f_y_U/(γ_U*1000)","kN")
        if laco["face_inferior_acima_mesa_mm"] is not None:
            v.update(a_U=laco["ate_face_superior_mm"],d_U=laco["diametro_mm"])
            eq("z_inf_U","h_s-a_U-d_U","mm",resultado_exato=laco["face_inferior_acima_mesa_mm"])
    sec("Forças de equilíbrio e flexão positiva")
    nota("Fa e Fc são os limites resistentes do aço e da capa. Ccd é a força transmitida ao concreto pelo trecho com menos conectores. Cad e Tad são as resultantes de compressão e tração no aço. Os momentos das resultantes são tomados em relação ao topo do perfil.")
    eq("F_a","A_a*f_yd/1000","kN")
    eq("F_c","σ_c*b*t_c/1000","kN")
    eq("F_hd","min(F_a,F_c)","kN",resultado_exato=r["fhd"])
    nota("Para contar pinos, a fração conserva as forças de cálculo em kN até o arredondamento para cima. A quantidade aplica-se a cada lado do pico.")
    contagem("n_int","F_hd","pinos por trecho")
    eq("C_cd","min(n*Q_Rd,F_hd)","kN")
    eq("η","C_cd/F_hd",resultado_exato=r["eta"])
    nota("Interação "+("completa" if r["eta"]==1 else "parcial")+" no caso principal.")
    eq("a","1000*C_cd/(σ_c*b)","mm")
    eq("A_ac","max(0,(A_a-1000*C_cd/f_yd)/2)","mm²")
    eq("C_ad","A_ac*f_yd/1000","kN")
    eq("T_ad","C_cd+C_ad","kN")
    eq("A_f","b_f*t_f","mm²")
    if v["A_ac"]<1e-8:
        nota("Toda a seção de aço está tracionada. A profundidade a do bloco comprimido é medida a partir do topo da laje.")
        eq("S_ac","0","mm³")
    elif v["A_ac"]<=v["A_f"]:
        nota("A linha neutra plástica corta a mesa superior. A profundidade yp é medida a partir da face superior do aço.")
        eq("y_p","A_ac/b_f","mm")
        eq("S_ac","A_ac*y_p/2","mm³")
    else:
        nota("A linha neutra plástica corta a alma. O momento estático da parte comprimida inclui a mesa superior e a faixa comprimida da alma.")
        eq("A_wc","A_ac-A_f","mm²")
        eq("y_p","t_f+A_wc/t_w","mm")
        eq("S_ac","A_f*t_f/2+A_wc*(t_f+(y_p-t_f)/2)","mm³")
    eq("M_a","f_yd*(A_a*(d-y_a)-2*S_ac)/1000000","kN·m")
    eq("M_c","C_cd*(H-a/2)/1000","kN·m")
    eq("M_Rd","M_a+M_c","kN·m",resultado_exato=r["mrd"])
    sec("Grau mínimo de interação")
    nota(f"A assimetria considera a razão das áreas das mesas inferior e superior. Para a condição construtiva informada, cp = {numero(v['c_p'])}.")
    eq("L_e","L_pos/1000","m")
    eq("c_r","max(0.7,M_Sd/M_Rd)")
    eq("ρ_f","(b_i*t_i/(b_f*t_f)-1)/2",resultado_exato=p.rho)
    eq("η_0","1-E/(580*f_y)*(0.75-0.45*ρ_f-(0.030-0.015*ρ_f)*L_e)")
    eq("η_lim","0.4*c_r*(1+0.8*ρ_f)")
    eq("η_mín","min(1,max(η_lim,c_p*c_r**2*η_0))",resultado_exato=r["eta_min"])
    if c.exige_completa:
        eq("η_req","1")
        nota("Interação completa é o escopo adotado para fechamento; o grau calculado para interação parcial é apenas informativo.")
    sec("Cisalhamento vertical do perfil")
    eq("A_w","d*t_w","mm²")
    eq("λ_p","1.10*sqrt(k_v*E/f_y)")
    eq("λ_r","1.37*sqrt(k_v*E/f_y)")
    ramo = ramo_cortante(p, c.fy)
    if ramo == "plástico":
        nota("A esbeltez satisfaz λ ≤ λp. Aplica-se o ramo plástico.")
        eq("C_v","1")
    elif ramo == "intermediário":
        nota("A esbeltez satisfaz λp < λ ≤ λr. Aplica-se o ramo intermediário.")
        eq("C_v","λ_p/λ")
    else:
        nota("A esbeltez supera λr. Aplica-se o ramo elástico.")
        eq("C_v","1.24*(λ_p/λ)**2")
    eq("V_Rd","C_v*0.60*A_w*f_yd/1000","kN",resultado_exato=r["vrd"])
    if diagrama := (meta.get("equilibrio_elu") or {}).get("diagrama"):
        sec("Equilíbrio do diagrama de momento após a cura")
        nota(diagrama["origem"]+". M₀ é o momento da carga uniforme na viga biapoiada equivalente. "
             "ΔM é o módulo da diferença dos momentos nos apoios. O limite de cortante não substitui o esforço informado.")
        v.update(M_0=diagrama["m0_kNm"],ΔM=diagrama["delta_apoios_kNm"],L_diag=diagrama["comprimento_mm"])
        eq("L_m","L_diag/1000","m")
        eq("V_diag","(4*M_0+ΔM)/L_m","kN")
    eq("W_a","I_a/y_a","mm³")
    for nome,fator in [("curta",1),("longa",3)]:
        sec("Rigidez de "+nome+" duração")
        nota("Coordenada vertical medida desde a face inferior do aço. O concreto participa apenas na zona comprimida.")
        v["k"]=fator
        eq("α","k*E/E_c")
        eq("b_tr","b/α","mm")
        eq("y_b","d+h_F","mm")
        eq("y_t","d+H","mm")
        eq("A_tr","b_tr*t_c","mm²")
        eq("y_i","(A_a*y_a+A_tr*(y_b+t_c/2))/(A_a+A_tr)","mm")
        if v["y_i"]>v["y_b"]:
            nota("O eixo neutro intercepta a capa. A altura comprimida resulta do equilíbrio da seção fissurada.")
            eq("D","y_t-y_a","mm")
            eq("x","2*A_a*D/(A_a+sqrt(A_a**2+2*b_tr*A_a*D))","mm")
            eq("y","y_t-x","mm")
        else:
            nota("A capa inteira está comprimida.")
            eq("x","t_c","mm")
            eq("y","y_i","mm")
        eq("I_s","I_a+A_a*(y-y_a)**2","mm⁴")
        eq("I_c","b_tr*x**3/12+b_tr*x*(y_t-x/2-y)**2","mm⁴")
        eq("I_tr","I_s+I_c","mm⁴")
        eq("I_ef","I_a+sqrt(η)*(I_tr-I_a)","mm⁴")
        eq("W_tr","I_tr/y","mm³")
        eq("W_ef","W_a+sqrt(η)*(W_tr-W_a)","mm³")
        eq("I_cm","I_ef/10000","cm⁴")
        eq("k_I","I_ef/I_a")
        v["W_"+nome]=v["W_ef"]
        v["y_"+nome]=v["y"]
        v["I_tr_"+nome]=v["I_tr"]
    if meta.get("costura") and costura_calculada(checks):
        sec("Armadura de costura em duas superfícies d-d")
        arm=meta["costura"]
        v.update(A_t=arm["At_mm2_m"],f_ys=arm["fy_MPa"],ρ=arm["densidade_kg_m3"])
        trecho=arm.get("governante")
        if not trecho:
            _,registro=envoltoria_costura(c,r,v["A_t"],v["f_ys"],v["ρ"],meta.get("interacao_lote") or [])
            trecho=registro["governante"]
        nota(f"Trecho de maior fluxo • {trecho['combinacao']}, lado {trecho['lado']} do pico em "
             f"x = {coordenada(trecho['pico_mm'])} mm. O índice dd identifica os dados dessa região positiva. "
             "As larguras efetivas e os pinos entre o pico e o zero adjacente são os da mesma combinação.")
        v.setdefault("Q_max",r.get("q_max", r["q"]))
        v.update(b_ddE=trecho["b_esq_mm"], b_ddD=trecho["b_dir_mm"],
                 x_dd1=trecho["inicio_mm"], x_dd2=trecho["fim_mm"], n_dd=trecho["n"])
        eq("k_b","2*max(b_ddE,b_ddD)/(b_ddE+b_ddD)")
        eq("L_m","x_dd2-x_dd1","mm")
        eq("F_hd_dd","min(F_a,σ_c*(b_ddE+b_ddD)*t_c/1000)","kN")
        eq("F_dd","min(n_dd*Q_max,F_hd_dd)","kN")
        eq("v_Sd","1000*k_b*F_dd/L_m","kN/m")
        eq("η_ρ","0.3+0.7*min(ρ,2400)/2400")
        eq("a_cv","2*t_c","mm²/mm")
        eq("f_ctk","0.21*f_ck**(2/3)","MPa")
        eq("v_c","0.6*η_ρ*a_cv*f_ctk/γ_c","kN/m")
        eq("v_s","2*A_t*f_ys/(1000*1.15)","kN/m")
        eq("v_lim","0.2*η_ρ*a_cv*η_c*f_cd","kN/m")
        eq("v_Rd","min(v_c+v_s,v_lim)","kN/m")
        eq("A_mín","0.001*t_c*1000","mm²/m")
        if v["v_Sd"] <= v["v_lim"]+1e-9:
            eq("A_req","max(A_mín,(v_Sd-v_c)*1000*1.15/(2*f_ys))","mm²/m")
        else:
            nota("O fluxo ultrapassa o limite de resistência do concreto neste modelo. Rever a seção.")
    local = secao_lote_governante(meta.get("secoes_criticas_lote") or [])
    if meta.get("seções_críticas") or local:
        sec("Conectores em seções críticas intermediárias • L.4.3.1")
        nota("Mi é o momento na seção crítica e MSd é o pico da mesma região positiva. "
             "O cálculo conserva os valores exatos e arredonda a quantidade para cima somente ao final. "
             "A contagem parte do zero do mesmo lado da seção em relação ao pico.")
        ma = meta["Ma_Rd_FLA_kNm"]

        def distribuicao(combinacao, x, m, pico, maximo, zero, n, disponiveis):
            lado = "E" if x < pico else "D"
            nota(f"{combinacao} • Seção em x = {coordenada(x)} mm, pico em {coordenada(pico)} mm "
                 f"e zero em {coordenada(zero)} mm. O trecho entre o zero e o pico tem {n} pinos.")
            dados = {"M_i":racional(m), "M_FLA":racional(ma), "M_Sd":racional(maximo), f"n_{lado}":n}
            if dados["M_i"] <= dados["M_FLA"]:
                nota(f"Mi = {decimal_br(m)} kN·m é inferior ou igual à resistência do aço para FLA. "
                     "O critério de distribuição nessa seção resulta em zero pinos exigidos.")
                eq("n_p","0","pinos")
            else:
                eq("n_p",f"ceil(n_{lado}*(M_i-M_FLA)/(M_Sd-M_FLA))","pinos",dados=dados)
            eq("n_disp","g*N_i","pinos",dados={"g":c.pinos_linha,"N_i":disponiveis//c.pinos_linha})

        for x,m in meta.get("seções_críticas") or []:
            _,disponiveis = secao_critica(c,r,x,m,ma)
            zero,n = (c.nulo_esq,r["ne"]) if x < c.x_max else (c.fim_positivo,r["nd"])
            distribuicao("Caso principal",x,m,c.x_max,c.msd,zero,n,disponiveis)
        if local:
            lado = "esquerdo" if local["secao_mm"] < local["pico_mm"] else "direito"
            trecho = next(t for t in meta["interacao_lote"] if t["lado"] == lado
                          and t["combinacao"] == local["combinacao"] and t["pico_mm"] == local["pico_mm"])
            zero = trecho["inicio_mm"] if lado == "esquerdo" else trecho["fim_mm"]
            distribuicao("Lote • "+local["combinacao"],local["secao_mm"],local["msd_kNm"],
                         local["pico_mm"],trecho["msd_kNm"],zero,trecho["n"],local["disponiveis"])
    if env := meta.get("envoltoria_tensoes"):
        sec("Envoltória de tensões de serviço por mesa")
        nota("A tensão de cada mesa soma as parcelas da mesma combinação rara em cada seção. "
             "Para u entre 0 e 1, a tensão vale σ₀ + (σ₁ − σ₀) u + K u (1 − u). "
             "A busca compara os módulos nas extremidades e no ponto estacionário interno de cada trecho. "
             "As tensões σ₀, σₘ e σ₁ correspondem ao início, meio e fim do trecho crítico.")
        for mesa,fibra in (("inferior","inf"),("superior","sup")):
            t = env["mesas"][mesa]
            sec(f"Mesa {mesa} • {t['combinacao']}")
            v["σ_0"],v["σ_m"],v["σ_1"] = t["tensoes_trecho_MPa"]
            v["x_a"],v["x_b"] = t["trecho_mm"]
            eq("K","2*((σ_m-σ_0)+(σ_m-σ_1))","MPa")
            if 0 < t["fracao"] < 1:
                eq("u","(1+(σ_1-σ_0)/K)/2")
            else:
                v["u"] = t["fracao"]
                nota(f"O maior módulo ocorre no extremo u = {numero(v['u'])}.")
            eq("x_cr","x_a+(x_b-x_a)*u","mm")
            v["M_pré"],v["M_curta"],v["M_longa"] = t["momentos_kNm"]
            for fase,y,i in [("pré","y_a","I_a"),("curta","y_curta","I_tr_curta"),("longa","y_longa","I_tr_longa")]:
                distancia = y if fibra=="inf" else f"({y}-d)"
                eq(f"σ_{fibra}_{fase}",f"1000000*M_{fase}*{distancia}/{i}","MPa")
            eq("σ_"+fibra,"+".join(f"σ_{fibra}_{fase}" for fase in ("pré","curta","longa")),"MPa",
               resultado_exato=t["sigma_MPa"])
    elif meta.get("momentos_ELS_kNm"):
        v["M_pré"],v["M_curta"],v["M_longa"]=meta["momentos_ELS_kNm"]
        if r["eta"]==1:
            sec("Tensões de serviço nas duas mesas do perfil")
            nota("Combinação rara na mesma seção positiva. Tração positiva e compressão negativa. "
                 "Para cada fase, y é a cota da linha neutra a partir da base do aço. A comparação com fy usa o módulo da soma de cada fibra.")
            for fase,y,i in [("pré","y_a","I_a"),("curta","y_curta","I_tr_curta"),("longa","y_longa","I_tr_longa")]:
                eq("σ_inf_"+fase,f"1000000*M_{fase}*{y}/{i}","MPa")
                eq("σ_sup_"+fase,f"1000000*M_{fase}*({y}-d)/{i}","MPa")
            for fibra in ("inf","sup"):
                eq("σ_"+fibra,"+".join(f"σ_{fibra}_{fase}" for fase in ("pré","curta","longa")),"MPa")
        elif not c.exige_completa:
            sec("Tensão de serviço na fibra inferior")
            nota("Estudo com interação parcial. A estimativa por Wef abrange somente a mesa inferior. A mesa superior não foi verificada.")
            eq("σ","1000000*(M_pré/W_a+M_curta/W_curta+M_longa/W_longa)","MPa")
    flecha=meta.get("flecha_por_momentos")
    if flecha:
        sec("Flecha de serviço por superposição")
        nota("Viga biapoiada e rigidez constante por fase. Mu é o momento no meio do vão devido à carga uniforme. Mp é o momento no meio do vão devido à carga central. As parcelas pertencem à mesma combinação de serviço.")
        if anterior := flecha.get("carga_anterior_kNm"):
            nota("As cargas sustentadas anteriores na seção mista já produziram a flecha imediata. "
                 "Para incluir apenas o efeito lento, subtraem-se seus momentos na parcela curta "
                 "e somam-se os mesmos valores na longa. Esses ajustes já estão nos termos abaixo. "
                 "Ver B.3.3 e L.1.2.1.")
            v.update(M_ua=anterior[0], M_pa=anterior[1], I_inst=r["curta"].ief, I_dif=r["longa"].ief)
            eq("δ_res","1000000*L**2/E*(5*M_ua/48+M_pa/12)*(1/I_dif-1/I_inst)","mm")
        for fase,mi,ii in zip(("pré","curta","longa"),flecha["momentos_kNm"],(p.inercia,r["curta"].ief,r["longa"].ief),strict=True):
            v.update(M_u=mi[0],M_p=mi[1],I_j=ii)
            nota("Fase "+fase+".")
            eq("δ_"+fase,"1000000*L**2/(E*I_j)*(5*M_u/48+M_p/12)","mm")
        eq("δ_ELS","δ_pré+δ_curta+δ_longa","mm")
    from fases import CONTINUA, EXTERNO, DIST_MCR, DIST_SIMPL, G
    for t in meta.get("resistências_por_trecho",[]):
        sec(t["titulo"])
        nota(t["metodo"]+". Mesa comprimida "+t["mesa"]+".")
        if obra := t.get("equilibrio_obra"):
            nota(obra["origem"]+". Conferência do cortante para o carregamento declarado entre contenções.")
            v["L_b"]=obra["comprimento_mm"]
            eq("L_b_m","L_b/1000","m")
            if obra.get("binario_declarado"):
                nota("Há salto de momento declarado. Conferir o equilíbrio de cada trecho na verificação externa.")
            elif "metades" in obra:
                nota("Sem binário intermediário, o máximo de |V| deve pelo menos igualar a maior "
                     "inclinação média em módulo nas duas metades de Lb.")
                v.update(M_1=t["m1"],M_CL=t["mcl"],M_2=t["m2"])
                eq("ΔM_1","abs(M_CL-M_1)","kN·m")
                eq("ΔM_2","abs(M_2-M_CL)","kN·m")
                eq("V_diag_obra","2*max(ΔM_1,ΔM_2)/L_b_m","kN")
            else:
                v.update(k_obra=obra["fator"],M_obra=obra["msd_kNm"])
                eq("V_diag_obra","k_obra*M_obra/L_b_m","kN")
        if t["metodo"] == EXTERNO:
            nota("MRd informado pelo projeto para o perfil e a condição de estabilidade deste trecho.")
            continue
        v["Z_x"] = t["zx"]
        if t["metodo"] in (DIST_MCR,DIST_SIMPL):
            v.update(A_s=t["area"],f_ys=t["fys"],c_s=t["cobr_eixo"])
            eq("T_s","A_s*f_ys/1.15/1000","kN",resultado_exato=t["ts"])
            eq("e","1000*T_s/(2*t_w*f_yd)","mm")
            eq("e_k","A_s*f_ys/(2*t_w*f_y)","mm")
            eq("h_p","h+2*e","mm")
            eq("z_s","d/2+H-c_s","mm")
            eq("M_sec","(f_yd*(Z_x-t_w*e**2)+1000*T_s*z_s)/1000000","kN·m")
            eq("M_k","(f_y*(Z_x-t_w*e_k**2)+A_s*f_ys*z_s)/1000000","kN·m")
            contagem("n_req","T_s","pinos")
            if t["pinos"] >= t["exigidos"]:
                v["E_s"]=t["es"]
                nota("Rigidez fissurada no apoio conforme L.1.2.2.1. A área equivalente da armadura é referida ao aço do perfil para uso no modelo e no cálculo das tensões de serviço.")
                eq("A_eq","A_s*E_s/E","mm²")
                eq("I_neg","I_a+A_a*A_eq*z_s**2/(A_a+A_eq)","mm⁴")
                eq("I_neg_cm","I_neg/10000","cm⁴")
            else:
                nota("A quantidade de pinos é insuficiente neste apoio. Não utilizar a resistência mista teórica ou a rigidez da seção com armadura no projeto.")
            if t["metodo"] == DIST_MCR:
                v["M_cr"]=t["mcr"]
                eq("λ_dist","sqrt(M_k/M_cr)")
            else:
                v["C_dist"]=t["cdist"]
                eq("h_o","d-t_f","mm")
                eq("λ_dist","2*sqrt(1+t_w*h_o/(4*b_f*t_f))*((f_y/(E*C_dist))**2*(h_o/t_w)**3*t_f/b_f)**0.25")
            expr = "1" if t["lam"]<=.4 else ("0.658**(λ_dist**2)" if t["lam"]<=1.5 else "0.877/λ_dist**2")
            eq("χ_dist",expr)
            eq("M_neg","χ_dist*M_sec","kN·m")
        else:
            v.update(I_y=t["iy"],I_t=t["it"],C_w=t["cw"],G=G)
            if p.bf_inferior is not None:
                eq("h_w","d-2*t_f","mm")
                eq("Z_x","b_f*t_f*(d-t_f)+t_w*h_w**2/4","mm³")
                eq("I_y","(2*t_f*b_f**3+h_w*t_w**3)/12","mm⁴")
                eq("I_t","(2*b_f*t_f**3+h_w*t_w**3)/3","mm⁴")
                eq("C_w","b_f**3*t_f*(d-t_f)**2/24","mm⁶")
            eq("M_pl","Z_x*f_y/1000000","kN·m")
            eq("M_lim","1.5*I_a*f_y/(d/2)/1000000","kN·m")
            if teto := t.get("limite_cb"):
                nota(t["origem_cb"])
                nota("S soma os módulos conhecidos ou mínimos de MA, MB e MC, com pesos 3, 4 e 3. "
                     "M_sup limita o momento máximo nas regiões atravessadas por Lb. "
                     "O teto serve apenas para detectar inconsistências.")
                if teto.get("momentos_minimos"):
                    nota("Sem salto de momento, cada leitura em p impõe |M(x)| ≥ |M(p)| − |V|máx |x − p| "
                         "com distâncias em metros. Vale o maior limite inferior não negativo.")
                v.update(M_sup=teto.get("maximo_limite_kNm",teto["maximo_global_kNm"]),S_conh=teto["soma_ponderada"])
                if faixa := teto.get("faixa_pico"):
                    nota("Entre os quartos de Lb e os zeros, o pico possível M impõe a cada ordenada "
                         "|Mi| ≥ máx(mínimo conhecido, M − |V|máx Di). Di é a maior distância até "
                         "as extremidades da faixa. O menor S/M entre todas as faixas limita Cb. "
                         "Os valores auxiliares abaixo não são leituras do diagrama.")
                    v.update(M_aux=faixa["pico_kNm"],S_aux=faixa["soma_kNm"])
                    eq("C_b_teto","12.5*M_aux/(2.5*M_aux+S_aux)")
                else:
                    eq("C_b_teto","12.5*M_sup/(2.5*M_sup+S_conh)")
                eq("C_b","1")
            if ctrl := t.get("controle_cb"):
                v.update(M_A=ctrl["ma_kNm"], M_B=ctrl["mb_kNm"], M_C=ctrl["mc_kNm"],
                         M_max=ctrl["mmax_kNm"], C_b_inf=ctrl["cb_informado"])
                eq("C_b_diag","12.5*M_max/(2.5*M_max+3*M_A+4*M_B+3*M_C)")
                eq("C_b","min(C_b_inf,C_b_diag)")
            if "m1" in t:
                v.update(M_1=t["m1"],M_2=t["m2"],M_CL=t["mcl"])
                eq("C_b","3-2*M_2/(3*M_1)-8*M_CL/(3*(M_1+min(0,M_2)))")
            if "lb" in t:
                v.update(L_b=t["lb"],C_1=t["cb"],C_2=t["c2"],z_g=t["zg"])
                eq("B","C_w/I_y+L_b**2*G*I_t/(π**2*E*I_y)","mm²")
                eq("e_g","C_2*z_g","mm")
                eq("M_cr","C_1*π**2*E*I_y/L_b**2*B/(sqrt(B+e_g**2)+e_g)/1000000","kN·m")
            elif "mcr" in t:
                v["M_cr"]=t["mcr"]
                nota("Mcr é o momento crítico elástico informado para este trecho.")
            if t["metodo"]==CONTINUA:
                eq("χ_FLT","1")
            else:
                eq("λ_FLT","sqrt(M_pl/M_cr)")
                expr = "1" if t["lam"]<=.4 else ("1-0.49*(λ_FLT-0.4)" if t["lam"]<=1.4 else "1/λ_FLT**2")
                eq("χ_FLT",expr)
            eq("M_perfil","min(χ_FLT*M_pl,M_lim)/γ_a","kN·m")
    # Cada condição ativa contém a expressão do critério e os dois lados calculados.
    sec("Verificações individuais")
    nota("Cada critério é apresentado com seu limite de aceitação e a comparação numérica do caso. Os esforços de construção, a resistência à flexão do aço na montagem e a flecha relativa são dados da análise do projeto quando essas opções são usadas.")
    v.update(L_com=c.comprimento_comercial,s_t=c.afast_transv,c_req=c.cob_req,e_mesa=abs(c.desvio_mesa or 0.))
    if c.paralelo:
        v["e_grupo"] = c.desvio_stud or 0.
        if c.desvio_stud is None:
            nota("Verificação geométrica preliminar com o grupo centrado. Conferir no detalhe o desvio real e as folgas de soldagem.")
        else:
            nota("O desvio transversal é medido do centro do grupo ao eixo da nervura. Para o encaixe, soma-se o dobro desse desvio à largura ocupada pelos fustes.")
        eq("b_ocup","(g-1)*s_t+d_s+2*e_grupo","mm")
        for face, abertura in (("fundo",c.fundo_livre),("topo",c.topo_livre),("meia",c.largura_mh_real)):
            if abertura is not None:
                v["b_"+face] = abertura
                eq("folga_"+face, "(b_"+face+"-b_ocup)/2", "mm")
    elif r.get("folgas_nervura"):
        v["e_long"] = r["desvio_nervura"]
        nota("O desvio longitudinal do fuste é a distância do eixo do pino ao centro da nervura. O diâmetro mais duas vezes esse desvio deve caber em cada abertura conhecida.")
        if c.desvio_stud is None and c.largura_mh_real is not None:
            v.update(b_real=c.largura_mh_real, e_medido=c.emh)
            eq("e_long","max(0,(b_real-d_s)/2-e_medido)","mm")
        for face in r["folgas_nervura"]:
            v["b_"+face] = c.fundo_livre if face == "fundo" else c.topo_livre
            eq("folga_"+face, "(b_"+face+"-d_s)/2-e_long", "mm")
    for nome,s_req,d_disp,_,_ in checks:
        if nome=="Espaçamento longitudinal mínimo": v["s_calc_min"]=d_disp
        if nome=="Espaçamento longitudinal máximo": v["s_calc_max"]=s_req
        if nome=="Fixações da fôrma contra arrancamento": v["s_fix"]=s_req
        if nome=="Ocupação no fundo da nervura": v["b_fundo"]=d_disp
        if nome=="Ocupação no topo da nervura": v["b_topo"]=d_disp
    max_passo="min(8*H,915)" if not c.paralelo else "8*H"
    min_larg="50+4*d_s*(g-1)" if c.paralelo and c.hf>=40 else "50"
    expressoes={
        "Momento positivo":("M_Sd","M_Rd"),"Cortante vertical":("V_Sd","V_Rd"),
        "Grau mínimo de interação":("η_req" if c.exige_completa else "η_mín","η"),"Altura da nervura":("h_F","75"),
        "Largura útil da nervura":(min_larg,"b_F"),"Diâmetro do fuste":("d_s","19"),
        "Capa acima da fôrma":("50","H-h_F"),"Projeção do pino acima da fôrma":("40","h_s-h_F"),
        "Cobrimento sobre a cabeça":("max(10,c_req)","H-h_s"),"Altura instalada mínima":("4*d_s","h_s"),
        "Altura instalada × comprimento comercial":("h_s","L_com"),"Espaçamento longitudinal mínimo":("4*d_s","s_calc_min"),
        "Espaçamento longitudinal máximo":("s_calc_max",max_passo),"Espaçamento transversal mínimo":("4*d_s","s_t"),
        "Espaçamento transversal máximo":("s_t",max_passo),
        "Ocupação transversal pelos fustes":("(g-1)*s_t+d_s+2*e_mesa","b_f"),"Diâmetro × espessura da mesa":("d_s","2.5*t_f"),
        "Ocupação no fundo da nervura":("(g-1)*s_t+d_s+2*e_grupo","b_fundo"),
        "Ocupação no topo da nervura":("(g-1)*s_t+d_s+2*e_grupo","b_topo"),
        "Ocupação em hF/2 da nervura":("(g-1)*s_t+d_s+2*e_grupo","b_meia"),
        "Compatibilidade de bF com o trapézio":("b_F","min(b_topo,(b_fundo+b_topo)/2)"),
        "Fuste na nervura • fundo":("d_s+2*e_long","b_fundo"),
        "Fuste na nervura • topo":("d_s+2*e_long","b_topo"),
        "Fixações da fôrma contra arrancamento":("s_fix","450"),
        "Costura • seção d-d • fluxo longitudinal":("v_Sd","v_Rd"),"Costura mínima em cada plano d-d":("A_mín","A_t"),
        "Tração de serviço na mesa inferior":("σ","f_y"),"Flecha relativa informada":("δ_Robot","δ_lim"),
        "Tensão de serviço no aço • mesa inferior":("abs(σ_inf)","f_y"),
        "Tensão de serviço no aço • mesa superior":("abs(σ_sup)","f_y"),
        "Flecha calculada por fases":("δ_ELS","δ_lim"),
        MINIMO_OBRA:("V_mín_obra","V_Rd"),
        "Construção • cortante do aço":("V_obra","V_Rd"),"Construção • momento positivo":("M_obra","M_aço"),
        "Construção • momento negativo":("M_obra","M_aço")}
    for titulo,s,d,un,ref in checks:
        a,b=("n_p","n_disp") if titulo.startswith(("Conectores até x","Seção crítica •")) else expressoes.get(titulo,("S_d","R_d"))
        # Apenas os resultados desta linha são usados para as grandezas específicas da seção/fase.
        vals=dict(v,S_d=s,R_d=d,n_p=s,n_disp=d,δ_Robot=s,δ_lim=d,V_obra=s,V_mín_obra=s,M_obra=s,M_aço=d)
        blocos.append(("criterio",(titulo,ref,ast.parse(a,mode="eval").body,ast.parse(b,mode="eval").body,vals,s,d,un)))
    sec("Utilização da viga em flexão e cisalhamento")
    usos=[]
    grupos={"lote":0,"apoio":0,"trecho":0}
    for rot,sol,res,_,_ in criterios_elu_viga(checks):
        if rot == "Momento positivo":
            nome,solic,resist="U_M","M_Sd","M_Rd"
        elif rot == "Cortante vertical":
            nome,solic,resist="U_V","V_Sd","V_Rd"
        elif rot == MINIMO_PRINCIPAL:
            nota(rot+" • verificação adicional de equilíbrio, com o esforço do modelo preservado.")
            nome,solic,resist="U_V_min","V_min","V_Rd"
            equilibrio = meta["equilibrio_elu"]
            diagrama = equilibrio.get("diagrama")
            if diagrama and diagrama["v_min_kN"] > equilibrio["v_secante_kN"]:
                eq("V_min","V_diag","kN")
            else:
                t = max(equilibrio["trechos"],key=lambda t:t["v_min_kN"])
                nota(f"Sem salto de momento entre x = {decimal_br(t['inicio_mm'])} e {decimal_br(t['fim_mm'])} mm.")
                v.update(ΔM_min=t["delta_m_kNm"],Δx_min=t["fim_mm"]-t["inicio_mm"])
                eq("V_min","1000*ΔM_min/Δx_min","kN")
        elif rot.startswith("Cortante"):
            nota(rot)
            nome,solic,resist="U_V_lote","V_lote","V_Rd"
            if rot.startswith("Cortante mínimo"):
                critico=max((x for x in meta["cortantes_lote"] if x["comparado_kN"] is not None),
                            key=lambda x:x["comparado_kN"])
                secante=critico["secante"]
                v.update(ΔM_lote=secante["delta_m_kNm"],Δx_lote=secante["fim_mm"]-secante["inicio_mm"])
                eq("V_lote","1000*ΔM_lote/Δx_lote","kN")
        else:
            grupo = "lote" if rot.startswith("Momento positivo • ") else "apoio"
            if rot.startswith("Momento negativo • trecho"):
                grupo = "trecho"
            grupos[grupo] += 1
            tag = grupo+str(grupos[grupo])
            nome,solic,resist="U_"+tag,"M_Sd_"+tag,"M_Rd_"+tag
            nota(nome_criterio_elu(rot,meta))
        # Os números vêm sempre da linha verificada, inclusive no lote com outro MRd.
        v[solic],v[resist]=sol,res
        eq(nome,f"100*({solic}/{resist})","%")
        usos.append(nome)
    if usos:
        nota("Critério governante após a cura • "+nome_criterio_elu(criterio_governante_viga(checks)[0],meta))
        eq("U_viga","max("+",".join(usos)+")" if len(usos)>1 else usos[0],"%")
    return blocos


def inserir_criterio(doc,linha):
    titulo,ref,a,b,v,s,d,un=linha
    ok=atende_criterio(s,d,un)
    digitos=precisao(s,d)
    relacao=" ≤ " if s<=d else (" ≈ " if ok else " > ")
    p=doc.add_paragraph()
    p.paragraph_format.keep_with_next=True
    p.add_run(titulo+" · "+ref).bold=True
    for valores in (None,v):
        par=doc.add_paragraph()
        par.paragraph_format.keep_with_next=True
        par.paragraph_format.left_indent=Pt(12)
        # A forma simbólica é sempre a condição exigida. A linha numérica mostra a relação observada.
        operador=" ≤ " if valores is None else relacao
        par._p.append(elemento("oMath",*partes(a,valores,digitos),texto(operador),*partes(b,valores,digitos)))
    unidade="" if un=="fração" else " "+un
    p=doc.add_paragraph()
    tolerancia=" (dentro da tolerância de 10⁻⁹)" if ok and s>d else ""
    run=p.add_run(("APROVADO" if ok else "REPROVADO")+"   ·   "+numero(s,digitos)+relacao+numero(d,digitos)+unidade+tolerancia)
    run.font.color.rgb=RGBColor.from_string("16634F" if ok else "9A3429")
