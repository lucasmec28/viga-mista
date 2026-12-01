import json
from functools import partial
import re
from dataclasses import asdict

import streamlit as st

from arquivos import VERSAO, FORMATO, Formulario, ImportacaoInvalida, ler_caso
from figuras import secao, longitudinal, detalhe_deck
from memoria import conteudo, pdf, word
from calculo import Caso, Perfil, verifica, secao_critica, costura_transversal
from catalogos import BITOLAS, DECKS, PINOS, CISER_SD, PESOS_MBP, GERDAU, DESENHO_MF, perfil_catalogo

st.set_page_config(page_title="Viga mista · LRO Engenharia", layout="wide")
st.title("Verificação de viga mista")
st.write("Viga I biapoiada com steel deck e pinos com cabeça · ABNT NBR 8800:2024, Errata 1:2025")
st.caption("Seção duplamente simétrica, uniforme, de alma cheia compacta e sem furos. Flexão positiva no eixo forte, esforço cortante vertical e ELU normal. Os valores iniciais ilustram o preenchimento.")

@st.cache_data(max_entries=32,show_spinner=False)
def desenhar_secao(caso):
    return secao(caso)


@st.cache_data(max_entries=32,show_spinner=False)
def desenhar_distribuicao(caso,posicoes,ne,nd):
    return longitudinal(caso,dict(posicoes=posicoes,ne=ne,nd=nd))


@st.cache_data(max_entries=32,show_spinner=False)
def desenhar_nervura(caso,passo_nervuras):
    return detalhe_deck(caso,passo_nervuras)


def validar_importacao(form):
    if st.session_state.get("conferir_json"):
        if st.session_state["conferir_json"]=="integral" and set(form.valores)!=set(form.iniciais):
            raise ImportacaoInvalida("O conjunto de campos do JSON está incompleto ou incompatível com as opções selecionadas.")
        st.session_state.pop("conferir_json")
        st.session_state.pop("antes_da_importacao",None)


def exibir(form):
    obra = form.text_input("Identificação da viga ou combinação", "Exemplo de preenchimento")
    t1,t2,t3,t4 = st.tabs(["Viga e laje", "Conectores", "Esforços e fases", "Resultados e Robot"])


    def campo(rotulo, valor, minimo=0.0, chave=None, ajuda=None):
        return form.number_input(rotulo, min_value=float(minimo), value=float(valor), format="%.2f", key=chave, help=ajuda)


    def numero(x, casas=2):
        return f"{x:,.{casas}f}".translate(str.maketrans(",.", ".,"))


    with t1:
        a,b = st.columns(2)
        with a:
            st.subheader("Perfil e vão")
            nome = form.selectbox("Perfil de aço", [*BITOLAS, "Entrada manual"])
            if nome == "Entrada manual":
                dim = [campo(k,v,0.01) for k,v in zip(
                    ["Altura d (mm)","Mesa bf (mm)","Alma tw (mm)","Mesa tf (mm)","Altura plana da alma h (mm)",
                     "Área do perfil (cm²)","Inércia de eixo forte (cm⁴)"], BITOLAS["W 310 × 38,7"])]
                p = Perfil(*dim[:5],dim[5]*100,dim[6]*10000)
            else:
                p = perfil_catalogo(nome)
                st.caption(f"d = {p.d:g} mm · bf = {p.bf:g} mm · tw = {p.tw:g} mm · tf = {p.tf:g} mm · A = {p.area/100:g} cm² · Ia = {p.inercia/10000:g} cm⁴")
                st.markdown(f"[Bitolas Gerdau]({GERDAU})")
            vao = campo("Vão da viga entre eixos de apoio (mm)",6500,1)
            fy = campo("fy do perfil (MPa)",345,1)
            st.caption("Para cada lado, considere a viga vizinha e a borda livre quando ambas existirem. A largura efetiva inclui também o limite L/8.")
            larguras = []
            bordas = []
            for lado in ("esquerdo","direito"):
                criterio = form.selectbox(f"Lado {lado}",["Viga vizinha","Borda livre","Viga vizinha e borda","Sem laje"],key="lado"+lado)
                limites = [vao/8]
                vizinha = float("inf")
                borda = float("inf")
                if "Viga" in criterio:
                    vizinha = campo(f"Eixo a eixo até a viga • {lado} (mm)",1625,1)
                    limites.append(vizinha/2)
                if "borda" in criterio or "Borda" in criterio:
                    borda = campo(f"Eixo até a borda • {lado} (mm)",250)
                    limites.append(borda)
                if criterio == "Sem laje" or borda < vizinha:
                    bordas.append(lado)
                larguras.append(0 if criterio == "Sem laje" else min(limites))
            st.write(f"Largura efetiva por lado: **{numero(larguras[0],1)} + {numero(larguras[1],1)} mm**.")
        with b:
            st.subheader("Laje e fôrma")
            deck = form.selectbox("Steel deck", list(DECKS))
            hf,largura_mod,pitch,fonte_deck = DECKS[deck]
            st.write(f"Altura nominal **{hf} mm** · largura útil **{largura_mod} mm** · passo interno **{pitch} mm**.")
            st.markdown(f"[Ficha de geometria]({fonte_deck})")
            if deck.startswith("Metform"):
                st.markdown(f"[Desenhos de seção MF 50 e MF 75]({DESENHO_MF})")
            if deck in PESOS_MBP:
                esp = form.selectbox("Espessura nominal da chapa MBP (mm)", list(PESOS_MBP[deck]), index=1)
                st.caption(f"Massa da chapa de catálogo: {numero(PESOS_MBP[deck][esp])} kg/m². O peso próprio entra nos casos de carga do modelo.")
            else:
                esp = None
            altura = campo("Altura total da laje sobre o topo da viga (mm)",110,1)
            st.write(f"Capa de concreto acima das nervuras: **{numero(altura-hf,1)} mm**.")
            orient = form.radio("Nervuras em relação à viga",["Perpendiculares","Paralelas"],horizontal=True)
            paralelo = orient == "Paralelas"
            bf = campo("Largura média útil da nervura bF (mm) • conferir no corte",130,1,
                       ajuda="Informe a média limitada à largura livre mínima no topo. Campo de projeto, independente do passo.")
            fck = form.number_input("fck (MPa) · concreto de densidade normal",20.0,50.0,30.0)
            ec = campo("Módulo do concreto Ec (MPa)",27000,1,ajuda="Use o valor do projeto. Este módulo entra na homogeneização e no ramo de concreto do conector.")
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
            if marca.startswith("CISER"):
                st.caption(f"Código CISER {CISER_SD[comercial]}. Informe a resistência mínima especificada no certificado.")
                fu = form.number_input("fu do pino certificado (MPa)",min_value=1.0,value=None,placeholder="Informar certificado")
            else:
                fu = ficha["fu"]
                st.write(f"Resistência à tração do pino: **{fu} MPa**.")
            instalado = campo("Altura do pino após a solda (mm) • dado de projeto",95,1,
                              ajuda="Comprimento instalado, medido da mesa à cabeça. Confirme a redução de comprimento para o sistema de soldagem.")
            cob = campo("Cobrimento superior requerido em projeto (mm)",10,10)
            if not paralelo:
                emh = campo("Menor eₘₕ nos dois sentidos de cisalhamento (mm)",45,0,
                            ajuda="Distância da borda do fuste à alma da nervura a meia altura, medida no sentido da força.")
            else:
                emh = 0
            st.caption("Soldagem através da fôrma. A qualificação do procedimento para a obra consta em L.4.1.")
        with b:
            st.subheader("Distribuição ao longo da viga")
            grupo = form.selectbox("Pinos por estação transversal",[1,2,3])
            afast = campo("Espaçamento transversal eixo a eixo (mm)",80,1) if grupo > 1 else 0.0
            sobre = grupo == 1 and form.checkbox("Pino alinhado diretamente sobre a alma",value=False)
            if paralelo:
                passo = campo("Espaçamento longitudinal (mm)",250,1)
                fix = passo
            else:
                modulo = form.number_input("Uma estação a cada quantas nervuras?",1,20,1)
                passo = pitch*modulo
                st.write(f"Passo longitudinal adotado: **{passo} mm**.")
                fix_extra = form.checkbox("A fôrma tem fixações intermediárias adicionais")
                fix = campo("Maior intervalo real entre fixações da fôrma (mm)",min(passo,450),1) if fix_extra else passo
            primeira = campo("Primeira estação a partir do apoio esquerdo (mm)",100,1)
            st.caption("Distribuição uniforme. Confira a coincidência do passo com as nervuras e com eventuais emendas da chapa. Pinos exatamente na seção de momento máximo ficam fora da contagem dos dois lados.")
        costura = False
        if bordas:
            st.info("Viga de borda. Confira do eixo do pino extremo à borda livre o mínimo de 114 mm para Ø19. Abaixo de 300 mm, L.1.3.7 exige armadura em laço. A verificação da costura de borda é complementar.")
        if not bordas and not paralelo and all(v > 0 for v in larguras):
            costura = form.checkbox("Verificar a armadura de costura • viga interna com laje nos dois lados")
            if costura:
                st.caption("Seção d-d da Figura L.2. Use armadura superior transversal contínua e ancorada dos dois lados. O cálculo considera apenas a altura da capa na área resistente, despreza a contribuição da chapa e as reduções favoráveis da demanda.")
                cs = st.columns(3)
                with cs[0]:
                    at_metro = campo("Área superior transversal por plano (mm²/m)",75)
                with cs[1]:
                    fys = campo("fy da armadura (MPa)",600,1)
                with cs[2]:
                    dens = campo("Massa específica do concreto (kg/m³)",2400,2000)
    with t3:
        a,b = st.columns(2)
        with a:
            st.subheader("ELU normal do Robot")
            unid = form.radio("Unidade dos momentos",["kN·m","kgf·m"],horizontal=True)
            conv = 1 if unid == "kN·m" else form.selectbox("Conversão de 1 kgf para N",[10.0,9.80665])/1000
            msd = campo(f"Momento positivo máximo de cálculo ({unid})",120/conv,0,"msd"+unid)*conv
            vsd = campo("Cortante máximo de cálculo em módulo (kN)",90)
            centro = form.checkbox("Momento máximo no meio do vão",value=True)
            xmax = vao/2 if centro else campo("Distância do apoio esquerdo a M máximo (mm)",vao/2,1)
            st.caption("Use resultantes da seção composta. Em casca com offset, componha a flexão e o binário axial do aço e da laje em um único eixo de referência. O momento isolado da barra representa somente uma parcela.")
            crit = form.checkbox("Há cargas concentradas em seções intermediárias")
            criticas = []
            mra = None
            if crit:
                mra = campo(f"Ma,Rd do perfil isolado para FLA ({unid})",100/conv,0.01,"mra"+unid)*conv
                qtd = form.number_input("Número de seções críticas adicionais",0,30,1)
                for j in range(qtd):
                    x = campo(f"Seção {j+1} • x desde o apoio esquerdo (mm)",vao/4,0.01)
                    m = campo(f"Seção {j+1} • momento da mesma combinação ({unid})",80/conv,0,"mcrit"+str(j)+unid)*conv
                    criticas.append((x,m))
                st.caption("Inclua as seções das cargas em ambos os lados. Se a carga estiver exatamente na seção de M máximo, ela já está coberta pela verificação principal.")
        with b:
            st.subheader("Construção e serviço")
            tipo = form.selectbox("Condição construtiva",["Esforços relevantes no aço antes da cura","Escorada conforme L.1.1.2 g"])
            escorada = tipo.startswith("Escorada")
            st.caption("Para adotar a condição escorada da norma, o aço deve ficar praticamente sem solicitação até a retirada das escoras, após o concreto atingir 75% de fck. Considere os apoios provisórios reais na análise da concretagem.")
            checar_obra = form.checkbox("Conferir esforços da fase de concretagem com resistências do perfil isolado")
            checks_obra = []
            if checar_obra:
                st.caption("Extraia os máximos de cada sinal do modelo de execução. Informe as resistências do aço verificadas considerando comprimentos destravados e contenções da fase. Resistências em módulo.")
                for sinal in ("positivo", "negativo"):
                    mm = campo(f"Construção • M {sinal} ({unid}, módulo)",0)
                    if mm > 0:
                        mr = campo(f"Construção • MRd {sinal} do aço ({unid})",100/conv,0.01)
                        checks_obra.append((f"Construção • momento {sinal}",mm*conv,mr*conv,"kN·m","Seção 5 / L.1.1.2"))
                vc = campo("Construção • máximo |VSd| (kN)",0)
            st.write("Para ELS, informe momentos da combinação rara na mesma seção. Separe as parcelas de curta e longa duração da combinação.")
            serv = form.checkbox("Inserir momentos de serviço por fase")
            momentos = []
            if serv:
                for tag in ["Pré-cura no perfil","Pós-cura de curta duração","Pós-cura de longa duração"]:
                    momentos.append(campo(f"{tag} ({unid})",0,0,tag+unid)*conv)
            flecha = form.checkbox("Conferir flecha relativa obtida no Robot")
            if flecha:
                delta = campo("Flecha relativa compatível com a combinação (mm)",0)
                delta_lim = campo("Limite aplicável à flecha verificada (mm)",vao/350,0.01)
                st.caption("Use a deformada relativa à corda dos apoios, na mesma posição, incluindo os incrementos por fase e a retirada das escoras quando aplicável.")
    # O JSON moderno registra todos os campos ativos, incluindo as unidades originais.
    validar_importacao(form)
    st.session_state["ultimo_formulario"] = form.valores.copy()
    caso_json={"formato":FORMATO,"versão":VERSAO,"formulario":form.valores}
    arquivo_base=re.sub(r"[^\w.-]+","_",obra).strip("_.")[:70] or "viga_mista"

    def baixar_json(dados):
        st.download_button("Exportar caso em JSON",json.dumps(dados,ensure_ascii=False,indent=2),
                           arquivo_base+".json","application/json",on_click="ignore")

    with t4:
        if fu is None:
            st.info("Informe a resistência do pino CISER no campo do certificado para calcular.")
            baixar_json(caso_json)
            st.stop()
        caso = Caso(p,vao,fy,fck,ec,hf,altura,*larguras,bf,paralelo,19,fu,instalado,comercial,cob,
                    grupo,emh,passo,primeira,afast,sobre,fix,msd,vsd,xmax,escorada)
        try:
            r = verifica(caso)
            checks = list(r["checks"])
            if costura:
                checks.extend(costura_transversal(caso,r,at_metro,fys,dens))
            if checar_obra:
                checks.extend(checks_obra)
                checks.append(("Construção • cortante do aço",vc,r["vrd"],"kN","5.4.3"))
            for x,m in criticas:
                requer, instalado_trecho = secao_critica(caso,r,x,m,mra)
                checks.append((f"Conectores até x = {x:g} mm",requer,instalado_trecho,"un.","L.4.3.1"))
        except ValueError as erro:
            st.error(str(erro))
            baixar_json(caso_json)
            st.stop()
        with t1:
            corte = desenhar_secao(caso)
            st.image(corte,caption="Seção mista no eixo da estação de pinos",width="stretch")
        with t2:
            nervura = desenhar_nervura(caso,pitch)
            st.image(nervura,caption="Corte perpendicular às nervuras no pino. Inclinação da chapa e posição lateral esquemáticas.",width="stretch")
            elevacao = desenhar_distribuicao(caso,r["posicoes"],r["ne"],r["nd"])
            st.image(elevacao,caption="Distribuição longitudinal das estações entre os apoios",width="stretch")
        if serv:
            wa = p.inercia/(p.d/2)
            tensao = 1e6*sum(m/w for m,w in zip(momentos,[wa,r["curta"].wef,r["longa"].wef]))
            checks.append(("Tração de serviço na mesa inferior",tensao,fy,"MPa","L.1.2.3 / L.2.3.2"))
        if flecha:
            checks.append(("Flecha relativa informada",delta,delta_lim,"mm","Anexo B / projeto"))
        atendem = all(sol <= disp+1e-9 for _,sol,disp,_,_ in checks)
        if atendem:
            st.success("APROVADO nas verificações executadas. Consulte os itens complementares abaixo.")
        else:
            st.error("REPROVADO nas verificações executadas. Consulte os critérios que excederam os limites antes de adotar a rigidez.")
        cols = st.columns(3)
        for col, (rot, v, und) in zip(cols,[("MRd positivo",r["mrd"],"kN·m"),("QRd por pino",r["q"],"kN"),("Interação η",100*r["eta"],"%")]):
            col.metric(rot, f"{numero(v,1)} {und}")
        tabela = [{"Verificação":l,"Solicitante ou requerido":numero(s),"Resistente ou disponível":numero(d),"Unidade":u,
                   "Resultado":"Atende" if s<=d+1e-9 else "Não atende","Referência":ref} for l,s,d,u,ref in checks]
        st.dataframe(tabela,hide_index=True,width="stretch")
        st.subheader("Propriedades para o modelo de barras")
        st.caption("Inércia efetiva do eixo forte referida ao aço, com E = 200 GPa. A geometria da laje entra uma única vez. Em um modelo com casca compatível e excentricidade, use a inércia do aço na barra.")
        st.table([{"Fase":"Pré-cura • perfil isolado","I (cm⁴)":numero(p.inercia/1e4,1),"I / Ia":"1,00"},
                  *[{"Fase":fase,"I (cm⁴)":numero(r[k].ief/1e4,1),"I / Ia":numero(r[k].ief/p.inercia)} for k,fase in [("curta","Pós-cura • curta duração"),("longa","Pós-cura • longa duração")]]])
        st.write(f"**{r['ne']} pinos** à esquerda e **{r['nd']} pinos** à direita de M máximo. Total instalado: **{r['n_total']}**. Para interação completa, cada trecho necessita de **{r['n_integral']}** pinos com o QRd calculado.")
        with st.expander("Memória numérica",expanded=False):
            st.write(f"b efetiva = {numero(r['b'])} mm · capa = {numero(r['tc'])} mm · bloco comprimido a = {numero(r['bloco'])} mm.")
            st.write(f"Rg = {numero(r['rg'])} · Rp = {numero(r['rp'])} · ramo concreto = {numero(r['qc'])} kN · ramo aço = {numero(r['qs'])} kN.")
            st.write(f"Fhd = {numero(r['fhd'])} kN · η mínimo = {numero(100*r['eta_min'])}% · γa1 = 1,10 · γc = 1,40 · γcs = 1,25.")
            st.write("Ief = Ia + √η (Itr − Ia). O cálculo de Itr despreza concreto tracionado. A razão modular de longa duração equivale a três vezes a de curta duração.")
            st.write("Posições das estações desde o apoio esquerdo, em mm:", ", ".join(f"{x:g}" for x in r["posicoes"]))
        pendencias = ["Dimensionar armadura de costura, ancoragens e, para vigas de borda, laços e afastamentos (L.1.3).",
                      "Verificar a fase de montagem no modelo do aço com as escoras e os travamentos reais, inclusive FLT e esforços locais.",
                      "Verificar a própria laje (Anexo N), fissuração e vibração conforme aplicáveis. Conferir soldagem, durabilidade e detalhamento."]
        if bordas:
            pendencias[0] = "Viga de borda. Conferir costura, ancoragem e distância da borda livre ao eixo do pino extremo (mínimo de 114 mm para Ø19). Para distância inferior a 300 mm, dimensionar a armadura em laço conforme L.1.3.7."
        if costura:
            pendencias[0] = "Conferir a ancoragem e disposição da armadura de costura. A checagem numérica se refere ao mecanismo d-d de viga interna."
        if not serv:
            pendencias.append("A tensão de serviço por fase depende dos momentos da combinação rara.")
        if not flecha:
            pendencias.append("A flecha depende da combinação ELS e dos incrementos de deslocamento no modelo.")
        st.write("**Verificações complementares para a memória de cálculo**")
        for item in pendencias:
            st.write("• "+item)
        dados = {**caso_json,"viga":obra,"norma":"NBR 8800:2024 + Errata 1:2025","perfil":nome,
                 "deck":deck,"espessura_chapa_mm":esp,"pino":marca,"fonte_deck":fonte_deck,"fonte_pino":ficha["fonte"],
                 "entrada_mm_MPa_kNm_kN":asdict(caso),"verificações":tabela,"I_curta_cm4":r["curta"].ief/1e4,
                 "I_longa_cm4":r["longa"].ief/1e4,"estações_mm":r["posicoes"],"seções_críticas":criticas,
                 "costura":dict(At_mm2_m=at_metro,fy_MPa=fys,densidade_kg_m3=dens) if costura else None,
                 "construção":checks_obra if checar_obra else None,"Ma_Rd_FLA_kNm":mra,"momentos_ELS_kNm":momentos,"verificações_complementares":pendencias}
        st.subheader("Arquivos do caso")
        baixar_json(dados)
        nivel=st.radio("Memória de cálculo",["Simplificada","Detalhada","Completa"],horizontal=True)
        blocos=conteudo(caso,r,checks,dados,pendencias,(corte,elevacao,nervura),nivel)
        arq=f"{arquivo_base}_MC_{nivel.lower()}"
        cpdf,cdocx=st.columns(2)
        if nivel!="Completa":
            cpdf.download_button("Baixar memória em PDF",partial(pdf,blocos),arq+".pdf","application/pdf",on_click="ignore")
        (cpdf if nivel=="Completa" else cdocx).download_button("Baixar memória em Word",partial(word,blocos),arq+".docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",on_click="ignore")


with st.expander("Abrir caso em JSON"):
    arquivo=st.file_uploader("Arquivo do Viga Mista LRO",type=["json"],max_upload_size=1)
    if st.button("Importar caso",disabled=arquivo is None):
        try:
            iniciais,avisos=ler_caso(arquivo.getvalue())
        except ValueError as erro:
            st.error(str(erro))
        else:
            st.session_state["antes_da_importacao"]=st.session_state.get("ultimo_formulario",{}).copy()
            st.session_state["iniciais"]=iniciais
            st.session_state["revisao"]=st.session_state.get("revisao",0)+1
            st.session_state["avisos_importacao"]=avisos
            st.session_state["conferir_json"]="legado" if avisos else "integral"
            st.rerun()
if erro_importacao := st.session_state.pop("erro_importacao",None):
    st.error(erro_importacao)
for aviso in st.session_state.get("avisos_importacao",[]):
    st.warning(aviso)
form=Formulario(st,st.session_state.get("iniciais",{}),st.session_state.get("revisao",0))
try:
    exibir(form)
except ImportacaoInvalida as erro:
    st.session_state["erro_importacao"]=str(erro)+" O caso anterior foi preservado."
    st.session_state["iniciais"]=st.session_state.pop("antes_da_importacao",st.session_state.get("ultimo_formulario",{}))
    st.session_state.pop("conferir_json",None)
    st.session_state.pop("avisos_importacao",None)
    st.session_state["revisao"]=st.session_state.get("revisao",0)+1
    st.rerun()
st.divider()
st.caption("Desenvolvido por LRO Soluções de Engenharia LTDA. · "+VERSAO)
