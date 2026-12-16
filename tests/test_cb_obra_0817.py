"""Controle por equilíbrio da distribuição de momentos na construção."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch
from streamlit.testing.v1 import AppTest

from calculo import Perfil
from equilibrio import teto_cb_obra
from fases import CENTRO, TOPO
from fechamento import situacao
import interface_fases as ui


class Entrada:
    def __init__(self, cb, sinal):
        self.valores = {"obra/positivo/n":1, "obra/negativo/n":1, "obra/vsd":6.,
                        "obra/positivo/0/msd/":0., "obra/negativo/0/msd/":0.}
        prefixo = f"obra/{sinal}/0/"
        self.valores.update({prefixo+k:v for k,v in dict(lb=8000.,cb=cb,estabilidade=CENTRO).items()})
        self.valores[prefixo+"msd/"] = 135.

    def momento(self, label, chave, *args, **kw):
        return self.valores[chave]

    def number_input(self, *args, key, **kw):
        return self.valores[key]

    selectbox = number_input

    def text_input(self,*args,**kw):
        return "Controle do trecho"

    def checkbox(self,*args,**kw):
        return False


class CbConstrução(TestCase):
    def test_limite_e_caso_sem_salto(self):
        p = Perfil.soldado(400,180,180,12,12,8)
        for sinal in ("positivo","negativo"):
            for libera in (False, True):
                with patch.object(ui, "st", MagicMock()):
                    checks, linhas, faltas = ui.concretagem(
                        Entrada(1.5,sinal), p, "soldado", 345, "kN·m", 1.,
                        confirmar_binario=lambda *a: libera)
                info = linhas[0]["controle_cb_obra"]
                self.assertAlmostEqual(info["teto"], 12.5*135/(12.5*135-5*6*8))
                self.assertEqual(info["binario_declarado"], libera)
                if not libera:
                    self.assertAlmostEqual(info["teto_mrd_kNm"],118.06121,5)
                    self.assertIn("1,165803",faltas[0])
                self.assertEqual(situacao(checks,faltas,[]), "ATENDE" if libera else "REPROVADO")

    def test_diagrama_compativel_e_metodos_distintos(self):
        t = dict(lb=8000., metodo=CENTRO, cb=1.5, msd=135.)
        self.assertEqual(teto_cb_obra(t, 0), 1.)
        self.assertIsNone(teto_cb_obra(t, None))
        self.assertIsNone(teto_cb_obra(t, 135.))
        self.assertIsNone(teto_cb_obra(dict(t,cb=1.010781672), 6.))
        self.assertIsNone(teto_cb_obra(dict(t,metodo=TOPO), 6.))

    def test_confirmacao_separa_combinacoes(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=60)
        with patch("streamlit.download_button", return_value=False) as baixar:
            def executar():
                baixar.reset_mock()
                app.run()
                self.assertFalse(app.exception)
                return json.loads(next(c.args[1] for c in baixar.call_args_list if c.args[0]=="Exportar caso em JSON"))
            executar()
            chave = "vm/0/obra/"
            for k,v in (("positivo/0/msd/kN·m",135.),("negativo/0/msd/kN·m",0.),("vsd",6.)):
                app.number_input(key=chave+k).set_value(v)
            executar()
            app.selectbox(key=chave+"positivo/0/estabilidade").select(CENTRO)
            executar()
            app.number_input(key=chave+"positivo/0/lb").set_value(8000.)
            app.number_input(key=chave+"positivo/0/cb").set_value(1.5)
            executar()
            confirmar = next(w for w in app.checkbox if w.label.startswith("Na concretagem, conferi os binários"))
            confirmar.check()
            d = executar()
            self.assertIn("binario_cb_obra",d["excecoes_conferidas"])
            app.number_input(key=chave+"vsd").set_value(7.)
            self.assertNotIn("binario_cb_obra", executar()["excecoes_conferidas"])
