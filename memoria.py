"""Memória de cálculo em PDF e DOCX a partir dos mesmos resultados do formulário."""
from decimal import Decimal, localcontext
from hashlib import sha256
from io import BytesIO
from math import sqrt, pi
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from matplotlib import get_data_path
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Image, Spacer

from arquivos import VERSAO
from cortantes import resumo_cortes
from fechamento import atende_criterio, situacao, tensoes_elasticas_positivas
from formatacao import decimal_br, num, par, percentual, razao, faixa_tributaria_br
from interacao import minimo_inteiro, aviso_espaco, resumo_interacao_completa
from calculo import E, racional, espacamento_maximo, largura_minima_nervura
from equacoes import (desenvolvimento, inserir_formula, inserir_criterio, utilizacao, nota_limite,
                       criterio_governante_viga, costura_calculada, nome_criterio_elu, pico_flexao_lote,
                       secao_lote_governante)
from medidas import faixa_transversal
from materiais import ARMADURAS

FONTE = Path(get_data_path()) / "fonts" / "ttf"
for familia,arquivo in [("VigaSans","DejaVuSans.ttf"),("VigaBold","DejaVuSans-Bold.ttf")]:
    pdfmetrics.registerFont(TTFont(familia,str(FONTE/arquivo)))

AZUL="224455"
VERDE="16634F"
VERMELHO="9A3429"


def resistencia_fla(valor):
    """O teto no número de pinos pode mudar se Ma,Rd for arredondado antes da conta."""
    fracao = racional(valor)
    if fracao == racional(float(valor)):
        return f"{decimal_br(valor)} kN·m"
    return (f"({decimal_br(fracao.numerator,0)} / {decimal_br(fracao.denominator,0)}) kN·m "
            f"≈ {num(valor,6)} kN·m")


def contagem_pinos(fhd, qrd):
    """Conserva o teto e permite reproduzir o quociente com os números impressos."""
    n = minimo_inteiro(fhd, qrd)
    f, q = Decimal(str(fhd)), Decimal(str(qrd))
    with localcontext() as contexto:
        contexto.prec = 48
        razao = f/q
        digitos = 6
        # Não confundir um valor quase inteiro com um múltiplo exato.
        while razao != n and round(razao, digitos) in (n-1, n):
            digitos += 1
        alvo = round(razao, digitos)
        for casas in range(2, 17):
            a, b = round(f, casas), round(q, casas)
            if b > 0 and round(a/b, digitos) == alvo and minimo_inteiro(a, b) == n and (razao != n or a == n*b):
                f_txt, q_txt = num(a, casas), num(b, casas)
                break
        else:
            f_txt, q_txt = decimal_br(f), decimal_br(q)
    valor = f"= {n}" if razao == n else f"≈ {num(alvo, digitos)}"
    quantidade = "1 pino" if n == 1 else f"{n} pinos"
    texto = (f"Fhd = {f_txt} kN · QRd = {q_txt} kN por pino · Fhd/QRd {valor}. "
             f"A interação completa no caso principal exige {quantidade} por trecho antes do agrupamento.")
    return f_txt, q_txt, texto


def forcas_contagem(fhd, qrd):
    return contagem_pinos(fhd, qrd)[:2]


def revisoes_json(caso, consulta):
    """Resumo dos bytes oferecidos para download, inclusive quando o lote é dividido."""
    return {nome: sha256(texto.encode("utf-8")).hexdigest()
            for nome, texto in (("JSON do caso", caso), ("JSON de consulta", consulta))
            if texto is not None}


def lista_estacoes(posicoes, desvios=None):
    """Abscissas adotadas em ordem crescente, com o desvio da respectiva estação."""
    if desvios:
        return [f"{decimal_br(x,0)} ({decimal_br(d,0)})"
                for x,d in zip(posicoes,desvios,strict=True)]
    return [decimal_br(x,0) for x in posicoes]


def resumo_diagrama(d):
    if d["v_informado_kN"] is None:
        v_min = num(d["v_min_kN"],3)
        leitura = "Falta informar |VSd| do modelo."
    else:
        v_min, v_inf = par(d["v_min_kN"],d["v_informado_kN"],3)
        leitura = f"|VSd| informado = {v_inf} kN."
    if "metades" in d:
        if d.get("binario_declarado"):
            return (d["origem"]+". Binário intermediário declarado. A conferência por inclinações "
                    "médias exige descontar o salto do diagrama. Ver a referência do equilíbrio no projeto.")
        momentos = f"máx(|ΔM|) = {num(d['delta_m_max_kNm'],3)} kN·m nas metades de Lb (sem binário intermediário)"
    elif "m0_kNm" in d:
        momentos = f"M0 = {num(d['m0_kNm'],3)} kN·m e |Me − Md| = {num(d['delta_apoios_kNm'],3)} kN·m"
    else:
        momentos = f"MSd = {num(d['msd_kNm'],3)} kN·m"
    comprimento = "L" if "m0_kNm" in d else "Lb"
    return (f"{d['origem']}. Para {momentos} e {comprimento} = {num(d['comprimento_mm']/1000,6)} m, "
            f"o cortante mínimo do diagrama é {d['formula']} = {v_min} kN. {leitura} "
            f"Com o arredondamento das entradas, o limite é {num(d['limite_kN'],5)} kN "
            f"e a tolerância do cortante é {num(d['tolerancia_v_kN'],4)} kN.")


def resumo_flexao_lote(meta):
    """O pico de maior MSd/MRd pode diferir do trecho crítico para a interação."""
    pico=pico_flexao_lote(meta)
    msd,mrd=par(pico["msd_kNm"],pico["mrd_kNm"])
    lados=[t for t in meta["interacao_lote"] if (t["combinacao"],t["pico_mm"]) ==
           (pico["combinacao"],pico["pico_mm"])]
    trechos=" · ".join(
        f"lado {t['lado']} de {decimal_br(t['inicio_mm'])} a {decimal_br(t['fim_mm'])} mm "
        f"com {t['n']} pinos e η = {percentual(t['eta'])}%" for t in lados)
    return (f"Maior utilização na flexão positiva do lote • {pico['combinacao']} "
            f"com pico em x = {decimal_br(pico['pico_mm'])} mm. "
            f"MSd = {msd} kN·m e MRd = {mrd} kN·m "
            f"({percentual(pico['msd_kNm']/pico['mrd_kNm'])}%). Trechos do pico • {trechos}.")


def grupo(linha):
    nome,_,_,_,ref=linha
    if nome.startswith("Construção"):
        return "Construção"
    if nome.startswith(("Tração de serviço","Tensão de serviço","Flecha")):
        return "Serviço"
    if nome.startswith("Costura"):
        return "Costura"
    if nome.startswith("Momento negativo •") or ref.startswith("L.2.3") or nome.startswith("Cortante"):
        return "Resistência da viga e interação"
    return "Conectores e geometria"


def conteudo(c,r,checks,meta,pendencias,figuras,detalhada):
    nivel=detalhada if isinstance(detalhada,str) else ("Detalhada" if detalhada else "Simplificada")
    completa=nivel=="Completa"
    detalhada=nivel in ("Completa","Detalhada")
    p=c.perfil
    governante=criterio_governante_viga(checks)
    sol,res=par(governante[1],governante[2])
    indice=utilizacao(governante)
    msd,mrd=par(c.msd,r["mrd"])
    vsd,vrd=par(c.vsd,r["vrd"])
    fhd_txt,qrd_txt,contagem=contagem_pinos(r["fhd"],r["q"])
    falhas=[l for l in checks if not atende_criterio(l[1],l[2],l[3])]
    pendentes = [*meta.get("pendente", []), *meta.get("verificacoes_externas_pendentes", [])]
    status=situacao(checks, pendentes, ())
    fonte="ABNT NBR 8800:2024 com Errata 1:2025"
    blocos=[("titulo","Memória de cálculo de viga mista"),
            ("p",f"{meta['viga']}  |  {nivel}  |  {fonte}"),
            ("status",f"{status} nas verificações executadas"),
            ("p",f"Maior utilização em flexão e cortante após a cura • {nome_criterio_elu(governante[0],meta)} · {sol} / {res} ≈ {razao(indice,4)} ({percentual(indice)}%). "
                 f"{len(checks)-len(falhas)} de {len(checks)} critérios atendidos. As verificações complementares constam ao final."),
            ("h","Seção e dados de projeto"),("img",figuras[0])]
    entradas=[["Perfil e vão",f"{meta['perfil']}  ·  L = {decimal_br(c.vao,0)} mm"],
              ["Aço do perfil",f"fy = {decimal_br(c.fy,0)} MPa  ·  A = {num(p.area/100)} cm²  ·  Ia = {num(p.inercia/1e4,1)} cm⁴"],
              ["Laje e concreto",f"{meta['deck']}  ·  fck = {decimal_br(c.fck)} MPa  ·  Ec = {decimal_br(c.ec)} MPa"],
              ["Conexão",f"{meta['pino']}  ·  fu = {decimal_br(c.fu_pino)} MPa  ·  {r['ne']} + {r['nd']} pinos nos trechos  ·  η = {percentual(r['eta'],1)}%"],
              ["Total instalado",f"{len(r['posicoes'])} estações × {c.pinos_linha} pino(s) por estação = {r['n_total']} pinos instalados."],
              ["Contagem de pinos",contagem],
              ["Esforços de cálculo",f"MSd = {decimal_br(c.msd)} kN·m em x = {decimal_br(c.x_max)} mm  ·  |VSd| = {decimal_br(c.vsd)} kN"],
              ["Construção","Escorada conforme L.1.1.2 g" if c.escorada else "Aço solicitado antes da cura"]]
    if c.estacoes_reais:
        entradas.append(["Distribuição manual","Ver as posições adotadas ao final da memória."])
    else:
        entradas.append(["Distribuição automática",f"Primeiro eixo a {decimal_br(c.primeira)} mm do apoio esquerdo. "
                         f"Passo de {decimal_br(c.passo)} mm até o último eixo antes do apoio direito."])
    especificacao = meta.get("formulario",{}).get("perfil/especificacao","").strip()
    if especificacao:
        entradas.insert(1,["Especificação do aço do perfil",especificacao])
    if meta.get("alertas_pre_cura"):
        entradas.append(["Conciliação da pré-cura • L.1.1.2 g e L.2.3.2", " ".join(meta["alertas_pre_cura"])])
    if meta.get("vinculo"):
        entradas.append(["Vínculos finais",meta["vinculo"]])
    formulario = meta.get("formulario", {})
    inversao = formulario.get("final/neg_interno/status", "")
    if inversao.startswith("Sim"):
        referencia = (formulario.get("final/neg_interno/prova") or "").strip()
        registro = ("Verificação externa registrada pelo responsável. " + referencia
                    if inversao == "Sim, verificado à parte" and referencia
                    else "Pendente. Informar a referência da verificação externa.")
        entradas.append(["Momento negativo interno • ELU", registro])
    if c.nulo_dir is not None:
        entradas.append(["Região de momento positivo",f"Zeros em x = {decimal_br(c.nulo_esq)} e {decimal_br(c.fim_positivo)} mm. Le = {num(c.le_positivo)} mm."])
    if meta.get("Ma_Rd_FLA_kNm") is not None:
        origem=meta.get("origem_Ma_Rd_FLA")
        entradas.append(["Carga concentrada • L.4.3.1",
                         f"Resistência do aço à flambagem local da alma (FLA) "
                         f"Ma,Rd = {resistencia_fla(meta['Ma_Rd_FLA_kNm'])}."
                         + (f" {origem}" if origem else "")])
    if not c.paralelo:
        intervalo=r["passo_fix_forma"]
        texto=(f"Maior intervalo entre fixações de {num(intervalo)} mm." if intervalo is not None
               else "Pendente. Informar o maior intervalo considerando também as fixações adicionais.")
        texto+=" Limite de 450 mm para nervuras perpendiculares à viga."
        if intervalo is not None and intervalo > 450:
            texto+=" Rever as estações ou prever fixações intermediárias."
        entradas.append(["Ancoragem da fôrma • L.2.6.2 b",texto])
        if meta.get("modulacao_nervuras"):
            entradas.append(["Modulação das nervuras",meta["modulacao_nervuras"]])
    elif c.fundo_livre is not None or c.topo_livre is not None:
        larguras=" e ".join(f"{num(valor)} mm no {local}" for local,valor in (
            ("fundo",c.fundo_livre),("topo",c.topo_livre)) if valor is not None)
        texto=larguras+f". Os fustes ocupam {num(c.largura_fustes)} mm."
        if c.desvio_stud is not None:
            texto+=f" Com desvio de {num(c.desvio_stud)} mm, a abertura mínima geométrica é {num(c.largura_fustes+2*c.desvio_stud)} mm."
            folgas=r.get("folgas_nervura",{})
            if folgas:
                valores=", ".join(f"{face} {num(folga)} mm" for face,folga in folgas.items())
                texto+=f" Folgas geométricas ({valores}). Valores negativos indicam interferência."
        else:
            texto+=" A ocupação considera o grupo centrado. Confirmar a posição real no detalhe."
        entradas.append(["Largura livre da nervura",texto+" Conferir também o espaço para a soldagem dos pinos."])
    if c.pinos_linha > 1:
        teto = espacamento_maximo(c.altura_laje, c.paralelo)
        minimo, maximo = faixa_transversal(
            p.bf, c.fundo_livre, c.topo_livre, c.pinos_linha, c.diametro,
            desvio_mesa=c.desvio_mesa, desvio_fundo=c.desvio_stud, folga=c.folga_solda,
            altura_laje=c.altura_laje, paralelo=c.paralelo)
        regra = "8H" if c.paralelo else "min(8H, 915 mm)"
        texto = (f"Entre eixos de pinos vizinhos na mesma estação, {decimal_br(c.afast_transv)} mm. "
                 f"Por critério conservador, adota-se também nesta direção o limite de {regra} = "
                 f"{decimal_br(teto)} mm, com H igual à altura total da laje.")
        if c.bf_nervura < largura_minima_nervura(c.hf,c.paralelo,c.pinos_linha,c.diametro):
            texto += " A largura útil da nervura é insuficiente. Mudar apenas o afastamento transversal não resolve."
        elif maximo < minimo:
            texto += " Não há espaço para o grupo com o afastamento mínimo. Rever o arranjo e recalcular."
        elif not minimo <= c.afast_transv <= maximo:
            faixa = "Faixa geométrica" if maximo < teto else "Faixa admissível"
            texto += f" Rever a distância entre eixos. {faixa} de {decimal_br(minimo)} a {decimal_br(maximo)} mm."
        entradas.append(["Espaçamento transversal • L.4.3.3 e L.4.3.4", texto])
    materiais = meta.get("materiais") or {}
    if materiais.get("origem_ec"):
        entradas.append(["Módulo secante do concreto",materiais["origem_ec"]])
    for aviso in materiais.get("orientacoes", []):
        entradas.append(["Conferência dos materiais", aviso])
    equilibrio = meta.get("equilibrio_elu") or {}
    excecoes = meta.get("excecoes_conferidas") or {}
    if equilibrio:
        secante,informado=par(equilibrio.get("v_secante_kN",equilibrio["v_min_kN"]),c.vsd,3)
        origem = ("pela parábola da Tabela L.1 nas abscissas lidas"
                  if (equilibrio.get("diagrama") or {}).get("secantes_parabola") else "nas seções lidas")
        texto = (f"Maior |ΔM|/Δx = {secante} kN {origem}. "
                 f"|VSd| informado = {informado} kN. "
                 "O quociente é um limite inferior na ausência de momentos aplicados no trecho. "
                 "O cortante informado vem do modelo. Sem binário, confronta-se também o maior limite inferior com VRd.")
        if diagrama := equilibrio.get("diagrama"):
            texto += " "+resumo_diagrama(diagrama)+f" O maior dos limites nominais é {num(equilibrio['v_min_kN'],3)} kN."
        if equilibrio.get("mensagem"):
            texto += " "+equilibrio["mensagem"]
        if "binario" in excecoes:
            texto += " Foi declarada a existência de momento aplicado. Conferir a demonstração do equilíbrio."
        entradas.append(["Equilíbrio do caso principal",texto])
    if "pre_cura" in excecoes:
        entradas.append(["Parcela de pré-cura","O responsável declarou ter conferido a parcela nula no modelo. Ver a conciliação das fases."])
    for t in meta.get("resistências_por_trecho",[]):
        texto=[t["metodo"],f"mesa comprimida {t['mesa']}"]
        for chave,rotulo,un in [("lb","Lb","mm"),("cb","C1/Cb",""),("c2","C2",""),("zg","zg","mm"),
                                ("m1","M1","kN·m"),("m2","M2","kN·m"),("mcl","MCL","kN·m"),("mcr","Mcr","kN·m"),("area","As","mm²"),("fys","fys","MPa"),
                                ("cobr_eixo","eixo da armadura desde o topo","mm"),("cdist","Cdist",""),
                                ("lam","esbeltez reduzida",""),("chi","fator de redução",""),
                                ("pinos","studs disponíveis",""),("exigidos","studs requeridos",""),
                                ("mrd_flm","Limite por FLM","kN·m"),
                                ("teto_aco","Teto da seção de aço","kN·m"),("mrd","MRd","kN·m")]:
            if t.get(chave) is not None:
                valor = decimal_br(t[chave]) if chave in ("lb","m1","m2","mcl","area") else num(t[chave])
                classe = f" ({ARMADURAS[t[chave]]})" if chave=="fys" and t[chave] in ARMADURAS else ""
                texto.append(f"{rotulo} = {valor} {un}{classe}".rstrip())
        for origem in ("criterio_flm","origem_resistencia","origem_c2","origem_cdist","origem_cb","origem_extremo","escopo_misto"):
            if t.get(origem):
                texto.append(t[origem])
        if "ineg" in t:
            if t["pinos"] >= t["exigidos"]:
                texto.append(f"I fissurada = {num(t['ineg']/1e4)} cm⁴ referida ao aço do perfil (E = {num(E/1000)} GPa) "
                             f"com Es = {num(t['es']/1000)} GPa para a armadura")
            else:
                texto.append("Interação insuficiente no apoio. A resistência mista é apenas teórica.")
        if t.get("referencia_contencao"):
            texto.append("Detalhe: "+t["referencia_contencao"])
        if "diagrama" in t:
            texto.append(t["diagrama"])
        if obra := t.get("equilibrio_obra"):
            texto.append(resumo_diagrama(obra))
            if obra["mensagem"] and not obra.get("binario_declarado"):
                texto.append(obra["mensagem"])
        entradas.append([t["titulo"]," · ".join(texto)])
    for chave,valor in meta.get("formulario",{}).items():
        if chave.startswith("obra/") and "/msd/" in chave and valor==0:
            _,sinal,i,_,_=chave.split("/")
            entradas.append(["Concretagem",f"Momento {sinal} no trecho {int(i)+1} informado como zero."])
    if pendentes:
        blocos.extend([("h","Verificações e dados pendentes"),*(("p",v) for v in pendentes)])
    for fase,v in meta.get("confirmacoes_els",{}).items():
        entradas.append(["Origem da flecha • "+fase,v["referencia"]])
    b = meta.get("borda") or {}
    entradas.append(["Largura efetiva na flexão",f"Esquerda {num(r['b_esq'])} mm e direita {num(r['b_dir'])} mm. Total de {num(r['b'])} mm."])
    if meta.get("escopo_tensoes_els"):
        entradas.append(["Tensões por fase • alcance da verificação",meta["escopo_tensoes_els"]])
    if meta.get("criterio_largura_els"):
        entradas.append(["Largura efetiva no ELS • L.2.2.2",meta["criterio_largura_els"]])
    for lado in b.get("lados",[]):
        texto = (f"Eixo até a borda livre = {num(lado['eixo_borda_mm'])} mm. "
                 f"Faixa tributária = {num(lado['faixa_mm'])} mm.")
        if lado["colaboracao_excluida"]:
            texto += " Contribuição excluída da flexão neste lado."
        entradas.append(["Borda • lado "+lado["lado"],texto])
    if b.get("distancia_mm") is not None:
        entradas.append(["Distância à borda",f"Eixo do stud extremo até a borda livre · {num(b['distancia_mm'])} mm."])
    if b.get("referencia"):
        entradas.append(["Detalhamento de borda",b["referencia"]])
    laco = b.get("laco")
    if laco or costura_calculada(checks):
        origem = ("Nervuras paralelas." if c.paralelo else
                  "Largura real em hF/2 desconhecida. Adotado o maior Rp possível." if r["emh_max"] is None
                  else f"Maior folga nos dois sentidos de cisalhamento em hF/2 = {decimal_br(r['emh_max'])} mm.")
        entradas.append(["QRd por sentido • L.4.2.1.3",
            f"Interação com QRd = {qrd_txt} kN. Para a demanda na armadura, "
            f"Rp = {num(r['rp_max'])} e QRd máximo = {num(r['q_max'])} kN por pino. "+origem])
    if laco:
        texto = (f"{laco['pinos']} pino(s) por laço. TSd = 0,5 × {laco['pinos']} × {num(laco['QRd_max_kN'])} "
                 f"≈ {num(laco['TSd_kN'])} kN. Para {ARMADURAS.get(laco['fy_MPa'],'aço')} com fy = {num(laco['fy_MPa'])} MPa, "
                 f"adotar ao menos {num(laco['area_sugerida_mm2'])} mm² efetivos para tração.")
        if laco["area_mm2"] is not None:
            texto += f" Área efetiva de {num(laco['area_mm2'])} mm² e TRd de {num(laco['TRd_kN'])} kN."
        entradas.append(["Armadura em laço • L.1.3.7",texto])
        if laco["face_inferior_acima_mesa_mm"] is not None:
            texto = (f"Barra Ø{num(laco['diametro_mm'])} mm. A face superior está {num(laco['ate_face_superior_mm'])} mm "
                     f"abaixo do topo do stud. Cota da face inferior em relação à mesa = {num(laco['face_inferior_acima_mesa_mm'])} mm.")
            if laco["entra_na_nervura"]:
                texto += " A barra entra na nervura. Conferir encaixe no corte executivo."
            entradas.append(["Posição do laço",texto])
    if meta.get("criterio_bF"):
        entradas.append(["Nervura de concreto",f"bF adotada = {decimal_br(c.bf_nervura)} mm. {meta['criterio_bF']}"])
    if not c.paralelo:
        pos=meta.get("posição_stud") or {}
        valor=f"eₘₕ = {decimal_br(c.emh)} mm · Rp = {num(r['rp'])}"
        if pos.get("w") is not None:
            origem = "largura conservadora do fundo" if pos.get("largura_conservadora") else "largura a meia altura"
            valor+=f" · {origem} = {decimal_br(pos['w'])} mm · desvio do centro = {decimal_br(pos['eixo'])} mm"
        elif c.largura_mh_real is not None and r.get("desvio_nervura") is not None:
            valor+=f" · abertura em hF/2 = {decimal_br(c.largura_mh_real)} mm · desvio deduzido da menor folga = {decimal_br(r['desvio_nervura'])} mm"
        valor+=". Conferir a folga em ambos os sentidos com as dimensões do fuste e as tolerâncias de montagem. O limite para Rp = 0,75 é 50 mm em hF/2 (L.4.2.1.3)."
        entradas.append(["Posição do stud",valor])
        if r.get("folgas_nervura"):
            texto=" e ".join(f"{num(folga)} mm no {face}" for face,folga in r["folgas_nervura"].items())
            entradas.append(["Encaixe longitudinal do fuste",f"Folga de {texto}. Valores negativos indicam interferência com a fôrma. Conferir o espaço para a soldagem."])
    if formulario.get("flecha/parcela"):
        entradas.append(["Parcela de flecha verificada", formulario["flecha/parcela"]])
    if formulario.get("flecha/residual"):
        entradas.append(["Efeito lento após a etapa de referência", formulario["flecha/residual"]])
    if m := meta.get("momentos_ELS_kNm"):
        texto = ("Momentos da combinação rara na mesma seção positiva, em ordem de pré-cura, curta e longa duração · "
                 +", ".join(num(v) for v in m)+" kN·m. ")
        if r["eta"]==1:
            inferior,superior=tensoes_elasticas_positivas(c,r,m)
            texto += (f"Interação completa. Mesa inferior {num(inferior)} MPa e superior {num(superior)} MPa. "
                      "Tração positiva e compressão negativa. Verificação em módulo.")
        elif c.exige_completa:
            texto += "Interação parcial. O fechamento exige interação completa para verificar as tensões das duas mesas."
        else:
            texto += "Interação parcial. O estudo estima apenas a tração na mesa inferior. A mesa superior não foi verificada."
        entradas.append(["Tensões de serviço • flexão positiva",texto])
    if meta.get("resultado_diagramas_els"):
        f = meta["resultado_diagramas_els"]
        entradas.append(["Origem dos diagramas ELS",meta["diagramas_ativos_els"]["referencia"]])
        entradas.append(["Flecha por diagramas ELS",
            f"{num(f['flecha_mm'])} mm em x = {num(f['abscissa_mm'])} mm. Integração de −M/(EI) por trecho, relativa à corda dos apoios."])
        fases = {"aco":"aço antes da cura", "curta":"curta duração", "longa":"longa duração"}
        for item in f.get("conferencia_inercias", []):
            minimo, maximo = item["min_cm4"], item["max_cm4"]
            dados = num(minimo) if minimo == maximo else f"{num(minimo)} a {num(maximo)}"
            tipo = "aço isolado" if item["fase"] == "aco" else "momento positivo"
            entradas.append(["Inércia • "+fases.get(item["fase"],item["fase"]),
                             f"CSV de serviço com {dados} cm⁴. Referência para {tipo} de {num(item['referencia_cm4'])} cm⁴."
                             + (" Conferir a rigidez adotada e a unidade." if item["alerta"] else "")])
            if negativos := item.get("trechos_negativos"):
                entradas.append(["Incrementos negativos • "+fases[item["fase"]],
                                 f"{len(negativos)} trecho(s). Um incremento negativo pode ser uma descarga. "
                                 "Confira o momento acumulado. Ver Anexo L, p. 195, L.5.2.2.1."])
            for zona in item.get("regioes_negativas", []):
                ref = zona["referencia_cm4"]
                criterio = (f"I− = {num(ref,6)} cm⁴. Seção do apoio constante na região, "
                            "sem contribuição do concreto tracionado." if ref is not None
                            else "Sem referência única de I−. Conferência externa da seção e da armadura.")
                entradas.append(["Momento total negativo • "+fases[item["fase"]],
                    f"De {num(zona['xi_mm'])} a {num(zona['xf_mm'])} mm ({zona['apoio']}). "
                    f"CSV de {num(zona['min_cm4'],6)} a {num(zona['max_cm4'],6)} cm⁴. {criterio}"])
        for aviso in f.get("alertas_inercias", []):
            entradas.append(["Conferência das inércias", aviso])
    if criterio := meta.get("criterio_flecha"):
        divisor=criterio.get("divisor")
        limite=f"{num(criterio['limite_mm'],3)} mm"
        descricao=(f"L / {num(divisor)} = {limite}, para L = {num(c.vao)} mm." if divisor
                   else f"Valor fixo de {limite}.")
        if criterio.get("revalidar"):
            descricao+=" Limite importado de arquivo anterior. Falta confirmar o critério para o vão atual."
        elif criterio.get("pendente"):
            descricao+=f" Definido para o vão de {num(criterio['vao_confirmado_mm'])} mm. Falta confirmar o limite para o vão atual."
        entradas.append(["Limite de flecha do projeto",descricao])
    flecha=meta.get("flecha_por_momentos")
    if flecha:
        if anterior := flecha.get("carga_anterior_kNm"):
            entradas.append(["Parcela adicional de longa duração",
                             f"Na seção mista, M uniforme = {num(anterior[0])} kN·m e M central = "
                             f"{num(anterior[1])} kN·m. Efeito lento integral de {num(flecha['efeito_residual_mm'],3)} mm "
                             "incluído pela diferença entre longa e curta duração. Ver B.3.3 e L.1.2.1."])
        flecha_txt,limite_txt=par(sum(flecha["parcelas_mm"]),flecha["limite_mm"],3)
        entradas.append(["Flecha de serviço",f"Viga biapoiada · flecha no meio do vão = {flecha_txt} mm · limite de projeto = {limite_txt} mm"])
    if p.bf_inferior is not None:
        entradas.insert(2,["Perfil soldado",f"d = {decimal_br(p.d,1)} mm · tw = {decimal_br(p.tw)} mm · mesas b × t superior {decimal_br(p.bf,1)} × {decimal_br(p.tf)} mm e inferior {decimal_br(p.bi,1)} × {decimal_br(p.ti)} mm"])
        entradas.insert(3,["Centroide e módulos",f"yCG = {num(p.yc)} mm desde a base · Iy = {num(p.iy_chapas/1e4,1)} cm⁴ · Wx,inf = {num(p.inercia/p.yc/1000)} cm³ · Wx,sup = {num(p.inercia/(p.d-p.yc)/1000)} cm³"])
    blocos.append(("tbl",(["Entrada","Valor adotado"],entradas,[.28,.72])))
    ordenadas = (equilibrio.get("diagrama") or {}).get("ordenadas") or []
    if ordenadas:
        blocos.append(("h","Momentos sob carga uniforme • Tabela L.1"))
        blocos.append(("p","Posição a partir do apoio esquerdo. Momentos com sinal, em kN·m. "
                            "Confira cada leitura na mesma combinação usada para os momentos dos apoios e o pico positivo."))
        linhas = []
        for d in ordenadas:
            lido = d["m_lido_kNm"]
            estado = "Pendente" if lido is None else "Divergente" if d["bloqueia"] else "Coerente"
            valores = (par(lido,d["m_esperado_kNm"],4) if d["bloqueia"] else
                       ("—" if lido is None else num(lido,4),num(d["m_esperado_kNm"],4)))
            linhas.append([d["local"],num(d["x_mm"],3),*valores,num(d["tolerancia_kNm"],6),estado])
        blocos.append(("tbl",(["Leitura","x (mm)","Informado","Esperado","Tolerância","Situação"],
                               linhas,[.25,.15,.15,.15,.15,.15])))
    conversao = meta.get("conversao_cargas_area") or {}
    if conversao.get("linhas"):
        blocos.extend([("h","Conversão de cargas por área"),
                       ("p",f"Faixa tributária = {faixa_tributaria_br(conversao['esquerda_m'],conversao['direita_m'])}. "
                            "Valores auxiliares, não combinados nem usados como esforços na verificação."),
                       ("tbl",(["Fase","Carregamento","q (kN/m²)","q linear (kN/m)"],
                               [(x["fase"],x["classe"],num(x["area_kNm2"],4),num(x["linear_kNm"],4))
                                for x in conversao["linhas"]],[.24,.26,.22,.28]))])
    if meta.get("modo_fechamento"):
        blocos.extend([("h","Escopo das verificações"),("p",meta["modo_fechamento"])])
        if c.exige_completa:
            blocos.append(("p","O fechamento exige interação completa em ambos os trechos de cada região positiva. As referências externas são declaradas no caso e não são recalculadas neste documento."))
            if r["eta"]<1:
                blocos.append(("p","A interação completa não foi atingida no caso principal. MRd e rigidez desse arranjo parcial são apresentados apenas para diagnóstico."))
    if meta.get("externos_confirmados"):
        blocos.append(("p","Verificações complementares declaradas como atendidas pelo responsável. A declaração não resulta de avaliação numérica do app."))
    if meta.get("referencias_externas_registradas"):
        blocos.append(("tbl",(["Verificação externa","Documento, revisão ou item"],
            [[v["titulo"],v["referencia"]] for v in meta["referencias_externas_registradas"]],[.37,.63])))
    if not costura_calculada(checks):
        motivo=" A distribuição está fora da hipótese de malha uniforme." if meta.get("costura_externa") else ""
        blocos.append(("p","Armadura de costura • O aplicativo não calculou a resistência das superfícies d-d neste caso."
                       +motivo+" Verificar as superfícies aplicáveis e a ancoragem no detalhamento conforme L.1.3."))
    elif (arm := meta.get("costura")) and (t := arm.get("governante")):
        fluxo,capacidade=par(t["vSd_kN_m"],arm["vRd_kN_m"])
        texto = (f"Costura d-d • maior fluxo entre {len(arm['trechos'])} trechos positivos, "
                 f"em {t['combinacao']}, lado {t['lado']} do pico em x = {decimal_br(t['pico_mm'])} mm. "
                 f"Intervalo de {decimal_br(t['inicio_mm'])} a {decimal_br(t['fim_mm'])} mm com {t['n']} pinos. "
                 f"Armadura {ARMADURAS.get(arm['fy_MPa'],'de costura')} com fy = {num(arm['fy_MPa'])} MPa. "
                 f"vSd = {fluxo} kN/m e vRd = {capacidade} kN/m. "
                 "A tabela por trecho consta no JSON. Demais planos, ancoragens e regiões negativas requerem verificação própria.")
        if arm["q_demanda_kN"] > r["q"]+1e-9:
            texto += f" A demanda usa o limite superior de {num(arm['q_demanda_kN'])} kN por pino, com força limitada a Fhd."
        blocos.append(("p",texto))
    if meta.get("interacao_trechos"):
        linhas_interacao = [("Caso principal",t) for t in meta["interacao_trechos"]]
        if critico := meta.get("interacao_lote_critico"):
            linhas_interacao.append((critico["combinacao"],critico))
        coluna = "Pinos disp. / mín. teórico" if c.exige_completa else "Pinos disp. / mín. flexão e interação"
        estado = "Estado" if c.exige_completa else "Interação atual"
        chave = "minimo_pinos" if c.exige_completa else "n_estudo"
        blocos.extend([("h","Interação mínima por trecho"),
            ("tbl",(["Combinação / lado","Intervalo (mm)",coluna,"Mín. de estações × grupo","η disp. / mín. (%)",estado],
                [[f"{comb} / {t['lado']}",f"{decimal_br(t['inicio_mm'])} a {decimal_br(t['fim_mm'])}",
                  f"{t['n']} / {t[chave] if t.get(chave) is not None else '—'}",
                  (f"{t['minimo_estacoes']} × {c.pinos_linha} = {t['minimo_pinos_agrupados']}" if t.get("minimo_estacoes") is not None else "—"),
                  " / ".join(par(t['eta']*100,t['minimo']*100)),
                  ("Rever zeros" if t.get("revisar_zeros") else "Atende") if t["atende"] else "Não atende"] for comb,t in linhas_interacao],
                 [.19,.19,.15,.17,.17,.13]))])
        if c.exige_completa:
            blocos.append(("p","O mínimo teórico é Fhd/QRd arredondado para cima. O arranjo mantém estações inteiras e o QRd atual. "
                              "Conferir a modulação, as emendas e o detalhamento ao redistribuir os pinos."))
        if alerta := aviso_espaco(c,meta["interacao_trechos"]+(meta.get("interacao_lote") or [])):
            blocos.append(("p",alerta))
        if not c.exige_completa:
            blocos.append(("p","Estudo de interação parcial. O mínimo de pinos por lado do pico considera flexão positiva e interação "
                               "com o mesmo grupo e QRd. O traço indica flexão insuficiente mesmo com interação completa. "
                               "O η mínimo e o estado da interação referem-se ao arranjo atual. "
                               "Ao alterar a distribuição, recalcular a resistência, os espaçamentos e as demais verificações."))
        if critico:
            total = len(meta["interacao_lote"])//2
            quantidade="uma região positiva" if total==1 else f"{total} regiões positivas"
            blocos.append(("p",f"O lote inclui {quantidade}. A tabela destaca o trecho crítico para interação. "
                                 f"O pico da combinação {critico['combinacao']} ocorre em x = {decimal_br(critico['pico_mm'])} mm. "
                                 "Os resultados por combinação e trecho constam no JSON."))
    if meta.get("escopo_lote") or meta.get("interacao_lote"):
        blocos.append(("p",resumo_cortes(meta.get("cortantes_lote"))))
    if meta.get("interacao_lote"):
        blocos.append(("p",resumo_flexao_lote(meta)))
    if locais := meta.get("secoes_criticas_lote"):
        condicao = secao_lote_governante(locais)
        blocos.append(("p",f"Seções críticas verificadas no lote conforme L.4.3.1 • {len(locais)}. "
                            f"Maior utilização em {condicao['combinacao']}, pico em {decimal_br(condicao['pico_mm'])} mm "
                            f"e seção em {decimal_br(condicao['secao_mm'])} mm com MSd = {decimal_br(condicao['msd_kNm'])} kN·m. "
                            f"Pinos exigidos e disponíveis na seção • {condicao['requeridos']} / {condicao['disponiveis']}."))
    if trechos := meta.get("trechos_criticos"):
        blocos.append(("p","A contagem até cada seção crítica parte do zero do mesmo lado da seção em relação ao pico, "
                           "sem atravessá-lo. Os pinos nos limites do intervalo ficam fora da contagem."))
        cruzamentos = [t for t in trechos if t["cruza_pico"]]
        if cruzamentos:
            blocos.append(("p",f"Seções em que o zero mais próximo fica além do pico • {len(cruzamentos)}. "
                               "Conferir o sentido da transferência longitudinal e o trecho de contagem no projeto. "
                               "Os valores da tabela usam o zero adotado. O JSON contém todos os trechos."))
            blocos.append(("tbl",(["Combinação","Pico (mm)","Seção (mm)","Zero adotado (mm)","Outro zero (mm)","Pinos exig. / disp."],
                      [[t["combinacao"],decimal_br(t["pico_mm"]),decimal_br(t["secao_mm"]),
                        decimal_br(t["zero_adotado_mm"]),decimal_br(t["zero_oposto_mm"]),
                        f"{t['requeridos']} / {t['disponiveis']}"] for t in cruzamentos[:5]],[.23,.14,.14,.18,.15,.16])))
    if env := meta.get("envoltoria_tensoes"):
        linhas = [[mesa,t["combinacao"],num(t["x_mm"],3),*(num(m,4) for m in t["momentos_kNm"]),
                   num(t["sigma_MPa"],4)] for mesa,t in env["mesas"].items()]
        blocos.extend([("h","Envoltória de tensões de serviço na região positiva"),
            ("p",f"Combinações raras analisadas · {env['combinacoes']}. Trechos · {env['trechos']}. "
             "Cada mesa é verificada pelo maior módulo entre as extremidades e os vértices internos das "
             "parábolas de tensão. Momentos na seção crítica em kN·m. Tração positiva e compressão negativa. "
             "O CSV completo consta no JSON do caso."),
            ("tbl",(["Mesa","Combinação","x (mm)","M pré","M curta","M longa","σ (MPa)"],linhas,
                    [.12,.19,.14,.13,.13,.13,.16]))])
    if meta.get("tensoes_els_apoios"):
        linhas = [[t["lado"],num(t["pre"]),num(t["pos"]),num(t["inferior"]),num(t["superior"]),
                  num(t["armadura"]) if t["armadura"] is not None else "—"] for t in meta["tensoes_els_apoios"]]
        blocos.extend([("h","Tensões de serviço nos apoios"),
            ("p","Momentos em kN·m e tensões em MPa. Tração positiva; seção fissurada no apoio quando há armadura considerada. Sem crédito ao concreto tracionado."),
            ("tbl",(["Apoio","M pré","M pós","Mesa inf.","Mesa sup.","Armadura"],linhas,[.17,.14,.14,.17,.17,.21]))])
    if detalhada:
        blocos.extend([("h","Distribuição dos conectores"),("img",figuras[1]),
            ("p",f"Primeira estação a {decimal_br(r['posicoes'][0])} mm do apoio esquerdo. {r['n_total']} pinos instalados. "
                 +resumo_interacao_completa(r["n_integral"],c.pinos_linha)
                 +" Os pinos coincidentes com M máximo ficam fora da contagem de ambos os trechos."),
            ("h","Desenvolvimento do cálculo")])
        if len(figuras)>2:
            blocos.extend([("img",figuras[2]),("p","Corte local perpendicular às nervuras. Inclinação da fôrma e posição do pino esquemáticas.")])
        if completa:
            blocos.extend(desenvolvimento(c,r,checks,meta))
        else:
            fyd=c.fy/1.1
            fcd=c.fck/1.4
            coef=min(1,(40/c.fck)**(1/3))
            cr=max(.7,c.msd/r["mrd"])
            cp=1 if c.escorada else .85
            comp=r["eta"]*r["fhd"]
            ca=max(0,(p.area*fyd/1000-comp)/2)
            tac=ca+comp
            area_comp=ca*1000/fyd
            yp=(area_comp/p.bf if area_comp <= p.bf*p.tf else p.tf+(area_comp-p.bf*p.tf)/p.tw)
            q=pi*c.diametro**2/4
            lp=1.10*sqrt(5.34*E/c.fy)
            descricoes=[
                ("Largura efetiva • L.2.2",f"Limite de largura = {num(c.base_largura/8)} mm por lado. Após os limites geométricos, b = {num(r['b'])} mm e tc = {num(r['tc'])} mm."),
                ("Propriedades de cálculo",f"fyd = fy/1,10 = {num(fyd)} MPa. fcd = fck/1,40 = {num(fcd)} MPa. Coeficiente ηc = {num(coef,3)}."),
                ("Pino com cabeça • L.4.2.1",f"Acs = πd²/4 = {num(q)} mm². Rg = {num(r['rg'])}, Rp = {num(r['rp'])}, γcs = 1,25. "
                 f"0,5 Acs √(fck Ec)/γcs = {num(r['qc'])} kN. Rg Rp Acs fu/γcs = {num(r['qs'])} kN. O menor ramo dá QRd = {qrd_txt} kN."),
                ("Interação • L.2.3.1.1.2",f"Fhd = mín(A fy,d; 0,85 ηc fcd b tc) = {fhd_txt} kN. "
                 f"O trecho com menos pinos tem {min(r['ne'],r['nd'])}. η = mín(1; n QRd/Fhd) = {razao(r['eta'],4)}. "
                 f"Com as áreas das mesas inferior e superior, ρ = {num(p.rho,4)}, cp = {num(cp)}, cr = {razao(cr,3)} e ηmín = {razao(r['eta_min'],4)}."),
                ("Flexão positiva • L.2.3.1.1",f"Ccd = {num(comp)} kN. Bloco comprimido a = {num(r['bloco'])} mm. "
                 f"Compressão e tração no aço de {num(ca)} e {num(tac)} kN. "
                 + (f"A linha neutra plástica no aço está a {num(yp)} mm da face superior. " if ca>1e-8 else "Toda a seção de aço está tracionada. ")
                 + f"O somatório dos momentos das resultantes plásticas fornece MRd = {mrd} kN·m."),
                ("Cisalhamento vertical • L.3 e 5.4.3",f"Aw = d tw = {num(p.d*p.tw)} mm². h/tw = {num(p.h_plana/p.tw)}. kv = 5,34 e λp = {num(lp)}. VRd = {vrd} kN."),
                ("Rigidez de serviço • L.1.2",f"Ief = Ia + √η (Itr − Ia). Razões modulares E/Ec e 3E/Ec. "
                 f"Ief de curta duração = {num(r['curta'].ief/1e4,1)} cm⁴ e de longa duração = {num(r['longa'].ief/1e4,1)} cm⁴. "
                 f"Wef na fibra inferior = {num(r['curta'].wef/1000,1)} e {num(r['longa'].wef/1000,1)} cm³, respectivamente.")]
            if meta.get("momentos_ELS_kNm") or meta.get("envoltoria_tensoes"):
                if r["eta"]==1:
                    descricoes.append(("Tensões de serviço • combinação rara",
                        "Para cada fase, com y medido desde a base do perfil, somam-se 10⁶ M y / I na mesa inferior "
                        "e 10⁶ M (y − d) / I na superior. Usam-se y e I do aço na pré-cura e da seção transformada nas fases curta e longa."))
                elif not c.exige_completa:
                    descricoes.append(("Tensão de serviço • combinação rara",
                        "Estimativa na mesa inferior · σ = 10⁶ (Mpré/Wa + Mcurto/Wef,curto + Mlongo/Wef,longo)."))
            if meta.get("seções_críticas"):
                descricoes.append(("Seções críticas • L.4.3.1",f"Ma,Rd do aço para FLA = {resistencia_fla(meta['Ma_Rd_FLA_kNm'])}. "
                                   +" / ".join(f"x = {decimal_br(x)} mm, MSd = {decimal_br(m)} kN·m" for x,m in meta["seções_críticas"])+"."))
            if meta.get("costura") and costura_calculada(checks):
                arm=meta["costura"]
                descricoes.append(("Costura • planos d-d",f"At/s por plano = {num(arm['At_mm2_m'])} mm²/m, fy = {num(arm['fy_MPa'])} MPa e massa específica = {num(arm['densidade_kg_m3'])} kg/m³. A demanda considera a assimetria da largura efetiva. A resistência considera as duas superfícies com a altura da capa e despreza o crédito da chapa."))
            if flecha:
                descricoes.append(("Flecha de serviço por fases","Para cada fase, δ = 10⁶ L² (5 Mu/48 + Mp/12) / (E I), com L em mm e momentos em kN·m. Mu provém da carga uniforme e Mp da carga central. Parcelas pré-cura, curta e longa: "+", ".join(num(v)+" mm" for v in flecha['parcelas_mm'])+"."))
            for titulo,txt in descricoes:
                blocos.extend([("sub",titulo),("p",txt)])
    blocos.append(("h","Verificações executadas"))
    if nota := nota_limite(checks):
        blocos.append(("p",nota))
    conector=max((l for l in checks if grupo(l)=="Conectores e geometria"),key=utilizacao,default=None)
    selecao=checks if detalhada else [l for l in checks if l in falhas or grupo(l)!="Conectores e geometria"
                                     or l==conector or l[0].startswith("Seção crítica •")]
    if not detalhada:
        blocos.append(("p","A tabela inclui todas as reprovações, o critério de conectores e geometria de maior utilização "
                           "e a seção crítica governante do lote, quando houver. As demais verificações constam nas memórias detalhada e completa."))
    linhas=[]
    for l in selecao:
        nome,s,d,u,ref=l
        resultado="Aprovado" if atende_criterio(s,d,u) else "Reprovado"
        unidade="%" if u=="fração" else u
        escala=100 if u=="fração" else 1
        linhas.append([nome + ("\n"+ref if detalhada else ""),*par(s*escala,d*escala),unidade,percentual(utilizacao(l),1),resultado])
    blocos.append(("tbl",(["Critério","Solicitado","Disponível","Un.","Uso %","Estado"],linhas,[.33,.14,.14,.09,.12,.18])))
    blocos.append(("h","Verificações complementares"))
    for v in pendencias:
        blocos.append(("p","• "+v))
    if c.estacoes_reais:
        desvios = meta.get("desvios_estacoes_mm")
        posicoes = lista_estacoes(r["posicoes"], desvios)
        blocos.extend([("h","Posições das estações informadas"),
                       ("p","Abscissas em mm desde o apoio esquerdo, em ordem crescente. "
                        "A numeração inclui todas as estações instaladas, inclusive nos limites dos trechos.")])
        if desvios:
            blocos.append(("p",f"Entre parênteses, o módulo do desvio em relação ao centro da nervura, em mm. "
                           f"O maior desvio, {decimal_br(max(desvios),0)} mm, define as folgas extremas. "
                           "Usa-se o menor QRd para a interação e o maior para a demanda na armadura."))
        passo = 5 if desvios else 8
        for i in range(0,len(posicoes),passo):
            grupo_x = posicoes[i:i+passo]
            intervalo = f"{i+1} a {i+len(grupo_x)}" if len(grupo_x)>1 else str(i+1)
            blocos.append(("p",f"Nº {intervalo}   |   " + " · ".join(grupo_x)))
    if revisoes := meta.get("revisoes_json"):
        blocos.append(("h","Conferência dos arquivos JSON"))
        for nome, resumo in revisoes.items():
            blocos.extend([("sub",f"{nome} · SHA-256 do arquivo exportado"),("p",resumo)])
    return blocos


def pdf(blocos):
    out=BytesIO()
    doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=17*mm,rightMargin=17*mm,topMargin=15*mm,bottomMargin=15*mm)
    seq=[]
    def par(txt,tam=9,cor=AZUL,bold=False,antes=0,depois=3,junto=False):
        estilo=ParagraphStyle("viga",fontName="VigaBold" if bold else "VigaSans",fontSize=tam,leading=tam*1.25,
                              textColor=colors.HexColor("#"+cor),alignment=TA_LEFT,spaceBefore=antes,spaceAfter=depois,keepWithNext=junto)
        return Paragraph(escape(str(txt)).replace("\n","<br/>"),estilo)
    for tipo,item in blocos:
        if tipo=="img":
            img=Image(BytesIO(item))
            img.drawWidth=min(doc.width-12,img.drawWidth,150*mm)
            img.drawHeight=img.drawWidth*img.imageHeight/img.imageWidth
            seq.extend([img,Spacer(1,5)])
        elif tipo=="tbl":
            tit,linhas,largs=item
            dados=[[par(v,8,"FFFFFF",True,depois=0) for v in tit]]
            larguras=[x*(doc.width-12) for x in largs]
            for linha in linhas:
                celulas=[]
                for v,largura in zip(linha,larguras,strict=True):
                    tam=8
                    if str(v).replace(".","").replace(",","").lstrip("-").isdigit():
                        # Reservar as duas margens da célula sem quebrar os decimais.
                        tam=min(8,(largura-12.1)/pdfmetrics.stringWidth(str(v),"VigaSans",1))
                    celulas.append(par(v,tam,VERMELHO if v=="Reprovado" else VERDE if v=="Aprovado" else AZUL,depois=0))
                dados.append(celulas)
            tab=Table(dados,colWidths=larguras,repeatRows=1,hAlign="LEFT")
            tab.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#"+AZUL)),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F0F4F3")]),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3)]))
            seq.append(tab)
        else:
            tam={"titulo":20,"h":13,"sub":10,"status":12,"p":9}[tipo]
            cor=(VERDE if item.startswith(("APROVADO","ATENDE")) else ("956315" if item.startswith("PENDENTE") else VERMELHO)) if tipo=="status" else AZUL
            seq.append(par(item,tam,cor,tipo!="p",7 if tipo in ("h","sub","status") else 0,4,tipo in ("h","sub","titulo")))
    def margem(canv,doc):
        canv.setFont("VigaSans",8)
        canv.setFillColor(colors.HexColor("#"+AZUL))
        canv.drawString(17*mm,10*mm,"LRO Soluções de Engenharia LTDA.  ·  Viga Mista "+VERSAO)
        canv.drawRightString(A4[0]-17*mm,10*mm,str(doc.page))
    doc.build(seq,onFirstPage=margem,onLaterPages=margem)
    return out.getvalue()


def word(blocos):
    doc=Document()
    sec=doc.sections[0]
    sec.page_width,sec.page_height=Cm(21),Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.7)
    sec.top_margin=sec.bottom_margin=Cm(1.8)
    sec.footer_distance=Cm(.8)
    sec.footer.paragraphs[0].add_run("LRO Soluções de Engenharia LTDA.  ·  Viga Mista "+VERSAO+"   |   ").font.size=Pt(12)
    pg=OxmlElement("w:fldSimple")
    pg.set(qn("w:instr"),"PAGE")
    sec.footer.paragraphs[0]._p.append(pg)
    for nome in ("Normal","Title","Heading 1","Heading 2","Footer"):
        estilo=doc.styles[nome]
        estilo.font.name="Times New Roman"
        estilo.font.size=Pt(12)
        fonts=estilo.element.get_or_add_rPr().rFonts
        for chave in list(fonts.attrib):
            if "theme" in chave.lower():
                del fonts.attrib[chave]
        for atributo in ("ascii","hAnsi","cs","eastAsia"):
            fonts.set(qn("w:"+atributo),"Times New Roman")
        estilo.paragraph_format.space_after=Pt(3)
        estilo.paragraph_format.line_spacing=1.0
        if nome in ("Title","Heading 1","Heading 2"):
            estilo.font.bold=True
            estilo.font.color.rgb=RGBColor.from_string(AZUL)
            estilo.paragraph_format.space_before=Pt(7)
    pr=doc.styles["Title"].element.get_or_add_pPr()
    for borda in pr.findall(qn("w:pBdr")):
        pr.remove(borda)
    largura_figura=14.5 if sum(tipo=="img" for tipo,_ in blocos)==1 else 16.8
    for tipo,item in blocos:
        if tipo=="eq":
            inserir_formula(doc,item)
        elif tipo=="criterio":
            inserir_criterio(doc,item)
        elif tipo=="img":
            doc.add_picture(BytesIO(item),width=Cm(largura_figura))
            doc.paragraphs[-1].alignment=1
        elif tipo=="tbl":
            tit,linhas,largs=item
            t=doc.add_table(rows=0,cols=len(tit))
            t.alignment=WD_TABLE_ALIGNMENT.CENTER
            t.autofit=False
            for col,w in zip(t.columns,largs):
                col.width=Cm(17.4*w)
            for i,vals in enumerate([tit,*linhas]):
                row=t.add_row()
                pr=row._tr.get_or_add_trPr()
                pr.append(OxmlElement("w:cantSplit"))
                if i==0:
                    pr.append(OxmlElement("w:tblHeader"))
                for cell,v,w in zip(row.cells,vals,largs):
                    cell.width=Cm(17.4*w)
                    fill=OxmlElement("w:shd")
                    fill.set(qn("w:fill"),AZUL if i==0 else "F0F4F3" if i%2==0 else "FFFFFF")
                    cell._tc.get_or_add_tcPr().append(fill)
                    pp=cell.paragraphs[0]
                    if i==0:
                        pp.paragraph_format.keep_with_next=True
                    pp.paragraph_format.space_after=Pt(2)
                    pp.paragraph_format.space_before=Pt(2)
                    run=pp.add_run(v)
                    run.font.name="Times New Roman"
                    run.font.size=Pt(10)
                    run.bold=i==0 or v in ("Aprovado","Reprovado")
                    run.font.color.rgb=RGBColor.from_string("FFFFFF" if i==0 else VERMELHO if v=="Reprovado" else VERDE if v=="Aprovado" else AZUL)
        else:
            pp=doc.add_paragraph(style={"titulo":"Title","h":"Heading 1","sub":"Heading 2"}.get(tipo,"Normal"))
            rr=pp.add_run(item)
            if tipo=="titulo":
                rr.font.color.rgb=RGBColor.from_string("172C34")
            if tipo=="status":
                rr.bold=True
                rr.font.color.rgb=RGBColor.from_string(VERDE if item.startswith(("APROVADO","ATENDE")) else ("956315" if item.startswith("PENDENTE") else VERMELHO))
    out=BytesIO()
    doc.save(out)
    return out.getvalue()
