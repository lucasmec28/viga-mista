"""Estabilidade da mesa inferior após a cura além dos trechos dos apoios."""
import streamlit as st

from fases import TRACIONADA, CRITICO, EXTERNO, resistencia_aco
from interface_fases import _momento_conhecido, _momento_texto, _numero, validar_ordenada
from rastreio import assinatura

CALCULAR = "Calcular por trecho • 5.4.2.4 a"
DOCUMENTAR = "Verificar em análise externa"
BASE = "final/intervalos/"
REF = "ABNT NBR 8800:2024, 5.4.2.4 a, D.2.1 e L.1.1.2 d."
LADOS = ("esquerdo", "direito")
EPS = 1e-7  # mm, apenas para as operações entre coordenadas


def _na_contencao(aco):
    # O cálculo do apoio pode ter reordenado os extremos por compressão.
    return aco.get("m_outro", aco.get("m2"))


def limites_internos(vao, ze, zd, apoios, conv=1.):
    """Retorna a parte entre os dois Lb que ainda contém momento negativo.

    O valor None para uma das coordenadas indica que é preciso verificar a
    extensão dos trechos em memória externa. Não se cria apoio nos zeros.
    """
    dados = [apoios[lado].get("aco") or {} for lado in LADOS]
    le, ld = [a.get("lb") if apoios[lado]["msd"] else 0. for lado, a in zip(LADOS, dados)]
    for lado, lb in zip(LADOS, (le, ld)):
        if lb is not None and lb > vao + EPS:
            raise ValueError(f"Lb do apoio {lado} ultrapassa o vão. Confira as contenções ou use análise externa.")
    if le is not None and ld is not None:
        # O mesmo intervalo de vão inteiro pode ser lançado nos dois apoios.
        if abs(le-vao) <= EPS and abs(ld-vao) <= EPS:
            return None
        if le+ld > vao+EPS:
            raise ValueError("Os trechos dos apoios se sobrepõem. Meça cada Lb até a primeira contenção efetiva.")
        if abs(vao-le-ld) <= EPS:
            me, md = map(_na_contencao, dados)
            if me is not None and md is not None and abs(me-md) > .0005*conv+1e-9:
                raise ValueError("Os dois apoios chegam à mesma contenção. Confira os valores de M2 nessa seção.")
            return None
    faltam = ((le is not None and le < ze-EPS) or (ld is not None and ld < vao-zd-EPS))
    # Mcr ou MRd externos não identificam o primeiro travamento. A referência
    # precisa cobrir toda a região, inclusive os trechos além desse ponto.
    if faltam or any(a.get("metodo") in (EXTERNO, CRITICO) for a in dados):
        return le, vao-ld if ld is not None else None
    return None


def trechos_negativos(inicio, fim, posicoes, ze, zd):
    """Intervalos físicos consecutivos, sem cortar Lb em um zero do diagrama."""
    pontos = [inicio, *posicoes, fim]
    pares = list(zip(pontos, pontos[1:]))
    if any(b <= a+EPS for a,b in pares):
        raise ValueError("Use posições em ordem crescente, sem repetir os extremos ou as contenções.")
    return [(a,b) for a,b in pares if a < ze-EPS or b > zd+EPS]


def trecho_interno(p, nome, fy, inicio, fim, mi, mf, mc):
    """Hipóteses de 5.4.2.4 a e perfil isolado em momento negativo."""
    m1, m2 = sorted((mi, mf))
    d = resistencia_aco(p, nome, fy, TRACIONADA, lb=fim-inicio, m1=m1, m2=m2, mcl=mc)
    titulo = f"Momento negativo • trecho de {_numero(inicio)} a {_numero(fim)} mm"
    d.update(titulo=titulo, msd=-m1, mesa="inferior", inicio_mm=inicio, fim_mm=fim,
             momento_inicio_kNm=mi, momento_fim_kNm=mf)
    return (titulo, -m1, d["mrd"], "kN·m", "5.4.2.4 a / D.2.1"), d


def intervalos_finais(form, p, nome, fy, apoios, vao, ze, xmax, zd, msd, unid, conv, faltas):
    """Calcula trechos adicionais ou exige documento próprio no fechamento."""
    checks, detalhes = [], []
    def pendencia(motivo):
        faltas.append("Estabilidade após a cura • "+motivo)
        st.warning(motivo)

    if (p is None or None in (ze, xmax, zd, msd) or not (0 <= ze < xmax < zd <= vao)
            or any(apoios.get(lado, {}).get("msd") is None for lado in LADOS)):
        return checks, detalhes, None
    for a in apoios.values():
        if a["msd"] and not (a.get("aco") or a.get("mista")):
            return checks, detalhes, None  # pendência específica já emitida no apoio
    try:
        limites = limites_internos(vao, ze, zd, apoios, conv)
    except ValueError as erro:
        pendencia(str(erro))
        return checks, detalhes, None
    if limites is None:
        return checks, detalhes, None
    inicio, fim = limites
    faixa = (f"de {_numero(inicio)} a {_numero(fim)} mm" if None not in limites
             else "nas regiões de momento negativo")
    with st.expander("Após a cura • estabilidade entre contenções", expanded=True):
        st.write(f"Confira a mesa inferior **{faixa}**. A verificação dos apoios por si só não cobre todos os trechos.")
        metodo = DOCUMENTAR
        if None not in limites:
            compativel = all(not a["msd"] or a["aco"]["metodo"] == TRACIONADA for a in apoios.values())
            metodo = form.selectbox("Estabilidade dos trechos internos", [CALCULAR, DOCUMENTAR],
                                     index=0 if compativel else 1, key=BASE+"metodo",
                                     help="A flambagem lateral com torção pode governar mesmo longe do máximo negativo. "+REF)
        if metodo == DOCUMENTAR:
            st.info("Em Resultados e Robot, registre a memória de estabilidade de todos os trechos com a mesa inferior comprimida.")
            return checks, detalhes, ("flt_interna", "Estabilidade da mesa inferior "+faixa,
                "Cite documento, revisão e item que verificam os intervalos entre contenções, inclusive os internos. "+REF)
        st.caption("Perfil de aço isolado, mesa superior continuamente contida e cargas para baixo. "
                   "Use contenções laterais e à torção, com empenamento livre nas extremidades de cada trecho. "
                   "O momento nulo não reduz o comprimento destravado.")
        n = form.number_input("Outras contenções da mesa inferior "+faixa, 0, 30, 0, key=BASE+"n",
                              help="Inclua apenas as contenções físicas internas à faixa. Use zero se não houver outra. "+REF)
        posicoes = [form.number_input(f"Contenção {i+1} • x desde o apoio esquerdo (mm)", min_value=0.,
                    value=None, format="%.3f", key=BASE+f"x/{i}",
                    help="Coordenada da contenção efetiva no mesmo tramo, em ordem crescente. "+REF)
                    for i in range(n)]
        if None in posicoes:
            pendencia("Complete as posições das contenções intermediárias.")
            return checks, detalhes, None
        try:
            trechos = trechos_negativos(inicio, fim, posicoes, ze, zd)
        except ValueError as erro:
            pendencia(str(erro))
            return checks, detalhes, None

        valores = {x:_na_contencao(apoios[lado].get("aco") or {}) for x,lado in zip(limites,LADOS)}
        def leitura(x, centro=False):
            m = valores.get(x)
            if m is None:
                m, _ = _momento_conhecido(x, apoios, vao, ze, xmax, zd, msd)
            if m is None:
                rotulo = "MCL no centro de Lb" if centro else "Momento na contenção"
                # Uma mudança de abscissa não pode reutilizar o valor de outra seção.
                m = form.momento(f"{rotulo} • x = {_numero(x)} mm ({unid}, com sinal)",
                                 BASE+f"m/{x}/", unid, conv)
            if m is None:
                pendencia(f"Informe o momento assinado em x = {_numero(x)} mm.")
                return None
            try:
                validar_ordenada(f"Momento em x = {_numero(x)} mm", x, m, apoios, vao, ze, xmax, zd, msd, unid, conv)
            except ValueError as erro:
                pendencia(str(erro))
                return None
            return m

        for x in sorted({x for par in trechos for x in par}):
            valores[x] = leitura(x)
        for a,b in trechos:
            st.write(f"**x de {_numero(a)} a {_numero(b)} mm** · Lb = {_numero(b-a)} mm")
            mi, mf, mc = valores[a], valores[b], leitura((a+b)/2, True)
            if None in (mi,mf,mc):
                continue
            try:
                check, d = trecho_interno(p, nome, fy, a, b, mi, mf, mc)
            except ValueError as erro:
                pendencia(f"Trecho de {_numero(a)} a {_numero(b)} mm • {erro}")
                continue
            checks.append(check)
            detalhes.append(d)
            st.caption(" · ".join(k+" = "+_momento_texto(d[k.lower()],unid,conv)
                                   for k in ("M1","M2","MCL"))+f" · Cb = {_numero(d['cb'])}")
            uso = d["msd"]/d["mrd"]
            st.write(f"MSd / MRd = {_numero(d['msd'])} / {_numero(d['mrd'])} kN·m · "
                     f"**{_numero(uso)} · {'ATENDE' if d['msd']<=d['mrd']+1e-9 else 'NÃO ATENDE'}**")
        contexto = assinatura([vao,ze,xmax,zd,msd,limites,posicoes,detalhes])
        if not form.checkbox("Confirmei todas as contenções e as hipóteses de 5.4.2.4 a nos trechos internos",
                             key=BASE+"confirmado", chave_widget=f"vm/{form.revisao}/{BASE}confirmado/{contexto}",
                             help="Confira os limites físicos de cada Lb, a direção das cargas e o diagrama da combinação. "+REF):
            faltas.append("Estabilidade após a cura • confirme as contenções da mesa inferior e as hipóteses dos trechos "+faixa+".")
    return checks, detalhes, None
