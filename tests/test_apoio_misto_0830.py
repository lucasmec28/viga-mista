"""Interação e limite local na ausência de um dado de estabilidade."""
from dataclasses import replace
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from calculo import verifica
from fases import DIST_MCR, DIST_SIMPL
from interface_fases import FIXA, MISTA, falhas_apoio_pendente, resultados_apoio
from test_calculo import referencia


class ApoioMisto(TestCase):
    def test_ambos_os_lados(self):
        c=replace(referencia(),nulo_esq=1200.,nulo_dir=7800.)
        r=verifica(c)
        for lado in ("esquerdo","direito"):
            for metodo in (DIST_MCR,DIST_SIMPL):
                m=dict(area=1000.,fys=500.,cobr_eixo=35.,metodo=metodo)
                if metodo==DIST_MCR:
                    m["mcr"]=None
                else:
                    m.update(uniforme=False,cdist=None)
                entrada=dict(msd=120.,titulo="Momento negativo",mista=m)
                with self.assertRaises(ValueError):
                    resultados_apoio(c,r,"W 460 × 52,0",lado,entrada)
                def conferir():
                    return falhas_apoio_pendente(c,r,"W 460 × 52,0",lado,entrada)
                self.assertEqual(conferir()[0][1:3],(7,4))
                entrada["msd"]=1300.
                self.assertEqual(len(conferir()),2)
                m["cobr_eixo"]=None
                self.assertEqual(len(conferir()),1)
                m["area"]=None
                self.assertFalse(conferir())

    def test_quatro_para_seis_com_e_sem_mcr(self):
        download=self.enterContext(patch("streamlit.download_button",return_value=False))
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=60)
        def rodar():
            download.reset_mock()
            app.run()
            self.assertFalse(app.exception)
            return json.loads(next(x.args[1] for x in download.call_args_list if x.args[0]=="Exportar caso em JSON"))
        rodar()
        app.selectbox("vm/0/Vínculos da viga na fase final").select(FIXA)
        next(w for w in app.selectbox if w.label=="Critério de fechamento").select_index(1)
        rodar()
        for n,v in {"positivo/kN·m":90.,"vsd":170.,"zero_e":1200.,"zero_d":6500.,
                    "xmax":4000.,"esquerdo/msd/kN·m":100.,"direito/msd/kN·m":0.}.items():
            app.number_input("vm/0/final/"+n).set_value(v)
        rodar()
        base="vm/0/final/esquerdo/"
        app.selectbox(base+"sec").select(MISTA)
        rodar()
        app.number_input(base+"as").set_value(1000.)
        app.number_input(base+"c").set_value(30.)
        for valor in (None,550.):
            app.number_input(base+"mcr_dist/kN·m").set_value(valor)
            j=rodar()
            self.assertEqual(j["situacao"],"REPROVADO")
            verifica_apoio=next(l for l in j["verificações"] if "Interação completa • apoio esquerdo" in l["Verificação"])
            self.assertEqual(verifica_apoio["Resultado"],"Não atende")
            linha=next(l for l in app.dataframe[0].value.itertuples(index=False,name=None)
                       if "Interação completa • apoio esquerdo" in l[0])
            self.assertEqual(linha[1:3],("6,00","4,00"))
            if valor is None:
                self.assertTrue(any("estabilidade do apoio esquerdo" in msg for msg in j["pendente"]))
