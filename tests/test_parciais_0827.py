"""Regressões de serviço, concretagem e centros das nervuras."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock, patch

from calculo import Perfil, verifica
from diagramas import integrar_diagramas
from fases import TRACIONADA, CONTINUA
from fechamento import situacao
from formatacao import num
from interface_fases import concretagem
from servico import conferir_inercias
from test_eixos_0815 import projeto


class Parciais(TestCase):
    def test_articulacao_oposta_nao_apaga_referencia(self):
        fissurada = 12298.137719
        refs = dict(aco=7000., curta=31443.198010, longa=24000.)
        for lado, mi, mf in (("esquerdo",-150.,0.),("direito",0.,-150.)):
            for ix in (refs["curta"],fissurada):
                fases = dict(curta=[(0,8000,mi,mf,ix)])
                for apoios in ({lado:fissurada},{"esquerdo":8500.,"direito":9900.,lado:fissurada}):
                    linhas,_,erros = conferir_inercias(fases,refs,num,apoios_els=apoios)
                    self.assertEqual(linhas[0]["regioes_negativas"][0]["apoio"],lado)
                    self.assertEqual(bool(erros),ix!=fissurada)
                f = integrar_diagramas(fases,8000)["flecha_mm"]
                self.assertAlmostEqual(f,25.037949 if ix==fissurada else 9.792902,5)
                self.assertEqual(f>8000/350,ix==fissurada)

    def obra(self,mcl,m2,lb=4000.):
        base="obra/negativo/0"
        dados={"obra/positivo/0/msd/":100.,base+"/msd/":50.,base+"/mcl/":mcl,
               base+"/m2/":m2,base+"/lb":lb,"obra/vsd":135.,
               base+"/estabilidade":TRACIONADA,"obra/positivo/0/estabilidade":CONTINUA}
        form=Mock(valores=dados)
        form.number_input.side_effect=lambda *args,key,**kw: dados.get(key,1)
        form.momento.side_effect=lambda titulo,chave,*args,**kw: dados[chave]
        form.checkbox.return_value=False
        form.text_input.return_value="Caso de teste"
        form.selectbox.side_effect=lambda *args,key,**kw:dados[key]
        with patch("interface_fases.st",Mock(session_state={"ultimo_formulario":{base+"/lb":lb}})):
            checks,detalhes,faltas=concretagem(form,Perfil.soldado(300,150,150,10,10,8),"",345,"kN·m",1)
        self.assertTrue(faltas)
        self.assertEqual(len(detalhes),1)
        return situacao(checks,faltas,[]),checks

    def test_ordenadas_parciais_nos_dois_sentidos(self):
        for mcl,m2 in ((220,None),(None,220),(-220,None),(None,-220)):
            status,checks=self.obra(mcl,m2)
            self.assertEqual(status,"REPROVADO")
            self.assertAlmostEqual(next(t[2] for t in checks if t[1]==220),185.61)
        self.assertEqual(self.obra(10,None)[0],"PENDENTE")

    def test_secante_parcial(self):
        for mcl,m2,lb in ((70,None,500),(None,70,250)):
            status,checks=self.obra(mcl,m2,lb)
            self.assertEqual(status,"REPROVADO")
            self.assertTrue(any(v==480 and r<480 for _,v,r,_,_ in checks))

    def test_passo_real_mesmo_na_malha(self):
        c=replace(projeto("105,09:0 314,91:0 525,09:0"),fundo_livre=90.15,topo_livre=209.85,
                  largura_mh_real=150.,bf_nervura=150.,passo_nervuras=210.,
                  primeira=105.,passo=210.,emh=65.5,eixos_projeto=False)
        for d in (None,(0.,0.,0.)):
            with self.assertRaisesRegex(ValueError,"209.82 mm"):
                verifica(replace(c,desvios_estacoes=d))
            verifica(replace(c,desvios_estacoes=d,estacoes_reais=(105.,315.,525.)))

    def test_sentidos_opostos_exigem_desvios_por_estacao(self):
        c=replace(projeto("145:40 275:40 565:40"),fundo_livre=120.,topo_livre=140.,
                  largura_mh_real=130.,bf_nervura=130.,passo_nervuras=210.,
                  primeira=145.,passo=210.,emh=15.5)
        with self.assertRaisesRegex(ValueError,"mesmo sentido.*posição:desvio"):
            verifica(replace(c,desvios_estacoes=None))
        self.assertEqual(verifica(c)["passo_min"],130.)
