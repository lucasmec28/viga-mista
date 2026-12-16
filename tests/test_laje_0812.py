"""Borda física, recorte da laje e folgas extremas da lista real."""
from dataclasses import replace
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import Caso, Perfil
from catalogos import MODOS_BF
from figuras import secao
from medidas import estacoes_com_desvios


class Geometria(TestCase):
    def test_lista_preserva_o_par_e_valida_todos_os_desvios(self):
        self.assertEqual(estacoes_com_desvios("20 10", 100), ((10, 20), None))
        self.assertEqual(estacoes_com_desvios("20:0;10:4,5", 100), ((10, 20), (4.5, 0)))
        for texto in ("10:0 20", "10:-1", "10:inf", "10:nan", "10:1 10:0", "100:3", "nan:0"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                estacoes_com_desvios(texto, 100)

    def test_laje_excluida_da_flexao_cobre_os_pinos(self):
        c = Caso(Perfil.soldado(250,150,150,10,10,6),6100,345,30,27000,50,110,0,762.5,
                 110,False,19,450,95,105,15,2,45.5,305,152.5,80,False,None,120,90,3050,True)
        with patch("figuras.png", lambda fig: fig):
            ax = secao(c,bordas_mm=(220,None)).axes[0]
            capa,nervura,pino,cabeca = ax.patches[3:7]
            self.assertEqual((capa.get_x(),nervura.get_x()),(-220,-220))
            self.assertGreater(cabeca.get_x(),capa.get_x())
            self.assertEqual(pino.get_x(),-49.5)
            self.assertEqual(next(l for l in ax.lines if l.get_color()=="#0063b1").get_xdata()[0],0)
            self.assertEqual(secao(c,bordas_mm=(0,None)).axes[0].patches[3].get_x(),0)
            self.assertEqual(secao(replace(c,largura_esq=100),bordas_mm=(220,None)).axes[0].patches[3].get_x(),-220)


class LajeTela(TestCase):
    def setUp(self):
        self.botao = self.enterContext(patch("streamlit.download_button",return_value=False))
        self.a = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=45)
        self.rodar()

    def campo(self,prefixo):
        return next(w for tp in ("number_input","checkbox","text_area","selectbox") for w in self.a.get(tp)
                    if w.label.startswith(prefixo))

    def rodar(self,*mudancas):
        for k,v in mudancas:
            self.campo(k).set_value(v)
        self.botao.reset_mock()
        self.a.run()
        self.assertFalse(self.a.exception)
        return json.loads(next(c.args[1] for c in self.botao.call_args_list if c.args[0]=="Exportar caso em JSON"))

    def test_vizinha_nao_apaga_o_criterio(self):
        self.rodar(("Lado esquerdo","Viga vizinha e borda"),("Pino alinhado",True))
        for b in (109.,110.,112.,114.,200.):
            d = self.rodar(("Eixo a eixo até a viga • esquerdo",110.),("Eixo até a borda • esquerdo",b))
            self.assertEqual(d["borda"]["distancia_mm"],b)
            self.assertEqual(d["entrada_mm_MPa_kNm_kN"]["largura_esq"],55.)
            linha = next(t for t in d["verificações"] if "distância do stud" in t["Verificação"])
            self.assertEqual(linha["Resultado"], "Não atende" if b < 114 else "Atende")
            self.assertEqual(any("eixo da vizinha" in w.value for w in self.a.warning),b>=110.)

    def test_importa_0811_com_borda_antes_omitida(self):
        d = self.rodar(("Pino alinhado",True),("Verificar a armadura de costura",True))
        d["versão"] = "0.8.11"
        d["formulario"].update({"ladoesquerdo":"Viga vizinha e borda",
                                "Eixo a eixo até a viga • esquerdo (mm)":110.,
                                "Eixo até a borda • esquerdo (mm)":112.})
        self.a.file_uploader[0].set_value(("anterior.json",json.dumps(d).encode(),"application/json"))
        self.rodar()
        next(b for b in self.a.button if b.label=="Importar caso").click()
        atual = self.rodar()
        self.assertEqual(atual["borda"]["distancia_mm"],112.)
        self.assertIsNone(atual["costura"])
        self.assertTrue(any("Dados antigos de viga interna" in w.value for w in self.a.warning))

    def test_mesma_lista_menor_qrd_na_interacao_maior_no_laco_e_costura(self):
        self.rodar(("Largura da nervura bF",MODOS_BF[1]),("Pino alinhado",True),("Vão da viga",6100.),
                   ("Primeira estação",152.5),("Verificar a armadura de costura",True))
        def lista(d):
            return " ".join(f"{152.5+i*305}:{d if i==8 else 0}" for i in reversed(range(20)))
        a = self.rodar(("Largura livre no fundo",90.),("Largura livre no topo",130.),
                       ("Posições das estações",lista(4.49)),("Área superior transversal",155.),
                       ("fy da armadura (MPa)",500.))
        b = self.rodar(("Posições das estações",lista(4.50)))
        self.assertFalse(any("eₘₕ adotado" in t.value for t in self.a.markdown))
        self.assertTrue(any("substituem a posição individual" in t.value for t in self.a.info))
        self.assertEqual(a["resistencia_pino"]["QRd_interacao_kN"],b["resistencia_pino"]["QRd_interacao_kN"])
        self.assertAlmostEqual(a["costura"]["q_demanda_kN"],61.242207,5)
        self.assertAlmostEqual(b["costura"]["q_demanda_kN"],76.552759,5)
        self.assertEqual(b["desvios_estacoes_mm"][8],4.5)
        self.rodar(("Lado esquerdo","Borda livre"))
        d = self.rodar(("Área resistente efetiva",80.),("Topo do stud até",25.),("Diâmetro da barra do laço",8.),
                       ("Posições das estações",lista(10)))
        self.assertAlmostEqual(d["borda"]["laco"]["TSd_kN"],38.276379,5)
        self.assertEqual(d["posição_stud"]["eixo"],10.)
        self.assertTrue(any("tração no laço" in e.value for e in self.a.error))
