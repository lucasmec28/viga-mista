"""Conversão geométrica de cargas por área, sem combinar ou majorar ações."""
from math import inf, isfinite

ACAO_AREA = (
    ("obra_cp", "Construção", "Permanente"),
    ("obra_sc", "Construção", "Sobrecarga"),
    ("oper_cp", "Operação", "Permanente"),
    ("oper_sc", "Operação", "Sobrecarga"),
)
CHAVES = {chave for chave, _, _ in ACAO_AREA}


def faixa_mm(vizinha_mm=inf, borda_mm=inf, sem_laje=False):
    if sem_laje:
        return 0.0
    faixa = min(vizinha_mm / 2, borda_mm)
    if not isfinite(faixa) or faixa < 0:
        raise ValueError("Informe uma distância válida à viga vizinha ou à borda.")
    return faixa


def preparar_cargas(valores, faixas_mm):
    if not isinstance(valores, dict) or not valores.keys() <= CHAVES:
        raise ValueError("Dados das cargas por área inválidos.")
    esquerda, direita = faixas_mm
    if any(not isfinite(x) or x < 0 for x in (esquerda, direita)):
        raise ValueError("Faixas tributárias inválidas.")
    largura = (esquerda + direita) / 1000
    linhas = []
    for chave, fase, classe in ACAO_AREA:
        q = valores.get(chave)
        if q is None:
            continue
        if type(q) not in (int, float) or not isfinite(q) or abs(q) > 1e9:
            raise ValueError("Carga por área inválida.")
        linhas.append(dict(fase=fase, classe=classe, area_kNm2=q, linear_kNm=q * largura))
    return dict(esquerda_m=esquerda / 1000, direita_m=direita / 1000,
                largura_m=largura, linhas=linhas)
