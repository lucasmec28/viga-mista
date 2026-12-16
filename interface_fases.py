"""Entradas locais por trecho e por fase. O Robot fornece os esforços da análise global."""
import streamlit as st

from calculo import cortante_aco
from cortantes import MINIMO_OBRA, corte_obra
from formatacao import par
from equilibrio import aviso_ordenada, conferir_cortante_obra, cb_do_trecho, limite_cb_parcial, extremo_oposto, ordenada_l1
from equilibrio import conflito_cargas_l1, teto_cb_obra
from fases import (CENTRAL, CENTRO, CONTINUA, CRITICO, DIST_MCR, DIST_SIMPL, EXTERNO, GERAL,
                   METODOS, TOPO, TRACIONADA, UNIFORME, cdist_l1, limite_fla, limites_locais, negativo_misto, resistencia_aco)

from fases import tracao_armadura, pinos_apoio, secao_negativa
from materiais import classe_armadura

BIAP = "Biapoiada"
FIXA = "Engastada / tramo contínuo com momentos negativos"
ACO = "Perfil de aço isolado"
MISTA = "Perfil e armadura longitudinal ancorada"


def entrada(form, titulo, chave, minimo=0.0):
    return form.number_input(titulo, min_value=float(minimo), value=None, key=chave, format="%.3f",
                             placeholder="Informar dado de projeto")


def momento(form, titulo, chave, unid, conv, minimo=0.0):
    return form.momento(f"{titulo} ({unid}, módulo)", chave+"/", unid, conv,
                        minimo=0.0 if not minimo else 1e-9 / conv)


def trecho_aco(form, p, nome, fy, titulo, chave, unid, conv, msd, mesa, *, leituras=None):
    st.caption(f"Mesa comprimida neste trecho: {mesa}.")
    metodos = METODOS + ([TRACIONADA] if mesa=="inferior" else [])
    metodo = form.selectbox("Condição de estabilidade • "+titulo, ["Selecionar condição",*metodos], key=chave+"/estabilidade")
    opt = {}
    extras = {}
    if metodo in (CENTRO, TOPO, TRACIONADA):
        opt["lb"] = entrada(form, "Lb entre contenções efetivas (mm) • "+titulo, chave+"/lb", .01)
        st.caption("Modelo de garfos nos limites do trecho, com contenção lateral e à torção e empenamento livre. "
                   "O ponto de momento nulo, a escora vertical e a divisão da barra no Robot só delimitam Lb se houver contenção eficaz.")
        if chave.startswith("final/"):
            st.caption("Meça Lb do apoio até a primeira contenção efetiva da mesa inferior. Se houver compressão além dela, confira também os trechos internos abaixo dos apoios.")
        if metodo == TRACIONADA:
            st.caption("5.4.2.4 a · mesa superior continuamente contida e tracionada em pelo menos uma extremidade. Forças transversais para baixo, em direção à mesa livre. Use sinal negativo quando a mesa inferior estiver comprimida.",
                       help="Sem binário intermediário, o cortante médio entre leituras sucessivas "
                       "de momento não pode crescer ao avançar pelo trecho. Um binário é um momento "
                       "aplicado que causa salto em M. Veja Engineering Statics, 8.5 e ABNT NBR 8800, 5.4.2.4 a.")
            if chave.startswith("final/"):
                st.caption("Se Lb for o vão inteiro, M2 é o momento assinado do apoio oposto. O maior momento de compressão da mesa livre será usado como M1 no cálculo.")
            else:
                st.caption("Informe em |M1| o momento no extremo que mais comprime a mesa livre. "
                           "Se M2 ou MCL for positivo, inclua o trecho de momento positivo da mesma combinação na concretagem.")
            opt["m1"]=-msd
            anterior = st.session_state.get("ultimo_formulario", {})
            vao = "Vão da viga entre eixos de apoio (mm)"
            mudou = (anterior.get(chave+"/lb") != opt["lb"] or
                     (chave.startswith("final/") and anterior.get(vao) != form.valores.get(vao)))
            if mudou and not st.session_state.get("conferir_json"):
                limpos = [k.upper() for k in ("m2","mcl") if form.limpar_leitura_anterior(chave+"/"+k+"/")]
                if limpos:
                    st.warning("O trecho mudou. Leia novamente " + " e ".join(limpos) +
                               " nas posições atuais do diagrama de momentos.")
            for id_,simbolo in (("m2","M2 na outra extremidade"),("mcl","MCL no centro de Lb")):
                opt[id_] = form.momento(f"{simbolo} ({unid}, com sinal) • "+titulo,
                                        chave+"/"+id_+"/", unid, conv)
            if leituras is not None:
                leituras.update(opt, metodo=metodo, mesa=mesa, titulo=titulo, msd=msd)
        elif metodo == CENTRO:
            opt["cb"] = form.number_input("Cb do trecho • "+titulo, min_value=.01, value=1.0,key=chave+"/cb",
                format="%.6f", step=.01,
                help="1,00 para momento uniforme ou escolha conservadora nas condições de 5.4.2.3. "
                "Sem binário, o app confere se o cortante permite as ordenadas de momento nos quartos de Lb. "
                "Entre o apoio e o zero, se |ΔM|/Δx atingir o máximo de |VSd|, o momento é linear. "
                "Veja Engineering Statics, seção 8.5, e NBR 8800, 5.4.2.3 a. "
                "Ao confirmar a carga uniforme da Tabela L.1 no outro apoio, o cálculo limita Cb pelo "
                "diagrama do trecho. Para carga gravitacional acima da meia altura sem contenção, use a opção de carga superior.")
        else:
            padrao = form.selectbox("Diagrama entre contenções • "+titulo,[GERAL,UNIFORME,CENTRAL],key=chave+"/diagrama",
                                    help="A tabela 3.2 de SN003b pressupõe, nos dois casos simples aqui disponíveis, "
                                         "carga para baixo aplicada acima do centro de cisalhamento e flexão positiva. "
                                         "Para momento negativo, confira o sentido da carga e os momentos de extremidade.")
            extras["diagrama"]=padrao
            st.markdown("[Diagramas e coeficientes C1 e C2 · NCCI SN003b](https://steelconstruction.info/upload/Wiki-Files/0/0f/SN003b.pdf)")
            if padrao == GERAL:
                opt["cb"] = entrada(form,"C1 do diagrama real • "+titulo,chave+"/c1",.01)
                opt["c2"] = entrada(form,"C2 do diagrama real • "+titulo,chave+"/c2")
                if opt["c2"] == 0:
                    st.warning("C2 igual a zero elimina o efeito da altura de aplicação. Para carga uniforme simples, "
                               "selecione o diagrama tabelado. Para outro caso, justifique a análise ou informe Mcr.")
                    opt["ref_c2"] = form.text_input("Justificativa e referência de C2 nulo • "+titulo, "",
                        key=chave+"/ref_c2", help="Indique como a altura de aplicação foi considerada e a origem dos "
                        "coeficientes. Consulte a NBR 8800, 5.4.2.3 e o NCCI SN003b, equação 2 e Tabela 3.2.")
            else:
                opt["cb"],opt["c2"] = (1.127,.454) if padrao==UNIFORME else (1.348,.630)
                st.caption("SN003b, Tabela 3.2 · selecione este diagrama somente se o trecho de comprimento Lb "
                           "for simplesmente apoiado, com momentos nulos nos dois extremos e a carga indicada "
                           "para baixo. Se Lb for apenas parte do vão com outro diagrama, informe C1 e C2 da análise.")
            opt["zg"] = entrada(form,"Altura da linha de carga acima do centro de cisalhamento (mm) • "+titulo,chave+"/zg")
            if p:
                face = f"{p.d/2:g}".replace(".", ",")
                st.caption(f"Na face superior deste perfil de mesas iguais, zg = {face} mm." if p.bi==p.bf and p.ti==p.tf else "Meça zg desde o centro de cisalhamento.")
            if padrao != GERAL and mesa == "inferior":
                raise ValueError("O diagrama simples com carga para baixo e momentos nulos nas extremidades é incompatível "
                                 "com momento negativo. Confira o sinal. Para momentos de extremidade, informe C1 e C2 "
                                 "do diagrama real. Para carga ascendente na face superior, informe Mcr ou MRd da análise específica.")
    elif metodo == CRITICO:
        opt["mcr"] = momento(form,"Mcr elástico do trecho • "+titulo,chave+"/mcr",unid,conv,.001)
        st.caption("Inclua vínculos, posição das cargas e diagrama real. Mcr é o momento crítico elástico do modo lateral da viga.")
    elif metodo == EXTERNO:
        opt["mrd"] = momento(form,"MRd do aço incluindo instabilidades • "+titulo,chave+"/mrd",unid,conv,.001)
        if p is not None and (p.bf!=p.bi or p.tf!=p.ti):
            st.warning("Mesas desiguais • confirme o domínio da Tabela D.1 e D.2.8 i para a mesa comprimida "
                       "deste trecho. Identifique na referência o método de estabilidade adotado e justifique "
                       "a alternativa se a seção estiver fora do domínio. O app não calcula a FLT nesse modo.")
        extras["origem_resistencia"] = form.text_input("Referência do MRd de projeto • "+titulo, "",
            key=chave+"/ref_mrd", help="Indique a memória, a revisão e o trecho. Verifique flambagem local da mesa "
            "(FLM), da alma (FLA) e lateral com torção (FLT). Consulte a NBR 8800, 5.4.2 e Anexos D e E.").strip()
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
    if metodo == EXTERNO:
        st.caption(f"Limite de seção calculável no app • {_momento_texto(dados['teto_aco'],unid,conv)}. "
                   + dados["criterio_flm"] + " Confira a FLT do trecho no projeto.")
        if not extras["origem_resistencia"]:
            raise ValueError("Informe a referência do MRd de projeto para o trecho.")
    return dict(**dados, **extras, titulo=titulo, msd=msd, mesa=mesa)


def _falha_local(form,chave,p,nome,fy,msd,titulo):
    """Mesmo sem MRd válido, um teto conhecido pode demonstrar uma reprovação."""
    # O perfil isolado não pode resistir além do teto local, qualquer que
    # seja o método escolhido para a estabilidade. Não inferir aprovação.
    if p is None or msd is None:
        return None
    try:
        limites = limites_locais(p,nome,fy)
    except ValueError:
        return None
    if msd <= limites["teto_aco"]+1e-9:
        return None
    teto = limites["teto_aco"]
    crit = "teto da seção"
    if teto < limite_fla(p,nome,fy):
        crit = "teto por FLM" if teto == limites["mrd_flm"] else "teto por FLA"
    return (titulo+" • "+crit+" (MRd de projeto pendente)",msd,teto,"kN·m","5.4.2 e D.2.2")


def _referencia_cb(form, dados, chave, faltas):
    """Um fator favorável sem diagrama conhecido requer rastreabilidade."""
    if dados["cb"] == 1.:
        dados["origem_cb"] = "Cb unitário • valor conservador da opção de meia altura."
        return
    ref = form.text_input("Origem de Cb • "+dados["titulo"], "", key=chave+"/ref_cb",
        help="Indique a combinação, o trecho, a memória de cálculo e o método. Confira o máximo e "
        "os momentos nos quartos de Lb na ABNT NBR 8800, 5.4.2.3 a. Para uma análise específica "
        "de estabilidade, use a opção de Mcr.").strip()
    if ref:
        dados["origem_cb"] = "Cb informado • 5.4.2.3 a • "+ref
    else:
        dados["origem_cb"] = "Cb informado • origem pendente."
        if faltas is not None:
            faltas.append(dados["titulo"]+" • informe a origem de Cb acima de 1,00 ou adote 1,00.")


def concretagem(form,p,nome,fy,unid,conv, *, confirmar_binario=None, recuperar_trechos=None):
    st.caption("Informe o esforço de cada sinal e sua condição de estabilidade no mesmo trecho e combinação. "
               "Registre outros trechos se o maior M e o maior Lb ocorrerem em locais diferentes. Zero explícito indica ausência desse sinal.")
    checks, detalhes, faltas = [], [], []
    momentos_obra = []
    diagramas_parciais = []
    for sinal,mesa in (("positivo","superior"),("negativo","inferior")):
        n = form.number_input("Trechos a verificar • momento "+sinal,1,10,1,key="obra/"+sinal+"/n")
        recuperados = recuperar_trechos(sinal, n) if recuperar_trechos else []
        if recuperados:
            st.info(f"Momento {sinal} recuperado nos trechos {', '.join(recuperados)}. "
                    "Confira os esforços e informe novamente as condições de estabilidade.")
        for i in range(n):
            titulo = f"Construção • momento {sinal} • trecho {i+1}"
            chave = f"obra/{sinal}/{i}"
            msd = momento(form,titulo,chave+"/msd",unid,conv)
            momentos_obra.append(msd)
            if msd is None:
                faltas.append(titulo+" — informar esforço ou zero.")
            elif msd > 0:
                leituras = {}
                try:
                    linha = trecho_aco(form,p,nome,fy,titulo,chave,unid,conv,msd,mesa,leituras=leituras)
                except ValueError as erro:
                    faltas.append(titulo+" — "+str(erro))
                    st.warning(str(erro))
                    linha = None
                else:
                    if linha is None:
                        faltas.append(titulo+" — completar a resistência e as contenções.")
                if linha is None:
                    falha = _falha_local(form,chave,p,nome,fy,msd,titulo)
                    if falha:
                        checks.append(falha)
                    if leituras:
                        # Mesmo sem FLT calculável, as ordenadas conhecidas podem
                        # ultrapassar a resistência local ou exigir cortante maior.
                        diagramas_parciais.append(leituras)
                        for campo in ("mcl","m2"):
                            valor = leituras[campo]
                            if valor is not None and valor < -msd:
                                falha = _falha_local(form,chave,p,nome,fy,-valor,titulo+" • "+campo.upper())
                                if falha:
                                    checks.append(falha)
                    # zg e a resistência à FLT não entram no equilíbrio dos
                    # dois diagramas simples. Não atribuir MRd a este trecho.
                    lb = form.valores.get(chave+"/lb")
                    padrao = form.valores.get(chave+"/diagrama")
                    if (mesa == "superior" and form.valores.get(chave+"/estabilidade") == TOPO
                            and lb and lb > 0 and padrao in (UNIFORME, CENTRAL)):
                        diagramas_parciais.append(dict(titulo=titulo,metodo=TOPO,mesa=mesa,
                                                       msd=msd,lb=lb,diagrama=padrao))
                    continue
                if linha["metodo"] == CENTRO:
                    _referencia_cb(form, linha, chave, faltas)
                detalhes.append(linha)
                ref = "MRd externo • conferir método e domínio" if linha["metodo"]==EXTERNO else "5.4.2 / Anexo D"
                checks.append((titulo,msd,linha["mrd"],"kN·m",ref))
    conferir_obra_assinada(detalhes+diagramas_parciais,checks,faltas,p,nome,fy,unid,conv)
    v = entrada(form,"Construção • máximo |VSd| (kN)","obra/vsd")
    # Cada sinal tem ao menos um trecho. Só a ausência explícita de ambos
    # em toda a obra permite testar o pico de |V| sem associá-lo a um trecho.
    if v is not None and v > 0 and all(m == 0 for m in momentos_obra):
        aviso = ("Construção • momentos positivo e negativo nulos em todos os trechos e |VSd| maior que zero. "
                 "Se M é nulo em toda a viga, dM/dx = V exige V nulo. Confira a precisão dos esforços "
                 "e inclua os momentos da combinação de obra que fornece o maior |VSd|.")
        faltas.append(aviso)
        st.warning(aviso)
    if v is None or p is None:
        faltas.append("Construção • informar o cortante do modelo de execução.")
    if p is not None:
        conflitos_cb = []
        for trecho in detalhes:
            teto = teto_cb_obra(trecho, v)
            if teto is None:
                continue
            informado, maximo = par(trecho["cb"], teto, 6)
            aviso = (f"{trecho['titulo']} • Cb = {informado} supera o limite de {maximo} sem "
                     "binário intermediário. Confira MSd, |VSd| máximo, Lb e os momentos nos "
                     "quartos do mesmo trecho. Recalcule Cb pelo diagrama ou use 1,00.")
            st.warning(aviso)
            conflitos_cb.append((trecho, teto, aviso))
        if conflitos_cb:
            justificado = confirmar_binario is not None and confirmar_binario(
                "binario_cb_obra", "Na concretagem, conferi os binários intermediários que explicam os valores de Cb indicados",
                "Uma força pontual isolada não provoca salto de momento. Confira o diagrama e a "
                "aplicabilidade do método do Cb com o binário indicado. Registre os valores, as "
                "posições e a memória no fechamento. ABNT NBR 8800:2024, 5.4.2.3 a.",
                [form.valores.get("Identificação da viga ou combinação"),
                 form.valores.get("Vão da viga entre eixos de apoio (mm)"), vars(p), nome, fy, v, detalhes])
            for t, teto, aviso in conflitos_cb:
                t["controle_cb_obra"] = dict(teto=teto, binario_declarado=bool(justificado),
                                             vsd_kN=v, cb_informado=t["cb"])
                if justificado:
                    t["origem_cb"] += " • Binário intermediário declarado. Conferir referência de fechamento."
                    continue
                # O valor informado fica no diagnóstico, sem produzir atendimento.
                # Se até o maior Cb possível reprova, preservar essa reprovação.
                faltas.append(aviso)
                limite = resistencia_aco(p,nome,fy,CENTRO,lb=t["lb"],cb=teto)["mrd"]
                t["controle_cb_obra"]["teto_mrd_kNm"] = limite
                t["origem_cb"] += " • Apenas diagnóstico, sem validação do Cb. "+aviso
                checks[:] = [q for q in checks if q[0] != t["titulo"]]
                if t["msd"] > limite:
                    checks.append((t["titulo"]+" • limite sem binário intermediário",t["msd"],
                                   limite,"kN·m","5.4.2.3 a / equilíbrio"))
        saltos = []
        trechos_corte = detalhes + diagramas_parciais
        for trecho in trechos_corte:
            # O formulário já converte as leituras para kN·m. A precisão
            # de comparação permanece a mesma quando só a exibição muda.
            equilibrio = conferir_cortante_obra(trecho, v, incluir_parcial=True)
            if equilibrio is None:
                continue
            trecho["equilibrio_obra"] = equilibrio
            if equilibrio["bloqueia"]:
                mensagem = trecho["titulo"]+" • "+equilibrio["mensagem"]
                if "metades" in equilibrio:
                    saltos.append((equilibrio,mensagem))
                else:
                    faltas.append(mensagem)
                st.warning(mensagem)
            elif "metades" in equilibrio:
                st.caption(f"{trecho['titulo']} • sem binários no trecho, o máximo de |V| é de pelo menos "
                           f"{_numero(equilibrio['v_min_kN'])} kN. Confira o pico no modelo.",
                           help="Entre as extremidades e o centro do comprimento destravado (Lb), "
                                "cada metade exige |V| máximo ≥ |ΔM| / (Lb/2). "
                                "MCL é o momento no centro de Lb. Consulte Estática de vigas, "
                                "dM/dx = V, e a NBR 8800, 5.4.2.4 a e 5.4.3.")
            else:
                st.caption(f"{trecho['titulo']} • |V| máximo do diagrama simples entre contenções "
                           f"({equilibrio['formula']}) = {_numero(equilibrio['v_min_kN'])} kN.")
        if saltos:
            confirmado = confirmar_binario is not None and confirmar_binario(
                "binario_obra", "Na concretagem, um momento externo aplicado explica cada salto indicado",
                "Um binário concentrado produz um salto no diagrama de M. Uma força pontual isolada "
                "altera V e não justifica esse salto. Demonstre o equilíbrio dos dois lados do binário "
                "e a aplicabilidade de 5.4.2.4 a na referência de fechamento. Consulte Estática de vigas, "
                "dM/dx = V, e a NBR 8800, 5.4.3.",
                [form.valores.get("Identificação da viga ou combinação"),
                 form.valores.get("Vão da viga entre eixos de apoio (mm)"), nome, fy, v, trechos_corte])
            for eq, mensagem in saltos:
                if confirmado:
                    eq["binario_declarado"] = True
                    eq["bloqueia"] = False
                else:
                    faltas.append(mensagem)
        try:
            cortes = corte_obra(trechos_corte, v, cortante_aco(p,fy))
            checks.extend(cortes)
            if cortes and cortes[-1][0] == MINIMO_OBRA:
                st.caption("O maior cortante mínimo dos diagramas de obra também é comparado com a "
                           "resistência da alma. A leitura do modelo permanece obrigatória. "
                           "A tolerância de preenchimento vale apenas para conferir os dados.")
        except ValueError as erro:
            faltas.append(str(erro))
    verificar_flecha = form.checkbox("Verificar flecha durante a concretagem (ELS)", key="obra/els")
    if "obra/els" in st.session_state.get("ultimo_formulario", {}):
        if form.alternar_entradas("obra/els", verificar_flecha, campos=("obra/flecha", "obra/limite_flecha")):
            st.info("Flecha e limite da concretagem recuperados como rascunho. Confira os valores e confirme a origem.")
    if verificar_flecha:
        delta = entrada(form,"Flecha relativa na concretagem (mm)","obra/flecha")
        limite = entrada(form,"Limite de flecha na concretagem (mm)","obra/limite_flecha",.001)
        if delta is None or limite is None:
            faltas.append("Concretagem • falta flecha ou limite de serviço.")
        else:
            checks.append(("Construção • flecha relativa",delta,limite,"mm","ELS / limite de projeto"))
    if checks:
        st.write("**Concretagem · resultados disponíveis**")
        if faltas:
            st.caption("Concretagem pendente. Abaixo estão somente os critérios com dados suficientes.")
        for titulo,s,d,u,_ in checks:
            if titulo == "Construção • flecha relativa":
                continue  # A confirmação da origem vem após reunir o formulário completo.
            valores = " / ".join(par(s,d))
            st.write(f"{titulo} · {valores} {u} · **{'ATENDE' if s<=d+1e-9 else 'NÃO ATENDE'}**")
    return checks, detalhes, faltas


def conferir_obra_assinada(detalhes, checks, faltas, p, nome, fy, unid, conv):
    """M2 e MCL podem revelar flexão positiva omitida na lista da concretagem."""
    if p is None:
        return
    maximo = max((d["msd"] for d in detalhes if d["mesa"]=="superior" and d.get("mrd")), default=0.)
    for d in detalhes:
        if d["metodo"] != TRACIONADA:
            continue
        campo, leitura = max(((k.upper(),d[k]) for k in ("m2","mcl") if d.get(k) is not None),
                             key=lambda v:v[1], default=("",0.))
        if leitura <= 0:
            continue
        # A tolerância de leitura serve para identificar um pico já lançado.
        # Nunca a somar à resistência conhecida do perfil ou do trecho.
        try:
            teto = limites_locais(p, nome, fy)["teto_aco"]
        except ValueError:
            continue  # A própria resistência do perfil está pendente.
        excede = leitura > teto + 1e-9
        if excede:
            trecho = d["titulo"].rsplit(" • ",1)[-1]
            checks.append((f"Construção • {campo} positivo no {trecho} de M1 negativo • teto da seção",
                           leitura,teto,"kN·m","5.4.2 e Anexo D"))
        if maximo > 0 and leitura <= maximo + .0005 + 1e-9:
            if leitura <= maximo + 1e-9:
                continue
            if not excede and any(t["mesa"] == "superior" and t["msd"] >= maximo-1e-9
                                 and leitura <= t.get("mrd",0.)+1e-9 for t in detalhes):
                continue
        mensagem = (f'{d["titulo"]} • {campo} = +{_momento_texto(leitura,unid,conv)}. '
                    f'O maior momento positivo verificado na obra é {_momento_texto(maximo,unid,conv)}. '
                    'Inclua o pico positivo e a estabilidade da mesa superior no trecho da mesma combinação.')
        faltas.append(mensagem)
        st.warning(mensagem)


OBRA_ZERADA = ("A condição selecionada prevê esforços relevantes no aço, mas os momentos "
               "positivo e negativo e o cortante da construção foram informados como zero.")


def conferir_pre_cura(escorada, campos, momentos, momentos_flecha, els_apoios, diagramas,
                      *, cp_obra_kn_m=None):
    """Cruza presença e sinais, sem equiparar as intensidades de ELU e ELS.

    A norma não define um corte numérico para solicitação desprezível. Um esforço
    residual com hipótese escorada pede conciliação documentada pelo projetista.
    """
    obra = {sinal: [v for k,v in campos.items() if k.startswith("obra/"+sinal+"/") and "/msd/" in k]
            for sinal in ("positivo","negativo")}
    elu = {sinal: any(valores) for sinal, valores in obra.items()}
    pre = []
    if momentos and momentos[0]:
        pre.append(("tensões na região positiva", momentos[0]))
    if momentos_flecha and any(momentos_flecha[0]):
        pre.append(("flecha por cargas", sum(momentos_flecha[0])))
    for lado,(valor,_) in els_apoios.items():
        if valor:
            pre.append(("apoio "+lado,valor))
    extremos = (diagramas or {}).get("extremos_pre_cura_kNm", [])
    for valor in extremos:
        if valor:
            pre.append(("CSV da fase de aço",valor))
    motivos = []
    if escorada:
        fontes = []
        if any(elu.values()) or campos.get("obra/vsd"):
            fontes.append("esforços de obra")
        if campos.get("obra/flecha"):
            fontes.append("flecha de concretagem")
        fontes.extend(dict.fromkeys(origem for origem,_ in pre))
        if fontes:
            motivos.append("Há parcelas anteriores à cura na hipótese escorada ("+", ".join(fontes)+"). "
                           "Justifique que o aço permanece praticamente sem solicitação até a desescora "
                           "ou selecione a condição com esforços relevantes no aço.")
    for sinal in elu:
        fontes = dict.fromkeys(origem for origem,m in pre if ("positivo" if m>0 else "negativo")==sinal)
        if fontes and not elu[sinal]:
            motivos.append(f"O ELS de pré-cura contém momento {sinal} ({', '.join(fontes)}) "
                           f"sem momento {sinal} informado no ELU de obra. Confira as combinações e os apoios provisórios.")
    if campos.get("obra/flecha") and not any(elu.values()):
        motivos.append("Há flecha de concretagem sem momentos de obra informados. Confira a origem do deslocamento.")
    tensoes_pre = bool(momentos and momentos[0]) or any(v for v,_ in els_apoios.values())
    # A flecha informada por outro modelo não expõe as parcelas. A incremental
    # pode ter como referência uma data posterior à concretagem.
    flecha_pre = None
    if campos.get("flecha/parcela","Total") == "Total" and (momentos_flecha or diagramas is not None):
        flecha_pre = any(momentos_flecha[0]) if momentos_flecha else any(extremos)
        if tensoes_pre and not flecha_pre:
            motivos.append("As tensões de serviço incluem a pré-cura, mas a flecha total omite essa parcela. "
                           "Confira os incrementos no aço. Se o limite abrange apenas parte do deslocamento, "
                           "selecione a flecha incremental. Ver B.2.4 e B.3.3.")
    if not escorada:
        origem = []
        if any(elu.values()) or campos.get("obra/vsd") or campos.get("obra/flecha"):
            origem.append("esforços ou deslocamento na obra")
        if cp_obra_kn_m:
            valor = f"{cp_obra_kn_m:.5g}".replace(".", ",")
            origem.append(f"carga permanente de construção de {valor} kN/m no conversor auxiliar")
        if flecha_pre:
            origem.append("parcela no aço na flecha total")
        # Campos de ELU em branco já geram pendência na concretagem. Só
        # confronte a condição declarada com zeros explícitos em cada trecho.
        if (not pre and not campos.get("obra/flecha") and campos.get("obra/vsd") == 0
                and all(valores and all(v == 0 for v in valores) for valores in obra.values())):
            carga = " Há " + " e ".join(origem) + "." if origem else ""
            motivos.append(OBRA_ZERADA + carga + " Confira os apoios provisórios, as combinações de obra "
                           "e as parcelas de pré-cura no ELS. Corrija os esforços ou a condição construtiva. "
                           "Se mantiver os zeros, justifique-os no modelo de execução. Ver L.1.1.2 g e L.2.3.2.")
            return motivos

        # A presença de pré-cura numa região não preenche as outras.
        # Um momento exclusivamente negativo na obra não indica, por si
        # só, que haja parcela positiva a conservar no vão.
        positivo_flecha = flecha_pre and (bool(momentos_flecha) or any(m > 0 for m in extremos))
        obra_sem_momentos = not any(elu.values()) and (campos.get("obra/vsd") or campos.get("obra/flecha"))
        verificar_vao = elu["positivo"] or positivo_flecha or (cp_obra_kn_m or 0) > 0 or obra_sem_momentos
        zero_vao = bool(momentos) and momentos[0] == 0 and verificar_vao
        ausentes = []
        if zero_vao:
            ausentes.append("tensões de serviço")
        if flecha_pre is False and not tensoes_pre:
            ausentes.append("flecha total")
        if origem and ausentes:
            regiao = " Confira a seção positiva no vão." if zero_vao else ""
            motivos.append("Há " + " e ".join(origem) + ", mas a pré-cura está zerada em "
                           + " e ".join(ausentes) + "." + regiao + " Inclua as ações mantidas no perfil de aço "
                           "ou justifique a ausência, por exemplo por retirada das cargas provisórias. "
                           "Confira o escoramento e a desescora. Use combinações de serviço para ELS. "
                           "Ver L.1.2.3, L.2.3.2 e B.3.3.")

        # O ELS dos apoios é opcional. Quando houver diagrama total da fase
        # de aço, confira o extremo correspondente, mesmo com sinal positivo.
        pontas = (diagramas or {}).get("apoios_pre_cura_kNm", {}) if flecha_pre is not None else {}
        for lado, (valor, _) in els_apoios.items():
            if valor != 0:
                continue
            if lado in pontas:
                if pontas[lado] == 0:
                    continue
                fonte = f"momento no apoio {lado} no CSV da fase de aço"
            elif elu["negativo"]:
                fonte = "momento negativo no ELU de obra"
            else:
                continue
            motivos.append(f"Há {fonte}, mas a pré-cura está zerada em tensões de serviço no apoio {lado}. "
                           "Confira o vínculo provisório e a combinação nessa seção. Inclua a parcela "
                           "que permanece no aço ou justifique o zero. Ver L.1.2.3 e L.2.3.2.")
    return motivos


def apoio(form,p,nome,fy,lado,unid,conv,faltas=None):
    titulo = "Momento negativo • apoio "+lado
    chave = "final/"+lado
    msd = momento(form,titulo,chave+"/msd",unid,conv)
    if msd is None or msd == 0:
        return {"titulo":titulo,"msd":msd}
    modo = form.selectbox("Seção resistente • apoio "+lado,[ACO,MISTA],key=chave+"/sec")
    if modo == ACO:
        aviso = None
        try:
            linha = trecho_aco(form,p,nome,fy,titulo,chave,unid,conv,msd,"inferior")
        except ValueError as erro:
            aviso = "Apoio "+lado+" — "+str(erro)
            linha = None
        if linha is None:
            falha = _falha_local(form,chave,p,nome,fy,msd,titulo)
            if not falha:
                if aviso:
                    raise ValueError(aviso)
                return {"titulo":titulo,"msd":msd,"aco":None}
            aviso = aviso or "Completar solicitação e estabilidade do apoio "+lado+"."
            st.warning(aviso)
            if faltas is not None:
                faltas.append(aviso)
            return {"titulo":titulo,"msd":msd,"falha_local":falha}
        return {"titulo":titulo,"msd":msd,"aco":linha}
    st.caption("Informe a armadura efetivamente ancorada e contínua, dentro da largura efetiva sobre o apoio segundo L.2.2.2. Use análise elástica sem redistribuição, ligação com continuidade e interação completa na região negativa. Confira a ancoragem a partir do último conector do trecho (L.4.3.2 e NBR 6118).")
    area = entrada(form,"Área de armadura efetiva e ancorada (mm²) • "+lado,chave+"/as",.01)
    fys = classe_armadura(form,"fy da armadura longitudinal (MPa) • "+lado,500,chave+"/fys")
    cob = entrada(form,"Topo da laje ao eixo da armadura (mm) • "+lado,chave+"/c",.01)
    metodo = form.selectbox("Estabilidade com distorção • "+lado,[DIST_MCR,DIST_SIMPL],key=chave+"/dist")
    if metodo==DIST_SIMPL:
        st.caption("Cdist automático pela Tabela L.1. Vigas paralelas na mesma laje, contenção lateral das duas "
                   "mesas nos apoios e tf/tw ≤ 3,5. A Tabela L.2 exige tramo sem carga, incompatível com o pico "
                   "positivo entre dois zeros deste formulário. Para outro diagrama, use Mcr com distorção.")
        uniforme = form.checkbox("Confirmo a carga uniforme em todo o tramo contínuo • "+lado,
            key=chave+"/fonte_cdist", help="A confirmação vale para o caso principal inteiro. Use análise "
            "elástica com carga uniforme, sem forças concentradas nem binários intermediários, inclusive "
            "no pico. Uma força pontual altera o cortante mesmo que o momento na seção coincida com a "
            "parábola. Confira separadamente as combinações do lote. "
            "M0 é o momento máximo do tramo biapoiado sob a mesma carga. Ψ é a razão entre "
            "o maior momento negativo em módulo e M0. O maior |V| do diagrama é (4 M0 + |Me − Md|) / L, "
            "com os momentos de apoio em módulo e L em metros. Consulte a NBR 8800, L.2.5.5, L.2.5.7 e Tabela L.1.")
        coef = form.number_input("Cdist do diagrama • "+lado+" (comparação opcional)", min_value=.01, value=None,
            key=chave+"/cdist", format="%.3f", placeholder="Calculado pelos momentos",
            help="O valor digitado ou lido de um arquivo anterior serve apenas para comparação. A resistência usa o valor da Tabela L.1.")
        extra = {"uniforme":uniforme, "cdist":coef}
    else:
        st.caption("Use o momento crítico de um modelo que permita distorção da seção e represente a rigidez da laje e da conexão.")
        extra = {"mcr":momento(form,"Mcr com distorção • "+lado,chave+"/mcr_dist",unid,conv,.001)}
    args=dict(area=area,fys=fys,cobr_eixo=cob,metodo=metodo,**extra)
    return {"titulo":titulo,"msd":msd,"mista":args}


def _numero(valor, casas=3):
    return f"{valor or 0:.{casas}f}".rstrip("0").rstrip(".").replace(".", ",")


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


def _resumo_cb(d):
    def fator(chave):
        return f"{d[chave]:.6f}".replace(".",",")
    momentos = " / ".join(fator(chave) for chave in ("ma_kNm","mb_kNm","mc_kNm","mmax_kNm"))
    fonte = d.get("fonte","carga uniforme confirmada na Tabela L.1")
    return (f"5.4.2.3 a • {fonte}. "
            f"Do extremo esquerdo de Lb, |MA| / |MB| / |MC| / |Mmáx| = {momentos} kN·m. "
            f"Cb informado = {fator('cb_informado')}, calculado = {fator('cb_calculado')}, "
            f"adotado = {fator('cb_adotado')} (menor valor).")


def orientar_apoios(form, apoios, vao, ze, xmax, zd, msd, unid, conv, faltas=None, vsd=None):
    """Mostra os valores conhecidos mesmo enquanto se preenchem M2 e MCL."""
    simplificados = [a["mista"] for a in apoios.values() if a.get("mista",{}).get("metodo")==DIST_SIMPL]
    if simplificados:
        try:
            cd = cdist_l1(vao,ze,xmax,zd,msd,apoios.get("esquerdo",{}).get("msd"),
                          apoios.get("direito",{}).get("msd"))
        except ValueError as erro:
            st.info(str(erro))
        else:
            st.info(cd["origem_cdist"])
            if any(a.get("cdist") is not None and abs(a["cdist"]-cd["cdist"])>.0005 for a in simplificados):
                st.warning("O Cdist de comparação diverge do diagrama. A resistência usa o Cdist calculado pela Tabela L.1.")
    for lado in ("esquerdo", "direito"):
        chave = "final/"+lado
        dados = apoios.get(lado,{}).get("aco") or {}
        extremo = extremo_oposto(lado,dados,apoios,vao,ze,xmax,zd,msd,vsd,1.)
        if extremo:
            x, valor, origem = extremo
            if valor is None and origem == "leitura do modelo":
                base = chave+"/m_extremo/"
                anterior = st.session_state.get("ultimo_formulario",{})
                if (not st.session_state.get("conferir_json")
                        and (anterior.get(chave+"/lb")!=dados["lb"] or
                             anterior.get("Vão da viga entre eixos de apoio (mm)")!=vao)):
                    form.limpar_leitura_anterior(base)
                valor = form.momento(f"Momento negativo na outra contenção • apoio {lado} ({unid}, módulo)",
                                     base,unid,conv,minimo=0.)
                st.caption(f"Leia em x = {_numero(x)} mm desde o apoio esquerdo. Confira também o maior "
                           "momento negativo nas duas partes de Lb. Se o máximo ocorrer no interior, "
                           "use uma verificação de estabilidade externa do trecho inteiro.")
            if valor is not None:
                dados["m_extremo"] = valor
                st.caption(f"Apoio {lado} • outra contenção em x = {_numero(x)} mm. "
                           f"M = {_momento_texto(-valor,unid,conv)} por {origem}. "
                           "A flexão negativa usa o maior módulo nos dois extremos de Lb.")
        if dados.get("metodo") == CENTRO:
            controle = cb_do_trecho(lado,dados,apoios,vao,ze,xmax,zd,msd,vsd=vsd)
            if controle:
                mensagem = f"**Apoio {lado}** · "+_resumo_cb(controle)
                if controle["cb_informado"] > controle["cb_calculado"]+1e-9:
                    st.warning(mensagem)
                else:
                    st.caption(mensagem)
            else:
                _referencia_cb(form, dados, chave, faltas)
            continue
        lb = form.valores.get(chave+"/lb")
        if not lb or form.valores.get(chave+"/estabilidade") != TRACIONADA:
            continue
        if lb > vao + .001:
            st.caption(f"**Apoio {lado}** · Lb ultrapassa o vão de {_numero(vao)} mm. Confira as contenções ou use análise externa.")
            continue
        dicas = []
        for campo, x in _pontos_trecho(lado, lb, vao):
            parabola = ordenada_l1(campo, x, None, apoios, vao, ze, xmax, zd, msd, 1.)
            if parabola:
                m = _momento_texto(parabola["m_esperado_kNm"], unid, conv)
                dicas.append(f"{campo} = {m} em x = {_numero(x)} mm pela Tabela L.1")
                continue
            valor, origem = _momento_conhecido(x, apoios, vao, ze, xmax, zd, msd)
            if valor is not None:
                dicas.append(f"{campo} = {_momento_texto(valor, unid, conv)} ({origem})")
            else:
                dicas.append(f"leia {campo} em x = {_numero(x)} mm a partir do apoio esquerdo")
        st.caption(f"**Apoio {lado}** · " + " · ".join(dicas))


def validar_ordenada(local, x, lido, apoios, vao, ze, xmax, zd, msd, unid, conv):
    """O mesmo diagrama e convenção de sinais valem nos apoios e entre contenções."""
    leitura = ordenada_l1(local, x, lido, apoios, vao, ze, xmax, zd, msd, 1.)
    if leitura and leitura["bloqueia"]:
        raise ValueError(aviso_ordenada(leitura,conv))
    esperado, origem = _momento_conhecido(x, apoios, vao, ze, xmax, zd, msd)
    tolerancia = .0005 + 1e-9
    if esperado is not None:
        if abs(lido-esperado) > tolerancia or lido*esperado < 0:
            raise ValueError(f"{local} deve ser {_momento_texto(esperado, unid, conv)} ({origem}). Confira o sinal e a combinação.")
    elif ze < x < zd:
        if lido <= 0 or lido > msd + tolerancia:
            raise ValueError(f"{local} está entre os zeros. Informe um momento positivo de até {_momento_texto(msd, unid, conv)}.")
    elif lido >= 0:
        raise ValueError(f"{local} está na região negativa. Confira o sinal, o trecho destravado e os zeros da combinação.")
    else:
        # O modelo de tramo pressupõe máximos negativos nos respectivos apoios.
        extremo = "esquerdo" if x < ze else "direito"
        limite = apoios.get(extremo, {}).get("msd")
        if limite is not None and -lido > limite + tolerancia:
            raise ValueError(f"{local} supera em módulo o momento do apoio {extremo}, {_momento_texto(-limite, unid, conv)}. Confira o diagrama da combinação.")


def validar_diagrama_apoio(c, lado, dados, apoios, unid="kN·m", conv=1.):
    """Confronta os pontos de 5.4.2.4 a com a mesma combinação do tramo final."""
    lb = dados["lb"]
    if lb > c.vao + .001:
        raise ValueError(f"Apoio {lado} • Lb ultrapassa o vão de {_numero(c.vao)} mm. Para um trecho que abrange outros vãos, use a análise externa de estabilidade.")
    leituras = {"M2": dados.get("m_outro", dados["m2"]), "MCL": dados["mcl"]}
    # Meia unidade na terceira casa em kN·m, inclusive ao exibir kgf·m.
    tolerancia = .0005 + 1e-9
    for campo, x in _pontos_trecho(lado, lb, c.vao):
        local = f"Apoio {lado} • {campo} em x = {_numero(x)} mm"
        validar_ordenada(local, x, leituras[campo], apoios, c.vao, c.nulo_esq, c.x_max,
                         c.fim_positivo, c.msd, unid, conv)
    outro = "direito" if lado == "esquerdo" else "esquerdo"
    oposto = apoios.get(outro, {}).get("aco") or {}
    if abs(lb-c.vao) <= .001:
        if apoios.get(outro, {}).get("msd") is None:
            raise ValueError(f"Apoio {lado} • informe o momento no apoio {outro} para conferir M2.")
        if (oposto.get("metodo") == TRACIONADA and abs(oposto["lb"]-c.vao) <= .001
                and abs(dados["mcl"]-oposto["mcl"]) > tolerancia):
            raise ValueError("MCL difere entre os apoios. Ambos os trechos cobrem o vão inteiro e têm o mesmo centro.")


def falha_apoio_isolado(c,nome,entrada):
    """Sem diagrama não inferir FLT. Preservar excessos sobre o teto do aço."""
    if entrada.get("falha_local"):
        return entrada["falha_local"]
    dados = entrada.get("aco")
    if not dados or "mista" in entrada:
        return None
    msd = entrada["msd"]
    if dados.get("metodo") == TRACIONADA:
        msd = max(msd, -dados["m1"])
    return _falha_local(None,None,c.perfil,nome,c.fy,msd,entrada["titulo"])


def falhas_apoio_pendente(c, r, nome, lado, entrada):
    """Recupera apenas reprovações demonstráveis, sem supor uma contenção ou um Mcr."""
    if "mista" not in entrada:
        falha = falha_apoio_isolado(c,nome,entrada)
        return [falha] if falha else []
    falhas = []
    dados = entrada["mista"]
    area, fys, eixo = (dados.get(k) for k in ("area","fys","cobr_eixo"))
    if area is None or fys is None or not entrada.get("msd"):
        return []
    try:
        ts = tracao_armadura(area,fys)
        if r and r.get("q") and r.get("posicoes") is not None:
            n, exigidos = pinos_apoio(c,r,lado,ts)
            if n < exigidos:
                falhas.append(("Interação completa • apoio "+lado,exigidos,n,"un.","L.2.4.2 / L.4.3"))
        if eixo is not None:
            local, _, _ = secao_negativa(c,nome,area,fys,eixo)
            if entrada["msd"] > local["msec"]+1e-9:
                falhas.append((entrada["titulo"]+" • teto da seção mista (estabilidade pendente)",
                               entrada["msd"],local["msec"],"kN·m","L.2.4 / L.2.5"))
    except ValueError:
        # A entrada principal já exige a correção dos dados do apoio.
        # Uma falha de interação já demonstrada continua válida.
        pass
    return falhas


def resultados_apoio(c,r,nome,lado,entrada,apoios=None,unid="kN·m",conv=1.,*,leituras=(),
                     cargas_concentradas=False, internos=()):
    """Declare as forças do caso principal inclusive no pico, independentemente de leituras."""
    titulo,msd=entrada["titulo"],entrada["msd"]
    if msd == 0:
        return [],None
    if entrada.get("falha_local"):
        return [entrada["falha_local"]],None
    dados = entrada.get("aco")
    checks = []
    if "mista" in entrada:
        parametros = entrada["mista"].copy()
        fonte = {}
        if parametros["metodo"] == DIST_SIMPL:
            if conflito := conflito_cargas_l1({lado:entrada}, cargas_concentradas):
                raise ValueError(conflito)
            if not parametros.pop("uniforme",False):
                raise ValueError(f"Apoio {lado} • confirme a carga uniforme da Tabela L.1 ou informe Mcr com distorção.")
            extremos = [(apoios or {}).get(pos,{}).get("msd") for pos in ("esquerdo","direito")]
            fonte = cdist_l1(c.vao,c.nulo_esq,c.x_max,c.fim_positivo,c.msd,*extremos,
                             estacoes=r["posicoes"])
            parametros["cdist"] = fonte["cdist"]
        if all(v is not None for v in parametros.values()):
            dados = negativo_misto(c,r,nome,lado,**parametros)
            dados.update(fonte)
            checks.append(("Interação completa • apoio "+lado,dados["exigidos"],dados["pinos"],"un.","L.2.4.2 / L.4.3"))
    if msd is None or dados is None:
        raise ValueError("Completar solicitação e estabilidade do apoio "+lado+".")
    if dados["metodo"] == TRACIONADA:
        validar_diagrama_apoio(c, lado, dados, apoios or {}, unid, conv)
        msd = -dados["m1"]
    elif dados["metodo"] in (CENTRO,TOPO):
        extremo = extremo_oposto(lado,dados,apoios or {},c.vao,c.nulo_esq,c.x_max,
                                 c.fim_positivo,c.msd,c.vsd,1.)
        if extremo:
            x, valor, origem = extremo
            if valor is None:
                raise ValueError(f"Apoio {lado} • informe o momento negativo na outra contenção "
                                 f"em x = {_numero(x)} mm, dentro da região negativa oposta.")
            if origem=="leitura do modelo":
                validar_ordenada(f"Apoio {lado} • extremo de Lb",x,-valor,apoios or {},c.vao,
                                 c.nulo_esq,c.x_max,c.fim_positivo,c.msd,unid,conv)
            dados = dict(dados,m_extremo=valor)
            msd = max(msd,valor)
        controle = cb_do_trecho(lado,dados,apoios or {},c.vao,c.nulo_esq,c.x_max,c.fim_positivo,c.msd,vsd=c.vsd,
                                leituras=leituras,internos=internos)
        if controle:
            # Recalcular Mcr, esbeltez e MRd antes da comparação. O formulário
            # conserva o dado original, inclusive no JSON de reabertura.
            calculo = resistencia_aco(c.perfil, nome, c.fy, CENTRO, lb=dados["lb"],
                                      cb=controle["cb_adotado"])
            dados = dict(calculo, controle_cb=controle, origem_cb=_resumo_cb(controle))
        elif teto := limite_cb_parcial(lado,dados,apoios or {},c.vao,c.nulo_esq,c.x_max,
                                       c.fim_positivo,c.msd,leituras,vsd=c.vsd,internos=internos):
            # Cb acima do teto é impossível. Não adotar o teto como se
            # fosse o fator real de um diagrama ainda incompleto.
            calculo = resistencia_aco(c.perfil,nome,c.fy,CENTRO,lb=dados["lb"],cb=1.)
            leituras_txt = ", ".join(f"|{k}| = {_numero(v)} kN·m"
                                     for k,v in teto["momentos_conhecidos"].items())
            if minimos := teto["momentos_minimos"]:
                limites = ", ".join(f"|{k}| ≥ {_numero(v,6)} kN·m" for k,v in minimos.items())
                leituras_txt = ", ".join(filter(None, (leituras_txt, limites)))
                leituras_txt += f" (sem binário, |VSd| máximo de {_numero(c.vsd,6)} kN)"
            if teto.get("faixa_pico"):
                leituras_txt = ((leituras_txt+". " if leituras_txt else "") +
                               f"Posições possíveis do pico em Lb, sem binário, com |VSd| máximo de {_numero(c.vsd,6)} kN")
            informado, maximo = par(teto["cb_informado"],teto["teto"],6)
            msg = (f"Apoio {lado} • Cb informado de {informado} supera "
                   f"o teto de {maximo} para {leituras_txt}. "
                   "Usou-se Cb = 1,00 para diagnóstico. Adote 1,00 ou confira os três quartos e "
                   "o máximo em módulo no mesmo Lb pela ABNT NBR 8800, 5.4.2.3 a.")
            limite = resistencia_aco(c.perfil,nome,c.fy,CENTRO,lb=dados["lb"],cb=teto["teto"])["mrd"]
            teto["teto_mrd_kNm"] = limite
            msg += (f" Mesmo no teto de Cb, a resistência fica limitada a {_numero(limite,6)} kN·m."
                    " A resistência com Cb unitário é apenas informativa até a correção.")
            dados = dict(calculo, limite_cb=teto, origem_cb=msg)
        comprimento_negativo = c.nulo_esq if lado == "esquerdo" else c.vao-c.fim_positivo
        if dados["lb"] > comprimento_negativo:
            dados["escopo_misto"] = (f"Apoio {lado} • Lb inclui parte da região positiva. "
                "O MRd de aço deste apoio verifica a flexão negativa. Justifique a estabilidade de todo "
                "o comprimento destravado, as contenções reais e a atuação da laje na região positiva "
                "conforme 5.4.2 e L.1.1.2 d. O ponto de momento nulo, por si só, não trava a seção.")
        if extremo:
            origem_extremo = (f"Flexão negativa no trecho do apoio {lado}. "
                              f"No apoio, |M| = {_numero(entrada['msd'])} kN·m. "
                              f"Na contenção em x = {_numero(x)} mm, |M| = {_numero(valor)} kN·m "
                              f"({origem}). Adotado o maior módulo.")
            dados = dict(dados,origem_extremo=origem_extremo,m_extremo=valor,x_extremo_mm=x)
    dados=dict(dados,titulo=titulo,msd=msd,mesa="inferior")
    ref = "L.2.4 / L.2.5" if "mista" in entrada else "L.1.1.2 d / 5.4.2"
    if dados.get("metodo")==EXTERNO:
        ref = "MRd externo • conferir método e domínio"
    if dados.get("limite_cb"):
        # A resistência com Cb unitário é um diagnóstico. Somente um
        # excesso sobre o teto prova reprovação sem as ordenadas reais.
        limite = dados["limite_cb"]["teto_mrd_kNm"]
        if msd > limite+1e-9:
            checks.append((titulo+" • limite sem binário intermediário",msd,limite,"kN·m",ref))
    else:
        checks.append((titulo,msd,dados["mrd"],"kN·m",ref))
    return checks,dados
