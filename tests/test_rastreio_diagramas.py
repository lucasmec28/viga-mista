import json
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import FORMATO, VERSAO
from calculo import E
from diagramas import MODELO, integrar_diagramas, ler_diagramas
from rastreio import assinatura_flecha
from fases import CONTINUA
from interface_fases import trecho_aco
from catalogos import perfil_catalogo

APP=Path(__file__).resolve().parents[1]/"app.py"

class Diagramas(unittest.TestCase):
    def calc(self,txt,v=6000):
        return integrar_diagramas(ler_diagramas(MODELO+txt,v),v)

    def test_flecha_carga_central_e_superposicao(self):
        l=6000
        p=20_000
        i=8000
        m=p*l/4/1e6
        t=f"aco;0;3000;0;{m};{i}\naco;3000;6000;{m};0;{i}\n"
        r=self.calc(t)
        self.assertAlmostEqual(r["abscissa_mm"],l/2,places=6)
        self.assertAlmostEqual(r["flecha_mm"],p*l**3/(48*E*i*10000),places=8)
        # Incremento inverso na seção com inércia dupla.
        contra=t.replace("aco","curta").replace(str(i),str(2*i)).replace(str(m),str(-m))
        self.assertAlmostEqual(self.calc(t+contra)["flecha_mm"],r["flecha_mm"]/2,places=8)

    def test_momentos_de_engaste_e_inercias_por_trecho(self):
        l=6000
        p=20_000
        i=8000
        m=p*l/8/1e6
        t=f"curta;0;3000;{-m};{m};{i}\ncurta;3000;6000;{m};{-m};{i}\n"
        self.assertAlmostEqual(self.calc(t)["flecha_mm"],p*l**3/(192*E*i*10000),places=8)
        t="aco;0;3000;20;20;8000\naco;3000;6000;20;20;16000\n"
        r=self.calc(t)
        # Para curvaturas k e k/2, a rotação inicial corresponde a (7/16)kL.
        self.assertAlmostEqual(r["abscissa_mm"],.4375*l,places=8)
        self.assertAlmostEqual(r["flecha_mm"], (20e6/(E*8000e4))*(.4375*l)**2/2,places=8)

    def test_rejeita_lacuna_sobreposicao_inercia_zero(self):
        for invalida in ("aco;0;1000;0;1;1000\n", "aco;0;4000;0;1;20\naco;3000;6000;1;0;20\n",
                         "curta;0;6000;0;1;0\n", "longa;0;6000;0;NaN;10\n"):
            with self.subTest(invalida=invalida),self.assertRaises(ValueError):
                self.calc(invalida)

    def test_assinatura_muda_so_com_base_ou_valor(self):
        a={"Perfil de aço":"W", "final/flecha":3.62,"obra/flecha":0.25}
        self.assertEqual(assinatura_flecha(a,"operacao"),assinatura_flecha({**a,"obra/flecha":0.45},"operacao"))
        for b in ({"Perfil de aço":"W2"},{"final/flecha":3.63}):
            self.assertNotEqual(assinatura_flecha(a,"operacao"),assinatura_flecha({**a,**b},"operacao"))

class InterfaceSegura(unittest.TestCase):
    def app(self):
        return AppTest.from_file(str(APP),default_timeout=30).run()

    def campo(self,a,kind,label):
        return next(x for x in getattr(a,kind) if x.label.startswith(label))

    def abrir(self,a,obj):
        a.file_uploader[0].upload("caso.json",json.dumps(obj).encode(),"application/json").run()
        self.campo(a,"button","Importar caso").click().run()
        self.assertFalse(a.exception)

    def test_borda_condicional_e_reprovacao(self):
        a=self.app()
        self.assertFalse(any(x.label.startswith("Menor distância do eixo") for x in a.number_input))
        self.campo(a,"selectbox","Lado esquerdo").select("Borda livre").run()
        self.assertTrue(any("falta a distância do eixo" in s.value for s in a.info))
        self.campo(a,"number_input","Menor distância do eixo").set_value(75.).run()
        self.assertTrue(any("REPROVADO" in e.value and "distância do stud" in e.value for e in a.error))
        self.campo(a,"number_input","Menor distância do eixo").set_value(150.).run()
        self.assertTrue(any("armadura em laço" in s.value for s in a.info))
        self.campo(a,"text_input","Referência da verificação de costura").set_value("Detalhe conferido").run()
        self.assertFalse(any("falta a referência da verificação de costura" in s.value for s in a.info))

    def test_flecha_manual_fica_pendente_apos_alterar_perfil(self):
        a=self.app()
        self.campo(a,"checkbox","Conferir flecha (ELS)").check().run()
        self.campo(a,"radio","Como verificar a flecha").set_value("Informar flecha relativa do Robot").run()
        self.campo(a,"number_input","Flecha relativa compatível").set_value(5.5).run()
        self.assertTrue(any("aguardando confirmação" in v.value for v in a.warning))
        self.campo(a,"text_input","Modelo/revisão").set_value("Modelo sintético · ELS 1").run()
        self.campo(a,"button","Confirmar valor informado").click().run()
        self.assertTrue(any("flecha informada confirmada" in v.value for v in a.caption))
        self.campo(a,"selectbox","Perfil de aço").select("W 310 × 44,5").run()
        self.assertTrue(any("aguardando confirmação" in v.value for v in a.warning))
        self.assertFalse(any("Flecha relativa informada" in df.value.to_string() for df in a.dataframe))

    def test_csv_calcula_e_reabre_sem_repetir_confirmacao(self):
        with patch("streamlit.download_button",return_value=False) as cap:
            a=self.app()
            self.campo(a,"checkbox","Conferir flecha (ELS)").check().run()
            self.campo(a,"radio","Como verificar a flecha").set_value("Calcular com diagramas por fase (CSV)").run()
            t=MODELO+"aco;0;3250;0;32.5;8000\naco;3250;6500;32.5;0;8000\n"
            self.campo(a,"file_uploader","Diagramas de serviço").upload("servico.csv",t.encode(),"text/csv").run()
            self.campo(a,"text_input","Origem dos diagramas").set_value("Caso de serviço sintético").run()
            self.campo(a,"button","Confirmar diagramas").click().run()
            self.assertFalse(a.exception)
            self.assertTrue(any("Flecha por diagramas de serviço" in d.value.to_string() for d in a.dataframe))
            out=json.loads([c.args[1] for c in cap.call_args_list if c.args[0]=="Exportar caso em JSON"][-1])
            exp=20_000*6500**3/(48*E*8000*1e4)
            self.assertAlmostEqual(out["resultado_diagramas_els"]["flecha_mm"],exp,places=9)
            b=self.app()
            self.abrir(b,out)
            self.assertTrue(any("Flecha por diagramas de serviço" in d.value.to_string() for d in b.dataframe))
            self.campo(b,"selectbox","Perfil de aço").select("W 310 × 44,5").run()
            self.assertFalse(any("Flecha por diagramas de serviço" in d.value.to_string() for d in b.dataframe))

    def test_json_legado_preserva_origem_no_reexport(self):
        with patch("streamlit.download_button",return_value=False) as cap:
            a=self.app()
            f=a.session_state["ultimo_formulario"]
            antigo={k:v for k,v in f.items() if k!="final/neg_interno/status"}
            src={"rastreabilidade_R27":{"modelo":"ref-sintetica"},"diagramas_flecha_ELS":{"fonte":"externa"}}
            self.abrir(a,{"versão":"0.5.0","formato":FORMATO,"formulario":antigo,**src})
            exp=json.loads([v.args[1] for v in cap.call_args_list if v.args[0]=="Exportar caso em JSON"][-1])
            for k in src:
                self.assertEqual(exp[k],src[k])
            self.assertEqual(exp["versão"],VERSAO)

    def test_contencao_continua_exige_referencia(self):
        class Form:
            def selectbox(self,*_args,**_kw):return CONTINUA
            def text_input(self,*_args,**_kw):return self.fonte
        p=perfil_catalogo("W 310 × 44,5")
        args=(p,"W 310 × 44,5",345,"teste","teste","kN·m",1.,197.33,"inferior")
        f=Form()
        f.fonte=""
        with patch("interface_fases.st.caption"):
            self.assertIsNone(trecho_aco(f,*args))
            f.fonte="detalhe sintético"
            out=trecho_aco(f,*args)
        self.assertAlmostEqual(out["mrd"],223.56,places=6)
        self.assertEqual(out["referencia_contencao"],f.fonte)

if __name__=="__main__":
    unittest.main()
