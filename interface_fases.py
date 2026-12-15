"""Entradas locais por trecho e por fase. O Robot fornece os esforços da análise global."""
import streamlit as st

from calculo import cortante_aco
from fases import (CENTRAL, CENTRO, CONTINUA, CRITICO, DIST_MCR, DIST_SIMPL, EXTERNO, GERAL,
                   METODOS, TOPO, TRACIONADA, UNIFORME, negativo_misto, resistencia_aco)

BIAP = "Biapoiada"
FIXA = "Engastada / tramo contínuo com momentos negativos"
ACO = "Perfil de aço isolado"
MISTA = "Perfil e armadura longitudinal ancorada"


def entrada(form, titulo, chave, minimo=0.0):
    return form.number_input(titulo, min_value=float(minimo), value=None, key=chave, format="%.3f",
                             placeholder="Informar dado de projeto")


def momento(form, titulo, chave, unid, conv, minimo=0.0):
    valor = entrada(form, f"{titulo} ({unid}, módulo)", chave+"/"+unid, minimo)
    return None if valor is None else valor*conv


def trecho_aco(form, p, nome, fy, titulo, chave, unid, conv, msd, mesa):
    st.caption(f"Mesa comprimida neste trecho: {mesa}.")
    metodos = METODOS + ([TRACIONADA] if mesa=="inferior" else [])
    metodo = form.selectbox("Condição de estabilidade • "+titulo, ["Selecionar condição",*metodos], key=chave+"/estabilidade")
    opt = {}
    extras = {}
    if metodo in (CENTRO, TOPO, TRACIONADA):
        opt["lb"] = entrada(form, "Lb entre contenções efetivas (mm) • "+titulo, chave+"/lb", .01)
        st.caption("Modelo de garfos nos limites do trecho, com contenção lateral e à torção e empenamento livre. "
                   "O ponto de momento nulo, a escora vertical e a divisão da barra no Robot só delimitam Lb se houver contenção eficaz.")
        if metodo == TRACIONADA:
            st.caption("5.4.2.4 a · mesa superior continuamente contida e tracionada em pelo menos uma extremidade. Forças transversais para baixo, em direção à mesa livre. Use sinal negativo quando a mesa inferior estiver comprimida.")
            if chave.startswith("final/"):
                st.caption("Meça Lb desde este apoio até a outra contenção. Se for o vão inteiro, M2 é o momento assinado do apoio oposto. O maior momento de compressão da mesa livre será usado como M1 no cálculo.")
            else:
                st.caption("Informe em |M1| o momento no extremo que mais comprime a mesa livre.")
            opt["m1"]=-msd
            for id_,simbolo in (("m2","M2 na outra extremidade"),("mcl","MCL no centro de Lb")):
                v = form.number_input(f"{simbolo} ({unid}, com sinal) • "+titulo,value=None,format="%.3f",key=chave+"/"+id_+"/"+unid)
                opt[id_] = None if v is None else v*conv
        elif metodo == CENTRO:
            opt["cb"] = form.number_input("Cb do trecho • "+titulo, min_value=.01, value=1.0,key=chave+"/cb",
                help="1,00 para momento uniforme ou escolha conservadora nas condições de 5.4.2.3. Para carga gravitacional acima da meia altura sem contenção, use a opção de carga superior.")
        else:
            padrao = form.selectbox("Diagrama entre contenções • "+titulo,[GERAL,UNIFORME,CENTRAL],key=chave+"/diagrama")
            extras["diagrama"]=padrao
            st.markdown("[Diagramas e coeficientes C1 e C2 · NCCI SN003b](https://steelconstruction.info/upload/Wiki-Files/0/0f/SN003b.pdf)")
            if padrao == GERAL:
                opt["cb"] = entrada(form,"C1 do diagrama real • "+titulo,chave+"/c1",.01)
                opt["c2"] = entrada(form,"C2 do diagrama real • "+titulo,chave+"/c2")
            else:
                opt["cb"],opt["c2"] = (1.127,.454) if padrao==UNIFORME else (1.348,.630)
                st.caption("Coeficientes de SN003b, tabela 3.2, para trecho simplesmente apoiado com a carga indicada.")
            opt["zg"] = entrada(form,"Altura da linha de carga acima do centro de cisalhamento (mm) • "+titulo,chave+"/zg")
            if p: st.caption(f"Na face superior deste perfil de mesas iguais, zg = {p.d/2:g} mm." if p.bi==p.bf and p.ti==p.tf else "Meça zg desde o centro de cisalhamento.")
    elif metodo == CRITICO:
        opt["mcr"] = momento(form,"Mcr elástico do trecho • "+titulo,chave+"/mcr",unid,conv,.001)
        st.caption("Inclua vínculos, posição das cargas e diagrama real. Mcr é o momento crítico elástico do modo lateral da viga.")
    elif metodo == EXTERNO:
        opt["mrd"] = momento(form,"MRd do aço incluindo instabilidades • "+titulo,chave+"/mrd",unid,conv,.001)
    elif metodo == CONTINUA:
        st.caption("Adote esta condição somente se o sistema de contenção da mesa comprimida tiver resistência e rigidez verificadas para esta fase.")
        referencia = form.text_input("Referência da contenção verificada • "+titulo, "",
                                    key=chave+"/prova_contencao",help="Indique o detalhe ou a verificação da contenção física.")
        if not referencia.strip():
            return None
        extras["referencia_contencao"] = referencia.strip()
    if msd is None or p is None or metodo not in metodos or any(v is None for v in opt.values()):
        return None
    if metodo == TRACIONADA and chave.startswith("final/") and opt["m2"] < opt["m1"]:
        # O extremo que governa pode ser o oposto ao apoio onde começou a leitura.
        extras["m_outro"] = opt["m2"]
        opt["m1"], opt["m2"] = opt["m2"], opt["m1"]
        st.caption("O outro extremo governa a compressão da mesa livre. Para a FLT do trecho, os extremos foram reordenados conforme 5.4.2.4 a.")
    dados = resistencia_aco(p,nome,fy,metodo,**opt)
    return dict(**dados, **extras, titulo=titulo, msd=msd, mesa=mesa)


def concretagem(form,p,nome,fy,unid,conv):
    st.caption("Informe o esforço de cada sinal e sua condição de estabilidade no mesmo trecho e combinação. "
               "Registre outros trechos se o maior M e o maior Lb ocorrerem em locais diferentes. Zero explícito indica ausência desse sinal.")
    checks, detalhes, faltas = [], [], []
    for sinal,mesa in (("positivo","superior"),("negativo","inferior")):
        n = form.number_input("Trechos a verificar • momento "+sinal,1,10,1,key="obra/"+sinal+"/n")
        for i in range(n):
            titulo = f"Construção • momento {sinal} • trecho {i+1}"
            chave = f"obra/{sinal}/{i}"
            msd = momento(form,titulo,chave+"/msd",unid,conv)
            if msd is None:
                faltas.append(titulo+" — informar esforço ou zero.")
            elif msd > 0:
                try:
                    linha = trecho_aco(form,p,nome,fy,titulo,chave,unid,conv,msd,mesa)
                except ValueError as erro:
                    linha = None
                    st.warning(str(erro))
                if linha is None:
                    faltas.append(titulo+" — completar a resistência e as contenções.")
                else:
                    detalhes.append(linha)
                    checks.append((titulo,msd,linha["mrd"],"kN·m","5.4.2 / Anexo D"))
    v = entrada(form,"Construção • máximo |VSd| (kN)","obra/vsd")
    if v is None or p is None:
        faltas.append("Construção • informar o cortante do modelo de execução.")
    else:
        checks.append(("Construção • cortante do aço",v,cortante_aco(p,fy),"kN","5.4.3"))
    if form.checkbox("Verificar flecha durante a concretagem (ELS)",key="obra/els"):
        delta = entrada(form,"Flecha relativa na concretagem (mm)","obra/flecha")
        limite = entrada(form,"Limite de flecha na concretagem (mm)","obra/limite_flecha",.001)
        if delta is None or limite is None:
            faltas.append("Concretagem • falta flecha ou limite de serviço.")
        else:
            checks.append(("Construção • flecha relativa",delta,limite,"mm","ELS / limite de projeto"))
    if checks:
        st.write("**Concretagem · resultados disponíveis**")
        for titulo,s,d,u,_ in checks:
            if titulo == "Construção • flecha relativa":
                continue  # A confirmação da origem vem após reunir o formulário completo.
            valores=f"{s:.2f} / {d:.2f}".replace(".",",")
            st.write(f"{titulo} · {valores} {u} · **{'ATENDE' if s<=d+1e-9 else 'NÃO ATENDE'}**")
    return checks, detalhes, faltas


def apoio(form,p,nome,fy,lado,unid,conv):
    titulo = "Momento negativo • apoio "+lado
    chave = "final/"+lado
    msd = momento(form,titulo,chave+"/msd",unid,conv)
    if msd is None or msd == 0:
        return {"titulo":titulo,"msd":msd}
    modo = form.selectbox("Seção resistente • apoio "+lado,[ACO,MISTA],key=chave+"/sec")
    if modo == ACO:
        linha = trecho_aco(form,p,nome,fy,titulo,chave,unid,conv,msd,"inferior")
        return {"titulo":titulo,"msd":msd,"aco":linha}
    st.caption("Informe a armadura efetivamente ancorada e contínua, dentro da largura efetiva sobre o apoio segundo L.2.2.2. Use análise elástica sem redistribuição, ligação com continuidade e interação completa na região negativa. Confira a ancoragem a partir do último conector do trecho (L.4.3.2 e NBR 6118).")
    area = entrada(form,"Área de armadura efetiva e ancorada (mm²) • "+lado,chave+"/as",.01)
    fys = form.number_input("fy da armadura longitudinal (MPa) • "+lado,min_value=1.,value=500.,key=chave+"/fys")
    cob = entrada(form,"Topo da laje ao eixo da armadura (mm) • "+lado,chave+"/c",.01)
    metodo = form.selectbox("Estabilidade com distorção • "+lado,[DIST_MCR,DIST_SIMPL],key=chave+"/dist")
    if metodo==DIST_SIMPL:
        st.caption("Vigas paralelas na mesma laje, contenção lateral das duas mesas nos apoios e tf/tw ≤ 3,5. Use Cdist da tabela L.1 ou L.2 para o diagrama real. Para outro diagrama, use Mcr com distorção.")
        coef = entrada(form,"Cdist do diagrama • "+lado,chave+"/cdist",.01)
        extra = {"cdist":coef}
    else:
        st.caption("Use o momento crítico de um modelo que permita distorção da seção e represente a rigidez da laje e da conexão.")
        extra = {"mcr":momento(form,"Mcr com distorção • "+lado,chave+"/mcr_dist",unid,conv,.001)}
    args=dict(area=area,fys=fys,cobr_eixo=cob,metodo=metodo,**extra)
    return {"titulo":titulo,"msd":msd,"mista":args}


def _numero(valor):
    return f"{valor or 0:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def _momento_texto(m, unid, conv):
    return f"{_numero(m/conv)} {unid}"


def _pontos_trecho(lado, lb, vao):
    # Coordenadas sempre referidas ao apoio esquerdo, inclusive no trecho direito.
    if lado == "esquerdo":
        return (("M2", lb), ("MCL", lb/2))
    return (("M2", vao-lb), ("MCL", vao-lb/2))


def _momento_conhecido(x, apoios, vao, ze, xmax, zd, msd):
    """Somente valores conhecidos do diagrama. Não interpola entre cargas."""
    for lado, pos in (("esquerdo", 0.), ("direito", vao)):
        if abs(x-pos) <= .001:
            momento_apoio = apoios.get(lado, {}).get("msd")
            if momento_apoio is not None:
                return -momento_apoio, "apoio " + lado
    for pos, valor, rotulo in ((ze, 0., "primeiro zero"), (zd, 0., "segundo zero"),
                               (xmax, msd, "máximo positivo")):
        if pos is not None and valor is not None and abs(x-pos) <= .001:
            return valor, rotulo
    return None, None


def orientar_apoios(form, apoios, vao, ze, xmax, zd, msd, unid, conv):
    """Mostra os valores conhecidos mesmo enquanto se preenchem M2 e MCL."""
    for lado in ("esquerdo", "direito"):
        chave = "final/"+lado
        lb = form.valores.get(chave+"/lb")
        if not lb or form.valores.get(chave+"/estabilidade") != TRACIONADA:
            continue
        if lb > vao + .001:
            st.caption(f"**Apoio {lado}** · Lb ultrapassa o vão de {_numero(vao)} mm. Confira as contenções ou use análise externa.")
            continue
        dicas = []
        for campo, x in _pontos_trecho(lado, lb, vao):
            valor, origem = _momento_conhecido(x, apoios, vao, ze, xmax, zd, msd)
            if valor is not None:
                dicas.append(f"{campo} = {_momento_texto(valor, unid, conv)} ({origem})")
            else:
                dicas.append(f"leia {campo} em x = {_numero(x)} mm a partir do apoio esquerdo")
        st.caption(f"**Apoio {lado}** · " + " · ".join(dicas))


def validar_diagrama_apoio(c, lado, dados, apoios, unid="kN·m", conv=1.):
    """Confronta os pontos de 5.4.2.4 a com a mesma combinação do tramo final."""
    lb = dados["lb"]
    if lb > c.vao + .001:
        raise ValueError(f"Apoio {lado} • Lb ultrapassa o vão de {_numero(c.vao)} mm. Para um trecho que abrange outros vãos, use a análise externa de estabilidade.")
    leituras = {"M2": dados.get("m_outro", dados["m2"]), "MCL": dados["mcl"]}
    # Campos de momento com três casas na unidade escolhida.
    tolerancia = .0005 * conv + 1e-9
    for campo, x in _pontos_trecho(lado, lb, c.vao):
        lido = leituras[campo]
        esperado, origem = _momento_conhecido(x, apoios, c.vao, c.nulo_esq, c.x_max, c.fim_positivo, c.msd)
        local = f"Apoio {lado} • {campo} em x = {_numero(x)} mm"
        if esperado is not None:
            if abs(lido-esperado) > tolerancia or lido*esperado < 0:
                raise ValueError(f"{local} deve ser {_momento_texto(esperado, unid, conv)} ({origem}). Confira o sinal e a combinação.")
        elif c.nulo_esq < x < c.fim_positivo:
            if lido <= 0 or lido > c.msd + tolerancia:
                raise ValueError(f"{local} está entre os zeros. Informe um momento positivo de até {_momento_texto(c.msd, unid, conv)}.")
        elif lido >= 0:
            raise ValueError(f"{local} está na região negativa. Confira o sinal, o trecho destravado e os zeros da combinação.")
        else:
            # O modelo de tramo pressupõe máximos negativos nos respectivos apoios.
            extremo = "esquerdo" if x < c.nulo_esq else "direito"
            limite = apoios.get(extremo, {}).get("msd")
            if limite is not None and -lido > limite + tolerancia:
                raise ValueError(f"{local} supera em módulo o momento do apoio {extremo}, {_momento_texto(-limite, unid, conv)}. Confira o diagrama da combinação.")
    outro = "direito" if lado == "esquerdo" else "esquerdo"
    oposto = apoios.get(outro, {}).get("aco") or {}
    if abs(lb-c.vao) <= .001:
        if apoios.get(outro, {}).get("msd") is None:
            raise ValueError(f"Apoio {lado} • informe o momento no apoio {outro} para conferir M2.")
        if (oposto.get("metodo") == TRACIONADA and abs(oposto["lb"]-c.vao) <= .001
                and abs(dados["mcl"]-oposto["mcl"]) > tolerancia):
            raise ValueError("MCL difere entre os apoios. Ambos os trechos cobrem o vão inteiro e têm o mesmo centro.")


def resultados_apoio(c,r,nome,lado,entrada,apoios=None,unid="kN·m",conv=1.):
    titulo,msd=entrada["titulo"],entrada["msd"]
    if msd == 0:
        return [],None
    dados = entrada.get("aco")
    checks = []
    if "mista" in entrada and all(v is not None for v in entrada["mista"].values()):
        dados = negativo_misto(c,r,nome,lado,**entrada["mista"])
        checks.append(("Interação completa • apoio "+lado,dados["exigidos"],dados["pinos"],"un.","L.2.4.2 / L.4.3"))
    if msd is None or dados is None:
        raise ValueError("Completar solicitação e estabilidade do apoio "+lado+".")
    if dados["metodo"] == TRACIONADA:
        validar_diagrama_apoio(c, lado, dados, apoios or {}, unid, conv)
        msd = -dados["m1"]
    dados=dict(dados,titulo=titulo,msd=msd,mesa="inferior")
    ref = "L.2.4 / L.2.5" if "mista" in entrada else "L.1.1.2 d / 5.4.2"
    checks.append((titulo,msd,dados["mrd"],"kN·m",ref))
    return checks,dados
