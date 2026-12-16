"""Os pontos usados na estabilidade pertencem ao mesmo Lb do diagrama."""
from types import SimpleNamespace
from unittest import TestCase

from calculo import Perfil
from equilibrio import conferir_equilibrio
from fases import TRACIONADA, resistencia_aco
from interface_fases import _pontos_trecho


class LimiteDoTrecho(TestCase):
    def conferir(self, lado, mcl, exigir):
        p = Perfil.soldado(350,160,160,12,12,8)
        for i in range(100):
            vao = (915000+i)/100
            inicio = (565000+i)/100
            fim = (740000+i)/100
            direito = lado == "direito"
            c = SimpleNamespace(perfil=p,vao=vao,fy=345,largura_por_vao=False,
                                nulo_esq=0 if direito else 3500, fim_positivo=inicio if direito else vao,
                                x_max=3000 if direito else (615000+i)/100,msd=125,vsd=150)
            aco = resistencia_aco(p,'',345,TRACIONADA,lb=3500.,m1=-150,m2=0,mcl=mcl)
            ap = {lado:dict(msd=150,aco=aco),
                  "esquerdo" if direito else "direito":dict(msd=0)}
            d = conferir_equilibrio(c,ap)
            self.assertEqual(d["exige_justificativa"],exigir,(lado,vao,d["mensagem"]))
            self.assertEqual(bool(d["aumentos_cortante"]),exigir)
            pontos = dict(_pontos_trecho(lado,3500,vao))
            self.assertEqual(pontos["M2"],inicio if direito else 3500)
            self.assertEqual(pontos["MCL"],fim if direito else 1750)
            if exigir:
                a = d["aumentos_cortante"][0]
                self.assertEqual(a["x_mm"],[inicio,fim,vao] if direito else [0,1750,3500])
                self.assertAlmostEqual(a["v_medios_kN"][1]-a["v_medios_kN"][0],200/7)

    def test_crescimento_nos_dois_apoios(self):
        for lado in ("esquerdo","direito"):
            self.conferir(lado,-100,True)

    def test_decrescente_sem_falso_alerta(self):
        for lado in ("esquerdo","direito"):
            self.conferir(lado,-50,False)
