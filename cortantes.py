"""Verificação independente do cisalhamento da alma em ELU normal, por combinação."""
from collections import defaultdict

from calculo import cortante_aco, racional
from fechamento import atende_criterio
from formatacao import decimal_br, par, num
from interacao import TOL

ESCOPO = ("O lote verifica flexão positiva, interação dos pinos e os máximos de |VSd| informados "
          "por combinação. Sem binário, |ΔM|/Δx é um limite inferior do máximo de |VSd|. "
          "Confira separadamente os apoios, a flexão negativa e o ELS.")


def secante_diagrama(a, ma, b, mb):
    """Δx em mm, |ΔM| em kN·m e |ΔM|/Δx em kN. Exige duas seções distintas."""
    # Em uma leitura próxima do apoio, um erro minúsculo em b-a pode ser
    # amplificado pela divisão. Preserve as duas diferenças até o quociente.
    dx = racional(b)-racional(a)
    dm = abs(racional(mb)-racional(ma))
    return float(dx), float(dm), float(1000*dm/dx)


def corte_parcial(perfil, fy, vsd):
    """O perfil e o aço bastam para o cortante. Independe do conector e da laje."""
    if perfil is None:
        return None, []
    perfil.validar()
    vrd = cortante_aco(perfil, fy)
    linhas = [] if vsd is None else [("Cortante vertical", vsd, vrd, "kN", "L.3 / 5.4.3")]
    return vrd, linhas


MINIMO_PRINCIPAL = "Cortante mínimo do caso principal"
MINIMO_OBRA = "Construção • cortante mínimo"


def corte_obra(trechos, v, vrd):
    """Preserva a leitura da obra e confere o maior mínimo nominal aplicável.

    A tolerância de leitura decide apenas o aviso de incompatibilidade.
    O binário declarado afasta a secante somente no trecho a que se refere.
    """
    linhas = [] if v is None else [("Construção • cortante do aço",v,vrd,"kN","5.4.3")]
    limites = (eq["v_min_kN"] for t in trechos if (eq := t.get("equilibrio_obra"))
               and not eq.get("binario_declarado"))
    minimo = max(limites, default=None)
    if minimo is not None and (v is None or not atende_criterio(minimo, v, "kN")):
        linhas.append((MINIMO_OBRA,minimo,vrd,"kN","5.4.3"))
    return linhas


def corte_principal(equilibrio, vrd, binario=False):
    """Confere o limite nominal adicional. O |VSd| medido tem linha própria.

    Não se desconta o arredondamento na comparação com VRd, assim como no
    lote. A tolerância de digitação se aplica à mensagem de compatibilidade.
    A Tabela L.1 não admite a descontinuidade de um momento concentrado.
    """
    v = equilibrio["v_informado_kN"]
    diagrama = equilibrio.get("diagrama")
    if binario and not diagrama and not equilibrio["bloqueia"]:
        return []
    minimo = equilibrio["v_min_kN"]
    if v is not None and atende_criterio(minimo, v, "kN"):
        return []
    return [(MINIMO_PRINCIPAL, minimo, vrd, "kN", "L.3 / 5.4.3")]


def cortes_lote(regioes, valores, binarios, locais, vrd):
    """Apura o maior esforço e a maior secante sem salto de cada combinação.

    Cada máximo corresponde ao vão inteiro. As regiões com binário declarado
    exigem memória externa específica e continuam sujeitas a VSd <= VRd.
    """
    pontos = defaultdict(list)
    for s in locais:
        pontos[s["combinacao"],s["pico_mm"]].append((s["secao_mm"],s["msd_kNm"]))
    resumo = {}
    for comb,e,p,d,m in regioes:
        row = resumo.setdefault(comb, dict(combinacao=comb, vsd_kN=valores.get(comb),
                                            vrd_kN=vrd, secante=None, picos_com_binario_mm=[]))
        if (comb,e,p,d,m) in binarios or (comb,p) in binarios:
            if p not in row["picos_com_binario_mm"]:
                row["picos_com_binario_mm"].append(p)
            continue
        pares = sorted([(e,0.), (p,m), (d,0.), *pontos[comb,p]])
        for (a,ma),(b,mb) in zip(pares,pares[1:]):
            if b-a <= TOL:
                raise ValueError(f"{comb} • confira as posições coincidentes no lote ELU.")
            _,dm,v = secante_diagrama(a,ma,b,mb)
            if row["secante"] is None or v>row["secante"]["minimo_kN"]:
                row["secante"] = dict(inicio_mm=a, fim_mm=b, delta_m_kNm=dm, minimo_kN=v)
    pendencias, checks = [], []
    for comb,row in resumo.items():
        v = row["vsd_kN"]
        sec = row["secante"]
        inferior = sec["minimo_kN"] if sec else None
        conflito = False
        if v is None:
            pendencias.append(f"{comb} • acrescente a coluna vsd_kN com o maior |VSd| do vão.")
        elif sec and not atende_criterio(inferior, v, "kN"):
            conflito = True
            a,b = par(inferior,v)
            pendencias.append(f"{comb} • entre {decimal_br(sec['inicio_mm'])} e {decimal_br(sec['fim_mm'])} mm, "
                              f"|ΔM|/Δx = {a} kN supera |VSd| = {b} kN. Confira o diagrama e eventuais binários.")
        minimo_governa = sec is not None and (v is None or conflito)
        solic = inferior if minimo_governa else v
        row["incompativel"] = conflito
        row["limite_governa"] = minimo_governa
        row["comparado_kN"] = solic
        row["excede_vrd"] = solic is not None and not atende_criterio(solic,vrd,"kN")
    validos = [r for r in resumo.values() if r["comparado_kN"] is not None]
    if validos:
        critico = max(validos, key=lambda r:r["comparado_kN"])
        nome = "Cortante mínimo do lote" if critico["limite_governa"] else "Cortante do lote"
        checks.append((nome+" • "+critico["combinacao"],critico["comparado_kN"],vrd,"kN","L.3 / 5.4.3"))
    if len(pendencias)>4:
        pendencias = pendencias[:4]+[f"Mais {len(pendencias)-4} combinações com cortante pendente. Veja a tabela do lote."]
    return list(resumo.values()), checks, pendencias


def resumo_cortes(linhas):
    """Aviso comum à tela e a todos os níveis da memória."""
    if not linhas:
        return ESCOPO
    n = sum(l["vsd_kN"] is not None for l in linhas)
    partes = [ESCOPO, f"Combinações com cortante informado • {n} de {len(linhas)}."]
    crit = max(linhas, key=lambda r:r["comparado_kN"] if r["comparado_kN"] is not None else -1)
    if crit["comparado_kN"] is not None:
        sol,res = par(crit["comparado_kN"],crit["vrd_kN"])
        tipo = "limite inferior" if crit["limite_governa"] else "|VSd|"
        partes.append(f"{crit['combinacao']} governa com {tipo} de {sol} kN e VRd de {res} kN.")
        if s := crit["secante"]:
            partes.append(f"Entre {decimal_br(s['inicio_mm'])} e {decimal_br(s['fim_mm'])} mm, "
                          f"|ΔM|/Δx = {num(s['minimo_kN'], 3)} kN.")
    if any(r["picos_com_binario_mm"] for r in linhas):
        partes.append("Em regiões com binário declarado, a demonstração do equilíbrio é externa.")
    return " ".join(partes)
