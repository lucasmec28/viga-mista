"""Escopo do cálculo, posições de projeto e registros para fechamento."""
from math import isfinite
import re

from calculo import E
from fases import ES_ARMADURA, secao_fissurada

COMPLETA = "Fechamento • exigir interação completa"
ESTUDO = "Estudo • avaliar interação parcial"
MODO = "Critério de fechamento"

REFERENCIAS = (
    ("modelo","Modelo e combinações","Análise e envoltórias de construção, ELU e ELS, inclusive vínculos, retirada das escoras, carregamentos relevantes e efeitos locais."),
    ("detalhe","Conectores, costura e ligações","Detalhe de modulação, pinos, solda, costura em superfícies aplicáveis, ancoragem, laços de borda e transmissão de esforços/estabilidade dos apoios."),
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
    if r["eta"]<1-1e-9:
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

def verificacoes_laco(qrd, n, area, fy, abaixo):
    """L.1.3.7: força para o laço e distância vertical mínima; não verifica ancoragem."""
    if not all(isfinite(x) and x>0 for x in (qrd,n,area,fy)) or not isfinite(abaixo) or abaixo<0:
        raise ValueError("Dados de resistência ou posição do laço inválidos.")
    return [("Borda • tração no laço",.5*qrd*n,area*fy/(1.15*1000),"kN","L.1.3.7"),
            ("Borda • laço abaixo do topo do stud",25.,abaixo,"mm","L.1.3.7")]
