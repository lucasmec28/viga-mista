"""Viga de alma cheia com região de momento positivo. Unidades internas: N, mm, MPa."""
from dataclasses import dataclass
from math import ceil, floor, isfinite, pi, sqrt

from interacao import contar, por_lado

E = 200_000.0
GA, GC, GCS = 1.10, 1.40, 1.25  # ELU normal


@dataclass(frozen=True)
class Perfil:
    d: float
    bf: float
    tw: float
    tf: float
    h_plana: float
    area: float
    inercia: float

    # bf e tf designam a mesa superior. No catálogo ambas as mesas são iguais.
    bf_inferior: float | None = None
    tf_inferior: float | None = None

    @property
    def bi(self):
        return self.bf if self.bf_inferior is None else self.bf_inferior

    @property
    def ti(self):
        return self.tf if self.tf_inferior is None else self.tf_inferior

    @property
    def hw(self):
        return self.d - self.tf - self.ti

    @property
    def yc(self):
        """Centroide medido a partir da face inferior do aço, em mm."""
        if self.bf == self.bi and self.tf == self.ti:
            return self.d / 2
        return propriedades_chapas(self.d, self.bi, self.bf, self.ti, self.tf, self.tw)[1]

    @property
    def rho(self):
        return 0.5 * (self.bi * self.ti / (self.bf * self.tf) - 1)

    @classmethod
    def soldado(cls, d, bi, bs, ti, ts, tw):
        area, _, ix = propriedades_chapas(d, bi, bs, ti, ts, tw)
        return cls(d, bs, tw, ts, d-ti-ts, area, ix, bi, ti)

    @property
    def iy_chapas(self):
        return (self.ti*self.bi**3 + self.hw*self.tw**3 + self.tf*self.bf**3) / 12

    def validar(self):
        area_chapas, _, i_chapas = propriedades_chapas(self.d, self.bi, self.bf, self.ti, self.tf, self.tw)
        if not all(isfinite(v) and v > 0 for v in (self.h_plana, self.area, self.inercia)):
            raise ValueError("Informe dimensões e propriedades positivas para o perfil.")
        if self.h_plana > self.hw + 1:
            raise ValueError("Confira a altura plana da alma, as mesas e as espessuras.")
        if not 0.99 * area_chapas <= self.area <= 1.10 * area_chapas:
            raise ValueError("A área informada diverge da geometria do perfil I. Confira as unidades.")
        if not 0.98*i_chapas <= self.inercia <= 1.12*i_chapas:
            raise ValueError("Confira a inércia do eixo forte e as dimensões da seção.")


def propriedades_chapas(d, bi, bs, ti, ts, tw):
    """Área, centroide desde a base e inércia forte de três retângulos centrados."""
    hw = d - ti - ts
    if not all(isfinite(v) and v > 0 for v in (d, bi, bs, ti, ts, tw, hw)) or tw >= min(bi, bs):
        raise ValueError("As seis dimensões devem ser positivas, a altura deve superar a soma das espessuras das mesas e a alma deve ser mais estreita que ambas.")
    retangulos = ((bi, ti, ti/2), (tw, hw, ti+hw/2), (bs, ts, d-ts/2))
    area = sum(b*h for b,h,y in retangulos)
    centro = sum(b*h*y for b,h,y in retangulos) / area
    ix = sum(b*h**3/12 + b*h*(y-centro)**2 for b,h,y in retangulos)
    return area, centro, ix


@dataclass(frozen=True)
class Caso:
    perfil: Perfil
    vao: float
    fy: float
    fck: float
    ec: float
    hf: float
    altura_laje: float
    largura_esq: float  # limite geométrico já calculado em cada lado
    largura_dir: float
    bf_nervura: float  # largura média limitada à livre no topo
    paralelo: bool
    diametro: float
    fu_pino: float
    altura_pino: float  # após soldagem
    comprimento_comercial: float
    cob_req: float
    pinos_linha: int
    emh: float
    passo: float
    primeira: float
    afast_transv: float
    sobre_alma: bool
    passo_fix_forma: float | None  # intervalo combinado declarado se houver fixações adicionais
    msd: float  # kN.m, flexão positiva
    vsd: float  # kN, módulo
    x_max: float
    escorada: bool
    nulo_esq: float = 0.0
    nulo_dir: float | None = None
    largura_por_vao: bool = False
    exige_completa: bool = False
    estacoes_reais: tuple = ()
    fixacoes_adicionais: bool = False
    fundo_livre: float | None = None
    topo_livre: float | None = None

    @property
    def base_largura(self):
        return self.vao if self.largura_por_vao else self.le_positivo

    @property
    def fim_positivo(self):
        return self.vao if self.nulo_dir is None else self.nulo_dir

    @property
    def le_positivo(self):
        return self.fim_positivo-self.nulo_esq


@dataclass(frozen=True)
class Rigidez:
    ln: float  # a partir da base do aço
    itr: float
    ief: float
    wef: float


def rigidez(p, largura, tc, hf, razao_modular, eta):
    """Despreza concreto tracionado. Eixo neutro por equilíbrio de áreas transformadas."""
    topo = p.d + hf + tc
    base = p.d + hf
    b = largura / razao_modular
    y = (p.area*p.yc + b*tc*(base+tc/2)) / (p.area+b*tc)
    if y > base:
        # Aço em tração. A_a (topo - x - yc) = b x²/2.
        altura = 2*p.area*(topo-p.yc)/(p.area+sqrt(p.area**2+2*b*p.area*(topo-p.yc)))
        y = topo-altura
    altura = min(tc, topo-y)
    itr = p.inercia + p.area*(y-p.yc)**2
    itr += b*altura**3/12 + b*altura*(topo-altura/2-y)**2
    fracao = sqrt(min(1.0, eta))
    wa = p.inercia/p.yc
    return Rigidez(y, itr, p.inercia+fracao*(itr-p.inercia), wa+fracao*(itr/y-wa))


def momento_plastico(p, fyd, compressao, bloco, altura_laje):
    """Equilíbrio do bloco plástico; coordenadas medidas para baixo a partir do topo do aço."""
    a_comprimida = max(0, (p.area-compressao/fyd)/2)
    a_mesa = p.bf*p.tf
    if a_comprimida <= a_mesa:
        profundidade = a_comprimida/p.bf
        primeiro_momento = a_comprimida*profundidade/2
    else:
        if a_comprimida > a_mesa + p.hw*p.tw and (p.bf != p.bi or p.tf != p.ti):
            raise ValueError("A linha neutra plástica alcança a mesa inferior. O método implementado abrange a linha neutra na laje, na mesa superior ou na alma.")
        a_alma = a_comprimida-a_mesa
        profundidade = p.tf+a_alma/p.tw
        primeiro_momento = a_mesa*p.tf/2+a_alma*(p.tf+(profundidade-p.tf)/2)
    # Momento das tensões em torno do topo do aço. A resultante de forças é nula.
    return (fyd*(p.area*(p.d-p.yc)-2*primeiro_momento)+compressao*(altura_laje-bloco/2))/1e6


def verifica(c):
    p = c.perfil
    p.validar()
    if p.bi*p.ti > 3*p.bf*p.tf:
        raise ValueError("Área da mesa inferior maior que três vezes a área da mesa superior. Fora do domínio de L.2.3.1.1.2 para esta verificação.")
    positivos = [c.vao, c.fy, c.ec, c.hf, c.altura_laje, c.bf_nervura, c.diametro,
                 c.fu_pino, c.altura_pino, c.comprimento_comercial, c.cob_req, c.passo, c.primeira]
    if any(not isfinite(v) or v <= 0 for v in positivos):
        raise ValueError("Confira os comprimentos e as resistências. Devem ser positivos.")
    if not 20 <= c.fck <= 90 or not 0 < c.x_max < c.vao or c.primeira >= c.vao:
        raise ValueError("Confira fck (20–90 MPa), posição do primeiro pino e seção de M máximo.")
    if min(c.largura_esq, c.largura_dir, c.msd, c.vsd, c.emh) < 0:
        raise ValueError("O módulo considera momento positivo e cortante em módulo.")
    if any(v is not None and (not isfinite(v) or v <= 0) for v in (c.fundo_livre, c.topo_livre)):
        raise ValueError("Confira as aberturas livres da nervura, em mm.")
    if c.pinos_linha not in (1, 2, 3):
        raise ValueError("O arranjo admite uma a três linhas transversais de pinos por estação.")
    if not 0 <= c.nulo_esq < c.x_max < c.fim_positivo <= c.vao:
        raise ValueError('M máximo deve ficar entre os dois pontos de momento nulo, dentro do vão.')
    tc = c.altura_laje-c.hf
    b = min(c.base_largura/8, c.largura_esq) + min(c.base_largura/8, c.largura_dir)
    if tc <= 0 or b <= 0:
        raise ValueError("Informe uma capa de concreto e uma largura colaborante positivas.")
    esbeltez = p.h_plana/p.tw
    if esbeltez > 3.76*sqrt(E/c.fy):
        raise ValueError("Alma fora do domínio plástico de L.2.3.1.1. Verifique pelo método elástico aplicável.")
    if c.paralelo and c.bf_nervura/c.hf < 1.5 and c.pinos_linha != 1:
        raise ValueError("L.4.2.1.2 não fornece Rg para esse grupo em nervura paralela estreita.")
    if c.paralelo:
        rg = 1 if c.bf_nervura/c.hf >= 1.5 else 0.85
        rp = 0.75
    else:
        rg = (1, 0.85, 0.70)[c.pinos_linha-1]
        rp = 0.75 if c.emh >= 50 else 0.60
    area_pino = pi*c.diametro**2/4
    qc = 0.5*area_pino*sqrt(c.fck*c.ec)/GCS
    qs = rg*rp*area_pino*c.fu_pino/GCS
    q = min(qc, qs)
    n_estacoes = ceil((c.vao-c.primeira)/c.passo)
    if n_estacoes > 5000:
        raise ValueError("Confira o passo e o vão em milímetros.")
    posicoes = list(c.estacoes_reais) if c.estacoes_reais else [
        c.primeira+i*c.passo for i in range(n_estacoes) if c.primeira+i*c.passo < c.vao]
    if (not posicoes or len(posicoes)>5000 or not all(0 < x < c.vao for x in posicoes)
            or any(b-a<1e-7 for a,b in zip(posicoes,posicoes[1:]))):
        raise ValueError("Confira a sequência das estações dos conectores.")
    intervalos = [x2-x1 for x1,x2 in zip(posicoes,posicoes[1:])]
    passo_min = min(intervalos) if intervalos else c.passo
    passo_max = max(intervalos) if intervalos else c.passo
    # A lista pode simplesmente ser outra forma de descrever a distribuição regular.
    uniforme = not c.estacoes_reais or (len(intervalos) > 0 and passo_max-passo_min <= 1e-6
        and max(posicoes[0], c.vao-posicoes[-1]) <= passo_max+1e-6)
    passo_fix = None
    if not c.paralelo:
        passo_fix = c.passo_fix_forma if c.fixacoes_adicionais else passo_max
        if passo_fix is not None and (not isfinite(passo_fix) or passo_fix <= 0):
            raise ValueError("Informe o maior intervalo efetivo entre as fixações da fôrma, em mm.")
    if c.estacoes_reais and not c.paralelo:
        if any(abs((x-c.primeira)/c.passo-round((x-c.primeira)/c.passo))*c.passo>.1 for x in posicoes):
            raise ValueError("Há estações fora da malha de nervuras adotada. Para arranjo irregular transversal, use o passo de uma nervura e uma primeira estação alinhada.")
    ne = contar(posicoes,c.nulo_esq,c.x_max,c.pinos_linha)
    nd = contar(posicoes,c.x_max,c.fim_positivo,c.pinos_linha)
    n = min(ne, nd)
    fyd = c.fy/GA
    tensao_bloco = 0.85*min(1, (40/c.fck)**(1/3))*c.fck/GC
    fhd = min(p.area*fyd, tensao_bloco*b*tc)
    comp = min(n*q, fhd)
    eta = comp/fhd
    bloco = comp/(tensao_bloco*b)
    mrd = momento_plastico(p, fyd, comp, bloco, c.altura_laje)
    cr = max(0.7, c.msd/mrd)
    rho = p.rho
    eta0 = 1-E/(580*c.fy)*(0.75-0.45*rho-(0.030-0.015*rho)*c.le_positivo/1000)
    eta_min = min(1, max(0.4*cr*(1+0.8*rho), (1 if c.escorada else 0.85)*cr**2*eta0))
    eta_requerida = 1.0 if c.exige_completa else eta_min
    vrd = cortante_aco(p,c.fy)
    checks = [
        ("Momento positivo", c.msd, mrd, "kN·m", "L.2.3.1.1"),
        ("Cortante vertical", c.vsd, vrd, "kN", "L.3 / 5.4.3"),
        ("Grau mínimo de interação", eta_requerida, eta, "fração", "L.2.3.1.1.2"),
        ("Altura da nervura", c.hf, 75, "mm", "L.2.6.1"),
        ("Largura útil da nervura", 50+(4*c.diametro*(c.pinos_linha-1) if c.paralelo and c.hf >= 40 else 0),
         c.bf_nervura, "mm", "L.2.6"),
        ("Diâmetro do fuste", c.diametro, 19, "mm", "L.2.6.1"),
        ("Capa acima da fôrma", 50, tc, "mm", "L.2.6.1"),
        ("Projeção do pino acima da fôrma", 40, c.altura_pino-c.hf, "mm", "L.2.6.1"),
        ("Cobrimento sobre a cabeça", max(10, c.cob_req), c.altura_laje-c.altura_pino, "mm", "L.4.1 / L.4.4.3"),
        ("Altura instalada mínima", 4*c.diametro, c.altura_pino, "mm", "L.4.1"),
        ("Altura instalada × comprimento comercial", c.altura_pino, c.comprimento_comercial, "mm", "Geometria"),
        ("Espaçamento longitudinal mínimo", 4*c.diametro, passo_min, "mm", "L.4.3.4"),
        ("Espaçamento longitudinal máximo", passo_max, min(8*c.altura_laje, float('inf') if c.paralelo else 915),
         "mm", "L.4.3.3"),
    ]
    if c.pinos_linha > 1:
        checks.append(("Espaçamento transversal mínimo", 4*c.diametro, c.afast_transv, "mm", "L.4.3.4"))
        checks.append(("Ocupação transversal pelos fustes", (c.pinos_linha-1)*c.afast_transv+c.diametro,
                       p.bf, "mm", "Geometria da mesa"))
    if c.paralelo:
        ocupacao = (c.pinos_linha-1)*c.afast_transv+c.diametro
        if c.fundo_livre is not None:
            checks.append(("Ocupação no fundo da nervura", ocupacao, c.fundo_livre,
                           "mm", "Geometria da nervura"))
        if c.topo_livre is not None and (c.fundo_livre is None or c.topo_livre < c.fundo_livre):
            checks.append(("Ocupação no topo da nervura", ocupacao, c.topo_livre,
                           "mm", "Geometria da nervura"))
    if not c.sobre_alma or c.pinos_linha > 1:
        checks.append(("Diâmetro × espessura da mesa", c.diametro, 2.5*p.tf, "mm", "L.4.4.1"))
    if passo_fix is not None:
        checks.append(("Fixações da fôrma contra arrancamento", passo_fix, 450, "mm", "L.2.6.2 b"))
    return dict(b=b, tc=tc, q=q/1000, qc=qc/1000, qs=qs/1000, rg=rg, rp=rp, ne=ne, nd=nd,
                malha_uniforme=uniforme, passo_min=passo_min, passo_max=passo_max, passo_fix_forma=passo_fix,
                n_total=len(posicoes)*c.pinos_linha, posicoes=posicoes, fhd=fhd/1000,
                n_integral=ceil(fhd/q), eta=eta, eta_min=eta_min, eta_requerida=eta_requerida, bloco=bloco, mrd=mrd, vrd=vrd,
                interacao_trechos=por_lado(c.nulo_esq,c.x_max,c.fim_positivo,ne,nd,q,fhd,eta_requerida),
                curta=rigidez(p,b,tc,c.hf,E/c.ec,eta), longa=rigidez(p,b,tc,c.hf,3*E/c.ec,eta),
                checks=checks)


def secao_critica(c, r, x, momento, mrd_fla):
    """L.4.3.1. Distribuição de conectores em trechos com força concentrada."""
    if not c.nulo_esq < x < c.fim_positivo or momento < 0 or momento > c.msd or mrd_fla <= 0:
        raise ValueError("Confira posição dentro da região positiva, momentos da mesma combinação e resistência do aço à FLA.")
    if abs(x-c.x_max) < 1e-7:
        raise ValueError("A seção de momento máximo já é verificada no dimensionamento principal.")
    lado_esquerdo = x < c.x_max
    n = r["ne"] if lado_esquerdo else r["nd"]
    disponiveis = sum(c.nulo_esq+1e-7 < pos < x-1e-7 if lado_esquerdo else x+1e-7 < pos < c.fim_positivo-1e-7 for pos in r["posicoes"])*c.pinos_linha
    exigidos = 0 if momento <= mrd_fla else ceil(n*(momento-mrd_fla)/(c.msd-mrd_fla))
    return exigidos, disponiveis


def costura_transversal(c, r, at_metro, fys, densidade):
    """Limite conservador na seção d-d (duas superfícies). Resultados em N/mm = kN/m."""
    if not r["malha_uniforme"]:
        raise ValueError("Costura numérica não abrange passo variável. Verifique a distribuição local e as superfícies aplicáveis externamente.")
    if c.paralelo or min(c.largura_esq,c.largura_dir) <= 0:
        raise ValueError("A verificação d-d implementada exige viga interna com nervuras transversais.")
    if not 2000 <= densidade <= 2800 or at_metro < 0 or fys <= 0:
        raise ValueError("Confira a massa específica do concreto e os dados da armadura.")
    tc = r["tc"]
    larguras = [min(c.base_largura/8,v) for v in (c.largura_esq,c.largura_dir)]
    assimetria = 2*max(larguras)/sum(larguras)
    fluxo = []
    for n, dist in [(r["ne"],c.x_max-c.nulo_esq),(r["nd"],c.fim_positivo-c.x_max)]:
        transferida = min(n*r["q"],r["fhd"])*1000
        fluxo.append(assimetria*transferida/dist)
    eta_dens = 0.3+0.7*min(densidade,2400)/2400
    eta_c = min(1,(40/c.fck)**(1/3))
    # A favor da segurança, adota hef >= tc, despreza AF, Along e o crédito de Ablc.
    acv_s = 2*tc
    concreto = 0.6*eta_dens*acv_s*0.21*c.fck**(2/3)/GC
    limite = 0.2*eta_dens*acv_s*eta_c*c.fck/GC
    resistente = min(concreto + 2*at_metro/1000*fys/1.15, limite)
    return [("Costura • seção d-d • fluxo longitudinal",max(fluxo),resistente,"kN/m","L.1.3.4–5"),
            ("Costura mínima em cada plano d-d",0.001*tc*1000,at_metro,"mm²/m","L.1.3.6")]

def folgas_pino(largura_meia_altura, diametro, deslocamento=0):
    """Folgas do fuste às paredes na metade da altura, eixo positivo à direita."""
    centrada = (largura_meia_altura-diametro)/2
    return centrada+deslocamento, centrada-deslocamento


def flecha_por_momentos(vao, inercias, momentos):
    """Flecha no meio do vão biapoiado, mm. M de serviço em kN·m por fase."""
    parcelas = []
    for inercia, (m_uniforme, m_central) in zip(inercias, momentos, strict=True):
        parcelas.append(1e6*vao**2/(E*inercia)*(5*m_uniforme/48+m_central/12))
    return parcelas


def cortante_aco(p, fy):
    """Alma sem enrijecedores intermediários, kv=5,34. NBR 8800, 5.4.3."""
    esbeltez = p.h_plana/p.tw
    lp = 1.10*sqrt(5.34*E/fy)
    lr = 1.37*sqrt(5.34*E/fy)
    fator = 1 if esbeltez <= lp else (lp/esbeltez if esbeltez <= lr else 1.24*(lp/esbeltez)**2)
    return fator*.60*p.d*p.tw*fy/GA/1000
