"""Dados geométricos em mm. L comercial do pino e altura instalada são campos distintos."""
from calculo import Perfil

MBP = "https://api.aecweb.com.br/cls/catalogos/20206/34402/Folder-Steel-Deck-V3.pdf"
METFORM = "https://metform.com.br/"
DESENHO_MF = "https://ipoli.macae.ufrj.br/wp-content/uploads/2023/11/TCC_Anna_Carolina_Fontes_da_Luz_Civil.pdf#page=31"
POLY = "https://api.aecweb.com.br/cls/catalogos/5562/36263/cat%C3%A1logo_arcelor.pdf#page=44"
HARD = "https://hard.com.br/pino-conector-stud-welding/"
CISER = "https://www.ciser.com.br/userfiles/downloads/catalogo-tecnico-6.pdf#page=36"
GERDAU = "https://gsn.gerdau.com/sites/gsn_gerdau/files/downloadable_files/Folder%20Perfis%20Estruturais%20Gerdau%20-%20Segmento%20Industrial.pdf#page=3"

# hF nominal, largura útil, passo entre nervuras internas, ficha
DECKS = {
    "MBP • SD-50/915": (50, 915, 305, MBP+"#page=8"),
    "MBP • SD-75/795": (75, 795, 268, MBP+"#page=10"),
    "Metform • MF 50": (50, 915, 305, METFORM),
    "Metform • MF 75": (75, 820, 274, METFORM),
    "ArcelorMittal Perfilor • Polydeck 59S": (59, 840, 210, POLY),
}
PINOS = {
    "HARD": {"fonte": HARD, "comprimentos": [80,105,110,120,135], "fu": 450},
    "CISER • linha 177 / SD": {"fonte": CISER, "comprimentos": [80,105,110,120,135], "fu": None},
}
CISER_SD = {80:"17700700",105:"17700300",110:"17700800",120:"17700500",135:"17700200"}
PESOS_MBP = {"MBP • SD-50/915": {0.80:8.39,0.95:9.97,1.25:13.11},
             "MBP • SD-75/795": {0.80:9.66,0.95:11.47,1.25:15.09}}

# d, bf, tw, tf, altura plana, A (cm²), Ix (cm⁴), catálogo Gerdau
BITOLAS = {
    "W 310 × 38,7": (310,165,5.8,9.7,271,49.7,8581),
    "W 310 × 44,5": (313,166,6.6,11.2,271,57.2,9997),
    "W 310 × 52,0": (317,167,7.6,13.2,271,67.0,11909),
    "W 460 × 52,0": (450,152,7.6,10.8,404,66.6,21370),
    "W 460 × 60,0": (455,153,8.0,13.3,404,76.2,25652),
}


def perfil_catalogo(nome):
    d,bf,tw,tf,h,a,i = BITOLAS[nome]
    return Perfil(d,bf,tw,tf,h,a*100,i*10000)
