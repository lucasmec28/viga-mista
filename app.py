import json
from functools import partial
from math import ceil
import re
from dataclasses import asdict

import streamlit as st

from ajudas import ajuda_campo, glossario_resultados
from medidas import limite_fla, faixa_pino, altura_minima_laje, faixa_transversal, faixa_borda, conferir_folgas, estacoes_com_desvios
from materiais import ARMADURAS, BOLETIM_HARD, campos_ec, verificar_pino, classe_armadura, validar_fy_armadura
from equilibrio import conferir_equilibrio, conflito_cargas_l1
from envoltoria import AJUDA as AJUDA_ENV, ESCOPO as ESCOPO_ENV, MODELO as MODELO_ENV, ler_tensoes, envoltoria_positiva
from cargas_area import ACAO_AREA, faixa_mm, preparar_cargas
from interface_fases import OBRA_ZERADA, conferir_pre_cura, falha_apoio_isolado, falhas_apoio_pendente
from fases import sensibilidade_laminado, CONTINUA, EXTERNO, CRITICO
from interface_fases import BIAP, FIXA, apoio, concretagem, entrada, momento, resultados_apoio, orientar_apoios
from intervalos import intervalos_finais
from arquivos import VERSAO, FORMATO, serializar_caso, FATOR_KGF, FATORES_KGF, Formulario, ImportacaoInvalida, ler_caso, modo_importacao
from arquivos import CAMPOS_PERFIL, ESPESSURA_MBP, FASES_ELS, VAO, PASSO_TRANSVERSAL, GRUPO
from rastreio import assinatura, origem_json, assinatura_flecha, confirmacao_valida
from formatacao import linha_unica
from diagramas import MODELO as MODELO_CSV
from servico import limite_flecha, selecionar_diagramas, confirmar_diagramas, mostrar_inercias
from servico import efeito_residual, compor_incrementos, conferir_apoios_csv, aviso_apoios_csv
from servico import preparar_flecha, formulario_flecha, guardar_flecha, alternar_csv, descartar_flechas
from fechamento import (COMPLETA, ESTUDO, MODO, REFERENCIAS, tensoes_elasticas_positivas,
                        tensoes_elasticas_apoio, calcular_laco, situacao, atende_criterio)
from cortantes import corte_principal, corte_parcial, cortes_lote, resumo_cortes, ESCOPO
from interacao import MODELO_CORTE as MODELO_ELU, REFERENCIA as REF_INTERACAO, ler_lote, verificar_lote, leituras_lote, MODELO_CRITICAS, verificar_secoes_lote
from interacao import separar_secoes, normalizar_lote, trecho_critico, trechos_lote
from interacao import aviso_espaco, resumo_interacao_completa
from formatacao import par, razao, percentual, decimal_br, faixa_tributaria_br
from equacoes import nota_limite, secao_lote_governante
from figuras import secao, longitudinal, detalhe_deck
from memoria import conteudo, pdf, word, criterio_governante_viga, utilizacao
from memoria import contagem_pinos, lista_estacoes, revisoes_json
from calculo import racional, validar_fy_perfil, fora_da_malha, alma_compacta, espacamento_maximo, largura_minima_nervura
from calculo import Caso, Perfil, verifica, InteracaoSemFlexao, secao_critica, envoltoria_costura, folgas_pino, flecha_por_momentos
from catalogos import (BITOLAS, SOB_ENCOMENDA, DECKS, NERVURAS, MODOS_BF, PINOS,
                       CISER_SD, PESOS_MBP, GERDAU, DESENHO_MF, largura_trapezio, perfil_catalogo)

st.set_page_config(page_title="Viga mista · LRO Engenharia", layout="wide")
st.title("Verificação de viga mista")
st.write("Viga I com steel deck e pinos com cabeça · ABNT NBR 8800:2024, Errata 1:2025")
st.caption("Perfil I uniforme com alma centrada, compacta e sem furos. Flexão no eixo forte e cortante vertical em ELU normal. Verifique no modelo as interações com esforço normal, flexão biaxial ou torção. Os dados iniciais são um exemplo.")
st.caption("Passe o mouse sobre o ícone de interrogação para ver a explicação e a referência. As sugestões de medidas acompanham a geometria informada.")

@st.cache_data(max_entries=32,show_spinner=False)
def desenhar_secao(caso,largura_definida=True,bordas_mm=(None,None)):
    return secao(caso,largura_definida,bordas_mm)


@st.cache_data(max_entries=32,show_spinner=False)
def desenhar_distribuicao(caso,posicoes,ne,nd):
    return longitudinal(caso,dict(posicoes=posicoes,ne=ne,nd=nd))


@st.cache_data(max_entries=32,show_spinner=False)
def desenhar_nervura(caso,passo_nervuras,largura_mh=None,desvio=None):
    return detalhe_deck(caso,passo_nervuras,largura_mh,desvio)


def validar_importacao(form):
    if st.session_state.get("conferir_json"):
        modo = st.session_state["conferir_json"]
        diferencas = set(form.valores) ^ set(form.iniciais)
        if modo != "integral":
            # A origem de Cb foi introduzida na 0.8.9. A falta da fonte em
            # versões anteriores permite abrir o caso e impede a aprovação.
            diferencas -= {k for k in form.valores.keys() - form.iniciais.keys()
                           if k.endswith("/ref_cb") or k.startswith(("final/esquerdo/m_extremo/", "final/direito/m_extremo/"))}
            # Um Cb que era informado com referência pode hoje ser recalculado.
            diferencas -= {k for k in form.iniciais.keys() - form.valores.keys()
                           if k in ("final/esquerdo/ref_cb","final/direito/ref_cb")}
            # Até 0.8.11 a borda deixava de gerar campos quando alcançava a vizinha.
            # Não transportar o cálculo d-d de uma viga interna para uma borda.
            f = form.valores
            # Até 0.8.19 a biapoiada com seções apenas no lote não exibia
            # a confirmação do caso principal. Nunca restaurar o aceite.
            if (f.get("Há cargas concentradas em seções intermediárias") and
                    f.get("Número de seções críticas adicionais") == 0 and
                    "final/sem_secoes_criticas" not in form.iniciais):
                diferencas.discard("final/sem_secoes_criticas")
            novas_bordas = [lado for lado in ("esquerdo", "direito")
                            if f.get("lado"+lado) == "Viga vizinha e borda"
                            and f[f"Eixo até a borda • {lado} (mm)"] >= f[f"Eixo a eixo até a viga • {lado} (mm)"]]
            if novas_bordas:
                diferencas -= {"borda/excluir/"+lado for lado in novas_bordas}
                diferencas -= {"borda/"+k for k in ("dist","prova","area_laco","fy_laco","n_laco","aba_laco","diam_laco")}
                anteriores = {k:form.iniciais[k] for k in (
                    "Verificar a armadura de costura • viga interna com laje nos dois lados",
                    "Área superior transversal por plano (mm²/m)", "fy da armadura (MPa)",
                    "Massa específica do concreto (kg/m³)") if k in form.iniciais}
                diferencas -= anteriores.keys()
                aviso = "Borda com viga vizinha • confira o afastamento real, a armadura e a ancoragem."
                if anteriores:
                    aviso += " Dados antigos de viga interna fora do cálculo atual • "+ " · ".join(
                        f"{k} = {v}" for k,v in anteriores.items())
                st.session_state["avisos_importacao"].append(aviso)
                st.warning(aviso)
        if modo in ("migrar_08", "migrar_084", "migrar_085"):
            diferencas -= {
                k for k in form.valores.keys() - form.iniciais.keys()
                if k in ("concreto/origem_ec", "flecha/residual",
                         "borda/excluir/esquerdo", "borda/excluir/direito")
                or k.endswith(("/ref_mrd", "/ref_c2", "/fonte_cdist", "/ref_cdist"))
            }
        if modo in ("migrar_08", "migrar_084"):
            # Aceite só ausências dos campos introduzidos nesta revisão, nunca
            # chaves extras ou valores incompatíveis no arquivo importado.
            diferencas -= {k for k in form.valores.keys() - form.iniciais.keys()
                           if k.startswith("final/intervalos/") or k == "deck/eixos_projeto"}
        if modo == "migrar_08":
            # Somente campos que mudaram de origem ou de visibilidade em 0.8.2.
            diferencas -= {"mrakN·m", "mrakgf·m", "final/ref_mra", "final/mra/kN·m", "final/mra/kgf·m",
                           "deck/fundo_livre/"+str(form.valores.get("Steel deck"))}
            if form.valores.get("Pino alinhado diretamente sobre a alma"):
                diferencas -= {"borda/"+k for k in ("dist","prova","area_laco","fy_laco","n_laco","aba_laco","diam_laco")}
        if modo != "legado" and diferencas:
            raise ImportacaoInvalida("O conjunto de campos do JSON está incompleto ou incompatível com as opções selecionadas.")
        st.session_state.pop("conferir_json")
        anterior = st.session_state.pop("antes_da_importacao")
        st.session_state.pop(f"momentos/{anterior.get('revisao', 0)}", None)
        st.session_state.pop(f"vinculos/{anterior.get('revisao', 0)}", None)
        st.session_state.pop(f"entradas/{anterior.get('revisao', 0)}", None)
        descartar_flechas(anterior.get("revisao", 0))
        # Estes dados já inicializaram a edição atual. Uma nova assinatura
        # ou a volta a uma antiga exige outra confirmação pelo responsável.
        for chave in ("referencias_fechamento", "cobertura_interacao_elu", "escopo_sem_secoes_criticas",
                      "cobertura_secoes_criticas_lote", "escopo_zeros_els", "confirmacoes_els", "excecoes_conferidas"):
            st.session_state["origem_caso"].pop(chave, None)


def exibir(form):
    obra = form.text_input("Identificação da viga ou combinação", "Exemplo de preenchimento")
    rastreio = st.session_state.get("origem_caso", {}).copy()
    confirmacoes_importadas = rastreio.pop("confirmacoes_els", {})
    if not isinstance(confirmacoes_importadas, dict):
        confirmacoes_importadas = {}
    diagramas_importados = rastreio.pop("diagramas_ativos_els", None)
    lote_importado = rastreio.pop("regioes_positivas_elu", None)
    tensoes_importadas = rastreio.pop("envoltoria_tensoes_csv", "") or ""
    if not isinstance(lote_importado,str) or len(lote_importado)>300_000:
        lote_importado = ""
    escopo_importado = rastreio.pop("escopo_sem_secoes_criticas", None)
    zeros_importados = rastreio.pop("escopo_zeros_els", None)
    cobertura_importada = rastreio.pop("cobertura_interacao_elu", None)
    estacoes_importadas = rastreio.pop("estacoes_informadas", "")
    if not isinstance(estacoes_importadas,str) or len(estacoes_importadas)>60_000:
        estacoes_importadas = ""
    criticas_importadas = rastreio.pop("secoes_criticas_lote_csv", "")
    if not isinstance(criticas_importadas,str) or len(criticas_importadas)>300_000:
        criticas_importadas = ""
    confirm_locais_importada = rastreio.pop("cobertura_secoes_criticas_lote", None)
    referencias_importadas = rastreio.pop("referencias_fechamento", {})
    rascunho = rastreio.pop("rascunho_fechamento", {})
    if not isinstance(referencias_importadas,dict):
        referencias_importadas = {}
    excecoes_importadas = rastreio.pop("excecoes_conferidas", {})
    excecoes = {}
    migrando = st.session_state.get("conferir_json", "integral") != "integral"
    rascunhos_els = {}
    if migrando:
        # Textos de referência ainda podem ajudar na revisão, mas a versão
        # anterior não verificou todas as condições da versão atual.
        escopo_importado = zeros_importados = cobertura_importada = confirm_locais_importada = None
        excecoes_importadas = {}
        for fase, registro in confirmacoes_importadas.items():
            if isinstance(registro, dict) and isinstance(registro.get("referencia"), str):
                rascunhos_els[fase] = registro["referencia"][:240]
        confirmacoes_importadas = {}
        if isinstance(diagramas_importados, dict):
            diagramas_importados = dict(diagramas_importados, estado="pendente")
            diagramas_importados.pop("assinatura", None)
    cargas_importadas = rastreio.pop("cargas_area_entradas", None)
    confirmacoes = {}
    verificacoes_externas = []
    t1,t2,t3,t4 = st.tabs(["Viga e laje", "Conectores", "Esforços e fases", "Resultados e Robot"])


    def campo(rotulo, valor, minimo=0.0, chave=None, ajuda=None):
        return form.number_input(rotulo, min_value=float(minimo), value=float(valor), format="%.2f", key=chave, help=ajuda)


    def numero(x, casas=2):
        return f"{x:,.{casas}f}".translate(str.maketrans(",.", ".,"))


    def confirmar_excecao(chave, texto, ajuda, contexto):
        # É uma hipótese excepcional de cálculo, além da referência documental.
        h = assinatura([VERSAO, chave, contexto])
        ativo = st.checkbox(texto, help=ajuda, key=f"excecao/{form.revisao}/{chave}/{h}",
                             value=isinstance(excecoes_importadas,dict) and excecoes_importadas.get(chave)==h)
        if ativo:
            excecoes[chave] = h
        return ativo

    with t1:
        a,b = st.columns(2)
        with a:
            st.subheader("Perfil e vão")
            opcoes = [*BITOLAS, "Entrada manual"]
            nome = form.selectbox("Perfil de aço", opcoes,index=opcoes.index("W 310 × 38,7"))
            erro_perfil = None
            if form.alternar_entradas("perfil", nome == "Entrada manual", campos=CAMPOS_PERFIL):
                st.info("Dimensões do perfil manual recuperadas. Confira as seis medidas para esta viga.")
            if nome == "Entrada manual":
                st.caption("Perfil I soldado de três chapas, com a alma centrada nas mesas. Dimensões em mm.")
                d = campo("Altura d (mm)",310,0.01)
                bi = campo("Largura da mesa inferior (mm)",165,0.01)
                bs = campo("Largura da mesa superior (mm)",165,0.01)
                ti = campo("Espessura da mesa inferior (mm)",9.7,0.01)
                ts = campo("Espessura da mesa superior (mm)",9.7,0.01)
                tw = campo("Espessura da alma (mm)",5.8,0.01)
                try:
                    p = Perfil.soldado(d,bi,bs,ti,ts,tw)
                    p.validar()
                except ValueError as erro:
                    p = None
                    erro_perfil = str(erro)
                    st.error(erro_perfil)
                else:
                    st.write(f"**Propriedades calculadas** · A = {numero(p.area/100)} cm² · Ix = {numero(p.inercia/1e4)} cm⁴ · Iy = {numero(p.iy_chapas/1e4)} cm⁴")
                    st.caption(f"Alma livre = {numero(p.hw)} mm · Centroide a {numero(p.yc)} mm da base · Wx,inf = {numero(p.inercia/p.yc/1000)} cm³ · Wx,sup = {numero(p.inercia/(p.d-p.yc)/1000)} cm³")
            else:
                p = perfil_catalogo(nome)
                st.caption(f"d = {p.d:g} mm · bf = {p.bf:g} mm · tw = {p.tw:g} mm · tf = {p.tf:g} mm · A = {p.area/100:g} cm² · Ia = {p.inercia/10000:g} cm⁴")
                if nome in SOB_ENCOMENDA:
                    st.caption("Bitola sob encomenda na edição 11/2018.")
                st.markdown(f"[Tabela de bitolas Gerdau · W e HP]({GERDAU})")
            vao = campo("Vão da viga entre eixos de apoio (mm)",6500,1)
            vinculo = form.selectbox("Vínculos da viga na fase final",[BIAP,FIXA])
            fixa = vinculo == FIXA
            volta = form.alternar_vinculo(vinculo)
            if volta is not None:
                lote_importado = volta.get("lote", "")
                tensoes_importadas = volta.get("tensoes", "")
                diagramas_importados = volta.get("diagrama")
                if volta:
                    st.info("Rascunho deste vínculo recuperado. Confira os esforços e as fases antes de confirmar novamente.")
                else:
                    st.info("Novo vínculo. Revise as entradas da fase final. O rascunho anterior fica nesta sessão.")
            st.caption("O JSON salva apenas o vínculo em uso. Exporte cada alternativa antes de importar outro caso ou sair.")
            modo_fechamento = form.selectbox(MODO,[COMPLETA,ESTUDO],
                help="Fechamento exige interação completa em todas as regiões positivas informadas. Estudo não certifica conformidade do projeto.")
            completa = modo_fechamento == COMPLETA
            if fixa:
                st.caption("Tramo de seção uniforme com uma região positiva entre os pontos de momento nulo e máximos negativos nos apoios. Informe um diagrama por combinação. Confira a rigidez e a resistência das ligações de engaste no modelo.")
            aco_perfil = form.text_input("Especificação do aço do perfil", "", key="perfil/especificacao",
                                         placeholder="Norma e grau indicados no projeto").strip()
            fy = campo("fy do perfil (MPa)",345,1)
            if completa and not aco_perfil:
                st.caption("Para concluir o fechamento, identifique a norma e o grau do aço acima.")
                verificacoes_externas.append("Viga e laje • falta informar a especificação do aço do perfil.")
            erro_fy = None
            try:
                validar_fy_perfil(fy)
            except ValueError as erro:
                erro_fy = str(erro)
                st.error(erro_fy)
            st.caption("Para cada lado, considere a viga vizinha e a borda livre quando ambas existirem. A largura efetiva inclui também o limite L/8.")
            larguras = []
            faixas = []
            bordas = []
            cotas_borda = []
            contorno_laje = []
            detalhes_borda = []
            for lado in ("esquerdo","direito"):
                criterio = form.selectbox(f"Lado {lado}",["Viga vizinha","Borda livre","Viga vizinha e borda","Sem laje"],key="lado"+lado)
                limites = [vao/8]
                vizinha = float("inf")
                borda = float("inf")
                eixo_vizinha = f"Eixo a eixo até a viga • {lado} (mm)"
                eixo_borda = f"Eixo até a borda • {lado} (mm)"
                tem_vizinha = "Viga" in criterio
                tem_borda = "borda" in criterio.lower()
                if form.alternar_cota(eixo_vizinha, tem_vizinha):
                    st.info(f"Confira a distância recuperada até a viga vizinha do lado {lado}.")
                if form.alternar_cota(eixo_borda, tem_borda):
                    st.info(f"Confira a distância recuperada até a borda do lado {lado}.")
                if tem_vizinha:
                    vizinha = campo(eixo_vizinha,1625,1)
                    limites.append(vizinha/2)
                if tem_borda:
                    borda = campo(eixo_borda,250)
                    limites.append(borda)
                chave_exclusao = "borda/excluir/" + lado
                exibir_exclusao = tem_borda and borda > 0
                recuperou_exclusao = form.alternar_entradas(
                    chave_exclusao, exibir_exclusao, campos=(chave_exclusao,))
                excluir = criterio == "Sem laje"
                if excluir:
                    borda = 0.
                    st.info("Sem laje deste lado considera a borda no eixo da viga (0 mm). Se o concreto avança além do eixo, use Borda livre e informe a cota real. É possível desprezar só a colaboração na flexão.")
                elif exibir_exclusao:
                    excluir = form.checkbox(f"Desprezar a colaboração na flexão • lado {lado}",
                                            key=chave_exclusao)
                    if recuperou_exclusao:
                        estado = "desprezada" if excluir else "considerada"
                        st.info(f"Opção recuperada para o lado {lado}. A colaboração na flexão está {estado}. "
                                "Confira se essa escolha se aplica à borda atual.")
                larguras.append(0. if excluir else min(limites))
                faixas.append(faixa_mm(vizinha,borda,criterio == "Sem laje"))
                contorno_laje.append(borda if borda != float("inf") else None)
                if tem_borda and tem_vizinha and borda >= vizinha:
                    st.warning(f"Lado {lado} • a borda coincide com o eixo da vizinha ou está além dele. "
                               "Confira a continuidade da laje. Por precaução, o cálculo mantém a verificação de borda "
                               "e o limite de meia distância entre vigas para a flexão. Se a borda pertence apenas à "
                               "viga vizinha, selecione Viga vizinha e confira o detalhe daquela viga. "
                               "ABNT NBR 8800:2024, L.1.3.7, Figura L.3 e L.2.2.")
                if tem_borda or criterio == "Sem laje":
                    bordas.append(lado)
                    cotas_borda.append(borda)
                    detalhes_borda.append(dict(lado=lado, eixo_borda_mm=borda, faixa_mm=faixas[-1],
                                               eixo_vizinha_mm=vizinha if tem_vizinha else None,
                                               colaboracao_excluida=excluir))
            if fixa:
                st.caption("A largura efetiva final usa a distância entre os zeros informados em Esforços e fases. O resultado aparece em Resultados e Robot.")
            else:
                st.write(f"Largura efetiva por lado: **{numero(larguras[0],1)} + {numero(larguras[1],1)} mm**.")
        with b:
            st.subheader("Laje e fôrma")
            deck = form.selectbox("Steel deck", list(DECKS))
            recuperados_deck = form.preparar_deck(deck)
            hf,largura_mod,pitch,fonte_deck = DECKS[deck]
            st.write(f"Altura nominal **{hf} mm** · largura útil **{largura_mod} mm** · passo interno **{pitch} mm**.")
            st.markdown(f"[Ficha de geometria]({fonte_deck})")
            if deck.startswith("Metform"):
                st.markdown(f"[Desenhos de seção MF 50 e MF 75]({DESENHO_MF})")
            if deck in PESOS_MBP:
                esp = form.selectbox(ESPESSURA_MBP, list(PESOS_MBP[deck]), index=1)
                st.caption(f"Massa da chapa de catálogo: {numero(PESOS_MBP[deck][esp])} kg/m². O peso próprio entra nos casos de carga do modelo.")
            else:
                esp = None
            altura = campo("Altura total da laje sobre o topo da viga (mm)",110,1)
            st.write(f"Capa de concreto acima das nervuras: **{numero(altura-hf,1)} mm**.")
            orient = form.radio("Nervuras em relação à viga",["Perpendiculares","Paralelas"],horizontal=True)
            paralelo = orient == "Paralelas"
            geometria_deck = NERVURAS[deck]
            origem_bf = form.selectbox("Largura da nervura bF", MODOS_BF, key=f"origem_bF/{deck}")
            especial = origem_bf == MODOS_BF[3]
            fundo_conservador = None
            fundo_livre = topo_livre = None
            largura_mh_real = desvio_stud = None
            falta_largura_mh = False
            if origem_bf == MODOS_BF[0]:
                bf = geometria_deck.bf
                fundo_conservador = geometria_deck.fundo_conservador
                fundo_livre = fundo_conservador
                largura_ref = fundo_conservador if fundo_conservador is not None else bf
                criterio_bf = geometria_deck.criterio
                st.markdown(f"[Referência da largura da nervura]({geometria_deck.fonte})")
                if geometria_deck.topo_nominal is not None:
                    st.caption(f"No trapézio nominal, a abertura em hF/2 é {numero(bf,1)} mm. "
                               "Se o corte for diferente, informe as cotas do trapézio ou escolha a seção especial.")
                    if paralelo:
                        topo_livre = geometria_deck.topo_nominal
                        largura_mh_real = largura_trapezio(fundo_livre, topo_livre)[1]
            elif origem_bf == MODOS_BF[1]:
                st.caption("Use as aberturas livres da mesma nervura de concreto, com paredes retas e simétricas.")
                fundo = form.number_input("Largura livre no fundo (mm)",min_value=1.0,key=f"fundo_bF/{deck}")
                topo = form.number_input("Largura livre no topo (mm)",min_value=1.0,key=f"topo_bF/{deck}")
                bf = largura_ref = None
                criterio_bf = "Informe as duas cotas do corte para calcular bF."
                if fundo is not None and topo is not None:
                    bf, largura_ref = largura_trapezio(fundo, topo)
                    fundo_livre, topo_livre = fundo, topo
                    largura_mh_real = largura_ref
                    criterio_bf = (f"Trapézio com fundo de {decimal_br(fundo,1)} mm e topo de {decimal_br(topo,1)} mm. "
                                   f"Largura em hF/2 = {decimal_br(largura_ref,1)} mm. bF limitada à abertura no topo.")
            elif especial:
                bf = entrada(form,"Largura bF adotada no projeto (mm)",f"deck/bF_especial/{deck}",.01)
                largura_ref = None
                criterio_bf = ("Paredes não retas. Informe a largura média do corte limitada à abertura livre "
                               "mínima no topo. Confira os estreitamentos e a folga do fuste em toda a altura. "
                               "ABNT NBR 8800:2024, Anexo L, Figuras L.11 e L.13.")
                if not paralelo:
                    st.caption("Na guia Conectores, informe a abertura real na metade da altura da nervura.")
            else:
                bf = campo("Largura bF adotada no projeto (mm)",geometria_deck.bf,1,f"bF_manual/{deck}")
                largura_ref = bf
                criterio_bf = ("Paredes retas. Adote a largura média limitada à abertura livre mínima no topo. "
                               "Para paredes escalonadas, escolha a seção especial.")
            if paralelo and fundo_livre is None and origem_bf != MODOS_BF[1]:
                fundo_livre = entrada(form,"Largura livre no fundo para os pinos (mm)",f"deck/fundo_livre/{deck}",.01)
                if not especial:
                    st.caption("Use o corte da nervura de concreto. Se a abertura no topo for menor, use a opção de informar fundo e topo.")
            if bf is not None:
                st.write(f"**bF adotada = {decimal_br(bf,1)} mm**")
            st.caption(criterio_bf)
            fck = form.number_input("fck (MPa) · concreto de densidade normal",20.0,50.0,30.0)
            ec, materiais, exigencias_materiais = campos_ec(form, fck, numero)
            if deck.startswith("MBP") and fck < 28:
                st.warning("O catálogo MBP recomenda fck ≥ 28 MPa.")
    with t2:
        a,b = st.columns(2)
        with a:
            st.subheader("Pino com cabeça")
            marca = form.selectbox("Fornecedor",list(PINOS))
            ficha = PINOS[marca]
            comercial = form.selectbox("Comprimento comercial Ø19 mm",ficha["comprimentos"],index=1,format_func=lambda v:f"{v} mm")
            st.markdown(f"[Catálogo do pino]({ficha['fonte']})")
            if form.alternar_cota("fu do pino certificado (MPa)", marca.startswith("CISER"), "Fornecedor"):
                st.info("Resistência do pino recuperada. Confira o certificado do lote antes de usar o valor.")
            if marca.startswith("CISER"):
                st.caption(f"Código CISER {CISER_SD[comercial]}. Informe a resistência mínima especificada no certificado.")
                fu = form.number_input("fu do pino certificado (MPa)",min_value=1.0,value=None,placeholder="Consultar certificado",
                    help="Confira a especificação do aço do pino Ø19, inclusive fu de 420 MPa "
                         "conforme a ABNT NBR 8800:2024, A.5.2.")
            else:
                fu = ficha["fu"]
                st.write(f"Resistência à tração do pino: **{fu} MPa**.")
            instalado = campo("Altura do pino após a solda (mm) • dado de projeto",95,1,
                              ajuda="Comprimento instalado, medido da mesa à cabeça. Confirme a redução de comprimento para o sistema de soldagem.")
            cob = campo("Cobrimento superior requerido em projeto (mm)",10,10)
            alt_min, alt_max, sugestao = faixa_pino(hf, altura, comercial, cob)
            laje_min = altura_minima_laje(hf, instalado, cob)
            if sugestao is None:
                st.warning(f"Sem altura de pino compatível. O mínimo instalado é {decimal_br(alt_min,1)} mm. "
                           f"Confira o comprimento comercial e uma laje de pelo menos {decimal_br(altura_minima_laje(hf,alt_min,cob),1)} mm.")
            else:
                st.caption(f"Altura instalada de {decimal_br(alt_min,1)} a {decimal_br(alt_max,1)} mm. "
                           f"Sugestão geométrica de {decimal_br(sugestao,1)} mm. Confirme a perda na solda com o fornecedor.")
            st.caption(f"Laje mínima para o pino informado · {decimal_br(laje_min,1)} mm, com capa ≥ 50 mm e cobrimento ≥ {decimal_br(cob,1)} mm.")
            pos_stud = {}
            if not paralelo:
                # O conteúdo colado já está na sessão no início desta execução.
                # As folgas da posição isolada não valem para a lista com desvios.
                lista_desvios = ":" in st.session_state.get(f"estacoes_reais/{form.revisao}",estacoes_importadas)
                modo = form.radio("Posição do stud dentro da nervura",["Centrado","Deslocado do centro","Informar eₘₕ medido"],key="posição_pino")
                if lista_desvios:
                    st.info("Os desvios da lista de estações substituem a posição individual e sua folga. "
                            "Confira a abertura livre em hF/2. As folgas de cálculo aparecem junto à lista.")
                eixo_stud = "Desvio do eixo do stud em relação ao centro da nervura (mm)"
                if modo=="Informar eₘₕ medido":
                    if largura_mh_real is None and bf is not None:
                        chave_mh = f"stud/mh_especial/{deck}" if especial else f"stud/mh_medida/{deck}"
                        largura_mh_real = entrada(form,"Largura livre da nervura na meia altura (mm)",chave_mh,.01)
                        falta_largura_mh = largura_mh_real is None
                        if falta_largura_mh:
                            st.info("Para conferir a menor folga, meça também a abertura interna na mesma seção, em hF/2.")
                    rotulo_emh = "Menor eₘₕ nos dois sentidos de cisalhamento (mm)"
                    emh = entrada(form,rotulo_emh,rotulo_emh)
                    if largura_mh_real is not None and not lista_desvios:
                        limite_mh = folgas_pino(largura_mh_real,19)[0]
                        if limite_mh < 0:
                            st.error("O fuste Ø19 exige pelo menos 19 mm de abertura em hF/2.")
                        elif emh is not None and racional(emh) > racional(limite_mh):
                            st.error(f"A menor folga não pode ultrapassar {decimal_br(limite_mh)} mm. Confira as duas medidas e o diâmetro do fuste.")
                        else:
                            st.caption(f"Abertura de {decimal_br(largura_mh_real)} mm em hF/2. A menor folga para Ø19 pode chegar a {decimal_br(limite_mh)} mm com o pino centrado.")
                else:
                    usar_ref = not especial and form.checkbox("Usar a largura de referência para o stud",value=True,
                                                             key="Usar bF como largura livre a meia altura")
                    largura_mh = largura_ref
                    if not usar_ref:
                        rotulo_mh = "Largura livre da nervura na meia altura (mm)"
                        chave_mh = f"stud/mh_especial/{deck}" if especial else rotulo_mh
                        largura_mh = entrada(form,rotulo_mh,chave_mh,.01)
                        largura_mh_real = largura_mh
                        if largura_mh is None:
                            st.info("Informe a largura interna em hF/2." if especial else
                                    "Informe a largura interna em hF/2 ou use a referência do corte.")
                    conservador = usar_ref and fundo_conservador is not None
                    if conservador and not lista_desvios:
                        st.caption(f"Cálculo conservador das folgas com a largura do fundo ({decimal_br(largura_mh,1)} mm). "
                                   "Para usar a largura real em hF/2, desmarque a opção acima e informe a medida do corte.")
                    elif usar_ref and origem_bf == MODOS_BF[2] and not lista_desvios:
                        st.caption("O cálculo usa bF como largura em hF/2. Se as cotas diferirem, desmarque a opção e informe a medida do corte.")
                    desvio = 0 if modo=="Centrado" else campo(eixo_stud,0)
                    desvio_stud = desvio
                    emh = None
                    if largura_mh is not None:
                        esquerda,direita = folgas_pino(largura_mh,19,desvio)
                        emh = min(esquerda,direita)
                        pos_stud = {"w":largura_mh,"eixo":desvio,"largura_conservadora":conservador}
                        if not lista_desvios:
                            st.write(f"**eₘₕ adotado = {decimal_br(emh,1)} mm** · folgas de cálculo {decimal_br(esquerda,1)} e {decimal_br(direita,1)} mm a hF/2.")
                if origem_bf == MODOS_BF[0] and largura_mh_real is not None:
                    # A referência conservadora do fundo permanece independente da medida em hF/2.
                    topo_livre = geometria_deck.topo_nominal
                st.caption("L.4.2.1.3 · Figura L.13. Meça da lateral do fuste até a parede da fôrma no sentido do cisalhamento.")
                if not lista_desvios and emh is not None and abs(emh-50) <= 1:
                    st.info("Folga próxima de 50 mm. Confira o diâmetro real do fuste e a tolerância de montagem nos dois sentidos. "
                            "Se a folga real diferir, selecione Informar eₘₕ medido e use a menor cota do detalhe.")
                if not lista_desvios and emh is not None and 0 <= racional(emh) < 50:
                    if origem_bf == MODOS_BF[0] and geometria_deck.topo_nominal is not None and bf < 119:
                        st.caption(f"No corte nominal de {numero(bf,1)} mm em hF/2, o pino Ø19 centrado "
                                   f"alcança {numero((bf-19)/2,1)} mm de folga por lado. A interação usa Rp = 0,60.")
                    else:
                        st.caption("A interação usa Rp = 0,60. Para atingir 50 mm de folga nos dois sentidos, um pino Ø19 centrado precisa de ao menos 119 mm livres em hF/2.")
                if not especial and (fundo_livre is None or topo_livre is None):
                    st.caption("Confirme no detalhe as aberturas disponíveis e o espaço para soldar. Para verificar fundo e topo automaticamente, informe as cotas do trapézio em Viga e laje.")
            else:
                emh = 0
            st.caption("Soldagem através da fôrma. A qualificação do procedimento para a obra consta em L.4.1.")
            pendencia_pino, exigencia_pino = verificar_pino(marca, fu, p.tf if p else None)
            if pendencia_pino:
                verificacoes_externas.append(pendencia_pino)
                materiais["orientacoes"].append(pendencia_pino)
                st.warning(pendencia_pino)
            if exigencia_pino:
                exigencias_materiais.append(exigencia_pino)
            if marca == "HARD":
                materiais["boletim_hard"] = BOLETIM_HARD
                st.caption("O catálogo HARD indica fu de 450 MPa. Confirme no certificado do lote o valor "
                           "especificado para o projeto e registre a fonte em Conectores, costura e ligações.",
                           help="fu é a resistência à ruptura do pino. A ABNT NBR 8800, A.5.2, indica 420 MPa "
                                "para a especificação ali descrita. Verifique a aplicabilidade dos 450 MPa "
                                "da ficha do produto antes de adotar essa resistência no cálculo de L.4.2.1.")
                if exigencia_pino and exigencia_pino[0] == "solda_hard":
                    aviso = (f"Mesa de {numero(p.tf)} mm. A HARD recomenda espessura superior a "
                             "7,62 mm para solda pelo deck com o pino de 3/4″, inclusive sobre a alma. "
                             "Confira a qualificação do procedimento para esta mesa antes de fechar o caso.")
                    materiais["orientacoes"].append(aviso)
                    st.warning(aviso)
                    st.markdown(f"[HARD • Boletim BT-10-50001, revisão 02, p. 3]({BOLETIM_HARD})")
        with b:
            st.subheader("Distribuição ao longo da viga")
            grupo = form.selectbox("Pinos por estação transversal",[1,2,3])
            recuperado = form.alternar_cota(PASSO_TRANSVERSAL, grupo > 1, *GRUPO)
            afast = campo(PASSO_TRANSVERSAL,80,1) if grupo > 1 else 0.0
            if recuperado:
                st.info(f"Espaçamento transversal recuperado para {grupo} pinos • {numero(afast)} mm. Confira a distribuição.")
            alinhamento = "Pino alinhado diretamente sobre a alma"
            if form.alternar_cota(alinhamento, grupo == 1, *GRUPO):
                st.info("Posição do pino único recuperada. Confira o alinhamento sobre a alma no detalhe de montagem.")
            sobre = grupo == 1 and form.checkbox(alinhamento,value=False)
            folgas_solda = None
            conferir_solda = False
            desvio_mesa = desvio_fundo = folga_min = None
            if paralelo:
                with st.expander("Posição dos pinos e folgas de soldagem"):
                    conferir_solda = form.checkbox("Calcular folgas laterais na mesa e no fundo",key="solda/calcular",
                        help="A folga é a distância livre do contorno do fuste extremo até a borda da mesa ou a parede da fôrma. Confira o procedimento de soldagem qualificado e a ABNT NBR 8800:2024, L.4.1 e L.4.4.")
                    if conferir_solda:
                        st.caption("Use os maiores desvios do centro do grupo em módulo. Para um pino, use o eixo do fuste. A folga de soldagem se aplica à mesa e ao fundo. Confira o encaixe em toda a altura.")
                        desvio_mesa = 0. if sobre else entrada(form,"Desvio do grupo em relação ao eixo da alma (mm)","solda/mesa")
                        desvio_fundo = entrada(form,"Desvio do grupo em relação ao centro do fundo (mm)","solda/fundo")
                        desvio_stud = desvio_fundo
                        folga_min = entrada(form,"Folga lateral mínima do procedimento (mm)","solda/folga")
                        if p and None not in (fundo_livre,desvio_mesa,desvio_fundo,folga_min):
                            folgas_solda = conferir_folgas(p.bf,fundo_livre,grupo,afast,desvio_mesa,desvio_fundo,folga_min)
                            st.caption(f"Folgas disponíveis · mesa {numero(folgas_solda[0][2])} mm e fundo {numero(folgas_solda[1][2])} mm. Valor negativo indica interferência.")
                    else:
                        st.caption("A comparação sem desvios supõe o grupo centrado. Para fechar o projeto, registre o detalhe que confirma a posição real e o espaço para a soldagem.")
                if topo_livre is None and not especial:
                    st.caption("Para conferir o topo da nervura no app, informe fundo e topo no modo de trapézio em Viga e laje. Em outro corte, confirme também os estreitamentos no detalhe de montagem.")
            fix_extra = False
            emenda = not paralelo and largura_mod % pitch != 0
            if paralelo:
                passo = campo("Espaçamento longitudinal (mm)",250,1)
                fix = None
            else:
                modulo = form.number_input("Uma estação a cada quantas nervuras?",1,20,1)
                passo = pitch*modulo
                st.write(f"Passo longitudinal da distribuição automática · **{passo} mm**.")
                if emenda:
                    n = round(largura_mod/pitch)
                    st.warning(f"Confira as emendas. {n} passos internos de {pitch} mm somam {n*pitch} mm, "
                               f"e a largura útil do painel é {largura_mod} mm. O app não presume o passo entre painéis. "
                               "Se a malha variar, informe as posições reais, inclusive depois de cada emenda.")
                fix_extra = form.checkbox("A fôrma tem fixações intermediárias adicionais")
                titulo_fix = "Maior intervalo real entre fixações da fôrma (mm)"
                fix = entrada(form,titulo_fix,titulo_fix,.01) if fix_extra else passo
                st.caption("Distância máxima entre fixações da fôrma · 450 mm. Se houver fixações extras, informe o maior intervalo entre fixações consecutivas, incluindo os pinos.")
            if recuperados_deck.intersection(form.valores):
                st.info(f"Dados recuperados para {deck}. Confira o corte, a espessura da chapa, as folgas e a distribuição dos pinos e fixações.")
            primeira = campo("Primeira estação a partir do apoio esquerdo (mm)",100,1)
            st.caption("O cálculo confere os intervalos e os recuos a partir das posições reais. Pinos exatamente no limite do trecho não entram na contagem.")
            with st.expander("Informar posições reais dos studs (opcional)",expanded=False):
                st.caption("Cole as posições em mm desde o apoio esquerdo, separadas por espaços ou ponto e vírgula. "
                           "Use o mesmo número de pinos por estação. Com uma lista simples, informe no corte a posição "
                           "que abrange a menor e a maior folga de toda a viga.")
                if not paralelo:
                    st.caption("Uma lista simples considera o mesmo deslocamento em módulo e sentido. "
                               "Se o lado ou a distância ao centro mudar, mesmo com módulos iguais, informe "
                               "posição e módulo do desvio em cada estação, por exemplo "
                               "152,5:0 457,5:10 762,5:4. A lista substitui a posição individual do stud. "
                               "Use a mesma abertura em hF/2 nas estações. Para interagir com o aço, vale o menor QRd. "
                               "Para costura e laço, vale o maior QRd nos dois sentidos. Ver L.4.2.1.3 e Figura L.13.")
                estacoes_texto = st.text_area("Posições das estações (mm)",value=estacoes_importadas,
                                              help=ajuda_campo("Posições das estações"),
                                              max_chars=60_000,key=f"estacoes_reais/{form.revisao}")
                erro_estacoes = ""
                desvios_estacoes = None
                try:
                    estacoes, desvios_estacoes = estacoes_com_desvios(estacoes_texto,vao)
                    if desvios_estacoes:
                        if paralelo:
                            raise ValueError("Use posição:desvio apenas em nervuras perpendiculares. Para as paralelas, "
                                             "informe só as posições e confira os desvios transversais na soldagem.")
                        if largura_mh_real is None:
                            raise ValueError("Para usar desvios por estação, informe as cotas do trapézio em Viga e laje "
                                             "ou a largura livre da nervura em hF/2 em Conectores.")
                        # Com abertura constante, o maior módulo de desvio produz simultaneamente
                        # as duas folgas extremas. O núcleo verifica as duas sem arredondamento.
                        desvio_stud = max(desvios_estacoes)
                        maior_folga, emh = folgas_pino(largura_mh_real,19,desvio_stud)
                        if emh < 0:
                            raise ValueError("O maior desvio da lista põe o fuste fora da abertura em hF/2. Confira as cotas.")
                        pos_stud = dict(w=largura_mh_real,eixo=desvio_stud,largura_conservadora=False)
                        x_crit = estacoes[desvios_estacoes.index(desvio_stud)]
                        st.info(f"Lista com desvios • maior desvio de {decimal_br(desvio_stud)} mm em "
                                f"x = {decimal_br(x_crit)} mm. Folgas extremas de {decimal_br(emh)} e "
                                f"{decimal_br(maior_folga)} mm. O corte e o cálculo usam este detalhe para toda a viga.")
                except ValueError as erro:
                    erro_estacoes = str(erro)
                    estacoes = ()
                    st.error(erro_estacoes)
            eixos_projeto = False
            if not paralelo and estacoes and fora_da_malha(estacoes, primeira, passo):
                eixos_projeto = form.checkbox("Usar coordenadas de projeto fora da malha nominal",
                    key="deck/eixos_projeto",
                    help="A malha nominal repete o passo a partir da primeira estação. As emendas dos painéis podem deslocar os eixos seguintes. "
                         "Use apenas coordenadas verificadas no desenho de montagem, uma por nervura ocupada. "
                         "Consulte a ficha de geometria do steel deck em Viga e laje e a ABNT NBR 8800:2024, L.2.6.2 e L.4.3.")
                if eixos_projeto:
                    st.info("A lista substitui o primeiro eixo e o passo automáticos. Confira o encaixe de cada estação na nervura do painel correspondente e use o detalhe mais desfavorável para o pino.")
            modulacao = ""
            if emenda or eixos_projeto:
                origem_malha = ("Coordenadas de projeto por painel" if eixos_projeto else
                                "Lista na malha nominal" if estacoes else "Distribuição automática uniforme")
                modulacao = (f"{origem_malha}. Passo interno de {pitch} mm e largura útil de {largura_mod} mm. "
                             "Conferir os eixos das estações em cada painel e nas emendas pelo desenho de montagem.")
            if desvios_estacoes and any(desvios_estacoes) and estacoes:
                nota = ("As posições x são os eixos dos pinos. O passo da fôrma é medido entre centros "
                        "de nervuras. Os desvios em módulo não informam de que lado fica cada pino. "
                        "Confira no desenho o sentido dos desvios, os centros das nervuras e as emendas.")
                st.info(nota)
                modulacao = (modulacao+" "+nota).strip()
            if len(estacoes) > 1:
                maior = max(b-a for a,b in zip(estacoes,estacoes[1:]))
                st.caption(f"Lista ativa · {len(estacoes)} estações. Maior intervalo entre estações de {numero(maior,1)} mm.")
                if not paralelo and not fix_extra:
                    fix = maior
            if not paralelo and fix is not None and fix > 450:
                st.warning(f"Fixações a cada {numero(fix,1)} mm excedem 450 mm. Reveja a distribuição ou detalhe fixações intermediárias.")
            with st.expander("Medidas para este arranjo"):
                max_long = espacamento_maximo(altura, paralelo)
                st.markdown(f"**Passo longitudinal dos pinos** · de 76 a {decimal_br(max_long,1)} mm. Confira a quantidade necessária em cada trecho.")
                ocupacao = (grupo-1)*afast + 19 + 2*(desvio_mesa or 0.)
                st.markdown(f"**Largura de mesa para os fustes** · pelo menos {numero(ocupacao)} mm "
                            "com a posição adotada. Acrescente as folgas do procedimento de soldagem.")
                if not sobre:
                    st.markdown("**Mesa superior** · espessura mínima de 7,6 mm para o fuste Ø19 fora do eixo da alma.")
                if marca == "HARD":
                    st.markdown(f"**Solda pelo deck** · a [HARD]({BOLETIM_HARD}) recomenda mesa com "
                                "mais de 7,62 mm para o pino de 3/4″. Consulte a página 3.")
                b_min = largura_minima_nervura(hf,paralelo,grupo,19)
                largura_inviavel = bf is None or bf < b_min
                if paralelo:
                    st.markdown(f"**Largura bF** · mínimo de {b_min} mm. Os fustes ocupam {numero((grupo-1)*afast+19,1)} mm no fundo da nervura.")
                    if fundo_livre is not None:
                        st.caption(f"Fundo livre de {decimal_br(fundo_livre,1)} mm. Confira a posição real da nervura e a folga para soldar.")
                        if origem_bf == MODOS_BF[2]:
                            limite_bf = (racional(fundo_livre)+racional(pitch))/2
                            if b_min >= limite_bf:
                                largura_inviavel = True
                                st.warning(f"O fundo e o passo limitam bF a menos de {decimal_br(float(limite_bf),1)} mm. "
                                           "Reduza a quantidade por estação ou reveja o corte e recalcule o passo longitudinal.")
                                st.caption("A abertura no topo precisa ser menor que o passo entre nervuras.",
                                           help=ajuda_campo("Largura da nervura bF"))
                if grupo>1 and bf is not None and bf < b_min:
                    st.warning(f"Com bF de {decimal_br(bf,1)} mm, o grupo exige pelo menos {b_min} mm. "
                               "Mudar apenas o afastamento transversal não resolve. Confira o corte da nervura "
                               "e recalcule a quantidade de pinos por estação.")
                if grupo>1 and p and not largura_inviavel and (not paralelo or fundo_livre is not None):
                    lo,hi = faixa_transversal(p.bf,fundo_livre,topo_livre,grupo,
                                               desvio_mesa=desvio_mesa,desvio_fundo=desvio_fundo,folga=folga_min,
                                               altura_laje=altura,paralelo=paralelo)
                    st.caption("Por critério conservador, o limite de L.4.3.3 aplica-se também ao afastamento transversal. "
                               "A faixa considera ainda as dimensões, os desvios e as folgas informados.")
                    if hi < lo:
                        st.warning(f"Não cabem {grupo} pinos na largura disponível. Para o mínimo de 76 mm entre eixos, reserve {19+76*(grupo-1)} mm para os fustes mais os desvios e as folgas de montagem.")
                    else:
                        st.markdown(f"**Entre eixos transversais** · de {decimal_br(lo,1)} a {decimal_br(hi,1)} mm.")
                        if afast > max_long:
                            st.warning(f"Reduza o espaçamento transversal de {decimal_br(afast)} mm para no máximo "
                                       f"{decimal_br(hi)} mm e confira a posição do grupo na mesa.")
                        if hi>80:
                            st.caption("Comece com 80 mm entre eixos e confira as folgas de montagem e soldagem.")
                st.caption("Limites de detalhamento da NBR 8800:2024, L.2.6, L.4.3 e L.4.4. Sugestões geométricas dependem do detalhe executivo.")
        costura = False
        dist_borda = None
        prova_borda = ""
        laco = dados_laco = faixa_dist = None
        erro_borda = ""
        if bordas:
            st.info("Viga de borda: meça do eixo do stud à borda livre (mínimo de 114 mm para Ø19), não do eixo da viga.")
            rotulo_borda = "Menor distância do eixo do stud à borda livre (mm)"
            if p:
                faixa_dist = faixa_borda(cotas_borda,p.bf,grupo,afast,sobre,
                                         desvio_mesa=desvio_mesa if conferir_solda else None,
                                         folga=(folga_min or 0.) if conferir_solda else 0.)
                if faixa_dist and faixa_dist[1] < 114:
                    ajuste = 114 - faixa_dist[1]
                    st.warning(f"A posição mais favorável permite até {numero(max(0,faixa_dist[1]))} mm até a borda. "
                               f"Faltam pelo menos {numero(ajuste)} mm. Reveja o balanço da laje ou a posição dos pinos.")
            if sobre:
                dist_borda = min(cotas_borda)
                st.number_input(rotulo_borda, value=float(dist_borda), format="%.2f", disabled=True,
                                key=f"borda_alinhada/{form.revisao}/{dist_borda}",help=ajuda_campo(rotulo_borda))
                st.caption("O pino está no eixo da alma. A distância vem da borda livre informada em Viga e laje.")
            else:
                dist_borda = entrada(form,rotulo_borda,"borda/dist")
                if faixa_dist:
                    piso,teto = faixa_dist
                    if teto < max(piso,0.):
                        erro_borda = "Borda • o grupo ultrapassa o espaço disponível. Confira a mesa, a solda e os eixos."
                    else:
                        faixa_txt = (f"{numero(teto)} mm" if abs(teto-piso)<1e-6
                                     else f"de {numero(max(piso,0.))} a {numero(teto)} mm")
                        st.caption("Distância compatível com as cotas e os desvios informados · "+faixa_txt+".")
                        if dist_borda is not None and not piso-1e-6 <= dist_borda <= teto+1e-6:
                            erro_borda = "Borda • distância incompatível com as cotas e a posição do pino extremo. Confira a medida no detalhe."
                            if 114 <= teto < 300:
                                erro_borda += " A posição exige armadura em laço."
                    if erro_borda:
                        st.warning(erro_borda)
            exibir_laco = completa and dist_borda is not None and 114 <= dist_borda < 300
            if form.alternar_entradas("laco", exibir_laco,
                    campos=("borda/area_laco", "borda/fy_laco", "borda/n_laco", "borda/diam_laco", "borda/aba_laco")):
                st.info("Dados do laço recuperados. Confira o número de studs, o aço e a posição das barras no detalhe atual.")
            if dist_borda is not None and dist_borda >= 114:
                if dist_borda < 300:
                    st.caption("Verifique armadura em laço, costura e ancoragem (L.1.3.7).")
                    if completa:
                        with st.expander("Armadura em laço de borda",expanded=False):
                            st.caption("Informe o laço crítico: área efetiva das pernas que resistem à força de tração de cálculo, número de studs envolvidos e posição vertical. Ancoragem é verificada no detalhe externo.")
                            area_laco = entrada(form,"Área resistente efetiva do laço (mm²)","borda/area_laco",.01)
                            fy_laco = classe_armadura(form,"fy da armadura em laço (MPa)",500,"borda/fy_laco")
                            n_laco = form.number_input("Studs abrangidos pelo laço",1,100,1,key="borda/n_laco")
                            diam_laco = entrada(form,"Diâmetro da barra do laço (mm)","borda/diam_laco",.01)
                            aba_laco = entrada(form,"Topo do stud até a face superior da barra do laço (mm)","borda/aba_laco",0)
                            if diam_laco is not None:
                                altura_min_laco = 25 + racional(diam_laco) + racional(hf)
                                teto_capa = racional(instalado) - altura_min_laco + 25
                                if teto_capa >= 25:
                                    st.caption(f"Para manter a barra na capa, use de 25 a {decimal_br(float(teto_capa))} mm abaixo do topo do pino. Confira o cobrimento e a ancoragem.")
                                else:
                                    st.caption("Para manter toda a barra na capa, confira uma altura instalada de pelo menos "
                                               f"{decimal_br(float(altura_min_laco))} mm e reveja também o cobrimento.")
                            laco = (n_laco,area_laco,fy_laco,aba_laco,instalado,diam_laco,hf)
                            dica_laco = st.empty()
                prova_borda = form.text_input(
                    ("Referência da verificação de costura, ancoragem e laço" if dist_borda < 300 else
                     "Referência da verificação de costura e ancoragem"), "", key="borda/prova",
                    help="Se ainda não verificou os detalhes, deixe em branco. O resultado ficará pendente.")
        exibir_costura = not bordas and not paralelo and all(v > 0 for v in larguras)
        opcao_costura = "Verificar a armadura de costura • viga interna com laje nos dois lados"
        form.alternar_cota(opcao_costura, exibir_costura)
        if exibir_costura:
            costura = form.checkbox(opcao_costura)
        if form.alternar_entradas("costura", costura, campos=("Área superior transversal por plano (mm²/m)",
                                  "fy da armadura (MPa)", "Massa específica do concreto (kg/m³)")):
            st.info("Dados de costura recuperados. Confira a área, o aço e a massa específica do concreto.")
        if costura:
            st.caption("Seção d-d da Figura L.2. Para todas as regiões positivas do caso e do lote, use a menor área superior transversal contínua e ancorada disponível dos dois lados. O cálculo considera apenas a altura da capa na área resistente, despreza a contribuição da chapa e as reduções favoráveis da demanda.")
            if altura>hf:
                st.caption(f"Mínimo por plano d-d · {numero(altura-hf,1)} mm²/m. A resistência ao fluxo longitudinal pode exigir área maior.")
            cs = st.columns(3)
            with cs[0]:
                at_metro = campo("Área superior transversal por plano (mm²/m)",75)
            with cs[1]:
                fys = classe_armadura(form,"fy da armadura (MPa)",600)
            with cs[2]:
                dens = campo("Massa específica do concreto (kg/m³)",2400,2000)
                if not 2000 <= dens <= 2800:
                    st.error("Para a costura, informe a massa específica entre 2.000 e 2.800 kg/m³.")
    with t3:
        a,b = st.columns(2)
        with a:
            st.subheader("ELU normal do Robot")
            unid = form.radio("Unidade dos momentos",["kN·m","kgf·m"],horizontal=True)
            conv = 1 if unid == "kN·m" else form.selectbox(FATOR_KGF,FATORES_KGF)/1000
            st.caption("Ao trocar a unidade ou o fator do kgf, os momentos preenchidos são convertidos. Os CSV continuam em kN·m.")
            st.caption("O equilíbrio considera a resolução de 0,01 kN·m nas leituras da viga biapoiada e "
                       "0,001 kN·m no tramo contínuo e na concretagem, independentemente da unidade exibida.")
            faltas = []
            # A opção por uma verificação externa não corrige uma entrada inválida.
            massa_invalida = costura and not 2000 <= dens <= 2800
            if massa_invalida:
                faltas.append("Costura d-d • informe a massa específica entre 2.000 e 2.800 kg/m³.")
            if erro_borda:
                faltas.append(erro_borda)
            # Mesmo se a malha não permitir calcular a costura, sinalize o aço importado.
            for detalhe, valor in (("Costura", fys if costura else None),
                                   ("Laço de borda", fy_laco if laco else None)):
                if valor is not None:
                    try:
                        validar_fy_armadura(valor)
                    except ValueError as erro:
                        faltas.append(f"{detalhe} • fy de {valor} MPa. {erro}")
            if conferir_solda and not folgas_solda:
                faltas.append("Soldagem • preencha os desvios, a largura no fundo e a folga do procedimento.")
            if paralelo and fundo_livre is None:
                faltas.append("Nervura paralela • informe a largura livre no fundo em Viga e laje.")
            if fix_extra and fix is None:
                faltas.append("Fôrma • informe o intervalo real entre as fixações em Conectores.")
            apoios = {}
            checks_internos, detalhes_internos, prova_interna = [], [], None
            reversao = ""
            prova_reversao = ""
            if fixa:
                st.caption("Use as abscissas desde o apoio esquerdo, o máximo positivo e os momentos nos dois apoios do mesmo tramo e combinação. Para outra combinação, verifique um novo caso. Não use os extremos globais da seleção.")
                msd = momento(form,"Momento positivo máximo de cálculo","final/positivo",unid,conv)
                vsd = entrada(form,"Cortante máximo de cálculo em módulo (kN)","final/vsd")
                ze = entrada(form,"Primeiro ponto de momento nulo (mm)","final/zero_e")
                xmax = entrada(form,"Posição do máximo positivo (mm)","final/xmax")
                zd = entrada(form,"Segundo ponto de momento nulo (mm)","final/zero_d")
                for lado in ("esquerdo","direito"):
                    with st.expander("Após a cura • apoio "+lado,expanded=True):
                        try:
                            apoios[lado] = apoio(form,p,nome,fy,lado,unid,conv,faltas=faltas)
                        except ValueError as erro:
                            faltas.append("Apoio "+lado+" — "+str(erro))
                orientar_apoios(form, apoios, vao, ze, xmax, zd, msd, unid, conv, faltas=faltas, vsd=vsd)
                checks_internos, detalhes_internos, prova_interna = intervalos_finais(
                    form,p,nome,fy,apoios,vao,ze,xmax,zd,msd,unid,conv,faltas)
            else:
                ze, zd = 0.0, vao
                msd = form.momento(f"Momento positivo máximo de cálculo ({unid})", "msd", unid, conv, padrao=120., minimo=0., casas=2)
                vsd = campo("Cortante máximo de cálculo em módulo (kN)",90)
                centro = form.checkbox("Momento máximo no meio do vão",value=True)
                posicao_maximo = "Distância do apoio esquerdo a M máximo (mm)"
                if form.alternar_cota(posicao_maximo, not centro, VAO):
                    st.info("Posição do momento máximo recuperada. Confira a abscissa no diagrama atual.")
                xmax = vao/2 if centro else campo(posicao_maximo,vao/2,1)
                with st.expander("Inversão de momento na operação", expanded=False):
                    reversao = form.selectbox("A envoltória tem momento negativo interno?",
                        ["Não conferido","Não","Sim, pendente","Sim, verificado à parte"],key="final/neg_interno/status")
                    retomados = [k for k, visivel in (
                        ("final/biap/zero_e", reversao.startswith("Sim")),
                        ("final/biap/zero_d", reversao.startswith("Sim")),
                        ("final/neg_interno/prova", reversao == "Sim, verificado à parte"))
                        if form.alternar_cota(k, visivel, VAO)]
                    if retomados:
                        st.info("Rascunho da inversão recuperado para este vão. Confira os zeros e a referência do caso atual.")
                    if reversao.startswith("Sim"):
                        st.caption("A largura da laje mantém L/8 do vão. Para contar os studs e avaliar a interação, informe os zeros da região positiva do caso principal.")
                        ze = entrada(form,"Zero esquerdo da região positiva (mm)","final/biap/zero_e")
                        zd = entrada(form,"Zero direito da região positiva (mm)","final/biap/zero_d")
                    if reversao == "Sim, verificado à parte":
                        prova_reversao = form.text_input("Referência da verificação em momento negativo • ELU", "",
                                                       key="final/neg_interno/prova",
                                                       placeholder="Documento, revisão e item do cálculo").strip()
            with st.expander("Combinações adicionais • flexão positiva, studs e cortante", expanded=False):
                if costura:
                    st.caption("A costura d-d também considera essas regiões positivas quando a distribuição dos pinos é uniforme até os apoios. Confira à parte as regiões negativas e os demais planos.")
                st.caption("Cole os dados em formato CSV (ponto e vírgula): uma linha por região positiva de cada combinação, sempre no mesmo tramo. Use coordenadas desde o apoio esquerdo e momentos de cálculo da seção mista. Inclua também combinações com picos menores e posições de momento nulo diferentes. Não use uma envoltória de máximos.")
                st.caption("Na sexta coluna (vsd_kN), informe o maior |VSd| do vão para cada combinação em kN. "
                           "Repita o valor nas linhas da mesma combinação. O CSV antigo abre para revisão. "
                           "Exemplo de linha com pico de 120 kN·m e cortante de 90 kN")
                st.code("C1;0;3250;6500;120;90",language=None)
                st.caption("Se houver momento concentrado na região, acrescente a coluna binario e preencha sim nas linhas afetadas. "
                           "Registre a demonstração do equilíbrio no fechamento.",help=ajuda_campo("Regiões positivas ELU"))
                st.download_button("Baixar cabeçalho CSV de interação ELU",MODELO_ELU,"interacao_elu.csv",
                                   "text/csv",on_click="ignore")
                lote_elu = st.text_area("Regiões positivas ELU (opcional)",value=lote_importado,
                                        key=f"lote_elu/{form.revisao}/{vinculo}",max_chars=300_000,
                                        help=ajuda_campo("Regiões positivas ELU"),placeholder=MODELO_ELU.strip())
                lote_elu = normalizar_lote(lote_elu)
            st.caption("Use resultantes da seção composta. Em casca com offset, componha a flexão e o binário axial do aço e da laje em um único eixo de referência. O momento isolado da barra representa somente uma parcela.")
            crit = form.checkbox("Há cargas concentradas em seções intermediárias",key="final/concentradas" if fixa else None,
                help="Marque se houver força concentrada no caso principal ou no lote ELU. Uma simples leitura "
                     "do momento em uma contenção não indica uma força aplicada.")
            criticas = []
            leituras_principais = []
            coincide_pico = False
            erro_secoes = None
            mra = origem_mra = None
            qtd = 0
            recuperou_qtd = form.alternar_criticas(crit, fixa)
            if not crit:
                form.linhas_criticas(0, fixa)
            if crit:
                if erro_fy and p and p.bf==p.bi and p.tf==p.ti:
                    st.info("A resistência automática à FLA depende de um fy nominal válido para o perfil.")
                elif p and p.bf==p.bi and p.tf==p.ti and not alma_compacta(p, fy):
                    faltas.append("FLA • alma fora do domínio automático. Confira a esbeltez do perfil.")
                    st.warning("Alma fora do domínio compacto. A resistência automática não se aplica a esta seção.")
                elif p and p.bf==p.bi and p.tf==p.ti:
                    mra = limite_fla(p,nome,fy)
                    origem_mra = "Cálculo automático para alma compacta, menor entre Zx e 1,5 Wmín, multiplicado por fy/γa1."
                    titulo_mra = f"Ma,Rd do perfil isolado para FLA ({unid})"
                    st.number_input(titulo_mra, value=mra/conv, format="%.3f", disabled=True,
                                    key=f"mra_auto/{form.revisao}/{mra}/{conv}/{unid}",help=ajuda_campo(titulo_mra))
                    st.caption(origem_mra)
                elif p:
                    teto = limite_fla(p,nome,fy) if not erro_fy else None
                    if teto is not None:
                        st.caption(f"Mesas desiguais. Informe a resistência calculada no projeto. Limite superior da seção de {numero(teto/conv,3)} {unid}.")
                    mra = momento(form,"Ma,Rd do aço para FLA","final/mra",unid,conv,.001)
                    origem_mra = form.text_input("Referência de Ma,Rd para FLA","",key="final/ref_mra",help=ajuda_campo("Ma,Rd")).strip()
                    if mra is None or not origem_mra:
                        faltas.append("Seções críticas • informe Ma,Rd para FLA e a referência do cálculo.")
                    if mra is not None and teto is not None and mra>teto+1e-6:
                        faltas.append("Seções críticas • Ma,Rd supera o limite da seção. Confira o perfil e as unidades.")
                        mra = None
                if fixa:
                    qtd = form.number_input("Seções com cargas concentradas na região positiva do caso principal",
                        0,30,1,key="final/ncrit", help="Inclua a carga no pico. Para cargas somente no lote, "
                        "informe zero e preencha o CSV de seções do lote. A Tabela L.1 exige carga uniforme "
                        "em todo o tramo na combinação principal (ABNT NBR 8800, L.2.5.5 e L.2.5.7).")
                else:
                    qtd = form.number_input("Número de seções críticas adicionais",0,30,1)
                recuperadas = form.linhas_criticas(qtd, fixa)
                if recuperadas or recuperou_qtd:
                    st.info("Seções críticas do caso principal recuperadas. Confira a quantidade, as posições e os momentos da combinação atual.")
                if fixa:
                    for j in range(qtd):
                        pos = entrada(form,f"Carga {j+1} • x desde o apoio esquerdo (mm)",f"final/crit/{j}/x")
                        m = momento(form,f"Carga {j+1} • momento da mesma combinação",f"final/crit/{j}/m",unid,conv)
                        if pos is None or m is None:
                            faltas.append(f"Carga {j+1} • falta posição ou momento na região positiva.")
                        else:
                            criticas.append((pos,m))
                else:
                    for j in range(qtd):
                        x = campo(f"Seção {j+1} • x desde o apoio esquerdo (mm)",vao/4,0.01)
                        m = form.momento(f"Seção {j+1} • momento da mesma combinação ({unid})", f"mcrit{j}", unid, conv, padrao=80., minimo=0., casas=2)
                        criticas.append((x,m))
                erros_leitura = []
                criticas, coincide_pico = separar_secoes(criticas, xmax, msd, pendencias=erros_leitura)
                if erros_leitura:
                    erro_secoes = True
                    for mensagem in dict.fromkeys(erros_leitura):
                        faltas.append("Seções críticas • "+mensagem)
                        st.error(mensagem)
                    st.caption("Diagnóstico parcial. Confira as posições repetidas e os momentos. "
                               "As demais seções continuam em verificação.")
                if coincide_pico:
                    st.caption("A carga coincide com o máximo positivo. A contagem de pinos até o pico já cobre essa seção.")
                leituras_principais = criticas.copy()
                if mra is None:
                    criticas = []
                st.caption("Inclua as cargas concentradas dos dois lados da região positiva, inclusive no pico. "
                           "Se houver cargas somente no lote, informe zero seções no caso principal e preencha o CSV do lote."
                           if fixa else "Inclua as seções de carga concentrada da região positiva em ambos os lados. "
                           "Se a força estiver no pico, informe sua posição e momento. Se houver cargas apenas no lote, "
                           "use zero seções adicionais, preencha o CSV do lote e confirme a ausência no caso principal.")
            # A declaração não depende de completar M, do cálculo de Ma,Rd ou de restarem
            # seções adicionais depois de separar a força que coincide com o pico.
            cargas_principais = qtd > 0
            conflito_cargas = conflito_cargas_l1(apoios, cargas_principais)
            if conflito_cargas:
                st.error(conflito_cargas)
            apenas_lote = crit and not cargas_principais
            lote_criticas = ""
            chave_secoes, texto_secoes, guardado = form.alternar_secoes_lote(crit, lote_elu, criticas_importadas)
            if guardado:
                st.warning("O CSV de seções críticas do lote anterior ficou fora do cálculo e do JSON. "
                           "Para recuperá-lo nesta sessão, use o mesmo vínculo e lote ELU e marque as cargas concentradas.")
            if chave_secoes:
                if texto_secoes and not st.session_state.get("conferir_json"):
                    st.info("CSV de seções críticas do lote recuperado. Confira as combinações, as posições e os momentos.")
                titulo_lote = "Seções críticas no lote ELU" + ("" if apenas_lote else " (opcional)")
                with st.expander(titulo_lote,expanded=apenas_lote or bool(texto_secoes)):
                    st.caption("Uma linha por seção com carga concentrada. Use a combinação e a coordenada de pico da tabela anterior. Informe o momento na própria seção na mesma combinação, em kN·m.")
                    st.download_button("Baixar cabeçalho CSV das seções críticas",MODELO_CRITICAS,
                                       "secoes_criticas_elu.csv","text/csv",on_click="ignore")
                    lote_criticas = st.text_area("Seções críticas do lote",value=texto_secoes,max_chars=300_000,
                                                help=ajuda_campo("Seções críticas do lote"),key=chave_secoes,placeholder=MODELO_CRITICAS.strip())
                    lote_criticas = normalizar_lote(lote_criticas)
                    st.session_state[f"entradas/{form.revisao}"]["ultima_edicao_secoes"] = lote_criticas
            if apenas_lote and not lote_criticas:
                faltas.append("Studs • com zero seções no caso principal, informe as regiões e as seções "
                              "críticas do lote ELU. Se não houver cargas concentradas, desmarque a opção (L.4.3.1).")
            escopo_confirmado = None
            if completa and (not crit or apenas_lote):
                # A confirmação sobre o caso principal não abrange as seções declaradas no lote.
                base_escopo = {"versao":VERSAO, "viga":obra, "vinculo":vinculo, "vao":vao,
                               "perfil":[nome, asdict(p) if p else None], "faixas":faixas,
                               "diagrama":[msd, vsd, ze, xmax, zd, reversao],
                               "apoios":{k:v.get("msd") for k,v in apoios.items()}, "lote":lote_elu}
                if apenas_lote:
                    base_escopo["secoes_apenas_lote"] = lote_criticas
                escopo = assinatura(base_escopo)
                rotulo = ("Confirmei que não há seções críticas por cargas concentradas no caso principal" if apenas_lote else
                          "Confirmei que não há seções críticas adicionais nas combinações verificadas")
                if form.confirmar_escopo(rotulo, "final/sem_secoes_criticas", escopo, escopo_importado):
                    escopo_confirmado = escopo
                else:
                    faltas.append("Studs • confira as seções críticas do caso e do lote atuais em Esforços e fases (L.4.3.1).")
        with b:
            st.subheader("Construção e serviço")
            tipo = form.selectbox("Condição construtiva",["Esforços relevantes no aço antes da cura","Escorada conforme L.1.1.2 g"])
            escorada = tipo.startswith("Escorada")
            st.caption("Para adotar a condição escorada da norma, o aço deve ficar praticamente sem solicitação até a retirada das escoras, após o concreto atingir 75% de fck. Considere os apoios provisórios reais na análise da concretagem.")
            st.subheader("Concretagem • perfil de aço isolado")
            checar_obra = fixa or form.checkbox("Conferir esforços da fase de concretagem com resistências do perfil isolado",value=True)
            checks_obra, detalhes_fases = [], []
            # Ao reabrir, não transportar resistências, contenções ou leituras de outro trecho.
            if form.alternar_entradas("obra", checar_obra,
                    campos=("obra/positivo/n", "obra/negativo/n", "obra/vsd"),
                    selecionar=lambda base: base.startswith("obra/") and base.endswith("/msd/")):
                st.info("Esforços de concretagem recuperados. Confira os trechos e os valores para o modelo atual. "
                        "Informe novamente as condições de estabilidade e as verificações complementares.")
            if checar_obra:
                checks_obra, detalhes_fases, faltas_obra = concretagem(form,p,nome,fy,unid,conv,
                    confirmar_binario=confirmar_excecao if completa else None, recuperar_trechos=form.trechos_obra)
                faltas.extend(faltas_obra)
            else:
                faltas.append("Concretagem • falta verificar o perfil isolado.")
            escopo_tensoes = ("O app verifica as tensões na seção informada. O máximo de tensão pode ocorrer fora do pico de "
                              "momento total, pois a rigidez muda entre fases. Confira a envoltória de tensões das duas mesas "
                              "ao longo da viga. Em Modelo e combinações, identifique a seção, a combinação rara e a memória dessa conferência.")
            st.write("Para tensões em ELS, informe os momentos de uma seção ou cole os diagramas por combinação rara.")
            serv = form.checkbox("Inserir momentos de serviço por fase",key="final/servico" if fixa else None)
            tensoes_importadas = form.alternar_csv_tensoes(serv, tensoes_importadas)
            if serv and tensoes_importadas and not st.session_state.get("conferir_json") and (
                    f"tensoes_els/{form.revisao}/{vinculo}" not in st.session_state):
                st.info("CSV de tensões recuperado. Confira a região positiva e as combinações para o modelo atual.")
            csv_tensoes = ""
            combinacoes_els = None
            momentos = []
            if serv:
                with st.expander("Calcular a envoltória de tensões por combinação (opcional)",expanded=bool(tensoes_importadas)):
                    st.caption("O CSV substitui os três campos de uma seção. Para cada combinação, informe "
                               "x desde o apoio esquerdo em mm e três parcelas de momento em kN·m, positivas ou nulas. "
                               "Use a região positiva inteira do caso, com zeros nos dois limites e interação completa.")
                    st.caption("Divida em trechos de carga uniforme ou nula. Encerre um trecho em cada força pontual, "
                               "apoio provisório ou mudança de carga de qualquer fase. Informe início, meio e fim do "
                               "primeiro trecho. Nos seguintes, acrescente meio e fim. Exemplo para 4 m com força em 3 m")
                    st.code(MODELO_ENV+"R1;0;0;0;0\nR1;1500;17,8125;0;15\nR1;3000;14,25;0;30\n"
                            "R1;3500;8,3125;0;15\nR1;4000;0;0;0",language=None)
                    st.download_button("Baixar cabeçalho CSV de tensões",MODELO_ENV,"tensoes_els.csv",
                                       "text/csv",on_click="ignore")
                    csv_tensoes = normalizar_lote(st.text_area("Envoltória de tensões positivas (CSV)",
                        value=tensoes_importadas,key=f"tensoes_els/{form.revisao}/{vinculo}",max_chars=300_000,
                        help=AJUDA_ENV,placeholder=MODELO_ENV.strip()))
                if csv_tensoes:
                    escopo_tensoes = ESCOPO_ENV
                    try:
                        combinacoes_els = ler_tensoes(csv_tensoes,ze,zd)
                    except ValueError as erro:
                        faltas.append("Tensões ELS • "+str(erro))
                        st.error(faltas[-1])
                    else:
                        st.write(f"**CSV de tensões ativo** · {len(combinacoes_els)} combinação(ões). "
                                 "Apague o CSV para retornar à entrada por seção.")
                st.caption(escopo_tensoes,help=AJUDA_ENV if csv_tensoes else ajuda_campo("Inserir momentos de serviço"))
            elif tensoes_importadas and st.session_state.get("conferir_json"):
                raise ImportacaoInvalida("O CSV de tensões exige a opção de momentos de serviço.")
            if form.alternar_entradas(f"secao/{vinculo}", serv and not csv_tensoes,
                    selecionar=lambda base: base in FASES_ELS or base.startswith("final/servico/")):
                st.info("Momentos de serviço recuperados. Confira a seção, as fases e a combinação rara para o modelo atual.")
            if serv and not csv_tensoes:
                st.caption("Momentos positivos de serviço, na mesma seção da região positiva.")
                for tag in FASES_ELS:
                    if fixa:
                        valor = momento(form,tag,"final/servico/"+tag,unid,conv)
                        if valor is None:
                            faltas.append(f"ELS • falta o momento de serviço: {tag}.")
                        momentos.append(valor)
                    else:
                        momentos.append(form.momento(f"{tag} ({unid})", tag, unid, conv, padrao=0., minimo=0., casas=2))
            # Exibir junto aos momentos, mas validar após ler os apoios e as cargas.
            painel_zeros = st.container() if completa and momentos and all(m==0 for m in momentos) else None
            els_apoios = {}
            if fixa and form.alternar_entradas("apoios", completa and serv, selecionar=lambda base: base.startswith("els/apoio/")):
                st.info("Momentos de serviço dos apoios recuperados. Confira os sinais e os incrementos da combinação rara.")
            if completa and fixa and serv:
                with st.expander("Tensões ELS nos apoios (opcional)",expanded=False):
                    st.caption("Informe momentos incrementais assinados da mesma combinação rara em cada apoio. Positivo traciona a mesa inferior. Neste cálculo o incremento pós-cura é negativo ou zero. Se o comportamento for outro, use análise externa.")
                    for lado in ("esquerdo","direito"):
                        if not apoios.get(lado,{}).get("msd"):
                            continue
                        ma = form.momento(f"ELS pré-cura no apoio {lado} ({unid})", f"els/apoio/{lado}/pre/", unid, conv)
                        mb = form.momento(f"ELS pós-cura no apoio {lado} ({unid})", f"els/apoio/{lado}/pos/", unid, conv, maximo=0.)
                        if ma is not None or mb is not None:
                            if ma is None or mb is None:
                                faltas.append("ELS • informe os dois incrementos de momento no apoio "+lado+".")
                            else:
                                els_apoios[lado]=(ma,mb)
            st.subheader("Flecha de serviço (ELS)")
            memoria_els = preparar_flecha(form)
            flecha = form.checkbox("Conferir flecha (ELS)",key="Conferir flecha relativa obtida no Robot")
            momentos_flecha = []
            carga_anterior = (0., 0.)
            modo_diagramas = False
            base_diagramas = None
            criterio_flecha = None
            if flecha:
                parcela_flecha = form.radio("Parcela de flecha a verificar", ["Total","Incremental"],
                    horizontal=True, key="flecha/parcela",
                    inicial=memoria_els.get(vinculo, form.iniciais.get("flecha/parcela", "Total")),
                    help="Total considera todas as fases aplicáveis à combinação de serviço. Incremental "
                         "considera só a variação desde a etapa de referência, por exemplo após instalar "
                         "uma divisória. Consulte a ABNT NBR 8800:2024, B.2.4, B.3.3 e Figura B.1.")
                if parcela_flecha == "Incremental":
                    st.caption("Informe somente os incrementos a partir da etapa escolhida. Registre a etapa e "
                               "a combinação na referência de serviço. Inclua o efeito lento ainda por ocorrer "
                               "das cargas já atuantes, quando aplicável. Ver B.3.3 e Figura B.1.")
                else:
                    st.caption("Inclua a parcela que atuou no aço antes da cura e os incrementos após a cura, "
                               "inclusive o da desescora quando aplicável.")
                manual = "Informar flecha relativa do Robot"
                simples = "Calcular pelos momentos de serviço"
                avancado = "Calcular com diagramas por fase (CSV)"
                els = formulario_flecha(form, memoria_els, parcela_flecha)
                opcoes = [manual,avancado] if fixa else [simples,manual,avancado]
                anterior = st.session_state.get("ultimo_formulario", {})
                padrao = {}
                if ("método_flecha" not in els.iniciais and not st.session_state.get("conferir_json")
                        and "método_flecha" in anterior):
                    anterior_els = anterior["método_flecha"]
                    if anterior_els in opcoes:
                        padrao["inicial"] = anterior_els
                    else:
                        st.info("O cálculo por momentos no meio do vão só vale para a viga biapoiada. "
                                "Para o novo vínculo, informe a flecha relativa do modelo ou importe os diagramas por fase.")
                metodo = els.radio("Como verificar a flecha",opcoes,key="método_flecha", **padrao)
                st.caption("As entradas de cada método e parcela ficam separadas nesta sessão. "
                           "O JSON guarda somente a opção em uso. Exporte cada alternativa que deseja conservar.")
                modo_diagramas = metodo == avancado
                if modo_diagramas:
                    base_diagramas = f"origem_diagramas/{els.revisao}"
                    if not st.session_state.get("conferir_json"):
                        diagramas_importados = None
                    with st.expander("Diagramas de serviço por fase", expanded=True):
                        st.caption("Exporte os incrementos assinados da mesma combinação de serviço. Cada fase inserida cobre o vão completo entre os mesmos apoios finais, com M em kN·m e I efetivo em cm⁴ por trecho. Não some novamente os pesos anteriores à cura na fase pós-cura.")
                        st.caption("Aço, curta e longa são parcelas incrementais (omita as ausentes). Para cargas distribuídas, compare a flecha com o dobro de trechos e refine até estabilizar o valor e a conclusão. Poucos pontos podem subestimar a flecha. Com mudança de apoios, use somente diagramas de incrementos compatíveis, incluindo a retirada das escoras. Caso contrário informe a flecha verificada externamente.")
                        st.caption("Na flecha total, divida os trechos nas mudanças de rigidez. Em flexão negativa, "
                                   "use I− com seis casas em cm⁴ e confira a continuidade da armadura do apoio até o "
                                   "zero de serviço. Para rigidez variável no mesmo trecho, informe a flecha do modelo.")
                        st.caption("O momento aplicado antes da cura atua no aço. Se o sinal do momento total "
                                   "divergir da soma de curta e longa duração, confira a história de carregamento "
                                   "e a fissuração da laje. Justifique a rigidez de cada faixa no fechamento. "
                                   "Se todos os momentos do CSV forem nulos, justifique também a ausência de cargas.")
                        st.download_button("Baixar cabeçalho do CSV", MODELO_CSV, "diagrama_els.csv","text/csv",
                                           key="diagrama_modelo",on_click="ignore")
                        csv_atual = selecionar_diagramas(base_diagramas, diagramas_importados, faltas)
                    delta = None
                elif metodo==simples:
                    st.caption("Viga biapoiada, com rigidez constante ao longo do vão em cada fase. Informe os momentos positivos no meio do vão da combinação de serviço da flecha. Separe por fase e origem da carga. Use zero nas parcelas ausentes.")
                    if parcela_flecha == "Incremental":
                        carga_anterior = efeito_residual(els, unid, conv)
                        st.write("**Cargas que passam a atuar após a etapa de referência**")
                    for fase in ("Pré-cura no aço","Pós-cura de curta duração","Pós-cura de longa duração"):
                        st.write(f"**{fase}**")
                        uniforme,central = st.columns(2)
                        with uniforme:
                            mq = els.momento(f"M de carga uniforme em todo o vão · {fase} ({unid})", "flecha_q_"+fase, unid, conv, padrao=0., minimo=0., casas=2)
                        with central:
                            mp = els.momento(f"M de carga concentrada no centro · {fase} ({unid})", "flecha_p_"+fase, unid, conv, padrao=0., minimo=0., casas=2)
                        momentos_flecha.append((mq,mp))
                    st.caption("Para cargas fora do centro, escoras intermediárias ativas ou outro diagrama de momentos, use a flecha relativa do Robot para a combinação e os apoios reais.")
                else:
                    titulo = "Flecha relativa compatível com a combinação (mm)"
                    delta = entrada(els, titulo, "final/flecha" if fixa else titulo)
                    if delta is None:
                        faltas.append("ELS • informar a flecha relativa do modelo por fases.")
                    st.caption("Informe o deslocamento relativo à corda dos apoios, incluindo os incrementos por fase.")
                criterio_flecha = limite_flecha(els, vao, numero)
                delta_lim = criterio_flecha["limite_mm"]
                guardar_flecha(form, memoria_els, els)
            alternar_csv(memoria_els, base_diagramas)
    entradas_area, conversao_area = None, None
    with t3, st.expander("Cargas por área → cargas lineares", expanded=False):
        st.caption("Para carga uniforme na laje transferida a esta viga. Usa meia distância à viga vizinha, limitada pela borda quando houver. Lado sem laje contribui com zero. Não usa a largura efetiva nem o limite L/8.")
        st.caption("Informe as parcelas já aplicáveis a cada fase, sem duplicar peso próprio. O sinal é preservado. A conversão não majora nem combina cargas e não altera os esforços do Robot.")
        try:
            preparar_cargas(cargas_importadas if cargas_importadas is not None else {},faixas)
        except ValueError as erro:
            raise ImportacaoInvalida("O JSON contém cargas por área inválidas.") from erro
        opcional = st.checkbox("Inserir cargas por área (kN/m²)",value=cargas_importadas is not None,
                               help=ajuda_campo("Inserir cargas por área"),key=f"cargas_area/ativa/{form.revisao}")
        esquerda, direita = [x/1000 for x in faixas]
        st.write(f"Faixa tributária: **{faixa_tributaria_br(esquerda,direita)}**.")
        # Rascunho da sessão por revisão. As parcelas ocultas não entram na exportação.
        memoria_area = st.session_state.setdefault(f"entradas/{form.revisao}", {})
        if not opcional:
            rascunho_area = {k: st.session_state.get(f"cargas_area/{form.revisao}/{k}") for k, _, _ in ACAO_AREA}
            if any(v is not None for v in rascunho_area.values()):
                memoria_area["cargas_por_area"] = rascunho_area
                st.info("Parcelas desativadas. Para recuperá-las nesta sessão, marque a opção novamente. "
                        "O JSON e a memória incluem somente as cargas ativas.")
        if opcional:
            recuperadas_area = memoria_area.pop("cargas_por_area", {})
            if recuperadas_area and cargas_importadas is None:
                st.info("Cargas por área recuperadas. Confira as fases e a faixa tributária atual antes de usar as cargas lineares.")
            if esquerda+direita == 0:
                st.warning("Sem faixa tributária de laje. Não use a conversão se a carga chega à viga por outro caminho.")
            entradas_area = {}
            colunas = st.columns(2)
            for i,(chave,fase,classe) in enumerate(ACAO_AREA):
                with colunas[i//2]:
                    valor = (cargas_importadas if cargas_importadas is not None else recuperadas_area).get(chave)
                    entradas_area[chave] = st.number_input(f"{fase} • {classe} (kN/m²)",
                        value=None if valor is None else float(valor),
                        help=ajuda_campo(f"{fase} • {classe} (kN/m²)"),min_value=-1e9,max_value=1e9,format="%.4f",key=f"cargas_area/{form.revisao}/{chave}")
            conversao_area = preparar_cargas(entradas_area,faixas)
            if conversao_area["linhas"]:
                st.dataframe([{"Fase":x["fase"],"Carregamento":x["classe"],
                               "Carga por área (kN/m²)":numero(x["area_kNm2"],4),
                               "Carga linear (kN/m)":numero(x["linear_kNm"],4)}
                              for x in conversao_area["linhas"]],hide_index=True,width="stretch")
    zeros_confirmados = None
    if painel_zeros is not None:
        escopo_zeros = assinatura({"versao":VERSAO, "caso":form.base_calculo(), "cargas_area":entradas_area,
                                   "lote":lote_elu, "criticas":lote_criticas, "estacoes":estacoes_texto.strip(),
                                   "csv_els":csv_atual.get("csv") if modo_diagramas else None})
        with painel_zeros:
            if form.confirmar_escopo("Confirmei que os momentos positivos raros são nulos nesta seção",
                                     "fechamento/els_zeros",escopo_zeros,zeros_importados):
                zeros_confirmados = escopo_zeros
            else:
                faltas.append("ELS • confirme a combinação rara se todas as parcelas são zero.")
    # O JSON moderno registra todos os campos ativos, incluindo as unidades originais.
    validar_importacao(form)
    st.session_state.setdefault("origem_caso", {})["envoltoria_tensoes_csv"] = csv_tensoes
    form.encerrar_momentos()
    if not (crit and lote_elu):
        for chave in ("secoes_criticas_lote_csv", "cobertura_secoes_criticas_lote"):
            st.session_state.get("origem_caso", {}).pop(chave, None)
    if not opcional:
        st.session_state.get("origem_caso", {}).pop("cargas_area_entradas", None)
    st.session_state["ultimo_formulario"] = form.valores.copy()

    registro_diagramas = None
    dados_diagramas = None
    resultado_diagramas = None
    campos_flecha = form.base_calculo()
    if csv_tensoes:
        campos_flecha["envoltoria_tensoes_csv"] = csv_tensoes
    if estacoes_texto.strip():
        campos_flecha["estacoes_reais_conferidas"] = estacoes_texto.strip()
    with t3:
        if modo_diagramas:
            painel_inercias = st.container()
            registro_diagramas, dados_diagramas, resultado_diagramas, fases_csv = confirmar_diagramas(
                base_diagramas, csv_atual, campos_flecha, vao, faltas)
            if dados_diagramas is None:
                verificacoes_externas.append("Operação • importe e confirme os diagramas de serviço atuais.")
            residuos = conferir_apoios_csv(fases_csv, parcela_flecha, vinculo == BIAP)
            if residuos:
                aviso = aviso_apoios_csv(residuos)
                st.warning(aviso)
                if resultado_diagramas is not None:
                    resultado_diagramas["momentos_residuais_apoios_kNm"] = residuos
                    if completa:
                        if not confirmar_excecao(
                                "binario_csv", "Conferi os binários aplicados nas extremidades da viga biapoiada no ELS",
                                "Confirme somente se os binários externos explicam os momentos acumulados "
                                "nos apoios após a mudança de vínculos. Identifique a memória no fechamento.",
                                [obra, campos_flecha, dados_diagramas, residuos]):
                            faltas.append("ELS • "+aviso)
                    else:
                        verificacoes_externas.append("ELS • "+aviso)
        st.session_state.setdefault("origem_caso", {})["diagramas_ativos_els"] = registro_diagramas
        candidatas = {}
        if flecha and not momentos_flecha and delta is not None:
            candidatas["operacao"] = ("Operação", delta)
        obra_flecha = next((q[1] for q in checks_obra if q[0]=="Construção • flecha relativa"),None)
        if obra_flecha is not None:
            candidatas["obra"] = ("Concretagem", obra_flecha)
        nova_confirmacao = False
        for fase,(rotulo,valor) in candidatas.items():
            hash_atual = assinatura_flecha(campos_flecha,fase)
            base_key = f"origem_flecha/{form.revisao}/{fase}"
            antiga = confirmacoes_importadas.get(fase)
            if confirmacao_valida(antiga,hash_atual):
                confirmacoes[fase] = antiga
                st.caption(f"{rotulo} • flecha informada confirmada: {antiga['referencia']}")
            else:
                with st.expander(f"{rotulo} • confirmar origem da flecha",expanded=False):
                    st.warning(f"{valor:.2f} mm aguardando confirmação para os dados atuais.".replace(".",","))
                    fonte = linha_unica(st.text_input("Modelo/revisão e combinação de serviço",
                        value=linha_unica(rascunhos_els.get(fase, "")),
                        key=base_key+"/"+hash_atual+"/texto",help=ajuda_campo("Modelo/revisão e combinação de serviço"),max_chars=240)).strip()
                    if st.button("Confirmar valor informado",key=base_key+"/"+hash_atual+"/botao",disabled=not fonte):
                        confirmacoes[fase] = {"assinatura":hash_atual,"referencia":fonte}
                        nova_confirmacao = True
        st.session_state["origem_caso"]["confirmacoes_els"] = confirmacoes
        if nova_confirmacao:
            st.rerun()
        # A pré-cura pode estar ausente em uma combinação rara e presente em outra.
        pre_els = [momentos]
        if combinacoes_els:
            pre_els = [[presente] for presente in sorted({any(m[0] for _,m in pontos)
                                                          for pontos in combinacoes_els.values()})]
        alertas_pre = list(dict.fromkeys(msg for pre in pre_els for msg in conferir_pre_cura(
            escorada, form.valores, pre, momentos_flecha, els_apoios, resultado_diagramas,
            cp_obra_kn_m=((entradas_area or {}).get("obra_cp") or 0.) * (esquerda+direita))))
        if alertas_pre:
            st.warning("**Revise a pré-cura** · L.1.1.2 g e L.2.3.2\n\n- "+"\n- ".join(alertas_pre))
            if completa:
                st.caption("Corrija os dados ou documente a conciliação das fases nos registros de fechamento.")
                obra_zerada = any(msg.startswith(OBRA_ZERADA) for msg in alertas_pre)
                if obra_zerada:
                    if not confirmar_excecao(
                            "pre_cura", "Conferi no modelo por que os esforços de construção e a parcela de pré-cura são nulos",
                            "Revise os esforços de montagem e de concretagem e as parcelas mantidas no aço. "
                            "Se os zeros forem intencionais, indique a justificativa em Conciliação da pré-cura. "
                            "Ver ABNT NBR 8800, L.1.1.2 g, L.1.2 e L.2.3.2.",
                            [obra, campos_flecha, entradas_area, dados_diagramas, alertas_pre]):
                        faltas.append("Pré-cura • informe os esforços de obra, revise a condição construtiva ou justifique os zeros.")
                elif any("pré-cura está zerada em " in msg for msg in alertas_pre) and not confirmar_excecao(
                        "pre_cura", "Conferi no modelo por que a parcela anterior à cura é nula no ELS indicado",
                        "Informe a parcela que permanece no aço. Se as cargas foram retiradas ou a referência é outra, "
                        "justifique o zero na conciliação. Ver NBR 8800, B.3, L.1.2 e L.2.3.2.",
                        [obra, campos_flecha, entradas_area, dados_diagramas, alertas_pre]):
                    faltas.append("Pré-cura • inclua as parcelas de serviço que permanecem no aço ou confirme a razão da omissão.")
            else:
                verificacoes_externas.append("Concretagem • confira a compatibilidade das fases e os incrementos da desescora.")
        if "obra" in candidatas and "obra" not in confirmacoes:
            checks_obra = [q for q in checks_obra if q[0]!="Construção • flecha relativa"]
            verificacoes_externas.append("Concretagem • confirme a origem da flecha para os dados atuais.")

    caso_json={"formato":FORMATO,"versão":VERSAO,"formulario":form.valores,**rastreio,
               "situacao":"PENDENTE",
               "confirmacoes_els":confirmacoes, "excecoes_conferidas":excecoes,
               "materiais":materiais,
               "diagramas_ativos_els":registro_diagramas,
               "criterio_flecha":criterio_flecha,
               "escopo_sem_secoes_criticas":escopo_confirmado,
               "escopo_zeros_els":zeros_confirmados,
               "envoltoria_tensoes_csv":csv_tensoes,
               "regioes_positivas_elu":lote_elu,
               "estacoes_informadas":estacoes_texto.strip(), "desvios_estacoes_mm":desvios_estacoes,
               "secoes_criticas_lote_csv":lote_criticas}
    if entradas_area is not None:
        caso_json["cargas_area_entradas"] = entradas_area
        caso_json["conversao_cargas_area"] = conversao_area
    arquivo_base=re.sub(r"[^\w.-]+","_",obra).strip("_.")[:70] or "viga_mista"

    def baixar_json(dados):
        caso_salvo, consulta = serializar_caso(dados)
        if caso_salvo is None:
            st.error("As entradas sozinhas excedem 8 MB. O arquivo de consulta preserva os dados. "
                     "Divida o lote para exportar casos que possam ser reabertos.")
        else:
            if consulta is not None:
                st.info("O JSON completo excede 8 MB. Para reabrir, use o arquivo do caso. "
                        "Ele preserva as entradas, os CSV e os registros de confirmação. "
                        "O aplicativo recalcula os resultados ao abrir.")
            st.download_button("Exportar caso em JSON",caso_salvo,
                               arquivo_base+".json","application/json",on_click="ignore")
        if consulta is not None:
            st.download_button("Baixar JSON completo apenas para consulta (sem reimportação)",consulta,
                               arquivo_base+"_consulta.json","application/json",on_click="ignore")
        return revisoes_json(caso_salvo, consulta)

    caso = Caso(p,vao,fy,fck,ec,hf,altura,*larguras,bf,paralelo,19,fu,instalado,comercial,cob,
                grupo,emh,passo,primeira,afast,sobre,fix,msd,vsd,xmax,escorada,ze,zd if fixa or reversao.startswith("Sim") else None,
                largura_por_vao=not fixa, exige_completa=completa, estacoes_reais=estacoes,
                fixacoes_adicionais=fix_extra, fundo_livre=fundo_livre, topo_livre=topo_livre,
                largura_mh_real=largura_mh_real, desvio_stud=desvio_stud,
                passo_nervuras=pitch, desvio_mesa=desvio_mesa, folga_solda=folga_min,
                eixos_projeto=eixos_projeto, paredes_retas=not especial,
                desvios_estacoes=desvios_estacoes if estacoes else None) if p is not None else None

    def verificacoes_principais(r):
        """Mesmos critérios por trecho com ou sem leitura do cortante."""
        checks = [q for q in r["checks"] if q[0]!="Grau mínimo de interação"]
        if folgas_solda:
            checks.extend(folgas_solda)
        checks.extend((f"Interação mínima • trecho {t['lado']} (caso principal)",t["minimo"],t["eta"],
                       "fração",REF_INTERACAO) for t in r["interacao_trechos"])
        return checks

    def resultado_parcial(motivo, avisar=st.info, falha_flexao=None):
        """As verificações já exibidas em Esforços e fases continuam válidas."""
        pendentes = list(dict.fromkeys([motivo, *faltas]))
        # A alma do perfil pode ser verificada antes de definir laje, fixações e fu do pino.
        corte, dados_parciais, eq_parcial = [], [], None
        regioes, secoes, lote_parcial, trechos_parciais = [], [], [], []
        if not erro_fy and p is not None:
            try:
                resistencia, corte = corte_parcial(p,fy,vsd)
                if None not in (msd,xmax,ze,zd) and 0 <= ze < xmax < zd <= vao:
                    eq_parcial = conferir_equilibrio(caso, apoios, leituras_principais,
                                                      internos=detalhes_internos, cargas_concentradas=cargas_principais)
                    corte.extend(corte_principal(eq_parcial, resistencia))
                    if eq_parcial["mensagem"]:
                        pendentes.append("Equilíbrio • "+eq_parcial["mensagem"])
                if lote_elu:
                    erros_regioes = []
                    regioes, valores, saltos = ler_lote(lote_elu,vao,pendencias=erros_regioes)
                    pendentes.extend("Interação em lote • "+msg for msg in erros_regioes)
                    secoes = []
                    if lote_criticas:
                        try:
                            erros_locais = []
                            secoes = leituras_lote(regioes, lote_criticas, pendencias=erros_locais)
                            pendentes.extend("Seções críticas do lote • "+msg for msg in erros_locais)
                        except ValueError as erro:
                            pendentes.append("Seções críticas do lote • "+str(erro))
                    dados_parciais, linhas, avisos = cortes_lote(regioes,valores,saltos,secoes,resistencia)
                    corte.extend(linhas)
                    pendentes.extend(avisos)
            except ValueError as erro:
                pendentes.append("Cortante após a cura • "+str(erro))
        if conflito_cargas and not eq_parcial:
            pendentes.append(conflito_cargas)
        # O aço isolado dos apoios independe do conector. Não estimar o
        # momento da seção mista com dados incompletos de pinos ou laje.
        negativos_parciais, aco_parcial, mistos_parciais = [], [], []
        if caso is not None and not erro_fy:
            limites = None not in (xmax,ze,zd) and 0<=ze<xmax<zd<=vao
            diagrama = msd is not None and limites
            secao = None
            dados_secao = (fu is not None and bf is not None and not falta_largura_mh
                           and emh is not None and emh>=0 and not erro_estacoes)
            if dados_secao and regioes:
                erros = []
                lote_parcial = verificar_lote(caso,regioes,pendencias=erros,incluir_sem_mrd=True)
                for t in lote_parcial:
                    nome_trecho = f"{t['combinacao']} ({t['lado']})"
                    if not t["atende"]:
                        mistos_parciais.append(("Interação mínima • "+nome_trecho,
                                               t["minimo"],t["eta"],"fração",REF_INTERACAO))
                    if t["mrd_kNm"] is not None and t["msd_kNm"] > t["mrd_kNm"]+1e-9:
                        mistos_parciais.append(("Momento positivo • "+nome_trecho,
                                               t["msd_kNm"],t["mrd_kNm"],"kN·m","L.2.3.1.1"))
                if secoes and mra:
                    for s in verificar_secoes_lote(caso,regioes,secoes,mra,pendencias=erros):
                        if s["requeridos"] > s["disponiveis"]:
                            mistos_parciais.append((f"Seção crítica • {s['combinacao']} · x = {decimal_br(s['secao_mm'])} mm",
                                                   s["requeridos"],s["disponiveis"],"un.","L.4.3.1"))
                pendentes.extend("Seção mista do lote • "+msg for msg in erros)
            if (dados_secao and limites and (msd is not None or completa)
                    and (vsd is None or msd is None)):
                try:
                    secao = verifica(caso,parcial_sem_vsd=True,interacao_sem_msd=True)
                except ValueError as erro:
                    pendentes.append("Seção mista • "+str(erro))
                    if isinstance(erro, InteracaoSemFlexao):
                        falha_flexao = erro
                else:
                    trechos_parciais = secao["interacao_trechos"]
                    mistos_parciais.extend(q for q in verificacoes_principais(secao) if q[0]!="Cortante vertical")
                    for x,m in criticas:
                        if not m or msd is None:
                            continue
                        try:
                            req,disp = secao_critica(caso,secao,x,m,mra)
                            mistos_parciais.append((f"Conectores até x = {decimal_br(x,0)} mm",req,disp,"un.","L.4.3.1"))
                        except ValueError as erro:
                            pendentes.append(str(erro))
                    if bordas and dist_borda is not None:
                        mistos_parciais.append(("Borda • distância do stud",6*caso.diametro,dist_borda,"mm","L.1.3.7"))
                        if laco and fy_laco in ARMADURAS:
                            _,linhas_laco = calcular_laco(secao["q_max"],*laco)
                            mistos_parciais.extend(linhas_laco)
                    if (costura and secao["malha"]["uniforme"] and (not lote_elu or lote_parcial)
                            and fys in ARMADURAS and not massa_invalida):
                        try:
                            linhas_costura,_ = envoltoria_costura(caso,secao,at_metro,fys,dens,lote_parcial)
                            mistos_parciais.extend(linhas_costura)
                        except ValueError as erro:
                            pendentes.append("Costura d-d • "+str(erro))
            if falha_flexao is not None:
                trechos_parciais = falha_flexao.dados["interacao_trechos"]
                for t in trechos_parciais:
                    mistos_parciais.append((f"Interação mínima • trecho {t['lado']} (caso principal)",
                                            t["minimo"],t["eta"],"fração",REF_INTERACAO))
            for lado, entrada_apoio in apoios.items():
                aco_apoio = entrada_apoio.get("aco") or {}
                mista = "mista" in entrada_apoio
                if mista and (secao is None or not diagrama):
                    mistos_parciais.extend(falhas_apoio_pendente(caso,secao,nome,lado,entrada_apoio))
                    continue
                if not (mista or aco_apoio or entrada_apoio.get("falha_local")):
                    continue
                if not diagrama and aco_apoio.get("metodo") not in (CONTINUA,EXTERNO,CRITICO):
                    if falha := falha_apoio_isolado(caso,nome,entrada_apoio):
                        negativos_parciais.append(falha)
                    continue
                try:
                    linhas, detalhe = resultados_apoio(caso,secao or {},nome,lado,entrada_apoio,apoios,unid,conv,
                        leituras=leituras_principais,cargas_concentradas=cargas_principais,internos=detalhes_internos)
                except ValueError as erro:
                    pendentes.append(str(erro))
                    falhas = falhas_apoio_pendente(caso,secao,nome,lado,entrada_apoio)
                    (mistos_parciais if mista else negativos_parciais).extend(falhas)
                else:
                    (mistos_parciais if mista else negativos_parciais).extend(linhas)
                    if detalhe:
                        if detalhe.get("limite_cb"):
                            pendentes.append(detalhe["origem_cb"])
                        aco_parcial.append(detalhe)
        status = situacao(checks_obra + checks_internos + corte + negativos_parciais + mistos_parciais,
                          pendentes, verificacoes_externas)
        with t4:
            avisar(motivo)
            for t in trechos_parciais + lote_parcial:
                if not t["atende"] and t.get("minimo_pinos_agrupados") is not None:
                    st.caption(f"{t.get('combinacao','Caso principal')} • trecho {t['lado']} · "
                               f"{t['n']} pinos disponíveis para {t['minimo_pinos_agrupados']} exigidos "
                               "em estações inteiras com o QRd atual.")
            if corte:
                st.caption("Cortante após a cura • verificação independente do pino e da laje. "
                           "Os limites por equilíbrio supõem trechos sem salto de momento, salvo binários declarados no lote. "
                           "As demais verificações da seção mista estão incompletas.")
            for fase, linhas in (("na construção", checks_obra), ("na estabilidade após a cura", checks_internos),
                                 ("no cortante após a cura", corte), ("nos apoios de aço isolado", negativos_parciais),
                                 ("na seção mista", mistos_parciais)):
                reprovacoes = [f"{nome} · {numero(s)} / {numero(d)} {un}"
                               for nome,s,d,un,_ in linhas if not atende_criterio(s,d,un)]
                if reprovacoes:
                    st.error(f"REPROVADO {fase}. " + " • ".join(reprovacoes))
            baixar_json({**caso_json, "situacao":status, "pendente":pendentes,
                         "verificacoes_externas_pendentes":verificacoes_externas,
                         "construção":checks_obra if checar_obra else None,
                         "estabilidade_interna":checks_internos, "cortante_final_parcial":corte,
                         "equilibrio_elu":eq_parcial, "cortantes_lote":dados_parciais, "escopo_lote":ESCOPO if lote_elu else None,
                         "apoios_aco_parciais":negativos_parciais,
                         "flexao_mista_parcial":mistos_parciais,
                         "interacao_parcial_por_trecho":trechos_parciais, "interacao_lote_parcial":lote_parcial,
                         "resistências_por_trecho":detalhes_fases + detalhes_internos + aco_parcial})

    if erro_fy:
        resultado_parcial(erro_fy, st.error)
        return
    if bf is None:
        resultado_parcial("Informe a largura bF da seção especial na guia Viga e laje." if especial else
                          "Preencha as larguras livres no fundo e no topo da nervura na guia Viga e laje.")
        return
    if falta_largura_mh or emh is None:
        resultado_parcial("Confira a largura na meia altura e a folga do pino na guia Conectores.", st.warning)
        return
    if p is None:
        resultado_parcial(erro_perfil or "Confira as dimensões do perfil na guia Viga e laje para gerar o desenho e os resultados.")
        return
    largura_definida = not fixa or (ze is not None and zd is not None and 0 <= ze < zd <= vao)
    corte = desenhar_secao(caso,largura_definida,tuple(contorno_laje))
    nervura = desenhar_nervura(caso,pitch,pos_stud.get("w"),pos_stud.get("eixo"))
    with t1:
        st.image(corte,caption="Seção mista no eixo da estação de pinos. A linha azul indica a parcela da laje que colabora na flexão dentro do recorte.",width="stretch")
    with t2:
        st.image(nervura,caption="Corte perpendicular às nervuras no pino. Inclinação da chapa e posição lateral esquemáticas.",width="stretch")
    if (fixa or reversao.startswith("Sim")) and any(v is None for v in (ze,zd,xmax,msd,vsd)):
        resultado_parcial("Fase final pendente. Informe M positivo, cortante e as três posições do diagrama. Os resultados já disponíveis da concretagem aparecem na guia Esforços e fases.")
        return
    with t4:
        if fu is None:
            resultado_parcial("Informe a resistência do pino CISER no campo do certificado para calcular.")
            return
        try:
            if erro_estacoes:
                raise ValueError("Corrija as posições reais dos studs antes de gerar os resultados.")
            if (fixa or reversao.startswith("Sim")) and not (0 <= ze < xmax < zd <= vao):
                raise ValueError("A sequência deve ser 0 ≤ primeiro zero < M máximo < segundo zero ≤ vão.")
            if fixa:
                for lado, distancia in (("esquerdo",ze),("direito",vao-zd)):
                    carga = apoios.get(lado,{}).get("msd")
                    if carga is not None and ((carga>0) != (distancia>0)):
                        raise ValueError("Confira o momento e o ponto de momento nulo do apoio "+lado+".")
            if emh<0:
                raise ValueError("O fuste intercepta a parede da nervura a meia altura. Confira a largura e o deslocamento do stud.")
            r = verifica(caso)
            if len(r["posicoes"]) == 1 and not paralelo and not fix_extra:
                faltas.append("Fôrma • uma única estação não define o intervalo entre fixações. Confira o detalhe.")
            if r["folgas_nervura"]:
                with t2:
                    for face, folga in r["folgas_nervura"].items():
                        # A folga já foi calculada com a cota da face correta,
                        # inclusive a meia altura deduzida do fundo e do topo.
                        maximo = folga + r["desvio_nervura"]
                        local = "na meia altura" if face == "meia altura" else "no "+face
                        if folga < -1e-9:
                            largura_minima = caso.largura_fustes+2*r["desvio_nervura"]
                            ajuste = (f"Limite o desvio a {decimal_br(maximo)} mm ou use" if maximo >= 0 else "Use")
                            st.error(f"O fuste interfere {decimal_br(-folga)} mm {local} da nervura. {ajuste} abertura mínima de {decimal_br(largura_minima)} mm para o desvio informado, antes das folgas de montagem.")
                        else:
                            st.caption(f"Folga geométrica {local} de {decimal_br(folga)} mm. Desvio limite de {decimal_br(maximo)} mm antes das folgas de montagem.")
            if completa:
                if crit and not (criticas or coincide_pico or apenas_lote):
                    faltas.append("Studs • informe as seções críticas ou confirme as que coincidem com o pico e registre a verificação do lote.")
                if r["eta"]<1:
                    st.warning("Interação completa não atingida no caso principal. A resistência e a rigidez exibidas abaixo são as do arranjo parcial informado, apenas para diagnóstico.")
            else:
                verificacoes_externas.append("Modo Estudo • resultados não constituem fechamento de projeto.")
            checks = verificacoes_principais(r)
            lote = []
            regioes_lote = []
            locais_lote = []
            lote_valido = True
            cortes, c_valores, c_binarios = [], {}, set()
            if lote_elu:
                try:
                    erros_regioes = []
                    regioes_lote, c_valores, c_binarios = ler_lote(lote_elu,vao,pendencias=erros_regioes)
                    lote = verificar_lote(caso, regioes_lote, pendencias=erros_regioes, incluir_sem_mrd=True)
                    if erros_regioes:
                        lote_valido = False
                        faltas.extend("Interação em lote • "+msg for msg in erros_regioes)
                except ValueError as erro:
                    lote_valido = False
                    faltas.append("Interação em lote • "+str(erro))
            crit_interacao = None
            if lote:
                crit_interacao = max(lote,key=lambda t:(not t["atende"], t["minimo"]/t["eta"] if t["eta"] else float("inf")))
                crit_flexao = max((t for t in lote if t["mrd_kNm"] is not None),
                                  key=lambda t:t["msd_kNm"]/t["mrd_kNm"], default=None)
                checks.append((f"Interação mínima • {crit_interacao['combinacao']} ({crit_interacao['lado']})",
                               crit_interacao["minimo"],crit_interacao["eta"],"fração",REF_INTERACAO))
                if crit_flexao:
                    checks.append((f"Momento positivo • {crit_flexao['combinacao']}",crit_flexao["msd_kNm"],
                               crit_flexao["mrd_kNm"],"kN·m","L.2.3.1.1"))
            pontos_corte = []
            if regioes_lote and lote_criticas:
                erros_locais = []
                try:
                    pontos_corte = leituras_lote(regioes_lote, lote_criticas, pendencias=erros_locais)
                    if lote:
                        locais_lote = verificar_secoes_lote(caso, regioes_lote, pontos_corte, mra, pendencias=erros_locais)
                except ValueError as erro:
                    erros_locais.append(str(erro))
                if erros_locais:
                    lote_valido = False
                    faltas.extend("Seções críticas do lote • "+msg for msg in erros_locais)
                if locais_lote:
                    local = secao_lote_governante(locais_lote)
                    checks.append((f"Seção crítica • {local['combinacao']} · x = {decimal_br(local['secao_mm'])} mm",
                                   local["requeridos"],local["disponiveis"],"un.","L.4.3.1"))
            if regioes_lote:
                cortes, q_corte, avisos_corte = cortes_lote(regioes_lote,c_valores,c_binarios,pontos_corte,r["vrd"])
                checks.extend(q_corte)
                faltas.extend("Cortante do lote • "+msg for msg in avisos_corte)
                if c_binarios and not confirmar_excecao(
                        "binario_lote", "Conferi os saltos de momento nas regiões do lote com binário aplicado",
                        "Confira os dois lados de cada salto, suas coordenadas e o maior cortante da combinação. "
                        "Uma carga pontual de força não produz salto de momento. Consulte Engineering Statics, 8.5, e NBR 8800, 5.4.3 e L.3.",
                        [obra,asdict(caso),lote_elu,lote_criticas]):
                    faltas.append("Cortante do lote • confirme os binários e demonstre o equilíbrio das regiões indicadas.")
            confirm_locais = False
            caso_json.pop("cobertura_secoes_criticas_lote", None)
            if lote_valido and completa and lote and crit and lote_criticas:
                h_loc = assinatura({"origem":obra,"caso":asdict(caso),"lote":lote_elu,"secoes":lote_criticas,"mra":mra})
                confirm_locais = st.checkbox("Confirmei todas as seções críticas aplicáveis no lote",
                                              value=confirm_locais_importada==h_loc,help=ajuda_campo("Seções críticas do lote"),
                                              key=f"cobertura_locais/{form.revisao}/{h_loc}")
                caso_json["cobertura_secoes_criticas_lote"] = h_loc if confirm_locais else None
            hash_cobertura = assinatura({"caso":asdict(caso),"regioes":lote_elu,"origem":obra})
            cobertura = False
            if lote_valido:
                cobertura = st.checkbox("Confirmei no modelo que os dados acima cobrem todas as regiões positivas ELU aplicáveis",
                                        value=cobertura_importada==hash_cobertura,
                                        key=f"cobertura_elu/{form.revisao}/{hash_cobertura}",
                                        help=ajuda_campo("Confirmei no modelo que os dados"))
            else:
                st.warning("Corrija o CSV do lote ELU antes de confirmar a cobertura e o fechamento. "
                           "Os resultados parciais conservam as verificações das entradas válidas.")
            caso_json["cobertura_interacao_elu"] = hash_cobertura if cobertura else None
            if not cobertura:
                verificacoes_externas.append("Interação dos studs • checagem restrita às regiões e combinações informadas; cobertura do modelo não confirmada.")
            if bordas:
                if dist_borda is None:
                    verificacoes_externas.append("Borda • falta a distância do eixo do stud extremo à borda livre.")
                else:
                    checks.append(("Borda • distância do stud",6*caso.diametro,dist_borda,"mm","L.1.3.7"))
                    if laco and fy_laco in ARMADURAS:
                        dados_laco, checks_laco = calcular_laco(r["q_max"],*laco)
                        checks.extend(checks_laco)
                        dica_laco.markdown(f"**Tração de cálculo de {numero(dados_laco['TSd_kN'])} kN** · "
                                           f"adote ao menos **{numero(dados_laco['area_sugerida_mm2'])} mm²** de área efetiva para a tração. "
                                           f"O laço considera o maior QRd possível nos dois sentidos ({numero(r['q_max'])} kN por pino).")
                        if None in (area_laco,aba_laco,diam_laco):
                            faltas.append("Borda • complete a área efetiva, o diâmetro e a posição vertical do laço.")
                        if n_laco > r["n_total"]:
                            faltas.append("Borda • a quantidade de studs envolvidos pelo laço supera o total instalado.")
                    if dist_borda>=6*caso.diametro and not prova_borda.strip():
                        verificacoes_externas.append("Borda • falta a referência da verificação de costura e ancoragem"+
                                                      (" e da armadura em laço." if dist_borda<300 else "."))
            if not fixa:
                if reversao in ("Não conferido","Sim, pendente") or (reversao == "Sim, verificado à parte" and not prova_reversao.strip()):
                    verificacoes_externas.append("Operação • conferir momento negativo interno na envoltória.")
            malha = r["malha"]
            costura_externa = costura and not malha["uniforme"]
            dados_costura = None
            if not malha["uniforme"]:
                if malha["passo_variavel"]:
                    motivo = "Costura com passo variável." if costura else "Passo variável entre os pinos."
                elif malha["recuo_maior_que_passo"]:
                    motivo = "Recuo extremo maior que o passo."
                else:
                    motivo = "Uma única estação não define uma distribuição uniforme."
                recuos = (f"Recuos esquerdo e direito de {numero(malha['recuo_esq_mm'])} "
                          f"e {numero(malha['recuo_dir_mm'])} mm.")
                if malha["passo_max_mm"] is not None:
                    recuos += f" Maior passo de {numero(malha['passo_max_mm'])} mm."
                alerta_malha = (motivo+" "+recuos+" A hipótese de distribuição uniforme não se aplica. "
                                "Verifique a transferência local, os trechos sem pinos e a costura em memória externa.")
                if costura:
                    alerta_malha += " O app não calculou a seção d-d."
                st.warning(alerta_malha)
                with t2:
                    st.info(recuos+" Para o modelo uniforme, mantenha o passo constante e cada recuo até um passo. "
                            "Esse critério delimita o cálculo automático. Confira as posições no projeto.")
                if not completa:
                    verificacoes_externas.append("Pinos • verificar externamente a transferência local e a costura.")
            elif costura and lote_elu and not lote:
                st.warning("Costura d-d pendente. Corrija as regiões positivas do lote para calcular a envoltória.")
            elif costura and fys in ARMADURAS and not massa_invalida:
                try:
                    checks_costura, dados_costura = envoltoria_costura(caso,r,at_metro,fys,dens,lote)
                except ValueError as erro:
                    # Uma inconsistência local não apaga flexão, cortante ou verificações de outras fases.
                    faltas.append("Costura d-d • "+str(erro)+" Faixa de massa específica de 2.000 a 2.800 kg/m³.")
                else:
                    checks.extend(checks_costura)
            if checar_obra:
                checks.extend(checks_obra)
            resultados_els_apoios = []
            for lado, negativas in apoios.items():
                try:
                    verificacoes, detalhe = resultados_apoio(caso,r,nome,lado,negativas,apoios,unid,conv,
                        leituras=leituras_principais,cargas_concentradas=cargas_principais,internos=detalhes_internos)
                except ValueError as erro:
                    faltas.append(str(erro))
                    checks.extend(falhas_apoio_pendente(caso,r,nome,lado,negativas))
                else:
                    checks.extend(verificacoes)
                    if detalhe:
                        detalhes_fases.append(detalhe)
                        controle_cb = detalhe.get("controle_cb") or {}
                        if (controle_cb.get("fonte","").startswith("ordenadas do mesmo diagrama")
                                and controle_cb["cb_informado"] > controle_cb["cb_adotado"]+1e-9):
                            st.warning(f"Apoio {lado} • "+detalhe["origem_cb"])
                        if detalhe.get("limite_cb"):
                            faltas.append(detalhe["origem_cb"])
                            with t3:
                                st.warning(detalhe["origem_cb"])
                        if escopo := detalhe.get("escopo_misto"):
                            with t3:
                                st.info(escopo)
                            if not completa:
                                verificacoes_externas.append(escopo)
                        if lado in els_apoios:
                            try:
                                tensoes = tensoes_elasticas_apoio(caso,detalhe,*els_apoios[lado])
                            except ValueError as erro:
                                faltas.append(f"ELS apoio {lado} • {erro}")
                            else:
                                for l in ("inferior","superior"):
                                    checks.append((f"Tensão de serviço • mesa {l} • apoio {lado}",abs(tensoes[l]),fy,"MPa","L.1.2.3"))
                                if tensoes["armadura"] is not None:
                                    checks.append((f"Tensão de serviço • armadura • apoio {lado}",abs(tensoes["armadura"]),detalhe["fys"],"MPa","L.1.2.3"))
                                resultados_els_apoios.append(dict(lado=lado,pre=els_apoios[lado][0],pos=els_apoios[lado][1],**tensoes))
            checks.extend(checks_internos)
            verificadas = []
            trechos_criticos = []
            for x,m in criticas:
                # O equilíbrio registra o zero interno e o mantém nas secantes.
                if caso.nulo_esq < x < caso.fim_positivo and m == 0:
                    continue
                try:
                    requer, instalado_trecho = secao_critica(caso,r,x,m,mra)
                except ValueError as erro:
                    motivo = (f"o momento de {numero(m)} kN·m supera o pico de {numero(msd)} kN·m. Confira a combinação."
                              if m > msd else str(erro))
                    faltas.append(f"Seção crítica em x = {numero(x)} mm • {motivo}")
                    continue
                verificadas.append((x,m))
                trechos_criticos.append(trecho_critico("Caso principal", caso.nulo_esq, caso.x_max,
                                                       caso.fim_positivo, x, requer, instalado_trecho))
                checks.append((f"Conectores até x = {decimal_br(x,0)} mm",requer,instalado_trecho,"un.","L.4.3.1"))
            criticas = verificadas
            trechos_criticos.extend(trechos_lote(regioes_lote, locais_lote))
            cruzamentos = [t for t in trechos_criticos if t["cruza_pico"]]
        except ValueError as erro:
            resultado_parcial(str(erro), st.error, erro if isinstance(erro, InteracaoSemFlexao) else None)
            return
        equilibrio = conferir_equilibrio(caso, apoios, leituras_principais, internos=detalhes_internos,
                                         cargas_concentradas=cargas_principais)
        # Conservar os valores como diagnóstico, sem sinalizar atendimento de um intervalo inválido.
        zeros_lote = {(s["combinacao"], s["pico_mm"]) for s in pontos_corte if s["msd_kNm"] == 0}
        for trecho in lote:
            if (trecho["combinacao"], trecho["pico_mm"]) in zeros_lote:
                trecho["revisar_zeros"] = True
        if any(m == 0 for x, m in leituras_principais):
            for trecho in r["interacao_trechos"]:
                trecho["revisar_zeros"] = True
        if equilibrio["bloqueia"]:
            faltas[:] = [f for f in faltas if f != conflito_cargas and
                          not (f.startswith("Apoio ") and f in equilibrio["mensagem"])]
            faltas.append(equilibrio["mensagem"])
            # O mesmo erro de posição pode surgir em cada apoio e no equilíbrio global.
            faltas[:] = list(dict.fromkeys(faltas))
        elif equilibrio["exige_justificativa"]:
            st.warning("**Confira o equilíbrio do caso principal** · "+equilibrio["mensagem"])
            if not confirmar_excecao(
                    "binario", "Há momento externo aplicado que explica o salto no diagrama",
                    "Um binário concentrado altera o momento sem a área correspondente de cortante. "
                    "Uma força pontual isolada não justifica esse salto. Confira o sentido das forças, "
                    "as ordenadas dos dois lados do salto e a validade de 5.4.2.4 a. Veja Estática de vigas, "
                    "equilíbrio diferencial dM/dx = V, e ABNT NBR 8800, 5.4.3 e L.3.",
                    [obra, vinculo, equilibrio]):
                if equilibrio.get("aumentos_cortante"):
                    faltas.append("Equilíbrio • "+equilibrio["mensagem"])
                else:
                    faltas.append("Equilíbrio • confira os momentos e o maior cortante em módulo da mesma combinação. "
                                  "Só admita uma descontinuidade comprovada por momento aplicado.")
        minimo = corte_principal(equilibrio,r["vrd"],"binario" in excecoes)
        if minimo:
            checks.extend(minimo)
            st.caption(f"Cortante mínimo do caso principal • {numero(minimo[0][1],3)} kN pelo equilíbrio. "
                       f"O valor informado de {numero(vsd,3)} kN permanece na tabela. "
                       "Confira o pico de |VSd| e os momentos da mesma combinação no Robot.",
                       help=ajuda_campo("Cortante máximo"))
        if equilibrio["diagrama"]:
            diagrama = equilibrio["diagrama"]
            if diagrama.get("aviso_superior"):
                st.warning(diagrama["aviso_superior"])
            st.caption(f"Hipótese de carga uniforme no tramo • cortante máximo pelo diagrama de momentos "
                       f"{numero(diagrama['v_min_kN'],3)} kN. Confira o valor da mesma combinação no Robot.",
                       help=ajuda_campo("Cortante máximo"))
            if diagrama["secantes_parabola"]:
                st.caption("As secantes usam a parábola da Tabela L.1 nas posições informadas, "
                           "para evitar distorção pelo arredondamento dos zeros, do pico e das leituras.")
        detalhes_fases.extend(detalhes_internos)
        with t2:
            elevacao = desenhar_distribuicao(caso,r["posicoes"],r["ne"],r["nd"])
            st.image(elevacao,caption="Distribuição longitudinal das estações entre os apoios",width="stretch")
        criterio_largura_els = None
        if fixa and serv:
            criterio_largura_els = (f"Largura efetiva usada nas tensões positivas de serviço = {numero(r['b'],3)} mm. "
                                    f"O cálculo usa os zeros do ELU principal em {decimal_br(ze)} e {decimal_br(zd)} mm. "
                                    "Confira se a largura é aplicável à combinação de serviço. Se for diferente, "
                                    "refaça a verificação de serviço com a largura correspondente antes de concluir.")
            with t3:
                st.info(criterio_largura_els)
                st.caption("Confira a parcela colaborante da laje segundo L.2.2.2.",
                           help=ajuda_campo("Largura efetiva no ELS"))
        envoltoria_els = None
        if combinacoes_els:
            try:
                envoltoria_els = envoltoria_positiva(caso,r,combinacoes_els)
            except ValueError as erro:
                faltas.append("Tensões ELS • "+str(erro))
                st.warning(faltas[-1])
            else:
                st.write("**Tensões máximas em módulo na região positiva** · tração positiva e compressão negativa.")
                tabela_els = []
                for mesa, t in envoltoria_els["mesas"].items():
                    checks.append(("Tensão de serviço no aço • mesa "+mesa,abs(t["sigma_MPa"]),fy,"MPa","L.1.2.3 / L.2.3.2"))
                    tabela_els.append({"Mesa":mesa,"Combinação rara":t["combinacao"],"x (mm)":numero(t["x_mm"],3),
                                       "σ (MPa)":numero(t["sigma_MPa"],3),"fy (MPa)":decimal_br(fy)})
                st.dataframe(tabela_els,hide_index=True,width="stretch")
        elif momentos and all(m is not None for m in momentos) and r["eta"]==1:
            s_inf,s_sup = tensoes_elasticas_positivas(caso,r,momentos)
            checks.extend((f"Tensão de serviço no aço • mesa {l}",abs(s),fy,"MPa","L.1.2.3 / L.2.3.2")
                          for l,s in (("inferior",s_inf),("superior",s_sup)))
        elif momentos and all(m is not None for m in momentos) and not completa:
            st.info("Estudo com interação parcial • nas tensões positivas, o app verifica apenas a tração "
                    "na mesa inferior. Confira a mesa superior e as demais fibras em análise específica.")
            verificacoes_externas.append("ELS • em interação parcial, conferir à parte a tensão na mesa superior.")
            wa = p.inercia/p.yc
            tensao = 1e6*sum(m/w for m,w in zip(momentos,[wa,r["curta"].wef,r["longa"].wef]))
            checks.append(("Tração de serviço na mesa inferior",tensao,fy,"MPa","L.1.2.3 / L.2.3.2"))
        if modo_diagramas and (fases_csv or apoios):
            with painel_inercias:
                inercias_csv, alertas_csv, erros_csv = mostrar_inercias(
                    fases_csv or {}, caso, r, numero, apoios, parcela_flecha)
            if erros_csv:
                faltas.extend("ELS • "+erro for erro in erros_csv)
                resultado_diagramas = None
            elif resultado_diagramas is not None:
                resultado_diagramas.update(conferencia_inercias=inercias_csv, alertas_inercias=alertas_csv)
                if alertas_csv and not completa:
                    verificacoes_externas.append("ELS • confira a rigidez por fase usada no CSV.")
        memoria_flecha = None
        pendente_flecha = bool(momentos_flecha) and not any(q or pnt for q,pnt in momentos_flecha)
        if carga_anterior and any(carga_anterior):
            momentos_flecha = compor_incrementos(momentos_flecha, carga_anterior)
            pendente_flecha = False
        if criterio_flecha and criterio_flecha.get("pendente"):
            faltas.append("ELS • confirme o limite fixo de flecha para o vão atual.")
        elif carga_anterior is None:
            faltas.append("ELS • indique como tratar o efeito lento das cargas anteriores na flecha incremental.")
        elif pendente_flecha:
            faltas.append("ELS • falta informar os momentos para a flecha.")
            st.info("Preencha os momentos de serviço para concluir a verificação da flecha.")
        elif flecha and momentos_flecha:
            parcelas = flecha_por_momentos(vao,[p.inercia,r["curta"].ief,r["longa"].ief],momentos_flecha)
            delta = sum(parcelas)
            checks.append(("Flecha calculada por fases",delta,delta_lim,"mm","ELS / limite de projeto"))
            memoria_flecha = dict(momentos_kNm=momentos_flecha,parcelas_mm=parcelas,limite_mm=delta_lim)
            with t3:
                if any(carga_anterior):
                    i_curta, i_longa = r["curta"].ief, r["longa"].ief
                    imediata, final = flecha_por_momentos(vao,[i_curta,i_longa],[carga_anterior]*2)
                    memoria_flecha.update(carga_anterior_kNm=carga_anterior, efeito_residual_mm=final-imediata)
                    st.caption(f"Efeito lento adicional incluído · {numero(final,3)} − {numero(imediata,3)} "
                               f"= {numero(final-imediata,3)} mm.")
                flecha_txt, limite_txt = par(delta, delta_lim)
                resultado = "ATENDE" if atende_criterio(delta, delta_lim, "mm") else "NÃO ATENDE"
                st.write(f"**Flecha calculada = {flecha_txt} mm** · limite = {limite_txt} mm · **{resultado}**")
        elif resultado_diagramas is not None:
            delta = resultado_diagramas["flecha_mm"]
            x = resultado_diagramas["abscissa_mm"]
            checks.append(("Flecha por diagramas de serviço",delta,delta_lim,"mm","Integração M/EI"))
            with t3:
                st.write(f"Flecha relativa máxima = **{numero(delta)} mm** em x = {numero(x)} mm.")
        elif flecha and delta is not None:
            if "operacao" in confirmacoes:
                checks.append(("Flecha relativa informada",delta,delta_lim,"mm","Anexo B / projeto"))
            else:
                verificacoes_externas.append("Operação • confirme a origem da flecha para os dados atuais.")
        elif not flecha:
            verificacoes_externas.append("Operação • flecha não verificada.")
        if not serv:
            verificacoes_externas.append("Operação • tensões de serviço por fase não verificadas.")
        refer_fechamento = {}
        externos_confirmados = False
        if prova_interna and not completa:
            verificacoes_externas.append(prova_interna[1]+" • conferir em análise externa.")
        if completa:
            exigencias = [(k,t,d+" "+escopo_tensoes if k=="modelo" and serv else d)
                          for k,t,d in REFERENCIAS] + exigencias_materiais
            mistos = [t["escopo_misto"] for t in detalhes_fases if t.get("escopo_misto")]
            if mistos:
                exigencias.append(("estabilidade_mista","Estabilidade de Lb com mudança de sinal",
                                   "Indique a memória da verificação do trecho completo. "+" ".join(mistos)))
            if especial:
                exigencias.append(("corte_especial","Seção especial da nervura",
                    "Identifique o detalhe executivo que justifica bF, a abertura no topo, a posição do stud "
                    "e o encaixe em toda a altura, inclusive em hF/2. Consulte a ABNT NBR 8800:2024, "
                    "Anexo L, Figuras L.11 e L.13."))
            if criterio_largura_els:
                exigencias.append(("largura_els",f"Largura efetiva no ELS • confirmar {numero(r['b'],3)} mm",
                                   "Registre a combinação de serviço e o item do modelo que demonstra a "
                                   "aplicabilidade dessa largura. Se ela for inadequada, deixe o campo em branco."))
            if cruzamentos:
                exigencias.append(("fluxo_critico","Trechos de contagem • transferência longitudinal no pico",
                                   "Identifique o cálculo do fluxo longitudinal e o detalhamento dos conectores "
                                   "nas seções marcadas. Esta referência não elimina reprovações numéricas."))
            if c_binarios:
                exigencias.append(("binario_lote","Equilíbrio das regiões com binário no lote",
                                   "Identifique combinação, região, posição e valor de cada binário. Cite a memória de equilíbrio "
                                   "com o cortante de ambos os lados, conforme Estática de vigas, dM/dx = V, e NBR 8800, 5.4.3 e L.3."))
            if "binario" in excecoes:
                exigencias.append(("binario", "Equilíbrio com momento externo aplicado",
                                   "Cite a combinação, a seção, o binário aplicado e o documento que demonstra o equilíbrio do trecho."))
            if "binario_cb_obra" in excecoes:
                exigencias.append(("binario_cb_obra","Cb na construção com binário intermediário",
                                   "Identifique a combinação, os valores e as posições dos binários, o máximo de "
                                   "momento e as leituras nos quartos de cada Lb. Cite o diagrama e a verificação de 5.4.2.3 a."))
            if "binario_obra" in excecoes:
                exigencias.append(("binario_obra","Equilíbrio na construção com momento externo aplicado",
                                   "Identifique a combinação, o binário, sua posição e a demonstração do equilíbrio em cada trecho afetado. "
                                   "Confira os dois lados de cada salto e a aplicabilidade da verificação de estabilidade."))
            if prova_interna:
                exigencias.append(prova_interna)
            if alertas_pre:
                exigencias.append(("pre_cura", "Conciliação da pré-cura e da concretagem",
                                   "Indique o documento, a revisão e o item que conciliam os esforços de obra "
                                   "com os incrementos de serviço e a hipótese de escoramento."))
            if resultado_diagramas and resultado_diagramas.get("momentos_residuais_apoios_kNm"):
                exigencias.append(("binario_csv", "Conciliação dos binários nos apoios da flecha total",
                                   "Cite o modelo, a revisão, a combinação de serviço e a memória de equilíbrio. "
                                   "Identifique o valor e o sentido de cada binário aplicado e os incrementos "
                                   "correspondentes à liberação dos vínculos."))
            if resultado_diagramas and resultado_diagramas.get("alertas_inercias"):
                chave_csv, titulo_csv = "inercias_csv", "Justificativa das inércias do CSV por fase"
                ajuda_csv = ("Identifique o cálculo que justifica a rigidez de cada trecho. Confira a "
                             "unidade em cm⁴, a duração das ações e os trechos fissurados. "
                             "Ver ABNT NBR 8800:2024, Anexo L, p. 195 e 196.")
                if any(linha["sinais_opostos"] for linha in inercias_csv):
                    chave_csv, titulo_csv = "sinais_csv", "Justificativa das inércias do CSV com sinais opostos"
                    ajuda_csv += (" Cite o modelo por etapas, a condição da laje na cura e a evolução da "
                                  "fissuração onde o momento total e a soma pós-cura têm sinais opostos.")
                elif any(linha["csv_zerado"] for linha in inercias_csv):
                    chave_csv, titulo_csv = "nulos_csv", "Justificativa do CSV de flecha com momentos nulos"
                    ajuda_csv += " Indique a combinação e a etapa que explicam os zeros em todo o vão."
                exigencias.append((chave_csv, titulo_csv, ajuda_csv))
            if flecha and parcela_flecha == "Incremental":
                exigencias = [(k,t+" • etapa e combinação da flecha incremental" if k=="laje" else t,
                               d+" Identifique a etapa a partir da qual os deslocamentos são medidos "
                                 "e a combinação adotada. Ver B.2.4 e B.3.3." if k=="laje" else d)
                              for k,t,d in exigencias]
            if dados_laco and dados_laco["entra_na_nervura"]:
                exigencias.append(("laco_nervura","Encaixe do laço na nervura",
                    "A barra desce além da capa. Indique o corte que comprova espaço no concreto, passagem livre pela fôrma e cobrimento. Consulte L.1.3.7 e Figura L.3."))
            if paralelo and not conferir_solda:
                exigencias = [(k,t+" • posição e folgas de soldagem" if k=="detalhe" else t,d)
                              for k,t,d in exigencias]
            if modulacao:
                exigencias.append(("modulacao","Modulação das nervuras e emendas dos painéis",
                                   modulacao+" Informe documento, revisão e detalhe que justificam a distribuição usada. Consulte a ficha de geometria da fôrma e L.2.6.2."))
            if fundo_livre is None or topo_livre is None:
                exigencias = [(k,t+" • corte da nervura e soldagem" if k=="detalhe" else t,
                               d+" Conferir o encaixe do fuste no fundo e no topo, o desvio real e as folgas de soldagem." if k=="detalhe" else d)
                              for k,t,d in exigencias]
            if fixa or reversao.startswith("Sim"):
                exigencias.append(("els_negativo","ELS em regiões negativas","Tensões no aço e, se considerada, na armadura longitudinal; fissuração, rigidez da seção e fases usadas no modelo."))
            if crit and lote and not confirm_locais:
                exigencias.append(("concentradas_lote","Seções críticas no lote","Verificação L.4.3.1 junto às cargas concentradas por combinação, com identificação das seções e forças transferidas."))
            if not malha["uniforme"]:
                exigencias.append(("costura_variavel","Transferência local e costura com distribuição não uniforme",
                                   "Indique a memória de verificação dos trechos sem pinos, da distribuição das forças, do fluxo local, da armadura e da ancoragem. Consulte a ABNT NBR 8800:2024, L.4.3.1, L.1.3.4 a L.1.3.6 e Figura L.2."))
            base_fechamento = {"versao":VERSAO,"caso":asdict(caso),"formulario":form.base_calculo(),"ELU":lote_elu,
                               "secoes_elu":lote_criticas,"cargas_area":entradas_area}
            if csv_tensoes:
                base_fechamento["envoltoria_tensoes_csv"] = csv_tensoes
            resumo = assinatura({**base_fechamento,"sem_secoes":escopo_confirmado,"ELS":dados_diagramas,"confirmacoes":confirmacoes,"excecoes":excecoes})
            # Reconfirmar o ELS preserva o texto em revisão, mas muda a
            # assinatura exigida para aceitar o fechamento.
            base_rascunho = assinatura({**base_fechamento,"csv":(registro_diagramas or {}).get("csv")})
            mesma_base = not migrando and referencias_importadas.get("assinatura")==resumo
            valores = referencias_importadas.get("referencias",{}) if mesma_base or migrando else {}
            if migrando and valores:
                st.info("As referências importadas são rascunhos. Confira os documentos e as "
                        "novas verificações antes de confirmar o fechamento novamente.")
            if rascunho.get("assinatura") == base_rascunho:
                valores = rascunho["referencias"]
            with st.expander("Registros para o fechamento de projeto", expanded=False):
                st.caption("Referências externas não são recalculadas pelo app. Cite documento/revisão e item do responsável. Ao alterar as entradas, confirme novamente.")
                for chave,titulo,descricao in exigencias:
                    anterior = valores.get(chave) if isinstance(valores,dict) else None
                    inicial = linha_unica(anterior[:240]) if isinstance(anterior,str) else ""
                    ref = linha_unica(st.text_input(titulo,value=inicial,
                                        help=ajuda_campo(titulo,complemento=descricao),max_chars=240,key=f"fechamento/{form.revisao}/{resumo}/{chave}")).strip()
                    if ref:
                        refer_fechamento[chave]=dict(titulo=titulo,referencia=ref)
                    else:
                        verificacoes_externas.append("Fechamento • falta referenciar "+titulo.lower()+".")
                if lote_valido and len(refer_fechamento)==len(exigencias):
                    assinatura_refs = assinatura(refer_fechamento)
                    externos_confirmados = st.checkbox("O responsável conferiu e considera atendidas as verificações externas referenciadas",
                        help=ajuda_campo("O responsável conferiu"),key=f"fechamento/confirmado/{form.revisao}/{resumo}/{assinatura_refs}",
                        value=mesma_base and referencias_importadas.get("confirmacao")==assinatura_refs)
                    if not externos_confirmados:
                        verificacoes_externas.append("Fechamento • falta confirmação do responsável pelas verificações externas.")
                else:
                    assinatura_refs = None
            caso_json["referencias_fechamento"] = dict(assinatura=resumo,referencias={k:v["referencia"] for k,v in refer_fechamento.items()},
                                                                 confirmacao=assinatura_refs if externos_confirmados else None)
            # Lembre somente o último texto editado para esta combinação, sem
            # transportar a aprovação ao trocar de dados e voltar.
            if refer_fechamento or rascunho.get("assinatura") == base_rascunho:
                st.session_state["origem_caso"]["rascunho_fechamento"] = dict(
                    assinatura=base_rascunho, referencias=caso_json["referencias_fechamento"]["referencias"])
        status = situacao(checks, faltas, verificacoes_externas)
        caso_json["situacao"] = status
        if faltas:
            st.warning("**VERIFICAÇÃO PENDENTE**\n\n- "+"\n- ".join(faltas))
        if verificacoes_externas:
            st.info("**VERIFICAÇÃO PARCIAL**\n\n- "+"\n- ".join(verificacoes_externas))
        if status == "ATENDE":
            st.success("Atende às verificações calculadas. Os complementos foram confirmados pelo responsável e não são recalculados pelo app.")
        elif status == "REPROVADO":
            st.error("REPROVADO nas verificações executadas. Critérios que não atendem: "+" · ".join(criterio for criterio,s,d,un,_ in checks if not atende_criterio(s,d,un))+".")
        mr,qr,uso = st.columns(3)
        _, mrd_texto = par(msd, r["mrd"], casas=1)
        mr.metric("MRd positivo",f"{mrd_texto} kN·m",help=ajuda_campo("MRd positivo"))
        fhd_txt,qrd_txt,contagem = contagem_pinos(r["fhd"],r["q"])
        qr.metric("QRd por pino",f"{qrd_txt} kN",help=ajuda_campo("QRd por pino"))
        if dados_laco or (costura and not costura_externa) or estacoes:
            qr.caption(f"Interação com o menor QRd. Para a armadura, QRd máximo de {numero(r['q_max'])} kN "
                       f"por pino com Rp = {numero(r['rp_max'])}.")
            if not paralelo and r["emh_max"] is None:
                qr.caption("Sem a largura real em hF/2, o cálculo da demanda considera Rp = 0,75.")
        governante = criterio_governante_viga(checks)
        indice = utilizacao(governante)
        uso.metric("Utilização máxima da viga · ELU final",razao(indice),help=ajuda_campo("Utilização máxima da viga · ELU final"))
        sol_txt, res_txt = par(governante[1], governante[2])
        uso.caption(f"{governante[0]} · {sol_txt} / {res_txt} ≈ {percentual(indice,1)} %")
        laminado = sensibilidade_laminado(caso, nome, r, lote)
        notas_laminado = []
        if laminado:
            criterio = ("Perfil laminado • A área tabelada inclui os raios de concordância. "
                        "O bloco comprimido do aço usa as larguras da mesa e da alma, conforme o modelo de L.2.3.1.1.1.")
            notas_laminado.append(criterio)
            st.caption(criterio, help="Os raios de concordância são as curvas entre a alma e as mesas. "
                       "Zx é o módulo plástico de resistência tabelado. Se a linha neutra plástica estiver na parte plana da alma, "
                       "a comparação usa o deslocamento u = Ccd / (2 tw fyd) e o momento fyd (Zx − tw u²) + Ccd (d/2 + H − a/2), "
                       "em N e mm. Consulte a NBR 8800:2024, L.2.3.1.1.1 b e c, e a Tabela de Vãos e Cargas Gerdau, seção 4.1, p. 30.")
            for comp in laminado:
                nota = (f"{comp['combinacao']} em x = {decimal_br(comp['pico_mm'])} mm • "
                        f"MRd adotado de {numero(comp['MRd_adotado_kNm'])} kN·m. ")
                if comp["MRd_Zx_kNm"] is None:
                    nota += "A conferência por Zx exige linha neutra plástica na parte plana da alma. Confira a região dos raios se a flexão governar."
                else:
                    nota += (f"A referência geométrica com Zx de {numero(comp['Zx_cm3'],1)} cm³ resulta em "
                             f"{numero(comp['MRd_Zx_kNm'])} kN·m. Diferença relativa do valor adotado de "
                             f"{numero(comp['diferenca_percentual'],3)}%.")
                if comp["margem_sensivel"]:
                    nota += " A diferença alcança a margem até MSd. Confira a geometria da bitola e mantenha o MRd adotado na verificação."
                    st.warning(nota)
                else:
                    st.caption(nota)
                notas_laminado.append(nota)
        elu_obra = [item for item in checks_obra if item[3] in ("kN","kN·m")]
        if elu_obra:
            pior = max(elu_obra,key=utilizacao)
            sol_txt, res_txt = par(pior[1], pior[2])
            st.write(f"**Maior utilização na concretagem entre os trechos calculados** · {razao(utilizacao(pior))} · {pior[0]} ({sol_txt} / {res_txt} {pior[3]}).")
        if fixa or reversao.startswith("Sim"):
            st.write(f"**Região positiva** · x = {decimal_br(ze)} a {decimal_br(zd)} mm · largura efetiva = {numero(r['b'],1)} mm.")
            st.caption("As inércias mistas abaixo se aplicam ao trecho positivo. No negativo, modele a seção fissurada coerente com a hipótese adotada e a análise global. O deck na mesa superior não garante contenção da inferior.")
        tabela = []
        for linha in checks:
            l,s,d,u,ref = linha
            sol_txt, res_txt = par(s,d)
            tabela.append({"Verificação":l,"Solicitante ou requerido":sol_txt,"Resistente ou disponível":res_txt,"Unidade":u,
                           "Razão":razao(utilizacao(linha)) if d>0 else ("∞" if s>d else "0,00"),
                           "Resultado":"Atende" if atende_criterio(s,d,u) else "Não atende","Referência":ref})
        st.dataframe(tabela,hide_index=True,width="stretch")
        if nota := nota_limite(checks):
            st.caption(nota)
        if trechos_criticos:
            if cruzamentos:
                quantidade = "1 seção" if len(cruzamentos)==1 else f"{len(cruzamentos)} seções"
                st.warning(f"Confira o trecho de contagem em {quantidade}. "
                           "O zero mais próximo fica além do pico. A transferência longitudinal "
                           "pode mudar de sentido nesse ponto. Confira o fluxo no modelo e no detalhe.")
            with st.expander("Trechos de contagem dos pinos • seções críticas", expanded=bool(cruzamentos)):
                st.caption("O app conta do ponto de momento nulo até a seção crítica no mesmo lado do pico. "
                           "Pinos no limite ou do outro lado do pico ficam fora dessa contagem.",
                           help=ajuda_campo("Trechos de contagem"))
                st.dataframe([{"Combinação":t["combinacao"],"Pico (mm)":decimal_br(t["pico_mm"]),
                               "Zero adotado (mm)":decimal_br(t["zero_adotado_mm"]),
                               "Seção (mm)":decimal_br(t["secao_mm"]),
                               "Zero oposto (mm)":decimal_br(t["zero_oposto_mm"]),
                               "Conferir fluxo":"Sim" if t["cruza_pico"] else "—",
                               "Exigidos":t["requeridos"],"Disponíveis":t["disponiveis"]}
                              for t in trechos_criticos],hide_index=True,width="stretch")
        if dados_costura:
            gov = dados_costura["governante"]
            st.subheader("Costura d-d · regiões positivas",help=ajuda_campo("Verificar a armadura de costura"))
            vsol, vres = par(gov['vSd_kN_m'], dados_costura['vRd_kN_m'])
            st.write(f"Maior fluxo em {gov['combinacao']}, lado {gov['lado']} do pico em {decimal_br(gov['pico_mm'])} mm · "
                     f"solicitação de {vsol} kN/m e resistência de {vres} kN/m.")
            if dados_costura["At_necessaria_mm2_m"] is None:
                st.caption("O fluxo supera o limite de resistência do concreto neste modelo. Rever a seção e o detalhamento da laje.")
            else:
                area_req = ceil(dados_costura["At_necessaria_mm2_m"]*100)/100
                st.caption(f"Área necessária por plano d-d, incluindo o mínimo · {numero(area_req)} mm²/m. "
                           "Arredondamento para cima. Confira a ancoragem e as demais superfícies.")
            if dados_costura["q_demanda_kN"] > r["q"] + 1e-9:
                st.caption(f"Para a demanda, usa-se o limite superior de {numero(dados_costura['q_demanda_kN'])} kN por pino, com a força do trecho limitada a Fhd.")
            with st.expander("Fluxo da costura por combinação e trecho"):
                st.dataframe([{"Combinação":t["combinacao"],"Lado":t["lado"],
                               "De (mm)":decimal_br(t["inicio_mm"]),"Até (mm)":decimal_br(t["fim_mm"]),
                               "Pinos":t["n"],"Força (kN)":numero(t["forca_kN"]),
                               "vSd (kN/m)":par(t["vSd_kN_m"],dados_costura["vRd_kN_m"])[0],"Fluxo":"Atende" if t["atende_fluxo"] else "Não atende"}
                              for t in dados_costura["trechos"]],hide_index=True,width="stretch")
        with st.expander("Símbolos e referências de cálculo"):
            colunas = st.columns(2)
            for i, (simbolo, texto) in enumerate(glossario_resultados()):
                colunas[i%2].markdown(f"**{simbolo}**  \n{texto}")
        st.subheader("Interação mínima dos studs por trecho",help="Razão entre a força transferível pelos conectores e a necessária à interação completa. Consulte a ABNT NBR 8800:2024, L.2.3.1.1.2 e L.4.3.")
        if completa:
            st.caption("Critério adotado para fechamento: interação completa (100%) dos dois lados do pico de momento em cada região. Esse é o escopo escolhido para o fechamento, não um mínimo universal da norma.")
        st.caption("Os studs são contados entre o máximo positivo e o zero adjacente de cada lado, sem contar pinos exatamente no limite. Os demais critérios de detalhamento continuam aplicáveis.")
        coluna_minima = "Mín. em grupos (pinos)" if completa else "Mín. flexão + interação (pinos/lado)"
        st.write(contagem)
        if completa:
            st.caption("O mínimo teórico usa Fhd/QRd arredondado para cima. O mínimo em grupos mantém a quantidade de pinos por estação.")
        else:
            st.caption("O mínimo do Estudo considera flexão positiva e interação nos dois lados, em estações inteiras, "
                       "mantendo o perfil, a largura efetiva e o QRd desta combinação. A coluna η mínimo vale para o arranjo atual. "
                       "Ao redetalhar, recalcule as posições, a resistência e as demais verificações.")
        trechos = [dict(combinacao="Caso principal",**t) for t in r["interacao_trechos"]] + lote
        if any(t.get("revisar_zeros") for t in trechos):
            st.warning("Contagem provisória nos trechos com zero interno. Separe as regiões antes de usar as quantidades e resistências.")
        st.caption("O limite de estações considera o espaçamento longitudinal mínimo e, na distribuição automática "
                   "perpendicular, todas as nervuras da malha nominal. Confira as emendas e os demais limites no detalhe.")
        st.dataframe([{"Combinação":t["combinacao"],"Lado":t["lado"],
                       "De (mm)":decimal_br(t["inicio_mm"]),"Até (mm)":decimal_br(t["fim_mm"]),
                       "Studs disponíveis":t["n"],
                       **({"Mín. teórico (pinos)":t["minimo_pinos"]} if completa else {}),
                       coluna_minima:t["minimo_pinos_agrupados"],"Mín. de estações":t["minimo_estacoes"],
                       "Limite de estações":t["limite_estacoes"],
                       "η disponível (%)":eta_txt,"η mínimo (%)":min_txt,
                       ("Resultado" if completa else "Interação atual"):("Rever zeros" if t.get("revisar_zeros") else "Atende") if t["atende"] else "Não atende"}
                      for t in trechos for eta_txt,min_txt in [par(100*t["eta"],100*t["minimo"])]],
                     hide_index=True,width="stretch")
        if not completa and any(t["n_estudo"] is None for t in trechos):
            st.info("O mínimo em branco indica que a flexão não atende nem com interação completa. "
                    "Revise a seção ou a solicitação dessa combinação.")
        if alerta_espaco := aviso_espaco(caso,trechos):
            st.warning(alerta_espaco)
        deficits = []
        for t in r["interacao_trechos"]:
            alvo = t["minimo_pinos_agrupados"]
            if alvo is not None and alvo > t["n"]:
                falta = alvo-t["n"]
                faltam = "falta 1 estação" if falta == grupo else f"faltam {falta//grupo} estações"
                pinos = "1 pino" if falta == 1 else f"{falta} pinos"
                deficits.append(f"{t['lado']} · {faltam} ({pinos})")
        if deficits:
            st.caption("Caso principal com o QRd atual · " + " / ".join(deficits) + ". Se mudar o grupo ou a posição dos pinos, confira o novo QRd.")
        if crit_interacao:
            minimo = crit_interacao["minimo_pinos_agrupados"]
            alvo = (f"mínimo de {minimo} pinos em estações inteiras" if minimo is not None else "flexão insuficiente mesmo com interação completa")
            st.write(f"**Interação crítica no lote** · {crit_interacao['combinacao']}, lado {crit_interacao['lado']} · "
                     f"{crit_interacao['n']} pinos disponíveis · {alvo}.")
        if cortes:
            st.caption(resumo_cortes(cortes),help=ajuda_campo("Regiões positivas ELU"))
            with st.expander("Cortante após a cura por combinação do lote"):
                st.dataframe([{"Combinação":c["combinacao"], "|VSd| (kN)":c["vsd_kN"],
                               "Mínimo sem salto (kN)":(c["secante"] or {}).get("minimo_kN"), "VRd (kN)":c["vrd_kN"],
                               "Regiões com binário":len(c["picos_com_binario_mm"]),
                               "Cortante":("Não atende" if c["excede_vrd"] else "Rever VSd" if c["incompativel"]
                                           else "Falta VSd" if c["vsd_kN"] is None else "VSd ≤ VRd")}
                              for c in cortes],hide_index=True,width="stretch")
        for t in detalhes_fases:
            if "pinos" in t and t["pinos"] < t["exigidos"]:
                st.warning(f"{t['titulo']} · a resistência mista calculada exige {t['exigidos']} studs. Com {t['pinos']} disponíveis, o trecho reprova por interação insuficiente.")
        if locais_lote:
            with st.expander("Resultados nas seções críticas do lote"):
                st.dataframe(locais_lote,hide_index=True,width="stretch")
        st.subheader("Propriedades para o modelo de barras")
        st.caption("Inércia efetiva do eixo forte referida ao aço, com E = 200 GPa. A geometria da laje entra uma única vez. Em um modelo com casca compatível e excentricidade, use a inércia do aço na barra.")
        st.table([{"Fase":"Pré-cura • perfil isolado","I (cm⁴)":numero(p.inercia/1e4,1),"I / Ia":"1,00"},
                  *[{"Fase":fase,"I (cm⁴)":numero(r[k].ief/1e4,1),"I / Ia":numero(r[k].ief/p.inercia)} for k,fase in [("curta","Pós-cura • curta duração"),("longa","Pós-cura • longa duração")]]])
        if fixa:
            for t in detalhes_fases:
                if t["titulo"].startswith("Momento negativo •"):
                    if "ineg" in t and t["pinos"]>=t["exigidos"]:
                        st.write(f"{t['titulo']} · I fissurada (aço e armadura longitudinal, Es/E = 210/200) = **{numero(t['ineg']/1e4,1)} cm⁴**.")
                    elif "ineg" in t:
                        st.warning(f"{t['titulo']} · rigidez mista indisponível para o Robot. Faltam conectores para mobilizar a armadura.")
                    else:
                        st.write(f"{t['titulo']} · I do perfil isolado = **{numero(p.inercia/1e4,1)} cm⁴**.")
        st.write(f"Entre M máximo e as seções de momento nulo: **{r['ne']} pinos** à esquerda e **{r['nd']} pinos** à direita. Total instalado: **{r['n_total']}**. "
                 +resumo_interacao_completa(r["n_integral"],grupo))
        with st.expander("Memória numérica",expanded=False):
            st.write(f"b efetiva = {numero(r['b'])} mm · capa = {numero(r['tc'])} mm · bloco comprimido a = {numero(r['bloco'])} mm.")
            st.write(f"Rg = {numero(r['rg'])} · Rp = {numero(r['rp'])} · ramo concreto = {numero(r['qc'])} kN · ramo aço = {numero(r['qs'])} kN.")
            st.write(f"Fhd = {fhd_txt} kN · η mínimo normativo para o estudo parcial = {numero(100*r['eta_min'])}% · exigido neste modo = {numero(100*r['eta_requerida'])}% · γa1 = 1,10 · γc = 1,40 · γcs = 1,25.")
            st.write("Ief = Ia + √η (Itr − Ia). O cálculo de Itr despreza concreto tracionado. A razão modular de longa duração equivale a três vezes a de curta duração.")
            desvios = caso_json.get("desvios_estacoes_mm")
            st.write("Posições das estações desde o apoio esquerdo, em mm."
                     + (" Desvio em mm entre parênteses." if desvios else ""))
            st.write(" · ".join(lista_estacoes(r["posicoes"],desvios)))
        pendencias = ["Dimensionar armadura de costura, ancoragens e, para vigas de borda, laços e afastamentos (L.1.3).",
                      "Conferir os esforços do modelo de execução e os efeitos locais das reações das secundárias e das escoras na mesa e na alma.",
                      "Verificar a própria laje (Anexo N), fissuração e vibração conforme aplicáveis. Conferir soldagem, durabilidade e detalhamento."]
        if fixa:
            pendencias.append("Verificar as ligações que transmitem os momentos de apoio, ancoragens, fissuração e a compatibilidade da rigidez com o modelo global.")
        if bordas:
            pendencias[0] = "Viga de borda. Conferir costura, ancoragem e distância da borda livre ao eixo do pino extremo (mínimo de 114 mm para Ø19). Para distância inferior a 300 mm, dimensionar a armadura em laço conforme L.1.3.7."
        if not malha["uniforme"]:
            pendencias.append(alerta_malha)
        elif dados_costura:
            pendencias[0] = "O cálculo d-d abrange as regiões positivas informadas da viga interna. Conferir a ancoragem, a disposição da armadura, os demais planos e as regiões negativas aplicáveis."
        if paralelo:
            if folgas_solda:
                pendencias.append(f"Desvios do centro do grupo na mesa e na nervura de {numero(desvio_mesa)} e {numero(desvio_fundo)} mm. Folga lateral exigida pelo procedimento de {numero(folga_min)} mm. Conferir também o espaço entre pinos e a execução da solda.")
            else:
                pendencias.append("Conferir a posição real dos eixos e as folgas laterais da soldagem no detalhe executivo. O cálculo de largura ocupada considera somente os fustes.")
        if fundo_livre is None or topo_livre is None:
            pendencias.append("Corte incompleto da nervura. Conferir no detalhe o desvio do pino, as aberturas no fundo e no topo e as folgas de soldagem.")
        if not serv:
            pendencias.append("A tensão de serviço por fase depende dos momentos da combinação rara.")
        if not flecha or pendente_flecha:
            pendencias.append("A flecha depende da combinação ELS e dos incrementos de deslocamento no modelo.")
        st.write("**Verificações complementares para a memória de cálculo**")
        for item in pendencias:
            st.write("• "+item)
        pendencias.extend(notas_laminado)
        caso_json["sensibilidade_laminado"] = laminado
        dados = {**caso_json,"vinculo":vinculo,"pendente":faltas,"resistências_por_trecho":detalhes_fases,"viga":obra,"norma":"NBR 8800:2024 + Errata 1:2025","perfil":nome,
                 "verificacoes_externas_pendentes":verificacoes_externas, "estabilidade_interna":checks_internos,
                 "borda":dict(distancia_mm=dist_borda,referencia=prova_borda,faixa_mm=faixa_dist,
                              lados=detalhes_borda,laco=dados_laco) if bordas else None,
                 "equilibrio_elu":equilibrio,"cortantes_lote":cortes,"escopo_lote":ESCOPO if lote_elu else None,
                 "escopo_tensoes_els":escopo_tensoes if serv else None,
                 "envoltoria_tensoes":envoltoria_els,
                 "criterio_largura_els":criterio_largura_els,"trechos_criticos":trechos_criticos,
                 "resistencia_pino":dict(QRd_interacao_kN=r["q"],QRd_max_kN=r["q_max"],
                                        Rp_interacao=r["rp"],Rp_max=r["rp_max"],emh_max_mm=r["emh_max"]),
                 "resultado_diagramas_els":resultado_diagramas,"alertas_pre_cura":alertas_pre,
                 "interacao_trechos":r["interacao_trechos"],"interacao_lote":lote,
                 "interacao_lote_critico":crit_interacao,"interacao_lote_flexao":crit_flexao if lote else None,"secoes_criticas_lote":locais_lote,
                 "modo_fechamento":modo_fechamento,"referencias_externas_registradas":list(refer_fechamento.values()),
                 "tensoes_els_apoios":resultados_els_apoios,"externos_confirmados":externos_confirmados,
                 "flecha_por_momentos":memoria_flecha,"posição_stud":pos_stud,"utilização_ELU_viga":indice,"critério_ELU_viga":governante[0],
                 "desvio_nervura_mm":r["desvio_nervura"],"folgas_nervura_mm":r["folgas_nervura"],
                 "deck":deck,"origem_bF":origem_bf,"criterio_bF":criterio_bf,
                 "fonte_bF":geometria_deck.fonte if origem_bf == MODOS_BF[0] else None,
                 "espessura_chapa_mm":esp,"pino":marca,"fonte_deck":fonte_deck,"fonte_pino":ficha["fonte"],
                 "entrada_mm_MPa_kNm_kN":asdict(caso),"verificações":tabela,"I_curta_cm4":r["curta"].ief/1e4,
                 "I_longa_cm4":r["longa"].ief/1e4,"estações_mm":r["posicoes"],"seções_críticas":criticas,
                 "total_estacoes":len(r["posicoes"]),"total_pinos_instalados":r["n_total"],
                 "costura":dados_costura,"malha_conectores":malha,"modulacao_nervuras":modulacao,
                 "costura_externa":costura_externa,"origem_Ma_Rd_FLA":origem_mra,
                 "construção":checks_obra if checar_obra else None,"Ma_Rd_FLA_kNm":mra,"momentos_ELS_kNm":momentos if all(m is not None for m in momentos) else None,"verificações_complementares":pendencias}
        if erro_secoes and not criticas:
            dados.pop("seções_críticas", None)
        st.subheader("Arquivos do caso")
        revisoes = baixar_json(dados)
        nivel=st.radio("Memória de cálculo",["Simplificada","Detalhada","Completa"],horizontal=True,
                       help="A simplificada destaca os resultados principais e as reprovações. A detalhada inclui as verificações individuais. A completa acrescenta equações editáveis no Word.")
        blocos=conteudo(caso,r,checks,{**dados,"revisoes_json":revisoes},pendencias,(corte,elevacao,nervura),nivel)
        arq=f"{arquivo_base}_MC_{nivel.lower()}"
        cpdf,cdocx=st.columns(2)
        if nivel!="Completa":
            cpdf.download_button("Baixar memória em PDF",partial(pdf,blocos),arq+".pdf","application/pdf",on_click="ignore")
        (cpdf if nivel=="Completa" else cdocx).download_button("Baixar memória em Word",partial(word,blocos),arq+".docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",on_click="ignore")


with st.expander("Abrir caso em JSON"):
    arquivo=st.file_uploader("Arquivo do Viga Mista LRO",type=["json"],max_upload_size=8)
    if st.button("Importar caso",disabled=arquivo is None):
        try:
            iniciais,avisos=ler_caso(arquivo.getvalue())
            origem = origem_json(arquivo.getvalue())
            modo = modo_importacao(json.loads(arquivo.getvalue()).get("versão"))
            if modo != "integral":
                avisos.append("Versão diferente ou não identificada. As referências foram abertas como rascunhos. "
                              "Confira os zeros, o pico e as seções críticas de cada combinação. "
                              "Confira |VSd| na coluna vsd_kN do lote, a origem de Cb, o Ec, as armaduras e os limites de flecha. "
                              "Confira também a largura da nervura, a espessura da chapa, o passo dos pinos, a costura, os laços e o lote. "
                              "Ao alternar opções, versões anteriores podiam substituir entradas por valores iniciais. "
                              "Depois, confirme novamente a cobertura do ELU, "
                              "as fontes de serviço e as verificações externas.")
            if modo in ("legado", "migrar_08", "migrar_084", "migrar_085"):
                if any(iniciais.get("lado"+lado) == "Sem laje" for lado in ("esquerdo","direito")):
                    avisos.append("Sem laje fixa a borda no eixo da viga. Confira a cota real no detalhe e informe o balanço em Borda livre, se existir.")
                    if iniciais.get("Pino alinhado diretamente sobre a alma"):
                        dados_antigos = {k:iniciais.pop(k) for k in list(iniciais) if k in (
                            "borda/dist","borda/prova","borda/area_laco","borda/fy_laco","borda/n_laco",
                            "borda/aba_laco","borda/diam_laco")}
                        if dados_antigos:
                            avisos.append("Dados anteriores de borda para conferência, fora do cálculo atual • "
                                           + " · ".join(f"{k} = {v}" for k,v in dados_antigos.items()))
        except ValueError as erro:
            st.error(str(erro))
        else:
            # O formulário, os CSV e as confirmações do caso em uso continuam na
            # revisão de origem. Somente o candidato recebe novas chaves de widget.
            anteriores = ("revisao", "iniciais", "origem_caso", "avisos_importacao")
            st.session_state["antes_da_importacao"] = {
                k: st.session_state[k] for k in anteriores if k in st.session_state
            }
            st.session_state["origem_caso"] = origem
            st.session_state["iniciais"] = iniciais
            revisao = st.session_state.get("ultima_revisao", 0) + 1
            st.session_state["revisao"] = st.session_state["ultima_revisao"] = revisao
            st.session_state["avisos_importacao"]=avisos
            st.session_state["conferir_json"] = modo
            st.rerun()
if erro_importacao := st.session_state.pop("erro_importacao",None):
    st.error(erro_importacao)
for aviso in st.session_state.get("avisos_importacao",[]):
    st.warning(aviso)
form=Formulario(st,st.session_state.get("iniciais",{}),st.session_state.get("revisao",0))
try:
    exibir(form)
except ImportacaoInvalida as erro:
    anterior = st.session_state.pop("antes_da_importacao", None)
    if anterior is None:
        raise
    st.session_state["erro_importacao"] = str(erro)+" O caso anterior foi preservado."
    st.session_state.pop("conferir_json", None)
    st.session_state.pop(f"momentos/{form.revisao}", None)
    st.session_state.pop(f"entradas/{form.revisao}", None)
    descartar_flechas(form.revisao)
    for k in ("revisao", "iniciais", "origem_caso", "avisos_importacao"):
        st.session_state.pop(k, None)
    st.session_state.update(anterior)
    st.rerun()
st.divider()
st.caption("Desenvolvido por LRO Soluções de Engenharia LTDA. · "+VERSAO)
