"""Separação das coordenadas dos pinos e dos centros das nervuras."""
import json
import unittest

from catalogos import MODOS_BF
import test_laje_0812 as tela


class EixosDoPainel(unittest.TestCase):
    def test_desvios_opostos_e_reabertura(self):
        fluxo = tela.LajeTela()
        self.addCleanup(fluxo.doCleanups)
        fluxo.setUp()
        fluxo.rodar(("Largura da nervura bF", MODOS_BF[1]), ("Vão da viga", 9150.),
                    ("Primeira estação", 152.5))
        pos = [152.5 + i*305 for i in range(30)]
        dx = [0.]*30
        dx[4:6] = [45., -45.]
        lista = " ".join(f"{x+d}:{abs(d)}" for x, d in zip(pos, dx))
        fluxo.rodar(("Largura livre no fundo", 140.), ("Largura livre no topo", 220.),
                    ("Posições das estações", lista))
        caso = fluxo.rodar(("Usar coordenadas de projeto", True))
        self.assertIn("entrada_mm_MPa_kNm_kN", caso, [e.value for e in fluxo.a.error])
        entrada = caso["entrada_mm_MPa_kNm_kN"]
        self.assertEqual(entrada["desvios_estacoes"], list(map(abs, dx)))
        self.assertEqual(entrada["estacoes_reais"][4:6], [1417.5, 1632.5])
        self.assertEqual(entrada["passo_nervuras"], 305.)
        self.assertTrue(any("sentido dos desvios" in e.value for e in fluxo.a.info))
        fluxo.a.file_uploader[0].set_value(("caso.json",json.dumps(caso).encode(),"application/json"))
        fluxo.rodar()
        next(b for b in fluxo.a.button if b.label=="Importar caso").click()
        self.assertEqual(fluxo.rodar(), caso)
