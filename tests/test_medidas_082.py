"""Pré-detalhamento, migração e limites de uso das recomendações."""
import json
from pathlib import Path
import unittest
from streamlit.testing.v1 import AppTest
from arquivos import FORMATO
from calculo import Perfil
from medidas import limite_fla, faixa_pino, faixa_transversal, limite_borda, conferir_folgas

APP = Path(__file__).resolve().parents[1] / "app.py"


def campo(app, nome, tipo="number_input"):
    return next(w for w in getattr(app,tipo) if w.label.startswith(nome))


class Medidas(unittest.TestCase):
    def test_altura_geometrica_e_inviabilidade(self):
        self.assertEqual(faixa_pino(50,110,100,10), (90,100,95))
        self.assertEqual(faixa_pino(75,110,100,10), (115,100,None))
        for hf in (50,59,75):
            for altura in range(100,156):
                a,b,s = faixa_pino(hf,altura,130,15)
                if b >= a:
                    self.assertTrue(a<=s<=b)
                else:
                    self.assertIsNone(s)

    def test_borda_cotas_dos_dois_lados(self):
        self.assertEqual(limite_borda([120,130],165,2,80,False),85)
        self.assertEqual(limite_borda([125,130],165,1,0,True),125)
        self.assertEqual(limite_borda([100],165,2,80,False),93)
        self.assertIsNone(limite_borda([],165,2,80,False))

    def test_folga_com_desvio_e_limite_transversal(self):
        self.assertEqual(faixa_transversal(165,100,170,2),(76,81))
        mesa, fundo = conferir_folgas(165,134,2,80,0,15,5)
        self.assertEqual(mesa[1:3], (5,33))
        self.assertEqual(fundo[1:3], (5,2.5))

    def test_teto_assimetrico_por_integracao_de_fatias(self):
        for bi,bs in ((120,160),(190,80),(140,140)):
            p = Perfil.soldado(300,bi,bs,12,10,6)
            faixas = [bi]*12+[6]*278+[bs]*10
            saldo = p.area/2
            for i,largura in enumerate(faixas):
                if saldo <= largura:
                    eixo = i+saldo/largura
                    break
                saldo -= largura
            zx = sum(abs(y+.5-eixo)*b for y,b in enumerate(faixas))
            teto = min(zx,1.5*p.inercia/max(p.yc,p.d-p.yc))*345/1.1e6
            self.assertAlmostEqual(limite_fla(p,"Entrada manual",345),teto,delta=.02)

    def test_json_legado_nao_impoe_mra_ou_posicao_de_borda(self):
        a = AppTest.from_file(str(APP),default_timeout=35).run()
        campo(a,"Perfil de aço","selectbox").select("W 200 × 19,3")
        campo(a,"Nervuras em relação","radio").set_value("Paralelas")
        campo(a,"Lado esquerdo","selectbox").select("Borda livre")
        campo(a,"Há cargas concentradas","checkbox").check()
        campo(a,"Pino alinhado","checkbox").check().run()
        campo(a,"Eixo até a borda").set_value(100.).run()
        f = a.session_state["ultimo_formulario"].copy()
        f.pop("solda/calcular")
        f["mrakN·m"], f["borda/dist"], f["borda/prova"] = 100.,300.,"Detalhe"
        caso = dict(formato=FORMATO,versão="0.8.1",formulario=f)
        a = AppTest.from_file(str(APP),default_timeout=35).run()
        a.file_uploader[0].upload("caso.json",json.dumps(caso).encode(),"application/json").run()
        a.button[0].click().run()
        self.assertFalse(a.exception)
        self.assertAlmostEqual(campo(a,"Ma,Rd do perfil").value,59.77909,places=4)
        self.assertEqual(campo(a,"Menor distância do eixo").value,100.)
        self.assertTrue(any("Borda • distância" in m.value for m in a.error))

    def test_folgas_na_interface_e_ajudas(self):
        a = AppTest.from_file(str(APP),default_timeout=35).run()
        campo(a,"Nervuras em relação","radio").set_value("Paralelas")
        campo(a,"Pinos por estação","selectbox").select(2).run()
        campo(a,"Calcular folgas","checkbox").check().run()
        self.assertTrue(any("Soldagem" in w.value for w in a.warning))
        campo(a,"Desvio do grupo em relação ao eixo").set_value(0.)
        campo(a,"Desvio do grupo em relação ao centro").set_value(15.)
        campo(a,"Folga lateral mínima").set_value(5.).run()
        self.assertFalse(a.exception)
        self.assertTrue(any("Folga lateral de soldagem • fundo" in w.value for w in a.error))
        self.assertIn("L.4.1",campo(a,"Folga lateral mínima").help)
        self.assertIn("L.4.2",campo(a,"QRd por pino","metric").help)
        self.assertIn("4.8",campo(a,"Inserir cargas por área","checkbox").help)
