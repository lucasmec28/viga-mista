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


def limite_flecha(form, vao, numero):
    tipo = form.radio("Critério do limite de flecha", [PROPORCIONAL, FIXO],
                      key="flecha/criterio", horizontal=True, help=AJUDA_LIMITE)
    chave = f"limite_anterior/{form.revisao}"
    anterior = st.session_state.get(chave)
    origem = st.session_state.setdefault("origem_caso", {})
    divisor = None
    if tipo == PROPORCIONAL:
        esquerda, direita = st.columns(2)
        with esquerda:
            divisor = form.number_input(
                "Divisor do vão", min_value=1., value=350., format="%.2f", key="flecha/divisor",
                help="Para L/350, informe 350. O limite acompanha o vão automaticamente. "
                     "Ver Tabela B.1 da ABNT NBR 8800:2024 e o critério do projeto.")
        limite = vao / divisor
        with direita:
            # O valor calculado nunca é lido do widget nem do JSON.
            st.number_input(LIMITE_MM, value=limite, format="%.3f", disabled=True,
                            key=f"limite_calculado/{form.revisao}/{vao}/{divisor}", help=AJUDA_LIMITE)
        st.caption(f"L/{numero(divisor).removesuffix(',00')} corresponde a {numero(limite, 3)} mm "
                   f"para o vão de {numero(vao).removesuffix(',00')} mm.")
    else:
        inicial = anterior[1] if anterior else vao/350
        limite = form.number_input(
            LIMITE_MM, min_value=0.01, value=max(0.01, round(inicial, 3)), format="%.3f",
            help="O valor em mm fica fixo ao trocar o vão. Para um critério proporcional, "
                 "escolha L / divisor. " + AJUDA_LIMITE)
        st.caption("O limite em mm permanece fixo quando o vão muda. Confira o critério do projeto.")
    criterio = {"tipo": tipo, "divisor": divisor, "limite_mm": limite}
    if tipo == FIXO:
        # O JSON pode preservar uma pendência. O limite vem sempre do formulário.
        salvo = origem.get("criterio_flecha")
        referencia = salvo.get("vao_confirmado_mm") if isinstance(salvo, dict) else None
        if type(referencia) not in (int, float) or not 0 < referencia <= 1e18:
            referencia = vao
        legado = isinstance(salvo, dict) and salvo.get("revalidar") is True
        if legado or referencia != vao:
            if st.button("Confirmar limite fixo para este vão",
                         key=f"limite_fixo/{form.revisao}/{vao}/{limite}", help=AJUDA_LIMITE):
                referencia = vao
            else:
                criterio["pendente"] = True
                if legado:
                    criterio["revalidar"] = True
                prefixo = ("Limite anterior importado sem critério de origem." if legado else
                           f"Limite anterior definido para um vão de {numero(referencia)} mm.")
                st.warning(f"{prefixo} Confira e confirme o limite de {numero(limite, 3)} mm para o "
                           f"vão atual de {numero(vao)} mm.")
        criterio["vao_confirmado_mm"] = referencia
        # Alternar temporariamente para L/divisor não confirma o valor fixo antigo.
        origem["criterio_flecha"] = criterio
    elif anterior and anterior[0] != vao:
        st.caption(f"Vão alterado de {numero(anterior[0])} para {numero(vao)} mm. "
                   f"Limite anterior de {numero(anterior[1], 3)} mm. "
                   f"Confira o limite atual de {numero(limite, 3)} mm.")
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


def confirmar_diagramas(base, atual, campos, vao, perfil, faltas, numero):
    """Separa o último arquivo recebido do conjunto confirmado que pode ser calculado."""
    registro = confirmado = resultado = None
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
            if perfil and "aco" in fases:
                ia = perfil.inercia / 1e4
                if any(abs(i - ia) > 0.01 * ia for *_, i in fases["aco"]):
                    st.warning(f"A inércia da fase de aço no CSV difere mais de 1% dos {numero(ia)} cm⁴ "
                               "do perfil. Confira a seção e a unidade antes de confirmar. "
                               "Converta mm⁴ para cm⁴ dividindo por 10.000.")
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
                st.caption("Diagramas confirmados: " + referencia)
            else:
                st.caption("CSV pendente de confirmação. O JSON salvará este diagrama sem aprová-lo.")
    st.session_state[base] = registro
    return registro, confirmado, resultado
