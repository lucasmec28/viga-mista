"""O formulário deve impedir o fechamento dos dois casos com esforços incompatíveis."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from fases import CONTINUA, TRACIONADA, DIST_SIMPL


class Fechamento087(TestCase):
    def test_apoios_e_obra_com_confirmacoes_ficticias(self):
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=55)
        botao = self.enterContext(patch('streamlit.download_button', return_value=False))

        def run():
            botao.reset_mock()
            at.run()
            self.assertFalse(at.exception)
            return json.loads(next(a.args[1] for a in botao.call_args_list if a.args[0]=="Exportar caso em JSON"))

        def campo(seq,prefixo):
            return next(i for i in seq if i.label.startswith(prefixo))
        def change(dic):
            for k,v in dic.items():
                opts=[w for w in list(at.number_input)+list(at.selectbox)+list(at.checkbox)+list(at.radio)+list(at.text_input) if ((w.key and k in w.key) or k==w.label)]
                assert len(opts)==1,(k,[w.key for w in opts])
                if isinstance(v,tuple):opts[0].select_index(v[0])
                else:opts[0].set_value(v)
            return run()
        def confirmar():
            for i in at.text_input:
                if i.key.startswith(('origem_flecha/','fechamento/')):
                    i.set_value('Referência fictícia de ensaio ' + i.key.split('/')[-1])
            campo(at.checkbox,'Confirmei no modelo').set_value(True)
            d=run()
            for b in at.button:
                if (b.key or '').startswith('origem_flecha/'): b.click()
            d=run()
            for i in at.text_input:
                if i.key.startswith('fechamento/'):i.set_value('Referência fictícia de ensaio '+i.key.split('/')[-1])
            d=run()
            if any('fechamento/confirmado' in (i.key or '') for i in at.checkbox): d=change({'fechamento/confirmado':True})
            return d

        run()
        change({'Identificação da viga':'Controle sintético | Apoios','Perfil de aço':'Entrada manual',
                'Vão da viga':12000.,'/perfil/especificacao':'A572 Gr.50 sintético','Vínculos da viga':(1,),
                'Altura total da laje':130.,'Nervuras em':'Paralelas','Condição construtiva':(1,),
                'obra/positivo/0/msd':0.,'obra/negativo/0/msd':0.,'obra/vsd':0.})
        change({'Altura d (mm)':400.,'Largura da mesa superior':160.,'Largura da mesa inferior':160.,
                'Espessura da mesa inferior':12.,'Espessura da mesa superior':12.,'Espessura da alma':8.,
                'Espaçamento longitudinal':120.,'Primeira estação':60.,'Pinos por estação':(1,),
                'final/positivo/kN':85.,'final/vsd':113.334,'final/zero_e':3000.,'final/zero_d':9000.,
                'final/xmax':6000.,'final/esquerdo/msd':255.,'final/direito/msd':255.,
                'final/sem_secoes':True,'final/servico':True,'obra/els':True})
        change({'obra/flecha':0.,'obra/limite_flecha':18.,'final/esquerdo/sec':(1,),
                'final/direito/estabilidade':TRACIONADA,'/servico/Pré-cura':0.,'/servico/Pós-cura de curta':50.,
                '/servico/Pós-cura de longa':0.,'Conferir flecha relativa':True})
        change({'final/esquerdo/as':800.,'final/esquerdo/c':30.,'final/esquerdo/dist':DIST_SIMPL,
                'final/direito/lb':4800.,'final/flecha':4.,
                **{f'els/apoio/{l}/pre':0. for l in ['esquerdo','direito']},
                **{f'els/apoio/{l}/pos':-150. for l in ['esquerdo','direito']}})
        def m(x):return 4*340*(x/12)*(1-x/12)-255
        for mc in (-3.4,round(m(9.6),3)):
            d=change({'final/esquerdo/fonte_cdist':True,'final/direito/m2/':71.4,'final/direito/mcl/':mc})
            d=confirmar()
            self.assertEqual(d['situacao'], 'PENDENTE' if mc==-3.4 else 'REPROVADO')
            self.assertTrue(d["externos_confirmados"])
            self.assertIn("1.500,000 mm",d["criterio_largura_els"])
            if mc == -3.4:
                self.assertEqual(len(d["pendente"]),1)
                self.assertIn("-37,4", d["pendente"][0])


        # C02 · Esforços da fase de construção em outro trecho. O apoio em operação tem Lb de 3 m.
        change({'Condição construtiva':(0,),'obra/positivo/0/msd':200.,'obra/negativo/0/msd':280.,
                'obra/vsd':100.,'obra/flecha':3.,'final/direito/lb':3000.,
                '/servico/Pré-cura':20.,**{f'els/apoio/{l}/pre':-15. for l in ['esquerdo','direito']}})
        change({'obra/positivo/0/estabilidade':CONTINUA,'obra/negativo/0/estabilidade':TRACIONADA,
                'final/esquerdo/fonte_cdist':True,'final/direito/m2/':0.,'final/direito/mcl/':round(m(10.5),3)})
        change({'obra/positivo/0/prova_contencao':'Hipótese fictícia de ensaio, mesa superior contida',
                'obra/negativo/0/lb':1500.})
        change({'obra/negativo/0/m2/':-280.,'obra/negativo/0/mcl/':200.})
        for v in (100.,640.):
            d=change({'obra/vsd':v})
            d=confirmar()
            # A secante de 640 kN também excede VRd quando o V informado é menor.
            self.assertEqual(d['situacao'],'REPROVADO')
            rotulo = "Construção • cortante mínimo" if v == 100 else "Construção • cortante do aço"
            self.assertTrue(any(w["Verificação"]==rotulo and w["Resultado"]=="Não atende"
                                for w in d["verificações"]))
            if v==100:
                self.assertIn("640",d["pendente"][0])
                self.assertTrue(d["externos_confirmados"])
