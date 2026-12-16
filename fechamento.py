"""Escopo do cálculo, posições de projeto e registros para fechamento."""
from math import isfinite, ceil
import re

from calculo import E, ValorCalculado, racional
from materiais import validar_fy_armadura
from fases import ES_ARMADURA, secao_fissurada, pinos_apoio, tracao_armadura

COMPLETA = "Fechamento • exigir interação completa"
ESTUDO = "Estudo • avaliar interação parcial"
MODO = "Critério de fechamento"


def atende_criterio(s, d, un):
    """Em interação, qualquer déficit de η já exige mais um pino."""
    return s <= d if un == "fração" else s <= d + 1e-9


def situacao(checks, pendencias, externas):
    """Conclusão comum à tela, ao JSON e às memórias. Uma falha prevalece sobre pendências."""
    if any(not atende_criterio(s, d, un) for _,s,d,un,_ in checks):
        return "REPROVADO"
    if not checks or pendencias or externas:
        return "PENDENTE"
    return "ATENDE"

REFERENCIAS = (
    ("modelo","Modelo e combinações","Análise e envoltórias de construção, ELU e ELS, inclusive vínculos, retirada das escoras, carregamentos relevantes e efeitos locais."),
    ("detalhe","Conectores, costura e ligações","Detalhe de modulação, pinos, certificado do lote e resistência especificada, solda, costura em superfícies aplicáveis, ancoragem, laços de borda e transmissão de esforços/estabilidade dos apoios."),
    ("laje","Laje e verificações de serviço","Verificação da fôrma e da laje (Anexo N), fissuração, vibração e outros critérios de serviço aplicáveis."),
)

def posicoes_reais(texto, vao):
    """Posições a partir do apoio, separadas por ponto e vírgula ou espaços."""
    if not texto.strip():
        return ()
    valores=[]
    for item in re.split(r"[;\s]+",texto.strip()):
        if not item:
            continue
        try:
            x=float(item.replace(",","."))
        except ValueError as erro:
            raise ValueError("Use apenas cotas em mm separadas por espaços ou ponto e vírgula.") from erro
        if not isfinite(x) or not 0 < x < vao:
            raise ValueError("Cada estação deve estar estritamente entre os apoios.")
        valores.append(x)
    if not valores or len(valores)>5000:
        raise ValueError("Informe de uma a 5.000 estações.")
    valores.sort()
    if any(b-a<1e-7 for a,b in zip(valores,valores[1:])):
        raise ValueError("Estações repetidas. Agrupe os pinos do mesmo eixo em uma única estação.")
    return tuple(valores)

def tensoes_elasticas_positivas(c,r,momentos):
    """Aço, fibras extrema inferior e superior, flexão da seção com interação completa.
    Positivo = tração. Momentos incrementais da combinação rara na MESMA seção.
    """
    if len(momentos)!=3 or any(not isfinite(m) or m<0 for m in momentos):
        raise ValueError("Informe três momentos positivos ou nulos de serviço na mesma seção.")
    if r["eta"] < 1:
        raise ValueError("O cálculo elástico de duas fibras exige interação completa no trecho.")
    p=c.perfil
    ys=[p.yc,r["curta"].ln,r["longa"].ln]
    ii=[p.inercia,r["curta"].itr,r["longa"].itr]
    tensao_inf=1e6*sum(m*y/i for m,y,i in zip(momentos,ys,ii))
    tensao_sup=1e6*sum(m*(y-p.d)/i for m,y,i in zip(momentos,ys,ii))
    return tensao_inf,tensao_sup

def tensoes_elasticas_apoio(c, apoio, m_pre, m_pos, es=None):
    """Flexão rara por fases no apoio. M positivo traciona a fibra inferior.
    Concreto tracionado desprezado; armadura elástica transformada para o aço do perfil.
    Sem crédito à armadura quando a resistência do apoio foi definida pelo aço isolado.
    """
    if es is None:
        es = apoio.get("es", ES_ARMADURA)
    if not all(isfinite(x) for x in (m_pre,m_pos,es)) or m_pos>0 or es<=0:
        raise ValueError("Na seção negativa, informe o momento pós-cura negativo ou zero e o Es positivo.")
    p=c.perfil
    y=p.yc
    i=p.inercia
    ns=es/E
    yr=None
    if "area" in apoio:
        if apoio.get("pinos",0)<apoio.get("exigidos",1):
            raise ValueError("A armadura no apoio exige interação completa comprovada pelos conectores.")
        secao = secao_fissurada(c, apoio["area"], apoio["cobr_eixo"], es)
        yr, y, i = secao["eixo_armadura"], secao["y_neg"], secao["ineg"]
    s0=1e6*(m_pre*p.yc/p.inercia+m_pos*y/i)
    sd=1e6*(m_pre*(p.yc-p.d)/p.inercia+m_pos*(y-p.d)/i)
    sr=1e6*ns*m_pos*(y-yr)/i if yr is not None else None
    return dict(inferior=s0,superior=sd,armadura=sr,ix_mm4=i,y_mm=y)

def conferir_els_apoios(c, secao, apoios, momentos):
    """O ELS usa a seção e os incrementos de serviço, sem recorrer ao MRd ou ao Mcr."""
    checks, resultados, faltas = [], [], []
    for lado, (pre, pos) in momentos.items():
        entrada = apoios[lado]
        detalhe = {}
        try:
            c.perfil.validar()
            if "mista" in entrada:
                m = entrada["mista"]
                if any(m.get(k) is None for k in ("area","fys","cobr_eixo")):
                    raise ValueError("Informe a área, o aço e a posição da armadura ancorada.")
                if not secao or not secao.get("q") or not secao.get("posicoes"):
                    raise ValueError("Confira os conectores para verificar a interação no apoio.")
                ts = tracao_armadura(m["area"],m["fys"])
                n, exigidos = pinos_apoio(c,secao,lado,ts)
                detalhe = dict(area=m["area"],cobr_eixo=m["cobr_eixo"],pinos=n,exigidos=exigidos)
            elif "aco" not in entrada and "falha_local" not in entrada:
                raise ValueError("Defina a seção resistente no apoio.")
            tensoes = tensoes_elasticas_apoio(c,detalhe,pre,pos)
        except ValueError as erro:
            faltas.append(f"ELS apoio {lado} • {erro}")
            continue
        for mesa in ("inferior","superior"):
            checks.append((f"Tensão de serviço • mesa {mesa} • apoio {lado}",
                           abs(tensoes[mesa]),c.fy,"MPa","L.1.2.3"))
        if tensoes["armadura"] is not None:
            checks.append((f"Tensão de serviço • armadura • apoio {lado}",
                           abs(tensoes["armadura"]),entrada["mista"]["fys"],"MPa","L.1.2.3"))
        resultados.append(dict(lado=lado,pre=pre,pos=pos,**tensoes))
    return checks, resultados, faltas


def calcular_laco(qrd_max, n, area, fy, abaixo, altura, diametro, hf):
    """Laço crítico de borda, com abscissa vertical até a face superior da barra.

    QRd máximo por pino envolve os sentidos de cisalhamento. A área é a
    efetiva das pernas ancoradas, independente da bitola usada no encaixe.
    """
    validar_fy_armadura(fy)
    if (not all(isfinite(x) and x > 0 for x in (qrd_max,n))
        or any(x is not None and (not isfinite(x) or x <= 0) for x in (area,altura,diametro))
        or (abaixo is not None and (not isfinite(abaixo) or abaixo < 0))):
        raise ValueError("Dados de resistência ou posição do laço inválidos.")
    tracao = .5*qrd_max*n
    minima = tracao*1.15*1000/fy
    resistente = area*fy/(1.15*1000) if area is not None else None
    checks = []
    if resistente is not None:
        checks.append(("Borda • tração no laço",tracao,resistente,"kN","L.1.3.7"))
    face_inf = None
    entra_na_nervura = False
    if abaixo is not None:
        checks.append(("Borda • laço abaixo do topo do stud",25.,abaixo,"mm","L.1.3.7"))
        if altura is not None:
            if diametro is not None:
                # A face na mesa ainda exige comprovar o encaixe na nervura.
                # Na cota hF a barra está toda na capa. Usar as cotas decimais
                # antes de converter os resultados em números para a tela.
                ocupacao = racional(abaixo) + racional(diametro)
                z = racional(altura) - ocupacao
                entra_na_nervura = 0 <= z < racional(hf)
                face_inf = ValorCalculado(z)
                checks.append(("Borda • espaço para a barra do laço",ValorCalculado(ocupacao),altura,"mm","Geometria do laço"))
            elif abaixo > altura:
                checks.append(("Borda • posição do laço acima da mesa",abaixo,altura,"mm","Geometria do laço"))
    dados = dict(QRd_max_kN=qrd_max, pinos=n, area_mm2=area, fy_MPa=fy,
                 TSd_kN=tracao, TRd_kN=resistente, area_min_mm2=minima,
                 area_sugerida_mm2=ceil(100*minima)/100, diametro_mm=diametro,
                 ate_face_superior_mm=abaixo, face_inferior_acima_mesa_mm=face_inf,
                 entra_na_nervura=entra_na_nervura)
    return dados, checks


def verificacoes_laco(qrd, n, area, fy, abaixo):
    """Tração e afastamento mínimo para consultas sem a geometria da seção."""
    return calcular_laco(qrd, n, area, fy, abaixo, None, None, None)[1]
