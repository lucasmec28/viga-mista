"""Limites de deslocamento e diagramas de serviço da sessão corrente."""
import csv

import streamlit as st

from diagramas import LIMITE, integrar_diagramas, ler_diagramas
from rastreio import assinatura_diagramas, confirmacao_valida

LIMITE_MM = "Limite aplicável à flecha verificada (mm)"
PROPORCIONAL = "L / divisor"
FIXO = "Limite fixo em mm"
AJUDA_LIMITE = (
    "L é o vão entre apoios. A ABNT NBR 8800:2024, Tabela B.1, indica L/350 para "
    "vigas de piso e L/500 para vigas que suportam pilares. Com alvenaria solidarizada "
    "sobre ou sob a viga, também se aplica o máximo de 15 mm (nota e). Confira a "
    "combinação e as parcelas de deslocamento em B.2.4 e B.3.3."
)


def _numero_aceitavel(valor, minimo):
    return type(valor) in (int, float) and minimo <= valor <= 1e18


def _limites_salvos(form, vao, origem):
    """Só o critério inativo usa os valores auxiliares gravados no JSON.

    Os valores ativos vêm do formulário. A memória por revisão sobrevive à
    remoção do widget pelo Streamlit e não vaza para outro caso importado.
    """
    chave = f"limites_flecha/{form.revisao}"
    if chave in st.session_state:
        return st.session_state[chave]
    salvo = origem.get("criterio_flecha")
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
        memoria["revalidar"] = salvo.get("revalidar") is True or not _numero_aceitavel(referencia, 1)
    st.session_state[chave] = memoria
    return memoria


def limite_flecha(form, vao, numero):
    origem = st.session_state.setdefault("origem_caso", {})
    memoria = _limites_salvos(form, vao, origem)
    tipo = form.radio("Critério do limite de flecha", [PROPORCIONAL, FIXO],
                      key="flecha/criterio", horizontal=True, help=AJUDA_LIMITE,
                      inicial=memoria["atual"])
    chave = f"limite_anterior/{form.revisao}"
    anterior = st.session_state.get(chave)
    if tipo != memoria["atual"]:
        # Uma edição pode chegar no mesmo evento em que o usuário troca o modo.
        campo = LIMITE_MM if tipo == PROPORCIONAL else "flecha/divisor"
        recebido = st.session_state.get(f"vm/{form.revisao}/{campo}")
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
                            key=f"limite_calculado/{form.revisao}/{vao}/{divisor}", help=AJUDA_LIMITE)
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
                         key=f"limite_fixo/{form.revisao}/{vao}/{limite}", help=AJUDA_LIMITE):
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
    origem["criterio_flecha"] = criterio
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


def conferir_inercias(fases, referencias, numero):
    """Compara I efetivo em cm⁴. O trecho negativo pode exigir uma seção fissurada.

    Os limites de 1% para conferência e três ordens de grandeza para a
    triagem de unidades são precauções do app, sem caráter normativo.
    """
    nomes = {"aco":"aço", "curta":"curta duração", "longa":"longa duração"}
    linhas, alertas, erros = [], [], []
    for fase, nome in nomes.items():
        trechos = fases.get(fase)
        if not trechos:
            continue
        ref = referencias[fase]
        valores = [i for *_,i in trechos]
        extremos = min(valores), max(valores)
        comparaveis = [i for _,_,mi,mf,i in trechos if fase == "aco" or max(mi,mf) > 0]
        suspeitas = [i for i in comparaveis if abs(i-ref) > .01*ref]
        desproporcao = extremos[1] >= 1000*ref or extremos[0] <= .001*ref
        linhas.append({"fase":fase, "referencia_cm4":ref, "min_cm4":extremos[0],
                       "max_cm4":extremos[1], "alerta":bool(suspeitas or desproporcao)})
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
    return linhas, alertas, erros


def mostrar_inercias(fases, perfil, r, numero):
    refs = {"aco":perfil.inercia/1e4, "curta":r["curta"].ief/1e4, "longa":r["longa"].ief/1e4}
    linhas, alertas, erros = conferir_inercias(fases, refs, numero)
    st.write("**Inércias do CSV por fase**")
    for linha in linhas:
        minimo, maximo = linha["min_cm4"], linha["max_cm4"]
        intervalo = numero(minimo) if minimo == maximo else f"{numero(minimo)} a {numero(maximo)}"
        nome = {"aco":"Aço", "curta":"Curta duração", "longa":"Longa duração"}[linha["fase"]]
        st.caption(f"{nome} • CSV {intervalo} cm⁴ · referência {numero(linha['referencia_cm4'])} cm⁴.")
    st.caption("A referência mista vale na região positiva. Em momento negativo, confira a seção "
               "fissurada do modelo. ABNT NBR 8800:2024, L.1.2.1 a L.1.2.3.")
    if erros:
        st.error("**Confira a unidade antes de calcular a flecha**\n\n- "+"\n- ".join(erros))
    if alertas:
        st.warning("**Inércia diferente da estimativa em mais de 1%**\n\n- "+"\n- ".join(alertas))
        st.caption("Confira os dados ou registre a justificativa da rigidez no fechamento. "
                   "A integração conserva as inércias do arquivo.")
    if erros or alertas:
        st.caption("Estes limites de conferência são critérios de controle do app.")
    return linhas, alertas, erros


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
                origem = st.text_input(
                    "Origem dos diagramas: modelo/revisão e combinação",
                    key=f"{base}/{sig}/origem", max_chars=240,
                    help="Identifique o modelo, a revisão e a combinação ELS dos incrementos. "
                         "Ver ABNT NBR 8800:2024, B.2.4, B.3.3 e L.1.2.").strip()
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
                st.caption("Origem confirmada • " + referencia)
            else:
                st.caption("CSV pendente de confirmação. O JSON salvará este diagrama sem aprová-lo.")
    st.session_state[base] = registro
    return registro, confirmado, resultado, fases
