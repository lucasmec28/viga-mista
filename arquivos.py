"""Persistência do formulário. Resultados importados nunca entram no cálculo."""
import json
from math import isfinite

from ajudas import ajuda_campo
from fechamento import ESTUDO, MODO
from catalogos import BITOLAS, DECKS, MODOS_BF, PINOS
from interacao import ler_regioes, normalizar_lote, leituras_lote
from rastreio import META_IMPORTACAO, assinatura

VERSAO = "0.8.23"
FORMATO = "lro.viga-mista/1"
LIMITE = 8_000_000
VINCULO = "Vínculos da viga na fase final"
VAO = "Vão da viga entre eixos de apoio (mm)"
PASSO_TRANSVERSAL = "Espaçamento transversal eixo a eixo (mm)"
GRUPO = ("Pinos por estação transversal", "Steel deck", "Nervuras em relação à viga")
FLECHA = "Conferir flecha relativa obtida no Robot"
LIMITE_MM = "Limite aplicável à flecha verificada (mm)"
CAMPOS_LIMITE = ("flecha/criterio", "flecha/divisor", LIMITE_MM)
FATOR_KGF = "Conversão de 1 kgf para N"
FATORES_KGF = (10.0, 9.80665)
CAMPOS_PERFIL = ("Altura d (mm)", "Largura da mesa inferior (mm)", "Largura da mesa superior (mm)",
                 "Espessura da mesa inferior (mm)", "Espessura da mesa superior (mm)", "Espessura da alma (mm)")
FASES_ELS = ("Pré-cura no perfil", "Pós-cura de curta duração", "Pós-cura de longa duração")
ESPESSURA_MBP = "Espessura nominal da chapa MBP (mm)"
CAMPOS_DECK = {
    ESPESSURA_MBP, "Desvio do eixo do stud em relação ao centro da nervura (mm)",
    "Menor eₘₕ nos dois sentidos de cisalhamento (mm)", "Largura livre da nervura na meia altura (mm)",
    "solda/mesa", "solda/fundo", "solda/folga",
}
CAMPOS_ORIENTACAO = {
    "posição_pino", "Usar bF como largura livre a meia altura", "Uma estação a cada quantas nervuras?",
    "A fôrma tem fixações intermediárias adicionais", "Maior intervalo real entre fixações da fôrma (mm)",
    "Espaçamento longitudinal (mm)", "solda/calcular",
}


def modo_importacao(versao):
    """Só a versão atual pode restaurar as confirmações pelas assinaturas."""
    if versao == VERSAO:
        return "integral"
    if versao in ("0.1.0", "0.2.0", "0.3.0", "0.4.0", "0.4.1", "0.5.0", "0.6.0", "0.7.0"):
        return "legado"
    if versao in ("0.8.0", "0.8.1"):
        return "migrar_08"
    if versao in ("0.8.2", "0.8.3"):
        return "migrar_084"
    if versao == "0.8.4":
        return "migrar_085"
    # Inclui versão ausente ou desconhecida. Exigir o formulário completo
    # evita aplicar transformações históricas que apagariam entradas válidas.
    return "revalidar"


def _linha_unica(texto):
    """Mesmo tratamento na digitação, na colagem de planilhas e na leitura do JSON."""
    return "".join(" " if ord(c)<32 else c for c in texto)


def _do_vinculo(campo):
    # O escoramento, o aço, a laje e as cargas por área são comuns aos dois modelos.
    return (campo.startswith(("final/", "els/apoio/", "msd", "mcrit", "flecha/residual", "flecha_q_", "flecha_p_",
                              "Seção ", "Pré-cura no perfil", "Pós-cura de curta", "Pós-cura de longa"))
            or campo in CAMPOS_LIMITE
            or campo in {FLECHA, "flecha/parcela", "método_flecha",
                         "Cortante máximo de cálculo em módulo (kN)", "Momento máximo no meio do vão",
                         "Distância do apoio esquerdo a M máximo (mm)",
                         "Há cargas concentradas em seções intermediárias", "Número de seções críticas adicionais",
                         "Inserir momentos de serviço por fase", "Flecha relativa compatível com a combinação (mm)"})


def _validar_legado(campos):
    """Não completar dados físicos de versões antigas com o exemplo da tela."""
    unidade = campos.get("Unidade dos momentos")
    if unidade not in ("kN·m", "kgf·m"):
        raise ValueError("JSON legado sem unidade de momento válida. O caso anterior foi preservado.")
    essenciais = {
        "Identificação da viga ou combinação", "Perfil de aço", VAO, "fy do perfil (MPa)",
        "Steel deck", "Altura total da laje sobre o topo da viga (mm)",
        "Nervuras em relação à viga", "fck (MPa) · concreto de densidade normal",
        "Fornecedor", "Comprimento comercial Ø19 mm", "Altura do pino após a solda (mm) • dado de projeto",
        "Cobrimento superior requerido em projeto (mm)", "Pinos por estação transversal",
        "Primeira estação a partir do apoio esquerdo (mm)", "Condição construtiva",
    }
    if unidade == "kgf·m":
        essenciais.add(FATOR_KGF)
    if campos.get(VINCULO) == "Biapoiada":
        essenciais.update(("msd"+unidade, "Cortante máximo de cálculo em módulo (kN)",
                           "Momento máximo no meio do vão"))
        if campos.get("Momento máximo no meio do vão") is False:
            essenciais.add("Distância do apoio esquerdo a M máximo (mm)")
    else:
        essenciais.update(("final/positivo/"+unidade, "final/vsd", "final/zero_e", "final/xmax",
                           "final/zero_d", "final/esquerdo/msd/"+unidade, "final/direito/msd/"+unidade))
    for lado in ("esquerdo", "direito"):
        essenciais.add("lado"+lado)
        criterio = campos.get("lado"+lado)
        if criterio in ("Viga vizinha", "Viga vizinha e borda"):
            essenciais.add(f"Eixo a eixo até a viga • {lado} (mm)")
        if criterio in ("Borda livre", "Viga vizinha e borda"):
            essenciais.add(f"Eixo até a borda • {lado} (mm)")
    if campos.get("Perfil de aço") == "Entrada manual":
        essenciais.update(CAMPOS_PERFIL)
    if campos.get("Nervuras em relação à viga") == "Paralelas":
        essenciais.add("Espaçamento longitudinal (mm)")
    else:
        essenciais.add("Uma estação a cada quantas nervuras?")
    if campos.get("Pinos por estação transversal") in (2, 3):
        essenciais.add("Espaçamento transversal eixo a eixo (mm)")
    if campos.get("concreto/origem_ec", "Informar valor de projeto") == "Informar valor de projeto":
        essenciais.add("Módulo do concreto Ec (MPa)")
    faltantes = essenciais - campos.keys()
    if faltantes:
        raise ValueError(f"JSON legado incompleto. Falta “{min(faltantes)}”. O caso anterior foi preservado.")


def serializar_caso(dados):
    """Devolve o JSON para reabrir e, só se necessário, o completo para consulta.

    Os resultados de cada região repetem os identificadores do CSV. Se o
    arquivo completo não couber mesmo sem a indentação, gravar exatamente os
    dados lidos na reabertura. O cálculo reconstrói as tabelas a cada revisão.
    """
    completo = json.dumps(dados, ensure_ascii=False, indent=2)
    if len(completo.encode("utf-8")) <= LIMITE:
        return completo, None
    completo = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    if len(completo.encode("utf-8")) <= LIMITE:
        return completo, None
    chaves = ("formato", "versão", "formulario", *META_IMPORTACAO)
    entradas = {k: dados[k] for k in chaves if k in dados}
    caso = json.dumps(entradas, ensure_ascii=False, separators=(",", ":"))
    # Metadados de origem trazidos de versões anteriores também ocupam espaço.
    # Não truncar entradas nem oferecer um arquivo que o leitor recusará.
    if len(caso.encode("utf-8")) > LIMITE:
        return None, completo
    return caso, completo


def ler_caso(conteudo):
    if len(conteudo) > LIMITE:
        raise ValueError("O arquivo excede 8 MB.")
    try:
        dados = json.loads(conteudo)
    except (ValueError, UnicodeError, RecursionError) as erro:
        raise ValueError("JSON inválido. Selecione um arquivo exportado pelo verificador.") from erro
    if not isinstance(dados, dict):
        raise ValueError("O arquivo precisa conter um caso de viga mista.")
    avisos = []
    if dados.get("formato") == FORMATO:
        campos = dados.get("formulario")
    elif dados.get("versão") == "0.1.0":
        try:
            campos = migrar_010(dados)
        except (KeyError, IndexError, TypeError, ValueError, ArithmeticError) as erro:
            raise ValueError("O arquivo da versão 0.1.0 contém dados ausentes ou incompatíveis.") from erro
        avisos = ["Caso 0.1.0 recuperado em kN e kN·m. Confira as larguras por lado, a condição de borda e as fixações da fôrma. A versão anterior gravava as larguras efetivas, sem os critérios de origem. Flecha e cortante de construção foram recuperados com a precisão da tabela antiga."]
    else:
        raise ValueError("Formato de caso desconhecido. Use um JSON exportado pelo Viga Mista LRO.")
    if not isinstance(campos, dict) or not campos or len(campos) > 650:
        raise ValueError("O formulário do arquivo está ausente ou é inválido.")
    for k,v in campos.items():
        if not isinstance(k,str) or len(k)>220 or type(v) not in (str, int, float, bool, type(None)):
            raise ValueError("O arquivo contém um campo inválido.")
        if isinstance(v,str):
            if len(v)>240 or any(ord(ch)<32 and ch not in "\t\r\n" for ch in v):
                raise ValueError("O texto de um campo é inválido.")
            campos[k] = _linha_unica(v)
        if type(v) in (int,float) and not -1e18 <= v <= 1e18:
            raise ValueError("Valor numérico fora do intervalo suportado.")
    # O fator fica no rascunho da sessão mesmo quando a unidade ativa é kN·m.
    # Validá-lo agora evita descobrir um erro só depois de substituir o caso.
    if FATOR_KGF in campos and campos[FATOR_KGF] not in FATORES_KGF:
        raise ValueError(f"Valor inválido no JSON para “{FATOR_KGF}”. O caso anterior foi preservado.")
    largura_antiga = "Largura média útil da nervura bF (mm) • conferir no corte"
    if largura_antiga in campos:
        deck = campos.get("Steel deck")
        if deck not in DECKS or f"origem_bF/{deck}" in campos or f"bF_manual/{deck}" in campos:
            raise ValueError("Dados incompatíveis na largura da nervura do arquivo.")
        campos[f"origem_bF/{deck}"] = MODOS_BF[2]
        campos[f"bF_manual/{deck}"] = campos.pop(largura_antiga)
        avisos.append("A largura bF gravada neste caso foi preservada como medida de projeto. "
                      "Para usar o catálogo, selecione Automático pelo modelo na guia Viga e laje.")
    if campos.get("Perfil de aço") == "Entrada manual" and "Mesa bf (mm)" in campos:
        legados = {"Mesa bf (mm)", "Mesa tf (mm)", "Alma tw (mm)", "Altura plana da alma h (mm)",
                   "Área do perfil (cm²)", "Inércia de eixo forte (cm⁴)"}
        novos = {"Largura da mesa inferior (mm)", "Largura da mesa superior (mm)",
                 "Espessura da mesa inferior (mm)", "Espessura da mesa superior (mm)", "Espessura da alma (mm)"}
        if not legados.issubset(campos) or novos.intersection(campos):
            raise ValueError("Campos incompatíveis na descrição do perfil manual do arquivo anterior.")
        bf = campos.pop("Mesa bf (mm)")
        tf = campos.pop("Mesa tf (mm)")
        campos["Espessura da alma (mm)"] = campos.pop("Alma tw (mm)")
        for face in ("inferior","superior"):
            campos[f"Largura da mesa {face} (mm)"] = bf
            campos[f"Espessura da mesa {face} (mm)"] = tf
        for chave in ("Altura plana da alma h (mm)", "Área do perfil (cm²)", "Inércia de eixo forte (cm⁴)"):
            campos.pop(chave)
        avisos.append("Perfil manual antigo importado com mesas iguais. Área, inércia e altura livre foram recalculadas pelas dimensões das chapas.")
    if dados.get("versão") in ("0.1.0","0.2.0","0.3.0") or dados.get("formato")!=FORMATO:
        if campos.get("Nervuras em relação à viga")=="Perpendiculares" and "Menor eₘₕ nos dois sentidos de cisalhamento (mm)" in campos:
            campos.setdefault("posição_pino","Informar eₘₕ medido")
        if campos.get("Conferir flecha relativa obtida no Robot"):
            campos.setdefault("método_flecha","Informar flecha relativa do Robot")
    modo = modo_importacao(dados.get("versão"))
    antigo = modo in ("legado", "migrar_08", "migrar_084", "migrar_085")
    if antigo and VINCULO not in campos:
        campos["Vínculos da viga na fase final"] = "Biapoiada"
        avisos.append("Este caso anterior usa vínculos biapoiados. Para uma principal engastada, selecione o vínculo e informe o diagrama do tramo.")
        if campos.get("Conferir esforços da fase de concretagem com resistências do perfil isolado"):
            unidade = campos.get("Unidade dos momentos","kN·m")
            for sinal in ("positivo","negativo"):
                pref = f"obra/{sinal}/0"
                antigo = f"Construção • M {sinal} ({unidade}, módulo)"
                if antigo in campos:
                    campos[pref+"/msd/"+unidade] = campos.pop(antigo)
                res = f"Construção • MRd {sinal} do aço ({unidade})"
                if res in campos:
                    campos[pref+"/estabilidade"] = "MRd do perfil verificado no projeto"
                    campos[pref+"/mrd/"+unidade] = campos.pop(res)
            if "Construção • máximo |VSd| (kN)" in campos:
                campos["obra/vsd"] = campos.pop("Construção • máximo |VSd| (kN)")
    if antigo and MODO not in campos:
        campos[MODO]=ESTUDO
        avisos.append("Caso anterior aberto em Estudo para manter as hipóteses de interação. Selecione Fechamento para exigir interação completa e registrar as verificações complementares.")
    if antigo:
        campos.setdefault("perfil/especificacao","")
        if campos.get("Conferir flecha relativa obtida no Robot"):
            campos.setdefault("flecha/parcela","Total")
            if dados.get("versão") in ("0.8.2","0.8.3"):
                avisos.append("Flecha • confira o limite e a parcela de deslocamento no projeto original. "
                              "Ao alternar os critérios, a versão anterior podia gravar outro limite ou divisor.")
        if dados.get("versão") == "0.8.2":
            avisos.append("Caso 0.8.2 • se você trocou a unidade antes de salvar, confira os momentos com o modelo original. O arquivo antigo pode ter gravado valores iniciais no lugar dos informados.")
        if "borda/aba_laco" in campos and "borda/diam_laco" not in campos:
            # A cota legada não especificava a face de referência da barra.
            anterior = campos["borda/aba_laco"]
            campos["borda/diam_laco"] = campos["borda/aba_laco"] = None
            texto = f" A cota vertical anterior era {anterior} mm." if anterior is not None else ""
            avisos.append("Laço de borda • informe o diâmetro da barra e a distância do topo do stud até a face superior da barra."+texto)
    if modo in ("legado", "migrar_08"):
        if campos.get("Nervuras em relação à viga") == "Paralelas":
            campos.setdefault("solda/calcular",False)
        if campos.get("Conferir flecha relativa obtida no Robot") and "Limite aplicável à flecha verificada (mm)" in campos:
            campos.setdefault("flecha/criterio","Limite fixo em mm")
            avisos.append("O limite anterior foi preservado em mm. Reconfirme o valor ou selecione L / divisor para acompanhar o vão.")
        if any(k.startswith(("mrak","final/mra/")) for k in campos):
            avisos.append("Confira Ma,Rd nas seções críticas. O app recalcula perfis simétricos e solicita a referência para mesas desiguais.")
        if "borda/dist" in campos and campos.get("Pino alinhado diretamente sobre a alma"):
            avisos.append("Confira a borda e os laços. A distância de um pino alinhado segue a cota conhecida da laje.")
        if campos.get("A fôrma tem fixações intermediárias adicionais"):
            campos["Maior intervalo real entre fixações da fôrma (mm)"] = None
            avisos.append("Reinforme o intervalo entre fixações adicionais. O arquivo antigo podia conter um valor sugerido.")
    if (dados.get("versão") in ("0.8.2","0.8.1","0.8.0")
            and campos.get("posição_pino") == "Informar eₘₕ medido"):
        deck = campos.get("Steel deck")
        origem = campos.get(f"origem_bF/{deck}")
        if deck in DECKS and f"stud/mh_medida/{deck}" not in campos and origem in (MODOS_BF[0], MODOS_BF[2]):
            campos.setdefault(f"stud/mh_medida/{deck}", None)
            avisos.append("A menor folga do pino foi mantida. Informe a abertura real em hF/2 na guia Conectores para validá-la.")
    if modo == "legado":
        _validar_legado(campos)
    return campos, avisos


def migrar_010(d):
    c = d["entrada_mm_MPa_kNm_kN"]
    p = c["perfil"]
    deck, marca, nome = d["deck"], d["pino"], d["perfil"]
    if deck not in DECKS or marca not in PINOS or nome not in [*BITOLAS,"Entrada manual"]:
        raise ValueError("Catálogo desconhecido.")
    f = {"Identificação da viga ou combinação":d["viga"], "Perfil de aço":nome, "Steel deck":deck,
         "Unidade dos momentos":"kN·m",
         "Fornecedor":marca, "Comprimento comercial Ø19 mm":c["comprimento_comercial"],
         "Vão da viga entre eixos de apoio (mm)":c["vao"], "fy do perfil (MPa)":c["fy"],
         "Altura total da laje sobre o topo da viga (mm)":c["altura_laje"],
         "Nervuras em relação à viga":"Paralelas" if c["paralelo"] else "Perpendiculares",
         "Largura média útil da nervura bF (mm) • conferir no corte":c["bf_nervura"],
         "fck (MPa) · concreto de densidade normal":c["fck"], "Módulo do concreto Ec (MPa)":c["ec"],
         "Altura do pino após a solda (mm) • dado de projeto":c["altura_pino"],
         "Cobrimento superior requerido em projeto (mm)":c["cob_req"],
         "Menor eₘₕ nos dois sentidos de cisalhamento (mm)":c["emh"], "Pinos por estação transversal":c["pinos_linha"],
         "Espaçamento transversal eixo a eixo (mm)":c["afast_transv"], "Pino alinhado diretamente sobre a alma":c["sobre_alma"],
         "Primeira estação a partir do apoio esquerdo (mm)":c["primeira"], "msdkN·m":c["msd"],
         "Cortante máximo de cálculo em módulo (kN)":c["vsd"], "Momento máximo no meio do vão":c["x_max"]==c["vao"]/2,
         "Distância do apoio esquerdo a M máximo (mm)":c["x_max"],
         "Condição construtiva":"Escorada conforme L.1.1.2 g" if c["escorada"] else "Esforços relevantes no aço antes da cura"}
    for lado, valor in [("esquerdo",c["largura_esq"]),("direito",c["largura_dir"])]:
        f["lado"+lado] = "Viga vizinha" if valor else "Sem laje"
        f[f"Eixo a eixo até a viga • {lado} (mm)"] = 2*valor
    for rotulo,k in [("Altura d","d"),("Mesa bf","bf"),("Alma tw","tw"),("Mesa tf","tf"),("Altura plana da alma h","h_plana")]:
        f[rotulo+" (mm)"]=p[k]
    f["Área do perfil (cm²)"]=p["area"]/100
    f["Inércia de eixo forte (cm⁴)"]=p["inercia"]/1e4
    f["Espessura nominal da chapa MBP (mm)"]=d.get("espessura_chapa_mm")
    f["fu do pino certificado (MPa)"]=c["fu_pino"]
    if c["paralelo"]:
        f["Espaçamento longitudinal (mm)"]=c["passo"]
    else:
        modulo = c["passo"]/DECKS[deck][2]
        if not modulo.is_integer():
            raise ValueError("Passo incompatível com o deck.")
        f["Uma estação a cada quantas nervuras?"]=int(modulo)
        f["A fôrma tem fixações intermediárias adicionais"]=c["passo_fix_forma"]!=c["passo"]
        f["Maior intervalo real entre fixações da fôrma (mm)"]=c["passo_fix_forma"]
    criticas = d.get("seções_críticas",[])
    if d.get("Ma_Rd_FLA_kNm") is not None:
        f["Há cargas concentradas em seções intermediárias"]=True
        f["mrakN·m"]=d["Ma_Rd_FLA_kNm"]
        f["Número de seções críticas adicionais"]=len(criticas)
        for j,(x,m) in enumerate(criticas):
            f[f"Seção {j+1} • x desde o apoio esquerdo (mm)"]=x
            f[f"mcrit{j}kN·m"]=m
    if d.get("costura"):
        arm=d["costura"]
        f["Verificar a armadura de costura • viga interna com laje nos dois lados"]=True
        for rot,k in [("Área superior transversal por plano (mm²/m)","At_mm2_m"),("fy da armadura (MPa)","fy_MPa"),("Massa específica do concreto (kg/m³)","densidade_kg_m3")]:
            f[rot]=arm[k]
    if d.get("momentos_ELS_kNm"):
        f["Inserir momentos de serviço por fase"]=True
        for rot,v in zip(FASES_ELS,d["momentos_ELS_kNm"],strict=True):
            f[rot+"kN·m"]=v
    if d.get("construção") is not None:
        f["Conferir esforços da fase de concretagem com resistências do perfil isolado"]=True
        for rot,ms,mr,*_ in d["construção"]:
            sinal=rot.split()[-1]
            f[f"Construção • M {sinal} (kN·m, módulo)"]=ms
            f[f"Construção • MRd {sinal} do aço (kN·m)"]=mr
    for row in d.get("verificações",[]):
        def valor(k):
            return float(str(row[k]).replace(".","").replace(",","."))
        if row["Verificação"]=="Flecha relativa informada":
            f["Conferir flecha relativa obtida no Robot"]=True
            f["Flecha relativa compatível com a combinação (mm)"]=valor("Solicitante ou requerido")
            f["Limite aplicável à flecha verificada (mm)"]=valor("Resistente ou disponível")
        elif row["Verificação"]=="Construção • cortante do aço":
            f["Construção • máximo |VSd| (kN)"]=valor("Solicitante ou requerido")
    return f


class ImportacaoInvalida(Exception):
    pass


class Formulario:
    """Mesmos limites na interface e na restauração de um caso."""
    def __init__(self, st, iniciais, revisao):
        self.st, self.iniciais, self.revisao = st, iniciais, revisao
        self.valores = {}
        self.momentos_knm = {}
        self.vinculo = None

    def _retirar_momentos(self, selecionar):
        """Inclui a última edição enviada junto com a troca, ainda na unidade de origem."""
        sessao = self.st.session_state
        cache = sessao.setdefault(f"momentos/{self.revisao}", {})
        momentos = {}
        for base in list(cache):
            if selecionar(base):
                chave, fator, valor, fisico = cache.pop(base)
                recebido = sessao.get(chave, valor)
                if recebido != valor:
                    fisico = _em_knm(recebido, fator)
                momentos[base] = (chave, fator, recebido, fisico)
        return momentos

    def alternar_entradas(self, bloco, ativo, *, campos=(), selecionar=None, contexto=()):
        """Guarda somente entradas explícitas, fora do cálculo, dos aceites e do JSON."""
        sessao = self.st.session_state
        if sessao.get("conferir_json"):
            return False
        memoria = sessao.setdefault(f"entradas/{self.revisao}", {})
        anterior = sessao.get("ultimo_formulario", {})
        if bloco == "obra" and not ativo:
            # Ao desativar toda a concretagem, só os esforços serão recuperados.
            memoria.pop("obra/els", None)
        if contexto:
            # O evento que oculta a medida pode também mudar o grupo, o deck ou o vão.
            origem = self.valores if ativo else anterior
            bloco = (bloco, *(origem.get(k) for k in contexto))
        if ativo:
            if bloco not in memoria:
                return False
            dados, momentos = memoria.pop(bloco)
            self.iniciais = {**self.iniciais, **dados}
            sessao.setdefault(f"momentos/{self.revisao}", {}).update(momentos)
            return True
        dados = {k: sessao.get(self._chave(k, origem=anterior), anterior[k]) for k in campos if k in anterior}
        momentos = self._retirar_momentos(selecionar) if selecionar else {}
        if dados or momentos:
            memoria[bloco] = dados, momentos
        return False

    def alternar_cota(self, campo, ativo, *contexto):
        anterior = self.st.session_state.get("ultimo_formulario", {})
        if ativo and campo in anterior:
            # Uma edição do vão não deve consumir uma medida que continua visível.
            if campo != PASSO_TRANSVERSAL or all(anterior.get(k) == self.valores.get(k) for k in GRUPO):
                return False
            # A medida muda de grupo mesmo quando o campo não sai da tela.
            self.alternar_entradas(campo, False, campos=(campo,), contexto=contexto)
        return self.alternar_entradas(campo, ativo, campos=(campo,), contexto=contexto)

    def preparar_deck(self, deck):
        """Só guarda dados do corte e da distribuição. Não recupera aceites de projeto."""
        sessao = self.st.session_state
        if sessao.get("conferir_json"):
            return set()
        anterior = sessao.get("ultimo_formulario", {})
        de = anterior.get("Steel deck")
        memoria = sessao.setdefault(f"entradas/{self.revisao}", {})
        if de:
            origem = memoria.setdefault(("deck", de), {})
            for k, valor in anterior.items():
                if k in CAMPOS_DECK or k in CAMPOS_ORIENTACAO or k.startswith((
                        "origem_bF/", "fundo_bF/", "topo_bF/", "bF_manual/", "deck/bF_especial/",
                        "deck/fundo_livre/", "stud/mh_especial/", "stud/mh_medida/")):
                    origem[k] = sessao.get(self._chave(k, deck=de), valor)
        # Os controles ainda visíveis conservam o valor do widget. Só as medidas
        # específicas do corte e a espessura têm uma chave distinta por modelo.
        volta = {k: v for k, v in memoria.get(("deck", deck), {}).items()
                 if k not in anterior or (de != deck and k in CAMPOS_DECK)}
        self.iniciais = {**self.iniciais, **volta}
        return set(volta)

    def alternar_criticas(self, ativa, fixa):
        campo = "final/ncrit" if fixa else "Número de seções críticas adicionais"
        return self.alternar_entradas(f"criticas/{self.vinculo}", ativa, campos=(campo,), contexto=(VAO,))

    def trechos_obra(self, sinal, n):
        """Retém os momentos físicos por sinal, vão e posição da linha, sem MRd ou aceites."""
        prefixo = f"obra/{sinal}/"
        anteriores = self.st.session_state.get("ultimo_formulario", {}).get(prefixo+"n", n)
        recuperados = []
        for i in range(min(n, anteriores), max(n, anteriores)):
            base = f"{prefixo}{i}/msd/"
            if self.alternar_entradas(base, i < n, selecionar=lambda k: k == base, contexto=(VAO,)):
                recuperados.append(str(i+1))
        return recuperados

    def linhas_criticas(self, qtd, fixa):
        """Cada linha retirada guarda a posição e o momento físico, inclusive ao reduzir a zero."""
        recuperadas = []
        anterior = self.st.session_state.get("ultimo_formulario", {})
        for j in range(30):
            x = f"final/crit/{j}/x" if fixa else f"Seção {j+1} • x desde o apoio esquerdo (mm)"
            # Uma linha ainda visível não deve receber um rascunho ao editar o vão.
            if (j < qtd) == (x in anterior):
                continue
            m = f"final/crit/{j}/m/" if fixa else f"mcrit{j}"
            if self.alternar_entradas(f"criticas/{self.vinculo}/{j}", j < qtd, campos=(x,),
                                      selecionar=lambda base: base == m, contexto=(VAO,)):
                recuperadas.append(str(j+1))
        return recuperadas

    def alternar_csv_tensoes(self, ativo, inicial):
        """Um CSV por vínculo. Apagar seu conteúdo é diferente de ocultar a opção."""
        sessao = self.st.session_state
        if sessao.get("conferir_json"):
            return inicial
        memoria = sessao.setdefault(f"entradas/{self.revisao}", {})
        chave = f"tensoes_els/{self.revisao}/{self.vinculo}"
        if ativo:
            return memoria.pop(chave, inicial)
        if chave in sessao or inicial:
            memoria[chave] = sessao.get(chave, inicial)
        return ""

    def alternar_secoes_lote(self, ativo, lote, inicial):
        """Retém o último texto do campo que saiu da tela, sem guardar aceites."""
        sessao = self.st.session_state
        memoria = sessao.setdefault(f"entradas/{self.revisao}", {})
        chave = None
        if ativo and lote:
            chave = f"lote_criticas/{self.revisao}/{self.vinculo}/{assinatura(lote)}"
        anterior, vinculo, lote_anterior = memoria.get("campo_secoes_lote", (None, None, None))
        memoria["campo_secoes_lote"] = chave, self.vinculo, lote
        if sessao.get("conferir_json"):
            if normalizar_lote(inicial) and not chave:
                raise ImportacaoInvalida("O CSV de seções exige o lote ELU e a opção de cargas concentradas.")
            return chave, inicial, False
        guardado = False
        if anterior and anterior != chave:
            # A edição (inclusive uma exclusão) pode vir junto com a troca.
            texto = sessao.get(anterior, "")
            if normalizar_lote(texto):
                # Uma edição contínua das solicitações conserva as mesmas regiões.
                # Após ocultar o campo, apenas o lote exato recupera o rascunho.
                if chave and vinculo == self.vinculo:
                    ultimo = memoria.get("ultima_edicao_secoes", "")
                    if normalizar_lote(texto) != ultimo:
                        # As duas colagens podem ser enviadas no mesmo recálculo.
                        # Só atribuir a edição ao destino quando os picos forem compatíveis.
                        try:
                            leituras_lote(ler_regioes(lote, self.valores[VAO]), texto)
                        except ValueError:
                            pass
                        else:
                            if ultimo:
                                memoria[anterior] = ultimo
                            memoria.pop(chave, None)
                            return chave, texto, False
                if chave and chave not in memoria and vinculo == self.vinculo:
                    def regioes(csv):
                        return sorted(r[:4] for r in ler_regioes(csv, self.valores[VAO]))
                    try:
                        if regioes(lote_anterior) == regioes(lote):
                            return chave, texto, False
                    except ValueError:
                        pass  # O leitor do lote informa o erro na tela.
                memoria[anterior] = texto
                guardado = True
            else:
                memoria.pop(anterior, None)
        return chave, memoria.pop(chave, ""), guardado

    def alternar_vinculo(self, vinculo):
        """Retém apenas o rascunho da sessão. Nunca exporta nem aprova um modelo inativo."""
        self.vinculo = vinculo
        sessao = self.st.session_state
        anterior = sessao.get("ultimo_formulario", {})
        de = anterior.get(VINCULO)
        if not de or de == vinculo or sessao.get("conferir_json"):
            return None

        cache = sessao.setdefault(f"momentos/{self.revisao}", {})
        rascunhos = sessao.setdefault(f"vinculos/{self.revisao}", {})
        momentos = self._retirar_momentos(_do_vinculo)
        # Não inicialize duas vezes uma ordenada que o novo vão pode invalidar.
        ignorar = {base+anterior["Unidade dos momentos"] for base in momentos}
        ignorar.update(("final/sem_secoes_criticas", "final/intervalos/confirmado"))
        campos = {k: sessao.get(self._chave(k, de), v) for k,v in anterior.items()
                  if _do_vinculo(k) and k not in ignorar}
        base = f"origem_diagramas/{self.revisao}"
        diagrama = sessao.get(base)
        if diagrama:
            diagrama = dict(csv=diagrama["csv"], nome=diagrama["nome"], estado="pendente")
        rascunhos[de] = dict(
            campos=campos, momentos=momentos, vao=anterior.get(VAO), diagrama=diagrama,
            lote=sessao.get(f"lote_elu/{self.revisao}/{de}", ""),
            tensoes=sessao.get(f"tensoes_els/{self.revisao}/{de}", ""))

        volta = rascunhos.pop(vinculo, {})
        cache.update(volta.get("momentos", {}))
        self.iniciais = {**self.iniciais, **volta.get("campos", {})}
        # Mesmo ao comparar as estações de leitura de M2 e MCL, use o último
        # vão e o último Lb deste modelo, nunca os do outro vínculo.
        if volta:
            sessao["ultimo_formulario"] = {**anterior, **volta["campos"], VAO:volta["vao"]}
        elif FLECHA in anterior:
            self.iniciais[FLECHA] = anterior[FLECHA]
        sessao[base] = volta.get("diagrama")
        sessao[base+"/upload"] = False
        sessao[base+"/revisao"] = sessao.get(base+"/revisao", 0)+1
        return volta

    def _chave(self, campo, vinculo=None, *, deck=None, origem=None):
        chave = f"vm/{self.revisao}/{campo}"
        if campo == PASSO_TRANSVERSAL:
            dados = self.valores if origem is None else origem
            chave += "/" + assinatura([dados.get(k) for k in GRUPO])
        if campo in CAMPOS_DECK:
            chave += "/" + (deck or self.valores["Steel deck"])
        if campo in (*CAMPOS_LIMITE, FLECHA, "flecha/parcela", "método_flecha", "final/ref_mra", "final/sem_secoes_criticas",
                     "fechamento/els_zeros") or campo.startswith("final/mra/"):
            chave += "/"+(vinculo or self.vinculo or "")
        return chave

    def _campo(self, metodo, label, padrao, validar, opcoes=None, **kwargs):
        campo = kwargs.pop("key",None) or label
        kwargs["help"] = ajuda_campo(label,campo,kwargs.get("help"))
        chave = kwargs.pop("chave_widget", None) or self._chave(campo)
        valor = kwargs.pop("inicial", self.iniciais.get(campo,padrao))
        if not validar(valor):
            raise ImportacaoInvalida(f"Valor inválido no JSON para o campo “{label}”.")
        if opcoes is None:
            if metodo=="number_input" and (isinstance(padrao,float) or isinstance(kwargs.get("min_value"),float)) and valor is not None:
                valor=float(valor)
            resultado=getattr(self.st,metodo)(label,value=valor,key=chave,**kwargs)
        else:
            resultado=getattr(self.st,metodo)(label,opcoes,index=opcoes.index(valor),key=chave,**kwargs)
        if metodo == "text_input":
            resultado = _linha_unica(resultado)
        self.valores[campo]=resultado
        return resultado

    def selectbox(self,label,options,index=0,**kw):
        return self._campo("selectbox",label,options[index],lambda v:type(v)!=bool and v in options,options,**kw)

    def radio(self,label,options,**kw):
        return self._campo("radio",label,options[0],lambda v:v in options,options,**kw)

    def checkbox(self,label,value=False,**kw):
        return self._campo("checkbox",label,value,lambda v:type(v) is bool,**kw)

    def confirmar_escopo(self, label, campo, escopo, importado):
        """Um aceite vale somente para o diagrama, o perfil e o lote conferidos."""
        sessao = self.st.session_state
        chave = self._chave(campo)
        controle = f"escopo/{self.revisao}/{campo}"
        anterior = sessao.get(controle)
        inicial = self.iniciais.get(campo, False)
        if type(inicial) is not bool:
            raise ImportacaoInvalida(f"Valor inválido no JSON para o campo “{label}”.")
        # Antes de desenhar o controle, revogue a declaração do escopo anterior.
        # Se o campo estava desmarcado, uma nova marcação é uma ação explícita.
        if anterior and anterior != escopo and sessao.get(chave):
            sessao[chave] = False
        confirmado = self.checkbox(label, key=campo, inicial=inicial and importado == escopo)
        sessao[controle] = escopo if confirmado else None
        return confirmado

    def text_input(self,label,value,**kw):
        return self._campo("text_input",label,value,lambda v:isinstance(v,str) and len(v)<=240,max_chars=240,**kw)

    def number_input(self,label,min_value=None,max_value=None,value=None,**kw):
        def valida(v):
            if v is None:
                return value is None
            return (type(v) in (float,int) and isfinite(v) and
                    (type(value) is not int or type(v) is int) and
                    (min_value is None or v>=min_value) and (max_value is None or v<=max_value))
        return self._campo("number_input",label,value,valida,min_value=min_value,max_value=max_value,**kw)

    def limpar_leitura_anterior(self, base):
        """Descarta a ordenada de outra seção, preservando uma edição simultânea."""
        cache = self.st.session_state.get(f"momentos/{self.revisao}", {})
        if base not in cache:
            return False
        chave, _, valor, _ = cache[base]
        if valor is None or self.st.session_state.get(chave, valor) != valor:
            return False
        self.st.session_state[chave] = None
        del cache[base]
        return True

    def momento(self, rotulo, base, unidade, conv, *, padrao=None, minimo=None, maximo=None, casas=3):
        """O campo e o JSON usam a unidade exibida. O cálculo sempre recebe kN·m."""
        # A revisão isola o caso em edição de qualquer tentativa de importação.
        cache = self.st.session_state.setdefault(f"momentos/{self.revisao}", {})
        campo = base + unidade
        chave = self._chave(campo)
        if unidade == "kgf·m" and conv != .01:
            chave += f"/{conv}"
        if base in cache:
            anterior, fator, valor, fisico = cache[base]
            if chave != anterior:
                # Também preserva a última edição enviada junto com a troca de unidade.
                recebido = self.st.session_state.get(anterior, valor)
                if recebido != valor:
                    fisico = _em_knm(recebido, fator)
                valor = None if fisico is None else fisico / conv
        else:
            valor = self.iniciais.get(campo, None if padrao is None else padrao / conv)
            fisico = None
        if type(valor) in (int, float):
            valor = float(valor)
            if valor and abs(valor) < 10**-casas:
                casas = 8
        if unidade == "kgf·m" and conv != .01:
            casas = max(casas, 5)
        exibido = self.number_input(rotulo, min_value=minimo, max_value=maximo, value=padrao, inicial=valor,
                                    format=f"%.{casas}f", key=campo, chave_widget=chave,
                                    placeholder="Informar dado de projeto")
        if base not in cache or exibido != valor:
            fisico = _em_knm(exibido, conv)
        cache[base] = (chave, conv, exibido, fisico)
        self.momentos_knm[campo] = (base + "kN·m", fisico)
        return fisico

    def encerrar_momentos(self):
        """Só conserva os campos ativos da revisão atual."""
        cache = self.st.session_state.get(f"momentos/{self.revisao}", {})
        for base in list(cache):
            if base + self.valores["Unidade dos momentos"] not in self.momentos_knm:
                del cache[base]
        # O JSON inicializa os widgets uma única vez. Os rascunhos dos
        # vínculos ficam na sessão, separados dos campos ativos do JSON.
        iniciais = {}
        fator = FATOR_KGF
        if fator in self.valores or fator in self.iniciais:
            iniciais[fator] = self.valores.get(fator, self.iniciais.get(fator))
        self.st.session_state["iniciais"] = iniciais

    def base_calculo(self):
        """Trocar apenas a unidade não altera as assinaturas das verificações."""
        dados = dict(self.valores)
        # Uma declaração de cobertura do ELU não modifica a flecha física.
        dados.pop("final/sem_secoes_criticas", None)
        dados["Unidade dos momentos"] = "kN·m"
        dados.pop("Conversão de 1 kgf para N", None)
        for campo, (chave, valor) in self.momentos_knm.items():
            dados.pop(campo)
            dados[chave] = valor
        return dados


def _em_knm(valor, conv):
    if valor is None:
        return None
    # Suprime apenas o ruído numérico da ida e volta kgf·m ↔ kN·m.
    return float(format(valor*conv, ".15g"))
