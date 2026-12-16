"""Limites de deslocamento e diagramas de serviço da sessão corrente."""
import csv
from math import fsum, ulp

import streamlit as st

from arquivos import Formulario, LIMITE_MM, _em_knm
from diagramas import LIMITE, integrar_diagramas, ler_diagramas, momentos_apoios
from fases import secao_fissurada
from formatacao import decimal_br, par, linha_unica
from rastreio import assinatura_diagramas, confirmacao_valida

PROPORCIONAL = "L / divisor"
FIXO = "Limite fixo em mm"
AJUDA_LIMITE = (
    "L é o vão entre apoios. A ABNT NBR 8800:2024, Tabela B.1, indica L/350 para "
    "vigas de piso e L/500 para vigas que suportam pilares. Com alvenaria solidarizada "
    "sobre ou sob a viga, também se aplica o máximo de 15 mm (nota e). Confira a "
    "combinação e as parcelas de deslocamento em B.2.4 e B.3.3."
)


def preparar_flecha(form):
    """Registra a última edição do conjunto que ainda está visível no navegador.

    O evento que troca o método, a parcela ou o vínculo também pode trazer um
    valor novo. Ele pertence ao campo de origem, antes de renderizar o destino.
    """
    sessao = st.session_state
    memoria = sessao.setdefault(f"els/{form.revisao}", {})
    anterior = memoria.pop("anterior", None)
    if anterior:
        modelo, chaves = anterior
        for nome, chave in chaves.items():
            if chave in sessao:
                memoria[modelo][nome] = sessao[chave]
        cache = sessao.get(f"momentos/{modelo}", {})
        for base, (chave, fator, valor, _) in cache.items():
            recebido = sessao.get(chave, valor)
            if recebido != valor:
                cache[base] = (chave, fator, recebido, _em_knm(recebido, fator))
    return memoria


def formulario_flecha(form, memoria, parcela):
    """Separa os widgets e os momentos em kN·m sem alterar as chaves do JSON."""
    modelo = f"{form.revisao}/els/{form.vinculo}/{parcela}"
    memoria[form.vinculo] = parcela
    iniciais = form.iniciais if st.session_state.get("conferir_json") else memoria.get(modelo, {})
    entradas = Formulario(st, iniciais, modelo)
    entradas.vinculo = form.vinculo
    return entradas


def guardar_flecha(form, memoria, entradas):
    """O cálculo e o JSON só recebem o conjunto em uso, nunca um rascunho."""
    form.valores.update(entradas.valores)
    form.momentos_knm.update(entradas.momentos_knm)
    modelo = entradas.revisao
    chaves = {k: entradas._chave(k) for k in entradas.valores if k not in entradas.momentos_knm}
    memoria.setdefault(modelo, {}).update({k: entradas.valores[k] for k in chaves})
    memoria["anterior"] = (modelo, chaves)


def alternar_csv(memoria, base):
    """Ao sair da opção, preserva o conteúdo sem transportar sua confirmação."""
    anterior = memoria.get("csv")
    if anterior and anterior != base:
        registro = st.session_state.get(anterior)
        if registro:
            st.session_state[anterior] = dict(csv=registro["csv"], nome=registro["nome"], estado="pendente")
        st.session_state[anterior + "/upload"] = False
    memoria["csv"] = base


def descartar_flechas(revisao):
    """Libera os rascunhos de uma revisão que não pode mais ser reaberta."""
    st.session_state.pop(f"els/{revisao}", None)
    prefixos = tuple(f"{nome}/{revisao}/els/" for nome in
                     ("momentos", "limites_flecha", "limite_anterior", "origem_diagramas"))
    for chave in list(st.session_state):
        if chave.startswith(prefixos):
            st.session_state.pop(chave, None)


def compor_incrementos(momentos, anteriores):
    """Inclui apenas δ₂ das ações que já atuavam na seção mista.

    A hipótese é que a parcela imediata ocorreu integralmente até a data de
    referência e todo o efeito lento simplificado ainda ocorrerá. Usar o mesmo
    par de momentos negativos na curta e positivos na longa dá a diferença das
    duas flechas. Não se altera o ELS de tensões nem a parcela anterior à cura.
    """
    aco, curta, longa = momentos
    return [aco, tuple(m-a for m,a in zip(curta, anteriores, strict=True)),
            tuple(m+a for m,a in zip(longa, anteriores, strict=True))]


def efeito_residual(form, unidade, conv):
    """Retorna None quando a parcela incremental ainda não está definida."""
    pendente = "Selecione a situação da carga anterior"
    sem = "Sem efeito lento adicional a incluir"
    com = "Incluir o efeito lento integral de cargas anteriores na seção mista"
    opcao = form.selectbox(
        "Efeito lento após a etapa de referência (δ₂)", [pendente, sem, com],
        key="flecha/residual",
        help="Uma divisória instalada após a aplicação da carga permanente pode receber parte da "
             "flecha que ainda se desenvolverá. Confira a etapa, o limite e a combinação. "
             "ABNT NBR 8800:2024, B.3.1, Figura B.1, B.3.3 e L.1.2.1.")
    if opcao == sem:
        return (0., 0.)
    st.caption("Se parte do efeito lento já ocorreu, ou se houver redistribuição ou mudança de "
               "apoios, informe a flecha incremental do modelo ou use diagramas compatíveis por fase.")
    if opcao == pendente:
        return None
    st.caption("Use se a flecha imediata da carga sustentada na seção mista já ocorreu e todo o "
               "efeito lento ainda é aplicável. Informe essa carga só abaixo, sem repeti-la nas "
               "parcelas novas. O acréscimo é a diferença entre as flechas de longa e curta duração "
               "para esses mesmos momentos. Veja B.3.3 e L.1.2.1.")
    a, b = st.columns(2)
    with a:
        q = form.momento(f"M de carga uniforme anterior na seção mista ({unidade})",
                         "flecha/residual/q/", unidade, conv, padrao=0., minimo=0.)
    with b:
        p = form.momento(f"M de carga concentrada no centro anterior na seção mista ({unidade})",
                         "flecha/residual/p/", unidade, conv, padrao=0., minimo=0.)
    if not (q or p):
        st.info("Informe pelo menos um momento da carga anterior ou reveja a opção de efeito lento.")
        return None
    return (q, p)


def _numero_aceitavel(valor, minimo):
    return type(valor) in (int, float) and minimo <= valor <= 1e18


def _limites_salvos(form, vao, modelo):
    """Só o critério inativo usa os valores auxiliares gravados no JSON.

    A memória é separada por revisão e vínculo. O JSON se refere somente
    ao vínculo importado e só inicializa os dados na primeira leitura.
    """
    chave = f"limites_flecha/{modelo}"
    if chave in st.session_state:
        memoria = st.session_state[chave]
        # Uma edição do limite pode chegar junto com a troca de vínculo.
        if "flecha/criterio" in form.iniciais:
            atual = memoria["atual"] = form.iniciais["flecha/criterio"]
            campo = LIMITE_MM if atual == FIXO else "flecha/divisor"
            if campo in form.iniciais:
                memoria[atual] = form.iniciais[campo]
        return memoria
    leitura = st.session_state.get("conferir_json")
    salvo = st.session_state.get("origem_caso", {}).get("criterio_flecha") if leitura else {}
    salvo = salvo if isinstance(salvo, dict) else {}
    atual = form.iniciais.get("flecha/criterio", PROPORCIONAL)
    alternativo = salvo.get("alternativo")
    alternativo = alternativo if isinstance(alternativo, dict) else {}
    memoria = {"atual": atual}
    if atual == PROPORCIONAL and alternativo.get("tipo") == FIXO:
        valor = alternativo.get("limite_mm")
        if _numero_aceitavel(valor, .01):
            memoria[FIXO] = valor
            salvo = alternativo
    elif atual == FIXO and alternativo.get("tipo") == PROPORCIONAL:
        valor = alternativo.get("divisor")
        if _numero_aceitavel(valor, 1):
            memoria[PROPORCIONAL] = valor
    if atual == FIXO or FIXO in memoria:
        referencia = salvo.get("vao_confirmado_mm")
        memoria["vao"] = referencia if _numero_aceitavel(referencia, 1) else vao
        memoria["revalidar"] = (leitura not in (None, "integral") or salvo.get("revalidar") is True
                                 or not _numero_aceitavel(referencia, 1))
    st.session_state[chave] = memoria
    return memoria


def limite_flecha(form, vao, numero):
    modelo = f"{form.revisao}/{form.vinculo}"
    memoria = _limites_salvos(form, vao, modelo)
    st.caption("Cada vínculo e parcela de flecha mantém seu próprio limite nesta sessão. "
               "Confira o critério de projeto ao mudar de opção.")
    tipo = form.radio("Critério do limite de flecha", [PROPORCIONAL, FIXO],
                      key="flecha/criterio", horizontal=True, help=AJUDA_LIMITE,
                      inicial=memoria["atual"])
    chave = f"limite_anterior/{modelo}"
    anterior = st.session_state.get(chave)
    if tipo != memoria["atual"]:
        # Uma edição pode chegar no mesmo evento em que o usuário troca o modo.
        campo = LIMITE_MM if tipo == PROPORCIONAL else "flecha/divisor"
        recebido = st.session_state.get(form._chave(campo))
        if _numero_aceitavel(recebido, .01 if tipo == PROPORCIONAL else 1):
            memoria[memoria["atual"]] = recebido
    memoria["atual"] = tipo
    divisor = None
    if tipo == PROPORCIONAL:
        esquerda, direita = st.columns(2)
        with esquerda:
            divisor = form.number_input(
                "Divisor do vão", min_value=1., value=350., format="%.2f", key="flecha/divisor",
                inicial=memoria.get(PROPORCIONAL, form.iniciais.get("flecha/divisor",350.)),
                help="Para L/350, informe 350. O limite acompanha o vão automaticamente. "
                     "Ver Tabela B.1 da ABNT NBR 8800:2024 e o critério do projeto.")
        limite = vao / divisor
        memoria[PROPORCIONAL] = divisor
        with direita:
            # O valor calculado nunca é lido do widget nem do JSON.
            st.number_input(LIMITE_MM, value=limite, format="%.3f", disabled=True,
                            key=f"limite_calculado/{modelo}/{vao}/{divisor}", help=AJUDA_LIMITE)
        st.caption(f"L/{numero(divisor).removesuffix(',00')} corresponde a {numero(limite, 3)} mm "
                   f"para o vão de {numero(vao).removesuffix(',00')} mm.")
    else:
        sugestao = max(.01, round(anterior[1] if anterior else vao/350, 3))
        limite = form.number_input(
            LIMITE_MM, min_value=0.01, value=sugestao, format="%.3f",
            inicial=memoria.get(FIXO, form.iniciais.get(LIMITE_MM, sugestao)),
            help="O valor em mm fica fixo ao trocar o vão. Para um critério proporcional, "
                 "escolha L / divisor. " + AJUDA_LIMITE)
        memoria[FIXO] = limite
        st.caption("O limite em mm permanece fixo quando o vão muda. Confira o critério do projeto.")
    criterio = {"tipo": tipo, "divisor": divisor, "limite_mm": limite}
    if tipo == FIXO:
        # O JSON pode preservar uma pendência. O limite vem sempre do formulário.
        referencia = memoria.get("vao", vao)
        legado = memoria.get("revalidar", False)
        if legado or referencia != vao:
            if st.button("Confirmar limite fixo para este vão",
                         key=f"limite_fixo/{modelo}/{vao}/{limite}", help=AJUDA_LIMITE):
                referencia = vao
                memoria["revalidar"] = False
            else:
                criterio["pendente"] = True
                if legado:
                    criterio["revalidar"] = True
                prefixo = ("Limite anterior importado. Compare o valor gravado com o critério do projeto." if legado else
                           f"Limite anterior definido para um vão de {numero(referencia)} mm.")
                st.warning(f"{prefixo} Confira e confirme o limite de {numero(limite, 3)} mm para o "
                           f"vão atual de {numero(vao)} mm.")
        criterio["vao_confirmado_mm"] = referencia
        memoria["vao"] = referencia
        if PROPORCIONAL in memoria:
            criterio["alternativo"] = {"tipo": PROPORCIONAL, "divisor": memoria[PROPORCIONAL]}
    elif anterior and anterior[0] != vao:
        st.caption(f"Vão alterado de {numero(anterior[0])} para {numero(vao)} mm. "
                   f"Limite anterior de {numero(anterior[1], 3)} mm. "
                   f"Confira o limite atual de {numero(limite, 3)} mm.")
    if tipo == PROPORCIONAL and FIXO in memoria:
        criterio["alternativo"] = {"tipo": FIXO, "limite_mm": memoria[FIXO],
                                   "vao_confirmado_mm": memoria["vao"],
                                   "revalidar": memoria.get("revalidar", False)}
    if limite > 15:
        st.caption("Com alvenaria solidarizada sobre ou sob a viga, adote o menor limite "
                   "entre o do projeto e 15 mm (NBR 8800:2024, Tabela B.1, nota e). "
                   "Para informar 15 mm, selecione Limite fixo em mm.")
    st.session_state[chave] = (vao, limite)
    return criterio


def _limpar(base):
    # O marcador None impede recuperar o arquivo que acompanhava o JSON importado.
    st.session_state[base] = None
    st.session_state[base + "/upload"] = False
    st.session_state[base + "/revisao"] = st.session_state.get(base + "/revisao", 0) + 1


def _erro_csv(erro, faltas):
    mensagem = str(erro)
    if isinstance(erro, UnicodeError):
        mensagem = "Salve o CSV com codificação UTF-8 e carregue-o novamente."
    elif isinstance(erro, csv.Error):
        mensagem = "Confira os separadores e o tamanho dos campos no CSV."
    st.error(mensagem)
    faltas.append("ELS • " + mensagem)


def selecionar_diagramas(base, importados, faltas):
    """Só usa o registro importado antes da primeira seleção ou remoção desta revisão."""
    atual = st.session_state.get(base, importados)
    if not isinstance(atual, dict) or not isinstance(atual.get("csv"), str):
        atual = {}
    geracao = st.session_state.get(base + "/revisao", 0)
    arq = st.file_uploader(
        "Diagramas de serviço", type=["csv"], key=f"{base}/arquivo/{geracao}",
        help="Use um CSV em UTF-8 de até 200 kB. Informe trechos em mm, momentos assinados "
             "em kN·m e inércias em cm⁴. A flecha resulta da integração da curvatura M/(EI). "
             "Ver ABNT NBR 8800:2024, L.1.2 e Anexo B.")
    removido = st.session_state.get(base + "/upload", False) and arq is None
    st.session_state[base + "/upload"] = arq is not None
    if removido:
        atual = {}
    if arq is not None:
        try:
            if arq.size > LIMITE:
                raise ValueError("O arquivo ultrapassa 200 kB.")
            texto = arq.getvalue().decode("utf-8-sig")
        except ValueError as erro:
            _erro_csv(erro, faltas)
            atual = {}
        else:
            if atual.get("csv") != texto:
                atual = {"csv": texto}
            atual = dict(atual, nome=arq.name)
    if atual:
        st.button("Remover diagramas de serviço", key=base + "/limpar",
                  on_click=_limpar, args=(base,), help="Retira o CSV da sessão e do próximo JSON.")
    return atual


def referencias_apoios(caso, apoios):
    """Hipótese de seção constante na região de cada apoio. I em cm⁴."""
    referencias = {}
    for lado, dados in apoios.items():
        mista = dados.get("mista")
        if mista:
            area, eixo = mista.get("area"), mista.get("cobr_eixo")
            if area is None or eixo is None:
                continue
            try:
                secao = secao_fissurada(caso, area, eixo)
            except ValueError:
                # O diagnóstico detalhado é feito em resultados_apoio.
                continue
            referencias[lado] = secao["ineg"]/1e4
        elif dados.get("aco"):
            referencias[lado] = caso.perfil.inercia/1e4
    return referencias


def _faixas_sinais(a, b, total, pos):
    """Sinais em cada intervalo aberto delimitado pelos zeros dos dois diagramas.

    Mesmo com sinais iguais nos extremos, os dois zeros podem ser distintos.
    Cada sinal é obtido pelo lado do zero para evitar cancelar ordenadas no meio.
    """
    def zero(m, n):
        if min(m, n) < 0 < max(m, n):
            return a + (b-a)*(m/(m-n))

    def sinal(valores, raiz, x):
        m, n = valores
        valor = (n if x >= raiz else m) if raiz is not None else (m or n)
        return (valor > 0) - (valor < 0)

    zt, zp = zero(*total), zero(*pos)
    xs = sorted({x for x in (a, b, zt, zp) if x is not None})
    for u, v in zip(xs, xs[1:]):
        yield u, v, sinal(total, zt, u), sinal(pos, zp, u)


def _regioes_els(fases):
    """Soma as ordenadas das fases na malha comum e separa os zeros do ELS.

    Cada faixa registra as inércias que intervêm na curvatura após a cura.
    Os dois lados de um salto são avaliados em seus respectivos trechos.
    """
    xs = sorted({x for trechos in fases.values() for a,b,*_ in trechos for x in (a,b)})
    curso = dict.fromkeys(fases, 0)
    positivas = {"curta":[], "longa":[]}
    negativas = []
    sem_sinal = set()
    divergencias = {"curta":[], "longa":[]}
    for a, b in zip(xs, xs[1:]):
        mi, mf, inercias = {}, {}, {}
        escala = escala_pos = 0.
        for fase, trechos in fases.items():
            while trechos[curso[fase]][1] <= a:
                curso[fase] += 1
            xi, xf, m1, m2, ix = trechos[curso[fase]]
            escala = max(escala, abs(m1), abs(m2))
            mi[fase] = m1 if a == xi else m1 + (m2-m1)*((a-xi)/(xf-xi))
            mf[fase] = m2 if b == xf else m1 + (m2-m1)*((b-xi)/(xf-xi))
            if fase != "aco" and (m1 or m2):
                inercias[fase] = ix
                escala_pos = max(escala_pos, abs(m1), abs(m2))
        # Evitar zonas espúrias no cancelamento de parcelas interpoladas.
        # A escala do aço não deve apagar uma parcela pós-cura pequena.
        def soma(parcelas, ordem):
            m = fsum(parcelas)
            return 0. if abs(m) <= 8*ulp(ordem) else m
        total = [soma(ms.values(), escala) for ms in (mi, mf)]
        pos = [soma((ms[f] for f in inercias), escala_pos) for ms in (mi, mf)]
        for inicio, fim, stotal, spos in _faixas_sinais(a, b, total, pos):
            if not stotal or not spos:
                sem_sinal.update(inercias)
            elif stotal != spos:
                for fase in inercias:
                    faixas = divergencias[fase]
                    if faixas and faixas[-1]["xf_mm"] == inicio and faixas[-1]["sinal_total"] == stotal:
                        faixas[-1]["xf_mm"] = fim
                    else:
                        faixas.append(dict(xi_mm=inicio, xf_mm=fim, sinal_total=stotal, sinal_pos_cura=spos))
            if stotal == spos == 1:
                for fase, ix in inercias.items():
                    positivas[fase].append(ix)
            if stotal != -1:
                continue
            # Um zero apenas do pós-cura não rompe a região negativa ligada ao apoio.
            if (not negativas or inicio != negativas[-1]["xf_mm"] or not negativas[-1]["aberta"]
                    or (inicio == a and total[0] >= 0)):
                negativas.append(dict(xi_mm=inicio, negativa_inicio=inicio == a and total[0] < 0,
                                      curta=[], longa=[], conferir={"curta":[], "longa":[]}))
            regiao = negativas[-1]
            regiao.update(xf_mm=fim, aberta=fim < b or total[1] < 0)
            for fase, ix in inercias.items():
                regiao[fase].append(ix)
                if spos == -1:
                    regiao["conferir"][fase].append(ix)
    return xs[-1], positivas, negativas, sem_sinal, divergencias


def _conferir_negativas(fase, vao, negativas, apoios, numero):
    registros, alertas, erros = [], [], []
    def incompativel(ix, ref):
        # Admitir a transcrição em cm⁴ com seis casas e preservar o CSV.
        return abs(ix-ref) > 5e-7 + 2*ulp(ref)

    for regiao in negativas:
        valores = regiao[fase]
        if not valores:
            continue
        a, b = regiao["xi_mm"], regiao["xf_mm"]
        # O zero de momento no apoio delimita a região. Não dá origem a
        # uma segunda referência de inércia nem anula a do extremo oposto.
        lados = [lado for lado, toca in (("esquerdo",a == 0 and regiao["negativa_inicio"]),
                                         ("direito",b == vao and regiao["aberta"])) if toca]
        fontes = [apoios.get(lado) for lado in lados]
        ref = fontes[0] if fontes and len(set(fontes)) == 1 else None
        apoio = " e ".join(lados) or "região interna"
        registros.append(dict(xi_mm=a, xf_mm=b, apoio=apoio, referencia_cm4=ref,
                              min_cm4=min(valores), max_cm4=max(valores)))
        # Manter a referência na memória. Só exigir a igualdade automática
        # nos subtrechos com flexão negativa também na soma pós-cura.
        valores = regiao["conferir"][fase]
        if not valores:
            continue
        trecho = f"Fase {fase} • momento total negativo entre {numero(a)} e {numero(b)} mm ({apoio})."
        if ref is None:
            if len(fontes) == 2 and all(fontes) and not erros:
                # Duas seções distintas na mesma região. A posição da transição
                # requer documentação, mas I fora de ambas não é justificável aqui.
                if any(all(incompativel(ix, valor) for valor in fontes) for ix in valores):
                    erros.append(f"{trecho} A inércia diverge das duas referências de apoio. "
                                 "Confira I− de cada lado e divida o diagrama na mudança da seção. "
                                 "Para outra seção, informe a flecha relativa do cálculo externo.")
                    continue
            if not alertas:
                alertas.append(f"{trecho} Sem referência única de I−. Documente o trecho, os limites e a "
                               "armadura efetiva de cada seção na justificativa das inércias.")
            continue
        pior = max(valores, key=lambda i: abs(i-ref))
        if incompativel(pior, ref) and not erros:
            exato = f"{ref:.6f}".replace(".", ",")
            erros.append(f"{trecho} I do CSV = {numero(pior,6)} cm⁴. Confira I− = {exato} cm⁴ no campo ix_cm4 "
                         "e divida o diagrama nas mudanças de rigidez. Se a seção variar ou o modelo for outro, "
                         "informe a flecha relativa do cálculo externo.")
    return registros, alertas, erros


def conferir_inercias(fases, referencias, numero, *, apoios_els=None, incremental=False):
    """Compara I efetivo em cm⁴. O trecho negativo pode exigir uma seção fissurada.

    Os limites de 1% para conferência e três ordens de grandeza para a
    triagem de unidades são precauções do app, sem caráter normativo.
    """
    nomes = {"aco":"aço", "curta":"curta duração", "longa":"longa duração"}
    linhas, alertas, erros = [], [], []
    # Sem contexto de projeto, manter somente a triagem de importação.
    total = apoios_els is not None and not incremental
    zerado = bool(fases) and not any(mi or mf for ts in fases.values() for _,_,mi,mf,_ in ts)
    if zerado:
        alertas.append("Todos os momentos do CSV são nulos. Confira se faltou exportar alguma ação. "
                       "Se o zero for intencional, justifique a combinação e as etapas no fechamento.")
    if total and fases:
        vao, positivas, zonas, sem_sinal, divergencias = _regioes_els(fases)
    for fase, nome in nomes.items():
        trechos = fases.get(fase)
        if not trechos:
            continue
        ref = referencias[fase]
        valores = [i for *_,i in trechos]
        extremos = min(valores), max(valores)
        comparaveis = [i for _,_,mi,mf,i in trechos if fase == "aco" or max(mi,mf) > 0]
        regioes, pendencias, inconsistencias = [], [], []
        opostos = []
        if total and fase != "aco":
            comparaveis = positivas[fase]
            regioes, pendencias, inconsistencias = _conferir_negativas(
                fase, vao, zonas, apoios_els, numero)
            if fase in sem_sinal:
                pendencias.append(f"Fase {fase} • há parcelas que se anulam em um intervalo do momento "
                                  "total ou da soma pós-cura. Documente a evolução dos momentos e as rigidezes adotadas.")
            opostos = divergencias[fase]
            if opostos:
                xi, xf = par(opostos[0]["xi_mm"], opostos[0]["xf_mm"])
                pendencias.append(f"Fase {fase} • momento total e soma pós-cura com sinais opostos "
                                  f"em {len(opostos)} faixa(s), a primeira de {xi} a {xf} mm. "
                                  "A pré-cura atua no aço. O sinal total sozinho não define o estado da laje. "
                                  "Justifique a sequência de carregamento, a fissuração e a inércia de cada faixa.")
        elif incremental and fase != "aco" and any(mi or mf for _,_,mi,mf,_ in trechos):
            pendencias.append(f"Fase {fase} • a flecha incremental não informa o estado inicial. "
                              "Documente o momento acumulado e a rigidez de cada região, inclusive I− onde aplicável.")
        suspeitas = [i for i in comparaveis if abs(i-ref) > .01*ref]
        desproporcao = extremos[1] >= 1000*ref or extremos[0] <= .001*ref
        negativos = []
        # Um incremento negativo pode ser apenas uma descarga da região
        # positiva. O sinal do incremento isolado não define a seção fissurada.
        if fase != "aco":
            for xi, xf, mi, mf, ix in trechos:
                if min(mi, mf) >= 0:
                    continue
                negativos.append(dict(xi_mm=xi, xf_mm=xf, ix_cm4=ix,
                                      muda_sinal=max(mi,mf)>0,
                                      proxima_positiva=abs(ix-ref)<=.01*ref))
        # Um valor acima do positivo não prova erro por si só. Na ausência
        # de uma inércia negativa única, peça a memória antes do fechamento.
        maior_neg = next((t for t in negativos if t["ix_cm4"]>1.01*ref),None)
        suspeita_neg = any(t["proxima_positiva"] or t["muda_sinal"] for t in negativos)
        if total:
            # A inércia correta em momento negativo pode até superar a positiva.
            maior_neg, suspeita_neg = None, False
        alertas.extend(pendencias)
        erros.extend(inconsistencias)
        linhas.append({"fase":fase, "referencia_cm4":ref, "min_cm4":extremos[0],
                       "regioes_negativas":regioes,
                       "sinais_opostos":opostos, "csv_zerado":zerado,
                       "max_cm4":extremos[1], "alerta":bool(zerado or suspeitas or desproporcao or suspeita_neg or maior_neg or pendencias or inconsistencias),
                       "trechos_negativos":negativos})
        if desproporcao:
            erros.append(f"Fase de {nome} • diferença de pelo menos 1.000 vezes entre a inércia "
                         "do CSV e a referência. Confira a unidade. Para passar de mm⁴ para cm⁴, "
                         "divida por 10.000. Corrija o CSV ou informe a flecha de uma análise externa.")
        elif suspeitas:
            pior = max(suspeitas, key=lambda i:abs(i-ref))
            texto = (f"Fase de {nome} • inércia de {numero(pior)} cm⁴ no CSV para uma referência de "
                     f"{numero(ref)} cm⁴ ({numero(pior/ref,3)} × a referência).")
            outra = {"curta":"longa","longa":"curta"}.get(fase)
            if outra and abs(pior-referencias[outra]) <= .01*referencias[outra]:
                texto += f" O valor se aproxima da inércia de {nomes[outra]}. Confira se trocou as fases."
            alertas.append(texto)
        if maior_neg and not desproporcao:
            alertas.append(f"Fase de {nome} • incremento negativo de {numero(maior_neg['xi_mm'])} a "
                           f"{numero(maior_neg['xf_mm'])} mm. A inércia de {numero(maior_neg['ix_cm4'])} cm⁴ "
                           f"supera a referência positiva de {numero(ref)} cm⁴. Confira as unidades, o sinal acumulado "
                           "e a rigidez com a armadura efetiva. Registre a memória do trecho no fechamento.")
        if suspeita_neg and not desproporcao:
            trecho = next(t for t in negativos if t["proxima_positiva"] or t["muda_sinal"])
            motivo = "a inércia é próxima da referência positiva" if trecho["proxima_positiva"] else "o momento muda de sinal"
            alertas.append(f"Fase de {nome} • de {numero(trecho['xi_mm'])} a {numero(trecho['xf_mm'])} mm "
                           f"há incremento negativo e {motivo}. Verifique o diagrama acumulado. "
                           "Nos trechos com flexão negativa use a inércia do perfil com a armadura "
                           "longitudinal efetiva. Se a rigidez variar, divida o trecho.")
    return linhas, alertas, erros


def mostrar_inercias(fases, caso, r, numero, apoios, parcela):
    perfil = caso.perfil
    refs = {"aco":perfil.inercia/1e4, "curta":r["curta"].ief/1e4, "longa":r["longa"].ief/1e4}
    apoios_els = referencias_apoios(caso, apoios)
    linhas, alertas, erros = conferir_inercias(fases, refs, numero, apoios_els=apoios_els,
                                               incremental=parcela == "Incremental")
    st.markdown("**Inércias do CSV por fase**",
        help="I− é a inércia na região de momento negativo. Na seção mista fissurada, soma-se ao perfil "
             "a armadura longitudinal efetiva referida ao aço por Es/E = 210/200, sem concreto tracionado. "
             "Consulte ABNT NBR 8800:2024, Anexo L, p. 195, L.5.2.2.1 e L.2.2.2.")
    for linha in linhas:
        minimo, maximo = linha["min_cm4"], linha["max_cm4"]
        intervalo = numero(minimo) if minimo == maximo else f"{numero(minimo)} a {numero(maximo)}"
        nome = {"aco":"Aço", "curta":"Curta duração", "longa":"Longa duração"}[linha["fase"]]
        st.caption(f"{nome} • CSV {intervalo} cm⁴ · referência {numero(linha['referencia_cm4'])} cm⁴.")
    st.caption("As referências de curta e longa duração acima valem para momento positivo. "
               "Na flecha total, o app localiza os zeros do momento total e da soma pós-cura (curta + longa).")
    for lado, ix in apoios_els.items():
        origem = "perfil e armadura efetiva" if apoios[lado].get("mista") else "perfil isolado"
        valor = f"{ix:.6f}".replace(".", ",")
        st.caption(f"Apoio {lado} • {origem} · I− para ix_cm4 = {valor}.")
    regioes = [{"Fase":l["fase"], "Apoio":t["apoio"], "De (mm)":t["xi_mm"], "Até (mm)":t["xf_mm"],
                "I mín. CSV (cm⁴)":t["min_cm4"], "I máx. CSV (cm⁴)":t["max_cm4"],
                "I− (cm⁴)":numero(t["referencia_cm4"],6) if t["referencia_cm4"] else "Conferir à parte"}
               for l in linhas for t in l["regioes_negativas"]]
    if regioes:
        st.write("**Regiões de momento acumulado negativo**")
        st.caption("A referência do apoio pressupõe seção constante até o zero de serviço. "
                   "A conferência automática de I− vale onde a soma pós-cura também é negativa. "
                   "Se a armadura ou a história de fissuração mudar, confira a flecha no modelo por fases.")
        st.dataframe(regioes, hide_index=True, width="stretch")
    inversoes = [{"Fase":l["fase"], "De (mm)":xi, "Até (mm)":xf,
                  "M total":"Negativo" if t["sinal_total"] < 0 else "Positivo",
                  "M pós-cura":"Negativo" if t["sinal_pos_cura"] < 0 else "Positivo"}
                 for l in linhas for t in l["sinais_opostos"] for xi,xf in [par(t["xi_mm"], t["xf_mm"])]]
    if inversoes:
        st.write("**Sinais opostos entre o momento total e a soma pós-cura**")
        st.caption("O CSV mantém a rigidez informada. Confira o estado da laje no início da ação mista "
                   "e justifique no fechamento a rigidez usada nestas faixas.")
        st.dataframe(inversoes, hide_index=True, width="stretch")
    negativos = [{"Fase": "Curta" if l["fase"]=="curta" else "Longa",
                  "De (mm)":t["xi_mm"], "Até (mm)":t["xf_mm"], "I (cm⁴)":t["ix_cm4"],
                  "Próxima à I positiva (±1%)":"Sim" if t["proxima_positiva"] else "Não",
                  "Mudança de sinal":"Sim" if t["muda_sinal"] else "Não"}
                 for l in linhas for t in l["trechos_negativos"]]
    if negativos:
        with st.expander(f"Trechos com incremento negativo após a cura ({len(negativos)})", expanded=True):
            st.caption("Confira o momento acumulado em cada trecho. Um incremento negativo pode ser "
                       "uma descarga. O app mantém as inércias do CSV.")
            st.dataframe(negativos, hide_index=True, width="stretch")
    if erros:
        st.error("**Confira a unidade e a rigidez antes de calcular a flecha**\n\n- "+"\n- ".join(erros))
    if alertas:
        st.warning("**Confira as inércias e os sinais dos momentos no CSV**\n\n- "+"\n- ".join(alertas))
        st.caption("Confira os dados ou registre a justificativa da rigidez no fechamento. "
                   "A integração conserva as inércias do arquivo.")
    if erros or alertas:
        st.caption("Estes limites de conferência são critérios de controle do app.")
    return linhas, alertas, erros


def conferir_apoios_csv(fases, parcela, biapoiada):
    """A parcela incremental não determina os momentos finais nos apoios."""
    if not fases or parcela != "Total" or not biapoiada:
        return {}
    return {lado: m for lado, m in momentos_apoios(fases).items() if m}


def aviso_apoios_csv(residuos):
    valores = " · ".join(f"apoio {lado} = {decimal_br(m)} kN·m" for lado, m in residuos.items())
    return (f"Flecha total da viga biapoiada • momento acumulado no CSV ({valores}). "
            "Sem binário externo, a soma com sinal das fases deve zerar em cada extremidade. "
            "Confira se incluiu os incrementos da liberação dos engastes e da retirada das escoras. "
            "Corrija o CSV ou justifique os binários aplicados no modelo final.")


def confirmar_diagramas(base, atual, campos, vao, faltas):
    """Separa o último arquivo recebido do conjunto confirmado que pode ser calculado."""
    registro = confirmado = resultado = fases = None
    if atual:
        texto = atual["csv"]
        nome = atual.get("nome")
        if not isinstance(nome, str) or not nome.strip():
            nome = "CSV do caso importado"
        try:
            if len(texto.encode("utf-8")) > LIMITE:
                raise ValueError("CSV de diagramas acima de 200 kB.")
            # Um arquivo pendente substitui o anterior mesmo antes da confirmação.
            registro = {"csv": texto, "nome": nome[:240], "estado": "pendente"}
            fases = ler_diagramas(texto, vao)
        except (ValueError, ArithmeticError, csv.Error) as erro:
            _erro_csv(erro, faltas)
        else:
            sig = assinatura_diagramas(campos, texto)
            st.caption(f"Diagrama atual • {registro['nome']} · {sum(map(len, fases.values()))} trechos")
            referencia = None
            if atual.get("estado") == "confirmado" and confirmacao_valida(atual, sig):
                referencia = atual["referencia"]
            else:
                if atual.get("assinatura"):
                    st.info("A confirmação anterior não cobre este CSV e os dados atuais da viga. "
                            "Confira o diagrama e informe a origem novamente.")
                origem = linha_unica(st.text_input(
                    "Origem dos diagramas: modelo/revisão e combinação",
                    value=linha_unica(atual["referencia"][:240]) if atual.get("estado") == "pendente"
                          and isinstance(atual.get("referencia"), str) else "",
                    key=f"{base}/{sig}/origem", max_chars=240,
                    help="Identifique o modelo, a revisão e a combinação ELS dos incrementos. "
                         "Ver ABNT NBR 8800:2024, B.2.4, B.3.3 e L.1.2.")).strip()
                if st.button("Confirmar diagramas para os dados atuais", key=f"{base}/{sig}/sim",
                             disabled=not origem, help="Confirme após conferir as unidades, "
                             "os apoios e as fases de carga. A confirmação vale para este CSV e esta viga."):
                    referencia = origem
            if referencia:
                registro.update(assinatura=sig, referencia=referencia, estado="confirmado")
                confirmado = registro
                resultado = integrar_diagramas(fases, vao)
                if "aco" in fases:
                    # O CSV tem momentos lineares por trecho. Seus extremos são as ordenadas de ponta.
                    valores = [m for _, _, mi, mf, _ in fases["aco"] for m in (mi, mf)]
                    resultado["extremos_pre_cura_kNm"] = [min(valores), max(valores)]
                    # O mínimo pode estar no interior do vão. Guarde também
                    # as ordenadas em x = 0 e x = L para conferir cada apoio.
                    resultado["apoios_pre_cura_kNm"] = {"esquerdo": valores[0], "direito": valores[-1]}
                st.caption("Origem confirmada • " + referencia)
            else:
                st.caption("CSV pendente de confirmação. O JSON salvará este diagrama sem aprová-lo.")
    st.session_state[base] = registro
    return registro, confirmado, resultado, fases
