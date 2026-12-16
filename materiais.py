"""Origem da rigidez do concreto e compatibilidade dos pinos Ø19."""
from math import sqrt

from formatacao import decimal_br


EC_PROJETO = "Informar valor de projeto"
EC_AGREGADO = "Calcular pelo agregado"
AGREGADOS = {
    "Granito ou gnaisse": 1.0,
    "Basalto ou diabásio": 1.2,
    "Calcário": 0.9,
    "Arenito": 0.7,
}
BOLETIM_HARD = "https://hard.com.br/wp-content/uploads/2022/06/BT-10-50001-STUD-WELDING-V2.pdf"


def modulo_secante(fck, agregado):
    """Ec em MPa para concreto normal, idade ≥ 28 dias. NBR 8800, 4.6.3.1 a–b."""
    if not 20 <= fck <= 50:
        raise ValueError("Para concreto de densidade normal, informe fck de 20 a 50 MPa.")
    return 0.85 * AGREGADOS[agregado] * 5600 * sqrt(fck)


def campos_ec(form, fck, numero):
    """Conserva a entrada manual dos JSON antigos e recalcula a opção por agregado."""
    st = form.st
    # Os campos dos dois métodos se alternam. Conserve os valores da sessão
    # por caso sem exportar um agregado ou módulo que não está em uso.
    chave = f"rascunho_ec/{form.revisao}"
    if st.session_state.get("conferir_json"):
        st.session_state.pop(chave, None)
    rascunho = st.session_state.setdefault(chave, {})
    modo = form.selectbox("Origem do módulo secante Ec", [EC_PROJETO, EC_AGREGADO],
        key="concreto/origem_ec",
        help="O módulo secante representa a rigidez do concreto usada em serviço e na resistência "
             "dos pinos. Para concreto normal com pelo menos 28 dias, a ABNT NBR 8800:2024, "
             "4.6.3.1 a–b, fornece a estimativa em função da rocha do agregado graúdo.")
    avisos, exigencias = [], []
    agregado = None
    if modo == EC_AGREGADO:
        rochas = list(AGREGADOS)
        agregado = form.selectbox("Agregado graúdo", rochas, key="concreto/agregado",
            index=rochas.index(rascunho.get("agregado",rochas[0])),
            format_func=lambda a: f"{a} · αe = {numero(AGREGADOS[a],1)}",
            help="Confira com a concreteira a rocha de origem da brita. O fator αe ajusta o módulo "
                 "tangente inicial Eci. O módulo secante é Ec = 0,85 Eci. "
                 "Consulte a ABNT NBR 8800:2024, 4.6.3.1 a–b.")
        rascunho["agregado"] = agregado
        ec = modulo_secante(fck, agregado)
        origem = (f"{agregado} · αe = {numero(AGREGADOS[agregado],1)} · idade ≥ 28 dias. "
                  "Ec = 0,85 × αe × 5.600 × √fck (NBR 8800, 4.6.3.1).")
        st.write(f"**Ec calculado = {numero(ec)} MPa**")
        st.caption(origem)
    else:
        ec = form.number_input("Módulo do concreto Ec (MPa)", min_value=1.,
            value=rascunho.get("ec",27000.), format="%.2f",
            help="Informe o Ec secante do projeto. O valor digitado permanece ao trocar o fck. "
                 "Revise a combinação e registre a fonte em Resultados e Robot.")
        rascunho["ec"] = ec
        fck_txt, ec_txt = decimal_br(fck), decimal_br(ec)
        origem = f"Ec de projeto informado para fck de {fck_txt} MPa."
        baixo, alto = modulo_secante(fck,"Arenito"), modulo_secante(fck,"Basalto ou diabásio")
        st.caption(f"Para fck de {fck_txt} MPa, a estimativa aos 28 dias varia de "
                   f"{numero(baixo)} a {numero(alto)} MPa conforme a brita. O Ec informado permanece "
                   "ao mudar o fck. Confira a fonte ao fechar o projeto.")
        if not baixo-.005 <= ec <= alto+.005:
            aviso = (f"Ec de {ec_txt} MPa fora da faixa estimada para fck de {fck_txt} MPa "
                     "(NBR 8800, 4.6.3.1). Confira a unidade e o ensaio ou escolha Calcular pelo agregado.")
            avisos.append(aviso)
            st.warning(aviso)
        exigencias.append(("modulo_ec", "Origem do Ec informado para o concreto adotado",
            f"Identifique o documento e o item que sustentam Ec de {ec_txt} MPa para fck de "
            f"{fck_txt} MPa. Confira a idade do concreto e o agregado. Se o valor divergir da "
            "estimativa, registre a justificativa técnica. Ver NBR 8800, 4.6.3.1 a–b."))
    dados = dict(origem_ec=origem, fck_MPa=fck, ec_MPa=ec, agregado=agregado,
                 alfa_e=AGREGADOS.get(agregado), orientacoes=avisos, boletim_hard=None)
    return ec, dados, exigencias


def verificar_pino(marca, fu, tf):
    """Separa a especificação do aço da recomendação de aplicação do fabricante."""
    pendencia = exigencia = None
    if fu is not None and fu < 420:
        pendencia = ("Pinos Ø19 • fu informado inferior a 420 MPa. Confira o certificado e a "
                     "especificação do aço conforme a ABNT NBR 8800:2024, A.5.2. "
                     "O cálculo do pino permanece disponível para diagnóstico.")
    elif marca.startswith("CISER") and fu is not None:
        exigencia = ("certificado_pino", "Certificado do aço do pino Ø19",
            "Identifique o certificado, a resistência mínima especificada e o lote do conector "
            "conforme a ABNT NBR 8800:2024, A.5 e 4.6.2.6.1.")
    if marca == "HARD" and tf is not None and tf <= 7.62:
        exigencia = ("solda_hard", "Qualificação da solda HARD na espessura da mesa adotada",
            "Indique o procedimento qualificado e a avaliação técnica para a espessura real, "
            "considerando a recomendação HARD para solda através da fôrma. Ver boletim "
            "BT-10-50001, revisão 02, p. 3, e ABNT NBR 8800:2024, L.4.1 e A.5.1.")
    return pendencia, exigencia


# Valores característicos nominais em MPa. O domínio automático não inclui
# outras classes nem a resistência real de um corpo de prova.
ARMADURAS = {250.: "CA-25", 500.: "CA-50", 600.: "CA-60"}


def validar_fy_armadura(fy):
    """ABNT NBR 8800, 4.6.3.3 e NBR 6118, 8.3.1. Verificação também fora da tela."""
    if type(fy) not in (int, float) or fy not in ARMADURAS:
        raise ValueError("O cálculo automático da armadura admite CA-25, CA-50 ou CA-60 "
                         "(250, 500 ou 600 MPa). Confira a especificação e a unidade. "
                         "Outra classe requer verificação própria do detalhe.")
    return ARMADURAS[fy]


def classe_armadura(form, rotulo, padrao, chave=None):
    """Mantém o campo numérico do arquivo. Nunca substitui um aço importado."""
    campo = chave or rotulo
    opcoes = list(ARMADURAS)
    nome = f"aco_importado/{form.revisao}/{campo}"
    recebido = form.iniciais.get(campo)
    if type(recebido) in (float,int) and 0 < recebido <= 2**53-1 and recebido not in ARMADURAS:
        form.st.session_state[nome] = recebido
    if nome in form.st.session_state:
        opcoes.append(form.st.session_state[nome])

    def descrever(fy):
        if fy in ARMADURAS:
            return f"{ARMADURAS[fy]} · {fy:.0f} MPa"
        return f"{fy} MPa · revisar valor importado".replace(".", ",")

    fy = form.selectbox(rotulo, opcoes, index=opcoes.index(padrao), key=campo,
                        format_func=descrever,
                        help="Escolha a classe especificada no projeto. Use a resistência característica "
                             "nominal. Confira o certificado, o diâmetro e a ancoragem. "
                             "Consulte a ABNT NBR 8800, 4.6.3.3, e a ABNT NBR 6118, 8.3.1.")
    if fy not in ARMADURAS:
        form.st.warning("O arquivo informa uma resistência fora das classes do app. "
                        "Confira a classe no projeto antes de alterar o valor. A verificação fica pendente.")
    return fy
