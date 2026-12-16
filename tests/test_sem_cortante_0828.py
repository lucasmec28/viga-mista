"""As verificações de flexão disponíveis continuam ativas com VSd pendente."""
from dataclasses import replace
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from calculo import verifica
from fases import CONTINUA
from interface_fases import FIXA
from test_calculo import referencia


class SemCortante(TestCase):
    def test_calculo_estrito_e_diagnostico(self):
        viga = referencia()
        sem = replace(viga,vsd=None)
        with self.assertRaises(ValueError):
            verifica(sem)
        parcial = verifica(sem,parcial_sem_vsd=True)
        completo = verifica(viga)
        self.assertEqual(parcial["mrd"],completo["mrd"])
        self.assertEqual(parcial["checks"],[c for c in completo["checks"] if c[0]!="Cortante vertical"])
        for valor in (-1.,float('inf'),float('nan')):
            with self.assertRaises(ValueError):
                verifica(replace(sem,vsd=valor),parcial_sem_vsd=True)

    def test_apoio_e_vao_sem_vsd(self):
        saida=self.enterContext(patch("streamlit.download_button",return_value=False))
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=60)
        def ler():
            saida.reset_mock()
            app.run()
            self.assertFalse(app.exception)
            return json.loads(next(x.args[1] for x in saida.call_args_list if x.args[0]=="Exportar caso em JSON"))
        def definir(**valores):
            for chave,x in valores.items():
                app.number_input("vm/0/final/"+chave).set_value(x)
        ler()
        app.selectbox("vm/0/Vínculos da viga na fase final").select(FIXA)
        next(w for w in app.selectbox if w.label=="Critério de fechamento").select_index(1)
        ler()
        definir(**{"esquerdo/msd/kN·m":250.,"direito/msd/kN·m":0.})
        self.assertEqual(ler()["situacao"],"REPROVADO")
        app.selectbox("vm/0/final/esquerdo/estabilidade").select(CONTINUA)
        ler()
        app.text_input("vm/0/final/esquerdo/prova_contencao").set_value("Exemplo de ensaio")
        self.assertEqual(ler()["situacao"],"REPROVADO")
        definir(**{"positivo/kN·m":90.,"zero_e":1600.,"xmax":4000.,"zero_d":6500.})
        j=ler()
        self.assertIsNone(app.number_input("vm/0/final/vsd").value)
        self.assertEqual(j["situacao"],"REPROVADO")
        self.assertTrue(j["pendente"])
        self.assertAlmostEqual(j["apoios_aco_parciais"][0][2],193.01181818)
        self.assertTrue(any("REPROVADO nos apoios" in x.value for x in app.error))
        definir(**{"esquerdo/msd/kN·m":50.})
        self.assertEqual(ler()["situacao"],"PENDENTE")
        definir(**{"positivo/kN·m":450.})
        j=ler()
        self.assertEqual(j["situacao"],"REPROVADO")
        self.assertEqual(j["flexao_mista_parcial"][0][1],450.)
        self.assertTrue(any("REPROVADO na seção mista" in x.value for x in app.error))
