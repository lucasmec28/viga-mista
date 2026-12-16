"""Separar dados de origem, confirmações externas e valores calculados."""
import hashlib
import json
from formatacao import linha_unica

META_IMPORTACAO = ("escopo_sem_secoes_criticas", "escopo_zeros_els", "envoltoria_tensoes_csv", "excecoes_conferidas", "cargas_area_entradas", "rastreabilidade_R27", "diagramas_flecha_ELS", "confirmacoes_els", "criterio_flecha",
                   "referencia_modelo", "diagramas_ativos_els", "regioes_positivas_elu", "cobertura_interacao_elu", "estacoes_informadas", "referencias_fechamento", "secoes_criticas_lote_csv", "cobertura_secoes_criticas_lote")

def origem_json(bytes_json):
    d = json.loads(bytes_json)
    origem = {k:d[k] for k in META_IMPORTACAO if k in d}
    for campo, limite in (("estacoes_informadas", 60_000), ("regioes_positivas_elu", 300_000),
                          ("secoes_criticas_lote_csv", 300_000), ("envoltoria_tensoes_csv", 300_000)):
        valor = origem.get(campo)
        if valor is not None and (not isinstance(valor, str) or len(valor) > limite):
            raise ValueError(f"Conteúdo inválido em {campo}. O caso anterior foi preservado.")
    campos = d.get("formulario") or {}
    if ("Limite aplicável à flecha verificada (mm)" in campos and
            ("flecha/criterio" not in campos or d.get("versão") in ("0.8.2", "0.8.3"))):
        # Um arquivo antigo pode ter gravado L/divisor no lugar do limite
        # fixo escolhido. O valor original não é recuperável a partir disso.
        anterior = origem.get("criterio_flecha")
        origem["criterio_flecha"] = dict(anterior if isinstance(anterior,dict) else {}, revalidar=True)
    return origem

def assinatura(dados):
    blob = json.dumps(dados,ensure_ascii=False,sort_keys=True,allow_nan=False,
                      separators=(",",":")).encode()
    return hashlib.sha256(blob).hexdigest()

def assinatura_flecha(campos, fase):
    # A transição de geometria, ações ou vínculos invalida uma flecha vinda de fora.
    # Descrições, critérios de comparação e o valor da outra fase não alteram o deslocamento.
    fora = ("perfil/especificacao", "flecha/criterio", "flecha/divisor", "Limite aplicável à flecha verificada (mm)", "obra/limite_flecha",
            "borda/dist", "borda/prova", "borda/laco", "final/neg_interno/prova")
    outro = ("obra/flecha",) if fase == "operacao" else (
        "final/flecha", "Flecha relativa compatível com a combinação (mm)")
    return assinatura({k:v for k,v in campos.items() if k not in fora+outro
                       and not k.endswith("/prova_contencao")})

def assinatura_diagramas(campos, texto):
    """A confirmação perde validade se a viga ou o conteúdo do CSV mudar."""
    return assinatura({"dados": assinatura_flecha(campos, "operacao"), "csv": texto})


def confirmacao_valida(entrada, hash_atual):
    return isinstance(entrada,dict) and entrada.get("assinatura") == hash_atual and isinstance(
        entrada.get("referencia"),str) and bool(entrada["referencia"].strip()) and (
        entrada["referencia"] == linha_unica(entrada["referencia"]))
