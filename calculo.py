"""Viga de alma cheia com região de momento positivo. Unidades internas: N, mm, MPa."""
from dataclasses import dataclass, replace
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import lru_cache
from math import ceil, floor, isfinite, sqrt

from interacao import TOL, aviso_zero_interno, contar, minimo_inteiro, por_lado
from materiais import validar_fy_armadura

E = 200_000.0
GA, GC, GCS = 1.10, 1.40, 1.25  # ELU normal


class ValorCalculado(float):
    """Conserva a fração original entre etapas sem mudar o formato numérico do JSON."""
    def __new__(cls, fracao):
        valor = super().__new__(cls, fracao)
        valor.fracao = fracao
        return valor


def racional(valor):
    """Usa o decimal informado ou o resultado exato antes da conversão para a tela."""
    return valor.fracao if isinstance(valor, ValorCalculado) else Fraction(str(valor))

def posicao_no_lb(vao, lado, lb, divisor=1):
    """Abscissa medida desde a esquerda, sem arredondar antes de subtrair."""
    distancia = racional(lb)/divisor
    return float(distancia if lado == "esquerdo" else racional(vao)-distancia)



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
    def razao_mesas(self):
        if self.bi == self.bf and self.ti == self.tf:
            return 1
        return racional(self.bi)*racional(self.ti) / (racional(self.bf)*racional(self.tf))

    @property
    def rho(self):
        return float((self.razao_mesas - 1)/2)

    @classmethod
    def soldado(cls, d, bi, bs, ti, ts, tw):
        _, _, ix = propriedades_chapas(d, bi, bs, ti, ts, tw)
        # A altura livre do soldado nasce das três cotas. No laminado, h
        # continua sendo o valor tabelado, já descontados os raios.
        h = ValorCalculado(racional(d)-racional(ti)-racional(ts))
        area = ValorCalculado(racional(bi)*racional(ti) + racional(bs)*racional(ts)
                              + racional(h)*racional(tw))
        return cls(d, bs, tw, ts, h, area, ix, bi, ti)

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
        # O eixo x é perpendicular à alma. Para o perfil soldado, Iy é exato
        # pelas três chapas. As bitolas laminadas também têm Ix > Iy tabelado.
        if self.inercia <= self.iy_chapas:
            ix, iy = (f"{i/1e4:.2f}".replace(".", ",") for i in (self.inercia, self.iy_chapas))
            raise ValueError(f"Fora do domínio de flexão no eixo forte. Ix = {ix} cm⁴ e Iy = {iy} cm⁴. "
                             "Este modelo exige Ix maior que Iy. Confira altura, larguras e orientação da alma "
                             "ou analise o eixo de flexão pelo método aplicável da NBR 8800, 5.4.2.")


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
    largura_mh_real: float | None = None  # cota da seção, independente da largura conservadora
    desvio_stud: float | None = None  # em módulo, em relação ao eixo da nervura, para o grupo inteiro
    passo_nervuras: float | None = None  # uma nervura, mesmo com estações salteadas
    desvio_mesa: float | None = None
    folga_solda: float | None = None  # exigida no plano de solda, não ao longo de todo o fuste
    eixos_projeto: bool = False  # lista de projeto sobre nervuras com emendas fora da malha nominal
    paredes_retas: bool = True  # em corte parcial, declarar False para uma seção especial
    desvios_estacoes: tuple[float, ...] | None = None  # módulos, na ordem de estacoes_reais

    @property
    def largura_fustes(self):
        """Ocupação no corte normal à nervura. Em corte longitudinal os fustes se sobrepõem."""
        return self.diametro + ((self.pinos_linha-1)*self.afast_transv if self.paralelo else 0.)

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
    """Equilíbrio a partir do topo do aço, conforme L.2.3.1.1.1.

    Nos laminados Aa é tabelada. O bloco comprimido é aproximado pelas
    larguras da mesa e da alma, sem modelar separadamente as concordâncias.
    A comparação com Zx em fases.py é uma verificação de sensibilidade.
    """
    # A fronteira entre alma e mesa inferior pertence à alma. Não
    # arredondar a área nem criar uma folga no limite do método.
    a_comprimida = max(0, (racional(p.area)-racional(compressao)/racional(fyd))/2)
    a_mesa = racional(p.bf)*racional(p.tf)
    if a_comprimida <= a_mesa:
        profundidade = a_comprimida/p.bf
        primeiro_momento = a_comprimida*profundidade/2
    else:
        altura = racional(p.d)-racional(p.tf)-racional(p.ti)
        if a_comprimida > a_mesa + altura*racional(p.tw) and (p.bf != p.bi or p.tf != p.ti):
            raise ValueError("A linha neutra plástica entra na mesa inferior. O método implementado abrange a linha neutra na laje, na mesa superior ou na alma.")
        a_alma = a_comprimida-a_mesa
        profundidade = p.tf+a_alma/p.tw
        primeiro_momento = a_mesa*p.tf/2+a_alma*(p.tf+(profundidade-p.tf)/2)
    # Momento das tensões em torno do topo do aço. A resultante de forças é nula.
    return (fyd*(p.area*(p.d-p.yc)-2*primeiro_momento)+compressao*(altura_laje-bloco/2))/1e6


def tensao_bloco_concreto(fck):
    return 0.85*min(1, (40/fck)**(1/3))*fck/GC


# O teto da quantidade de conectores é descontínuo nos números inteiros.
# Preservar as parcelas antes da representação binária usada nos gráficos e no JSON.
_PI = Decimal("3.141592653589793238462643383279502884197169399375105820974944592307816")


@lru_cache(maxsize=512)
def _resistencias_pino(d, fu, fck, ec, rg, rp, rp_max):
    """Parcelas em kN, com precisão estendida inclusive na raiz do concreto."""
    with localcontext() as ctx:
        ctx.prec = 60
        d, fu, fck, ec, rg, rp, rp_max, gama = map(
            lambda x: Decimal(str(x)), (d, fu, fck, ec, rg, rp, rp_max, GCS))
        fator = _PI*d*d/(4000*gama)
        forcas = (fator*(fck*ec).sqrt()/2, fator*rg*rp*fu, fator*rg*rp_max*fu)
        return tuple(ValorCalculado(Fraction(x)) for x in forcas)


def _forca_interacao(c):
    """Força em kN a partir das cotas originais e das duas resultantes."""
    le = racional(c.vao) if c.largura_por_vao else racional(c.fim_positivo)-racional(c.nulo_esq)
    b = sum(min(le/8, racional(x)) for x in (c.largura_esq, c.largura_dir))
    tc = racional(c.altura_laje)-racional(c.hf)
    aco = racional(c.perfil.area)*racional(c.fy)/racional(GA)
    concreto = racional(.85)*racional(c.fck)*b*tc/racional(GC)
    if c.fck > 40:
        with localcontext() as ctx:
            ctx.prec = 60
            fator = (Decimal(40)/Decimal(str(c.fck)))**(Decimal(1)/3)
            concreto *= Fraction(fator)
    return ValorCalculado(min(aco, concreto)/1000)


@lru_cache(maxsize=32)
def estacoes_automaticas(vao, primeira, passo):
    """Pontos do arranjo dentro do vão aberto, usando as cotas decimais digitadas."""
    fim, inicio, intervalo = (Decimal(str(valor)) for valor in (vao, primeira, passo))
    if not 0 < inicio < fim or intervalo <= 0 or inicio + 5000*intervalo < fim:
        raise ValueError("Confira a primeira estação, o passo e o limite de 5.000 estações.")
    # Construir a lista uma única vez por geometria, inclusive nos lotes de combinações.
    n, resto = divmod(fim-inicio, intervalo)
    quantidade = int(n) + int(resto != 0)
    return tuple(float(inicio + i*intervalo) for i in range(quantidade))


def validar_fy_perfil(fy):
    """Domínio do aço estrutural. As barras de armadura têm requisitos próprios."""
    if fy is None or not isfinite(fy) or not 0 < fy <= 450:
        raise ValueError("O fy nominal do perfil deve ser positivo e no máximo 450 MPa "
                         "(NBR 8800:2024, 4.6.2.2.1 a 4.6.2.2.3). Confira a especificação e a espessura do aço.")


def fora_da_malha(posicoes, primeira, passo):
    """Tolerância de leitura em mm. A lista ativa conserva as abscissas sem arredondamento."""
    return any(abs((x-primeira)/passo-round((x-primeira)/passo))*passo > .1 for x in posicoes)


def largura_meia_altura(fundo, topo):
    """Trapézio de paredes retas, a partir das duas cotas de projeto."""
    return ValorCalculado((racional(fundo) + racional(topo))/2)


def _passo_entre_nervuras(posicoes, desvios):
    """Maior passo mínimo possível entre os centros das nervuras ocupadas."""
    if len(posicoes) < 2:
        return None
    if desvios is None:
        # Com deslocamento comum, todos os centros sofrem a mesma translação.
        return ValorCalculado(min(racional(b)-racional(a) for a,b in zip(posicoes, posicoes[1:])))
    # Para cada centro candidato basta guardar o melhor mínimo até ele.
    # Assim a estação intermediária tem um só centro para os dois intervalos.
    melhores = {}
    for x, d in zip(posicoes, desvios):
        x, d = racional(x), racional(d)
        centros = (x-d, x+d)
        if not melhores:
            melhores = dict.fromkeys(centros, float("inf"))
        else:
            melhores = {centro: max(min(passo, centro-anterior) for anterior, passo in melhores.items())
                        for centro in centros}
    return ValorCalculado(max(melhores.values()))


def geometria_nervura(c, passo_minimo=None):
    """Fundo e topo juntos definem o trapézio. Em cortes parciais, a hipótese é explícita."""
    fundo, topo, largura = c.fundo_livre, c.topo_livre, c.largura_mh_real
    desvio = c.desvio_stud
    if largura is not None and (not isfinite(largura) or largura <= 0):
        raise ValueError("Confira a largura livre em hF/2.")
    if desvio is not None and (not isfinite(desvio) or desvio < 0):
        raise ValueError("Informe o desvio do stud em módulo.")
    if not isfinite(c.emh) or c.emh < 0:
        raise ValueError("Confira a menor folga do stud em hF/2.")
    for passo in (c.passo_nervuras, passo_minimo):
        if passo is not None and (not isfinite(passo) or passo <= 0 or
                any(v is not None and racional(v) >= racional(passo) for v in (c.bf_nervura, fundo, topo, largura))):
            if passo is passo_minimo and c.desvios_estacoes is not None:
                raise ValueError(f"Os desvios informados não permitem separar as nervuras. O menor passo "
                                 f"entre centros pode atingir no máximo {passo:g} mm. As aberturas precisam "
                                 "ser menores que esse valor. Confira o corte do deck, as posições reais "
                                 "dos pinos e o desvio de cada estação em relação à sua nervura.")
            if passo is passo_minimo and c.estacoes_reais and c.desvios_estacoes is None:
                raise ValueError(f"As aberturas da nervura devem ser menores que o passo real de {passo:g} mm. "
                                 "A lista simples considera um deslocamento comum, no mesmo sentido. "
                                 "Se o sentido ou a distância ao centro variar, use posição:desvio em cada "
                                 "estação, mesmo para desvios de mesmo módulo. Confira os eixos no desenho.")
            raise ValueError(f"As aberturas da nervura devem ser menores que o passo entre duas nervuras ({passo:g} mm). Confira o corte e a modulação da fôrma.")
        if passo is not None and c.paredes_retas and largura is None and fundo is not None and topo is None:
            # L.2.6.1 b. bF pode ter sido reduzida. Trata-se de um limite
            # para o topo, não de uma cota real de montagem ou soldagem.
            minimo = 2*racional(c.bf_nervura) - racional(fundo)
            if minimo >= racional(passo):
                limite = (racional(fundo)+racional(passo))/2
                raise ValueError(f"Com fundo de {fundo:g} mm, bF de {c.bf_nervura:g} mm exige topo "
                                 f"de pelo menos {float(minimo):g} mm, incompatível com o passo de {passo:g} mm. "
                                 f"Em paredes retas, bF deve ser menor que {float(limite):g} mm. "
                                 "Informe as cotas reais do trapézio e confira a quantidade de pinos por estação "
                                 "em L.2.6.1 b e L.2.6.3 c.")
    if c.paredes_retas and largura is not None:
        if fundo is not None:
            implicito = 2*racional(largura) - racional(fundo)
            if implicito <= 0 or any(p is not None and implicito >= racional(p)
                                     for p in (c.passo_nervuras, passo_minimo)):
                raise ValueError(f"Com fundo de {fundo:g} mm e abertura de {largura:g} mm em hF/2, "
                                 f"o topo do trapézio teria {float(implicito):g} mm. A abertura deve "
                                 "ser positiva e menor que o passo. Confira o corte em Viga e laje.")
            if topo is None and racional(c.bf_nervura) > implicito:
                raise ValueError(f"A largura bF supera a abertura de {float(implicito):g} mm no topo "
                                 "do trapézio deduzida do fundo e da largura em hF/2.")
        if (fundo is None or topo is None) and racional(c.bf_nervura) > racional(largura):
            raise ValueError(f"Em paredes retas, a largura bF não pode superar os {largura:g} mm "
                             "livres em hF/2. Confira as medidas ou informe a seção especial em Viga e laje.")
    if fundo is not None and topo is not None:
        media = largura_meia_altura(fundo, topo)
        if largura is not None and abs(largura - media) > 1e-7:
            raise ValueError("Em um trapézio de paredes retas, a largura em hF/2 deve ser a média do fundo e do topo. Use a largura de referência ou reveja o corte.")
        largura = media
    if not c.paralelo and topo is not None and c.bf_nervura > topo + 1e-7:
        raise ValueError("A largura bF não pode superar a abertura livre no topo da nervura.")
    if not c.paralelo and fundo is not None and topo is not None and c.bf_nervura > largura + 1e-7:
        raise ValueError("A largura bF supera a abertura em hF/2 no corte adotado. Confira a geometria da nervura em Viga e laje.")
    if not c.paralelo and largura is not None:
        limite = (racional(largura) - racional(c.diametro))/2
        if limite < 0:
            raise ValueError("A abertura na meia altura é menor que o diâmetro do fuste.")
        # A cota de entrada deve caber sem tolerância. Quando o desvio é
        # conhecido, e_mh é redundante e pode conter resíduo de cálculo.
        # Nesse caso as duas folgas de Rp são recalculadas pelas cotas.
        cota = racional(c.emh if desvio is None else desvio)
        if cota > limite or (desvio is not None and c.emh + desvio > limite + 1e-9):
            raise ValueError("A menor folga eₘₕ é incompatível com o fuste e a abertura em hF/2. Confira o corte e os dois sentidos de cisalhamento.")
        if desvio is None:
            desvio = float(max(0, limite - racional(c.emh)))
    folgas = {}
    if desvio is not None:
        for face, abertura in (("fundo", fundo), ("topo", topo)):
            if abertura is not None:
                folgas[face] = (abertura - c.largura_fustes)/2 - desvio
        if c.paralelo and largura is not None:
            folgas["meia altura"] = (largura - c.largura_fustes)/2 - desvio
    return desvio, folgas


def esbeltez_ate(h, t, fy, coeficiente, k=1):
    """Compara h/t ≤ coeficiente √(k E/fy) sem arredondar razões ou raízes."""
    return racional(h)**2*racional(fy) <= (racional(t)*racional(coeficiente))**2*racional(k)*racional(E)


def alma_compacta(p, fy):
    """Limite inclusivo de L.1.1.2 c e da Tabela D.1 para alma simétrica."""
    return esbeltez_ate(p.h_plana, p.tw, fy, 3.76)


def minimo_estudo(c, q, fhd, n_integral, flexao):
    """Menor quantidade por lado para flexão e interação, com o mesmo QRd.

    A cada estação, a compressão na laje e MRd crescem até a interação
    completa. Assim, cr e o mínimo de interação não aumentam. A busca
    binária considera estações inteiras e não substitui o detalhamento.
    """
    # O fechamento também importa o núcleo de cálculo. A importação local
    # permite usar a mesma comparação de momentos sem duplicar a tolerância.
    from fechamento import atende_criterio
    grupo = c.pinos_linha

    def atende(estacoes):
        n = estacoes*grupo
        try:
            _, mrd, eta_min = flexao(n)
        except ValueError:
            # Em seções assimétricas, a linha neutra de um arranjo com
            # menos conectores pode atingir a mesa inferior, fora do método.
            return False
        return atende_criterio(c.msd, mrd, "kN·m") and n >= minimo_inteiro(fhd, q, eta_min)

    a, b = 0, (n_integral+grupo-1)//grupo
    if not atende(b):
        return None
    while b-a > 1:
        meio = (a+b)//2
        if atende(meio):
            b = meio
        else:
            a = meio
    return b*grupo


def espacamento_maximo(altura_laje, paralelo):
    """L.4.3.3. Por critério conservador, o limite vale nas duas direções."""
    return 8*altura_laje if paralelo else min(8*altura_laje, 915)


def largura_minima_nervura(hf, paralelo, grupo, diametro):
    return 50 + (4*diametro*(grupo-1) if paralelo and hf >= 40 else 0)


def limite_estacoes(c, inicio, fim):
    """Limite superior no trecho aberto, sem presumir espaço nas estações vizinhas.

    Na distribuição automática transversal, contam-se também as nervuras
    saltadas, mantendo a modulação nominal. Uma lista real só informa eixos
    ocupados, sem descrever todos os eixos livres ou as emendas.
    """
    a, b = racional(inicio)+racional(TOL), racional(fim)-racional(TOL)
    limite = max(0, ceil((b-a)/(4*racional(c.diametro))))
    if not c.paralelo and not c.estacoes_reais and c.passo_nervuras is not None:
        passo, origem = racional(c.passo_nervuras), racional(c.primeira)
        if racional(c.passo) % passo == 0:
            # Índices inteiros i que satisfazem a < origem + i*passo < b.
            eixos = ceil((b-origem)/passo) - floor((a-origem)/passo) - 1
            limite = min(limite, max(0, eixos))
    return limite


class InteracaoSemFlexao(ValueError):
    """Diagnóstico de interação completa quando o modelo de flexão não se aplica."""
    def __init__(self, motivo, dados):
        self.dados = dados
        super().__init__(motivo)


def verifica(c, *, parcial_sem_vsd=False, interacao_sem_msd=False):
    validar_fy_perfil(c.fy)
    p = c.perfil
    p.validar()
    if p.razao_mesas > 3:
        raise ValueError("Área da mesa inferior maior que três vezes a área da mesa superior. Fora do domínio de L.2.3.1.1.2 para esta verificação.")
    positivos = [c.vao, c.fy, c.ec, c.hf, c.altura_laje, c.bf_nervura, c.diametro,
                 c.fu_pino, c.altura_pino, c.comprimento_comercial, c.cob_req]
    if not c.estacoes_reais or (not c.paralelo and not c.eixos_projeto):
        # Uma lista na malha nominal ainda precisa da origem e do passo de referência.
        positivos.extend([c.passo, c.primeira])
    if any(not isfinite(v) or v <= 0 for v in positivos):
        raise ValueError("Confira os comprimentos e as resistências. Devem ser positivos.")
    if not 20 <= c.fck <= 50:
        raise ValueError("O concreto de densidade normal requer fck de 20 a 50 MPa (NBR 8800:2024, 4.6.3.1).")
    if not 0 < c.x_max < c.vao or (not c.estacoes_reais and c.primeira >= c.vao):
        raise ValueError("Confira a posição do primeiro pino e a seção de M máximo.")
    cotas = (c.largura_esq, c.largura_dir, c.emh)
    sem_msd = interacao_sem_msd and c.exige_completa and c.msd is None
    if not sem_msd:
        cotas += (c.msd,)
    if c.vsd is not None or not parcial_sem_vsd:
        cotas += (c.vsd,)
    if any(v is None or not isfinite(v) for v in cotas):
        raise ValueError("Informe larguras, esforços e folga do pino com valores finitos.")
    if min(cotas) < 0:
        raise ValueError("O módulo considera momento positivo e cortante em módulo.")
    if any(v is not None and (not isfinite(v) or v <= 0) for v in (c.fundo_livre, c.topo_livre)):
        raise ValueError("Confira as aberturas livres da nervura, em mm.")
    if type(c.pinos_linha) is not int or c.pinos_linha not in (1, 2, 3):
        raise ValueError("O arranjo admite uma a três linhas transversais de pinos por estação.")
    if not isfinite(c.afast_transv) or c.afast_transv < 0:
        raise ValueError("Confira o afastamento transversal entre pinos.")
    if c.desvio_mesa is not None and (not isfinite(c.desvio_mesa) or c.desvio_mesa < 0):
        raise ValueError("Informe o desvio transversal em relação ao eixo da alma em módulo.")
    if c.eixos_projeto and (c.paralelo or not c.estacoes_reais):
        raise ValueError("Para usar os eixos de projeto, informe a lista de estações em nervuras perpendiculares.")
    if c.eixos_projeto and c.passo_nervuras is None:
        raise ValueError("Informe o passo nominal das nervuras, inclusive com eixos de projeto.")
    if c.desvios_estacoes is not None:
        if c.paralelo or not c.estacoes_reais or len(c.desvios_estacoes) != len(c.estacoes_reais):
            raise ValueError("Informe um desvio por estação da lista em nervuras perpendiculares.")
        if any(not isfinite(d) or d < 0 for d in c.desvios_estacoes):
            raise ValueError("Informe o desvio de cada estação em módulo finito e não negativo.")
        maior = max(c.desvios_estacoes)
        if c.desvio_stud is None:
            c = replace(c, desvio_stud=maior)
        elif c.desvio_stud != maior:
            raise ValueError("O desvio do stud deve coincidir com o maior módulo da lista de estações.")
    if not 0 <= c.nulo_esq < c.x_max < c.fim_positivo <= c.vao:
        raise ValueError('M máximo deve ficar entre os dois pontos de momento nulo, dentro do vão.')
    tc = c.altura_laje-c.hf
    b_esq = min(c.base_largura/8, c.largura_esq)
    b_dir = min(c.base_largura/8, c.largura_dir)
    b = b_esq + b_dir
    if tc <= 0 or b <= 0:
        raise ValueError("Informe uma capa de concreto e uma largura colaborante positivas.")
    if not alma_compacta(p, c.fy):
        raise ValueError("Alma fora do domínio plástico de L.2.3.1.1. Verifique pelo método elástico aplicável.")
    # Usar a mesma razão decimal para o domínio do grupo e seu fator Rg.
    # Uma divisão binária pode transformar a igualdade em uma razão menor.
    paralela_estreita = c.paralelo and 2*racional(c.bf_nervura) < 3*racional(c.hf)
    if paralela_estreita and c.pinos_linha != 1:
        raise ValueError("L.4.2.1.2 não fornece Rg para esse grupo em nervura paralela estreita.")
    posicoes = list(c.estacoes_reais or estacoes_automaticas(c.vao,c.primeira,c.passo))
    if (not posicoes or len(posicoes)>5000 or not all(0 < x < c.vao for x in posicoes)
            or any(b-a<1e-7 for a,b in zip(posicoes,posicoes[1:]))):
        raise ValueError("Confira a sequência das estações dos conectores.")
    intervalos = [x2-x1 for x1,x2 in zip(posicoes,posicoes[1:])]
    passo_min = min(intervalos, default=None)
    passo_max = max(intervalos, default=None)
    if c.estacoes_reais and not c.paralelo and not c.eixos_projeto and fora_da_malha(posicoes, c.primeira, c.passo):
        raise ValueError("Há estações fora da malha de nervuras adotada. Confira o primeiro eixo e o passo ou selecione as coordenadas de projeto em Conectores e registre o detalhe de montagem.")
    # O alinhamento dos pinos na malha não garante o alinhamento dos centros.
    # Com desvios por estação a mesma geometria física vale em ambos os modos.
    conferir_centros = bool(c.estacoes_reais) and not c.paralelo
    passo_centros = _passo_entre_nervuras(posicoes, c.desvios_estacoes) if conferir_centros else None
    desvio_nervura, folgas_nervura = geometria_nervura(c, passo_centros)
    # L.4.2.1.3. Comparar ambas as folgas antes da conversão para a tela.
    # A força que mobiliza o laço e a costura pode ser maior no outro sentido.
    emh_min = racional(c.emh)
    emh_max = None
    largura_real = c.largura_mh_real
    if c.fundo_livre is not None and c.topo_livre is not None:
        largura_real = largura_meia_altura(c.fundo_livre, c.topo_livre)
    if not c.paralelo and largura_real is not None:
        livre = racional(largura_real) - racional(c.diametro)
        if c.desvio_stud is None:
            emh_max = livre - emh_min
        else:
            # Com desvio conhecido, as duas folgas derivam das cotas originais.
            desvio = racional(c.desvio_stud)
            emh_max = livre/2 + desvio
            emh_min = livre/2 - desvio
    if c.paralelo:
        rg = 0.85 if paralela_estreita else 1
        rp = 0.75
    else:
        rg = (1, 0.85, 0.70)[c.pinos_linha-1]
        rp = 0.75 if emh_min >= 50 else 0.60
    # Sem a largura real, o maior Rp possível envolve ambos os sentidos.
    rp_max = 0.75 if emh_max is None or emh_max >= 50 else 0.60
    if emh_max is not None:
        emh_max = ValorCalculado(emh_max)
    qc, qs, qs_max = _resistencias_pino(c.diametro, c.fu_pino, c.fck, c.ec, rg, rp, rp_max)
    q_kN = min(qc, qs, key=racional)
    q_max = min(qc, qs_max, key=racional)
    q = racional(q_kN)*1000
    # Hipótese do modelo uniforme, não limite normativo para o recuo do apoio.
    # A mesma lista de posições deve dar o mesmo resultado, qualquer que seja a origem.
    recuos = (posicoes[0], c.vao-posicoes[-1])
    variavel = bool(intervalos) and passo_max-passo_min > 1e-6
    recuo_maior = bool(intervalos) and max(recuos) > passo_max+1e-6
    uniforme = bool(intervalos) and not variavel and not recuo_maior
    malha = dict(uniforme=uniforme, passo_variavel=variavel, recuo_maior_que_passo=recuo_maior,
                 recuo_esq_mm=recuos[0], recuo_dir_mm=recuos[1], passo_min_mm=passo_min, passo_max_mm=passo_max)
    passo_fix = None
    if not c.paralelo:
        passo_fix = c.passo_fix_forma if c.fixacoes_adicionais else passo_max
        if passo_fix is not None and (not isfinite(passo_fix) or passo_fix <= 0):
            raise ValueError("Informe o maior intervalo efetivo entre as fixações da fôrma, em mm.")
    ne = contar(posicoes,c.nulo_esq,c.x_max,c.pinos_linha)
    nd = contar(posicoes,c.x_max,c.fim_positivo,c.pinos_linha)
    n = min(ne, nd)
    fyd = ValorCalculado(racional(c.fy)/racional(GA))
    tensao_bloco = tensao_bloco_concreto(c.fck)
    fhd_kN = _forca_interacao(c)
    fhd = racional(fhd_kN)*1000
    n_integral = minimo_inteiro(fhd_kN, q_kN)
    rho = p.rho
    eta0 = 1-E/(580*c.fy)*(0.75-0.45*rho-(0.030-0.015*rho)*c.le_positivo/1000)

    def flexao(pinos):
        comp = ValorCalculado(fhd if pinos >= n_integral else min(pinos*q, fhd))
        bloco = comp/(tensao_bloco*b)
        mrd = momento_plastico(p, fyd, comp, bloco, c.altura_laje)
        if sem_msd:
            return bloco, mrd, None  # Só a interação completa independe de MSd.
        cr = max(0.7, c.msd/mrd)
        eta_min = min(1, max(0.4*cr*(1+0.8*rho), (1 if c.escorada else 0.85)*cr**2*eta0))
        return bloco, mrd, eta_min

    def por_trecho(exigencia, estudo):
        trechos = por_lado(c.nulo_esq, c.x_max, c.fim_positivo, ne, nd, q_kN, fhd_kN, exigencia, estudo)
        # A recomendação arredonda o grupo. O critério usa a força efetivamente disponível.
        alvo = n_integral if c.exige_completa else estudo
        estacoes = None if alvo is None else (alvo+c.pinos_linha-1)//c.pinos_linha
        for t in trechos:
            t.update(minimo_estacoes=estacoes,
                     minimo_pinos_agrupados=None if estacoes is None else estacoes*c.pinos_linha,
                     limite_estacoes=limite_estacoes(c,t["inicio_mm"],t["fim_mm"]))
        return trechos

    try:
        bloco, mrd, eta_min = flexao(n)
    except ValueError as erro:
        if not c.exige_completa:
            raise
        # Fhd e QRd independem da posição da linha neutra. Não extrapolar MRd.
        dados = dict(interacao_trechos=por_trecho(1., None), mrd=None, q=q_kN,
                     fhd=fhd_kN, b=b, b_esq=b_esq, b_dir=b_dir)
        raise InteracaoSemFlexao(str(erro), dados) from erro
    eta_requerida = 1.0 if c.exige_completa else eta_min
    n_estudo = None if c.exige_completa else minimo_estudo(c, q_kN, fhd_kN, n_integral, flexao)
    trechos = por_trecho(eta_requerida, n_estudo)
    eta = min(t["eta"] for t in trechos)
    vrd = cortante_aco(p,c.fy)
    checks = [
        ("Momento positivo", c.msd, mrd, "kN·m", "L.2.3.1.1"),
        ("Grau mínimo de interação", eta_requerida, eta, "fração", "L.2.3.1.1.2"),
        ("Altura da nervura", c.hf, 75, "mm", "L.2.6.1"),
        ("Largura útil da nervura", largura_minima_nervura(c.hf,c.paralelo,c.pinos_linha,c.diametro),
         c.bf_nervura, "mm", "L.2.6"),
        ("Diâmetro do fuste", c.diametro, 19, "mm", "L.2.6.1"),
        ("Capa acima da fôrma", 50, tc, "mm", "L.2.6.1"),
        ("Projeção do pino acima da fôrma", 40, c.altura_pino-c.hf, "mm", "L.2.6.1"),
        ("Cobrimento sobre a cabeça", max(10, c.cob_req), c.altura_laje-c.altura_pino, "mm", "L.4.1 / L.4.4.3"),
        ("Altura instalada mínima", 4*c.diametro, c.altura_pino, "mm", "L.4.1"),
        ("Altura instalada × comprimento comercial", c.altura_pino, c.comprimento_comercial, "mm", "Geometria"),
    ]
    if sem_msd:
        checks.pop(0)
    if c.vsd is not None:
        checks.insert(1, ("Cortante vertical", c.vsd, vrd, "kN", "L.3 / 5.4.3"))
    maximo_eixos = espacamento_maximo(c.altura_laje, c.paralelo)
    if intervalos:
        checks.append(("Espaçamento longitudinal mínimo", 4*c.diametro, passo_min, "mm", "L.4.3.4"))
        checks.append(("Espaçamento longitudinal máximo", passo_max, maximo_eixos, "mm", "L.4.3.3"))
    if c.pinos_linha > 1:
        checks.append(("Espaçamento transversal mínimo", 4*c.diametro, c.afast_transv, "mm", "L.4.3.4"))
        checks.append(("Espaçamento transversal máximo", c.afast_transv, maximo_eixos, "mm", "L.4.3.3"))
    # A projeção na mesa independe do sentido da nervura e da dispensa de
    # d ≤ 2,5 tf. O contorno do fuste deve caber inclusive no caso de um pino.
    ocupado_mesa = (c.pinos_linha-1)*c.afast_transv+c.diametro+2*(c.desvio_mesa or 0.)
    checks.append(("Ocupação transversal pelos fustes", ocupado_mesa, p.bf, "mm", "Geometria da mesa"))
    if c.paralelo:
        ocupacao = c.largura_fustes + 2*(desvio_nervura or 0.)
        if c.fundo_livre is not None:
            checks.append(("Ocupação no fundo da nervura", ocupacao, c.fundo_livre,
                           "mm", "Geometria da nervura"))
        if c.topo_livre is not None:
            checks.append(("Ocupação no topo da nervura", ocupacao, c.topo_livre,
                           "mm", "Geometria da nervura"))
            if c.fundo_livre is not None:
                limite_bf = min(c.topo_livre, largura_real)
                checks.append(("Compatibilidade de bF com o trapézio", c.bf_nervura, limite_bf,
                               "mm", "Geometria da nervura / L.2.6"))
        if c.largura_mh_real is not None and (c.fundo_livre is None or c.topo_livre is None):
            checks.append(("Ocupação em hF/2 da nervura", ocupacao, c.largura_mh_real,
                           "mm", "Geometria da nervura"))
    elif folgas_nervura:
        for face in folgas_nervura:
            abertura = c.fundo_livre if face == "fundo" else c.topo_livre
            checks.append(("Fuste na nervura • "+face, c.diametro+2*desvio_nervura, abertura,
                           "mm", "Geometria / L.4.1"))
    if not c.sobre_alma or c.pinos_linha > 1 or c.desvio_mesa:
        checks.append(("Diâmetro × espessura da mesa", c.diametro, 2.5*p.tf, "mm", "L.4.4.1"))
    if passo_fix is not None:
        checks.append(("Fixações da fôrma contra arrancamento", passo_fix, 450, "mm", "L.2.6.2 b"))
    return dict(b=b, tc=tc, q=q_kN, qc=qc, qs=qs, rg=rg, rp=rp, ne=ne, nd=nd,
                b_esq=b_esq, b_dir=b_dir, malha=malha,
                emh_max=emh_max, rp_max=rp_max, qs_max=qs_max, q_max=q_max,
                desvio_nervura=desvio_nervura, folgas_nervura=folgas_nervura,
                malha_uniforme=uniforme, passo_min=passo_min, passo_max=passo_max, passo_fix_forma=passo_fix,
                n_total=len(posicoes)*c.pinos_linha, posicoes=posicoes, fhd=fhd_kN,
                n_integral=n_integral, eta=eta, eta_min=eta_min, eta_requerida=eta_requerida, bloco=bloco, mrd=mrd, vrd=vrd,
                interacao_trechos=trechos,
                curta=rigidez(p,b,tc,c.hf,E/c.ec,eta), longa=rigidez(p,b,tc,c.hf,3*E/c.ec,eta),
                checks=checks)


def quantidade_secao(n, momento, maximo, mrd_fla):
    """L.4.3.1. Teto exato dos valores decimais, sem tolerância sobre a demanda."""
    mi, msd, ma = map(racional, (momento, maximo, mrd_fla))
    if mi <= ma:
        return 0
    return ceil(n * (mi - ma) / (msd - ma))


def secao_critica(c, r, x, momento, mrd_fla):
    """L.4.3.1. Distribuição de conectores em trechos com força concentrada."""
    if c.nulo_esq < x < c.fim_positivo and momento == 0:
        raise ValueError(aviso_zero_interno(x))
    if not c.nulo_esq < x < c.fim_positivo or momento < 0 or momento > c.msd or mrd_fla <= 0:
        raise ValueError("Confira posição dentro da região positiva, momentos da mesma combinação e resistência do aço à FLA.")
    if abs(x-c.x_max) < 1e-7:
        raise ValueError("A seção de momento máximo já é verificada no dimensionamento principal.")
    lado_esquerdo = x < c.x_max
    n = r["ne"] if lado_esquerdo else r["nd"]
    disponiveis = sum(c.nulo_esq+1e-7 < pos < x-1e-7 if lado_esquerdo else x+1e-7 < pos < c.fim_positivo-1e-7 for pos in r["posicoes"])*c.pinos_linha
    exigidos = quantidade_secao(n, momento, c.msd, mrd_fla)
    return exigidos, disponiveis


def envoltoria_costura(c, r, at_metro, fys, densidade, lote=()):
    """L.1.3.4–6, planos d-d. Armadura constante, duas faces e apenas regiões positivas.

    Calcula o fluxo em cada lado do pico com as larguras, os pinos e a força de
    interação completa da própria região. A resistência da laje por metro é comum.
    """
    if not r["malha_uniforme"]:
        raise ValueError("Costura numérica exige malha uniforme até os apoios. Verifique externamente o fluxo local e as superfícies aplicáveis.")
    if c.paralelo or min(c.largura_esq,c.largura_dir) <= 0:
        raise ValueError("A verificação d-d implementada exige viga interna com nervuras transversais.")
    validar_fy_armadura(fys)
    if not 2000 <= densidade <= 2800 or at_metro < 0:
        raise ValueError("Confira a massa específica do concreto e os dados da armadura.")
    tc = r["tc"]
    eta_dens = 0.3+0.7*min(densidade,2400)/2400
    eta_c = min(1,(40/c.fck)**(1/3))
    # A favor da segurança, adota hef >= tc, despreza AF, Along e o crédito de Ablc.
    acv_s = 2*tc
    concreto = 0.6*eta_dens*acv_s*0.21*c.fck**(2/3)/GC
    limite = 0.2*eta_dens*acv_s*eta_c*c.fck/GC
    resistente = min(concreto + 2*at_metro/1000*fys/1.15, limite)

    principal = [dict(combinacao="Caso principal", pico_mm=c.x_max, fhd_kN=r["fhd"],
                      b_esq_mm=r["b_esq"], b_dir_mm=r["b_dir"], **t) for t in r["interacao_trechos"]]
    # O sentido desfavorável para a demanda pode diferir do que limita a interação.
    q_demanda = r.get("q_max", r["q"])
    trechos = []
    for t in principal + list(lote):
        be, bd = t["b_esq_mm"], t["b_dir_mm"]
        assimetria = 2*max(be,bd)/(be+bd)
        lm = t["fim_mm"]-t["inicio_mm"]
        forca = min(t["n"]*q_demanda, t["fhd_kN"])
        fluxo = 1000*assimetria*forca/lm
        trechos.append(dict(combinacao=t["combinacao"], pico_mm=t["pico_mm"], lado=t["lado"],
                            inicio_mm=t["inicio_mm"], fim_mm=t["fim_mm"], n=t["n"],
                            b_esq_mm=be, b_dir_mm=bd, fhd_kN=t["fhd_kN"], forca_kN=forca,
                            vSd_kN_m=fluxo, atende_fluxo=fluxo<=resistente+1e-9))
    critico = max(trechos, key=lambda t:t["vSd_kN_m"])
    demanda = critico["vSd_kN_m"]
    minimo = 0.001*tc*1000
    necessaria = (max(minimo, (demanda-concreto)*1000*1.15/(2*fys))
                  if demanda <= limite+1e-9 else None)
    checks = [("Costura • seção d-d • fluxo longitudinal",demanda,resistente,"kN/m","L.1.3.4–5"),
              ("Costura mínima em cada plano d-d",minimo,at_metro,"mm²/m","L.1.3.6")]
    dados = dict(At_mm2_m=at_metro, fy_MPa=fys, densidade_kg_m3=densidade, trechos=trechos,
                 governante=critico, q_demanda_kN=q_demanda, vRd_kN_m=resistente,
                 vRd_limite_kN_m=limite, At_necessaria_mm2_m=necessaria)
    return checks, dados


def costura_transversal(c, r, at_metro, fys, densidade, lote=()):
    """Verificações da envoltória em N/mm = kN/m e mm²/m."""
    return envoltoria_costura(c, r, at_metro, fys, densidade, lote)[0]


def folgas_pino(largura_meia_altura, diametro, deslocamento=0):
    """Folgas do fuste às paredes na metade da altura, eixo positivo à direita."""
    centrada = (racional(largura_meia_altura)-racional(diametro))/2
    desvio = racional(deslocamento)
    return ValorCalculado(centrada+desvio), ValorCalculado(centrada-desvio)


def flecha_por_momentos(vao, inercias, momentos):
    """Flecha no meio do vão biapoiado, mm. M de serviço em kN·m por fase."""
    parcelas = []
    for inercia, (m_uniforme, m_central) in zip(inercias, momentos, strict=True):
        parcelas.append(1e6*vao**2/(E*inercia)*(5*m_uniforme/48+m_central/12))
    return parcelas


def ramo_cortante(p, fy):
    """NBR 8800, 5.4.3.1.1. A igualdade em λr pertence ao ramo intermediário."""
    validar_fy_perfil(fy)
    if esbeltez_ate(p.h_plana, p.tw, fy, 1.10, 5.34):
        return "plástico"
    if esbeltez_ate(p.h_plana, p.tw, fy, 1.37, 5.34):
        return "intermediário"
    return "elástico"


def cortante_aco(p, fy):
    """Alma sem enrijecedores intermediários, kv=5,34. NBR 8800, 5.4.3."""
    ramo = ramo_cortante(p, fy)
    if ramo == "plástico":
        fator = 1
    else:
        esbeltez = float(racional(p.h_plana)/racional(p.tw))
        razao = 1.10*sqrt(5.34*E/fy)/esbeltez
        fator = razao if ramo == "intermediário" else 1.24*razao**2
    return fator*.60*p.d*p.tw*fy/GA/1000
