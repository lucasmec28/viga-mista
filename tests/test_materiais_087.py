"""C04 e conferência de hipóteses de projeto. Ensaios sintéticos."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from ajudas import ajuda_campo
from calculo import Caso, Perfil, verifica, envoltoria_costura
from fases import DIST_MCR, negativo_misto
from fechamento import calcular_laco
from interacao import trecho_critico, trechos_lote
from materiais import validar_fy_armadura


class Armaduras(unittest.TestCase):
    def test_classes_e_ajudas(self):
        for fy in (250,500,600):
            self.assertEqual(validar_fy_armadura(fy), f"CA-{fy//10}")
            dados, _ = calcular_laco(76.55,1,100,fy,25,95,10,50)
            self.assertAlmostEqual(dados["TRd_kN"],100*fy/1150)
        self.assertIn("L.2.2.2",ajuda_campo("Largura efetiva no ELS"))
        self.assertIn("L.4.3.1",ajuda_campo("Trechos de contagem"))

    def test_resistencia_sem_classe_nao_chega_aos_tres_calculos(self):
        c = Caso(Perfil.soldado(200,120,120,8,8,6), 6600,250,30,27000,50,120,
                 750,750,152.5,False,19,450,95,105,10,1,66.75,305,100,0,
                 True,None,120,80,3300,False,largura_por_vao=True,exige_completa=True,
                 fundo_livre=134,topo_livre=171,passo_nervuras=305,desvio_stud=0)
        r = verifica(c)
        self.assertAlmostEqual(envoltoria_costura(c,r,75,600,2400)[1]['vRd_kN_m'],199.912532,places=5)
        for fy in (700,5000,500.01,float('nan'),True):
            with self.subTest(fy=fy):
                with self.assertRaisesRegex(ValueError,'CA-50'):
                    envoltoria_costura(c,r,75,fy,2400)
                with self.assertRaisesRegex(ValueError,'CA-50'):
                    calcular_laco(71.45,1,62.34,fy,25,95,6.3,50)
                with self.assertRaisesRegex(ValueError,'CA-50'):
                    negativo_misto(c,r,"Entrada manual","esquerdo",240,fy,30,DIST_MCR,mcr=800)

    def test_pico_descentrado_com_e_sem_cruzamento(self):
        casos=[("A",0,6000,8000,110), ("B",500,2500,8500,120)]
        linhas=[dict(combinacao=nome,pico_mm=pico,secao_mm=x,requeridos=18,disponiveis=15)
                for nome,pico,x in (("A",6000,4600),("B",2500,3700))]
        a,b=trechos_lote(casos,linhas)
        self.assertTrue(a["cruza_pico"] and b["cruza_pico"])
        self.assertEqual((a["zero_adotado_mm"],b["zero_adotado_mm"]),(0,8500))
        self.assertFalse(trecho_critico("C",0,6000,8000,4000,18,15)["cruza_pico"])
        self.assertFalse(trecho_critico("D",0,6000,8000,6200,4,5)["cruza_pico"])


class Interface(unittest.TestCase):
    def setUp(self):
        self.baixar = self.enterContext(patch('streamlit.download_button',return_value=False))
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=50)
        self.rodar()

    def campo(self, prefixo):
        return next(w for t in ('number_input','checkbox','text_input','selectbox','button','text_area')
                    for w in self.app.get(t) if w.label.startswith(prefixo))

    def rodar(self,*pares):
        for k,v in pares:
            self.campo(k).set_value(v)
        self.baixar.reset_mock()
        self.app.run()
        self.assertFalse(self.app.exception)
        return json.loads(next(b.args[1] for b in self.baixar.call_args_list if b.args[0]=="Exportar caso em JSON"))

    def importar(self,d):
        self.app.file_uploader[0].set_value(("antigo.json",json.dumps(d).encode(),"application/json"))
        self.rodar()
        self.campo("Importar caso").click()
        return self.rodar()

    def test_costura_importada_fora_da_faixa(self):
        d=self.rodar(("Verificar a armadura de costura",True))
        campo="fy da armadura (MPa)"
        self.assertEqual(self.campo(campo).options,["CA-25 · 250 MPa","CA-50 · 500 MPa","CA-60 · 600 MPa"])
        self.assertIn('8.3.1',self.campo(campo).help)
        d["formulario"][campo]=5000.
        d["versão"]="0.8.6"
        d=self.importar(d)
        for novo in (d,self.rodar(),self.importar(d)):
            self.assertEqual(novo["formulario"][campo],5000.)
            self.assertIsNone(novo["costura"])
            self.assertNotEqual(novo["situacao"],"ATENDE")
            self.assertIn("CA-60"," ".join(novo["pendente"]))
            self.assertTrue(novo["verificações"])
        d=self.rodar((campo,500.))
        self.assertEqual(d['costura']['fy_MPa'],500.)
        self.assertEqual(self.rodar()['costura']['fy_MPa'],500.)

    def test_laco_sem_classe_preserva_flexao(self):
        self.rodar(("Pino alinhado",True),("Lado esquerdo","Borda livre"))
        d=self.rodar(("Eixo até a borda • esquerdo",200.),("Momento positivo máximo",590.))
        self.assertIn("borda/fy_laco",d["formulario"])
        d["formulario"]["borda/fy_laco"]=700.
        d=self.importar(d)
        self.assertIsNone(d["borda"]["laco"])
        self.assertIn("CA-60"," ".join(d["pendente"]))
        self.assertEqual(d["situacao"],"REPROVADO")
        self.assertTrue(any("Momento positivo" in linha["Verificação"] and linha["Resultado"]=="Não atende"
                            for linha in d["verificações"]))

    def test_pico_descentrado_alerta_do_principal_e_do_lote(self):
        self.rodar(("Momento máximo no meio",False),("Há cargas concentradas",True))
        d=self.rodar(("Distância do apoio esquerdo a M",4800.),("Seção 1 • x",3600.),
                     ("Seção 1 • momento",111.),
                     ("Regiões positivas ELU","combinacao;zero_esq_mm;pico_mm;zero_dir_mm;msd_kNm\nA;0;2150;6500;120"))
        d=self.rodar(
                     ("Seções críticas do lote","combinacao;pico_mm;secao_mm;msd_kNm\nA;2150;3000;109"))
        self.assertEqual([v["zero_adotado_mm"] for v in d["trechos_criticos"]],[0.,6500.])
        self.assertTrue(all(v["cruza_pico"] for v in d["trechos_criticos"]))
        self.assertTrue(any((w.key or '').endswith('/fluxo_critico') for w in self.app.text_input))
