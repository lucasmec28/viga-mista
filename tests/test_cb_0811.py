"""NBR 8800, 5.4.2.3 a. Diagramas com e sem saturação das secantes."""
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from streamlit.testing.v1 import AppTest

from calculo import Perfil, verifica
from fases import CENTRO, resistencia_aco
from interface_fases import FIXA, resultados_apoio
from equilibrio import cb_do_trecho, limite_cb_parcial
from equacoes import desenvolvimento
from test_contencoes_089 import BASE

ACO = Perfil.soldado(400,170,170,12,12,8)
C = replace(BASE,perfil=ACO,vao=12000,msd=50,vsd=50,x_max=6000,nulo_esq=5000,nulo_dir=7000)
LADOS = ('esquerdo','direito')

def apoios(cb=3.,lb=5000):
    return {s:dict(titulo=s,msd=250,aco=resistencia_aco(ACO,None,345,CENTRO,lb=lb,cb=cb)) for s in LADOS}


class Estabilidade(TestCase):
    def test_linear_e_espelho(self):
        r=verifica(C)
        for lado in LADOS:
            for lb in (5000,3000,500):
                for fator in (1.,1.15,3.):
                    a=apoios(fator,lb)
                    checks,d=resultados_apoio(C,r,None,lado,a[lado],a)
                    cont=d['controle_cb']
                    self.assertEqual(a[lado]['aco']['cb'],fator)
                    self.assertEqual(cont['ma_kNm'],250-50*lb/4000*(1 if lado=='esquerdo' else 3))
                    self.assertAlmostEqual(d['cb'],min(fator,12.5/(12.5-5*lb/5000)))
                    if lb==5000 and fator==3.:
                        self.assertLess(checks[0][2],checks[0][1])
                        self.assertAlmostEqual(d['mrd'],226.92366332)
                        eq={v.nome:v.resultado for k,v in desenvolvimento(
                            C,r,checks,{'resistências_por_trecho':[d]}) if k=='eq'}
                        self.assertAlmostEqual(eq['C_b_diag'],5/3)
                        self.assertAlmostEqual(eq['M_cr'],d['mcr'])

    def test_teto_por_v_sem_interpolar(self):
        for lado in LADOS:
            for fator in (1.6,3.):
                a=apoios(fator)
                _,d=resultados_apoio(replace(C,vsd=51),{},None,lado,a[lado],a)
                self.assertNotIn('controle_cb',d)
                if fator==1.6:
                    self.assertEqual(d['cb'],1.6)
                    self.assertNotIn('limite_cb',d)
                else:
                    self.assertAlmostEqual(d['limite_cb']['teto'],3125/(625+3*(186.25+58.75)+4*122.5))
                    self.assertEqual(d['cb'],1.)
                    self.assertIn('VSd',d['origem_cb'])

    def test_arredondamento_do_cortante_nao_desativa_o_limite(self):
        a=apoios()
        _,d=resultados_apoio(replace(C,vsd=49.9999),{},None,"esquerdo",a["esquerdo"],a)
        self.assertIn("limite_cb",d)
        self.assertEqual(d["cb"],1.)

    def test_apoio_oposto_mais_solicitado_e_salto(self):
        a=apoios()
        a['direito']['msd']=350
        args=('esquerdo',a['esquerdo']['aco'],a,12000,5000,6000,7000,50)
        self.assertIsNone(cb_do_trecho(*args,vsd=50))
        self.assertIsNone(limite_cb_parcial(*args,vsd=50))
        teto=limite_cb_parcial(*args,vsd=70)
        self.assertEqual(teto['maximo_limite_kNm'],250)
        self.assertEqual(teto['maximo_global_kNm'],350)

    def test_inversao_na_tela(self):
        a=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=40).run()
        def preencher(d):
            for prefixo,v in d.items():
                next(e for e in a.number_input if e.label.startswith(prefixo)).set_value(float(v))
            a.run()
            self.assertFalse(a.exception)
        for prefixo,opcao in [('Perfil de aço','Entrada manual'),('Vínculos da viga',FIXA)]:
            next(e for e in a.selectbox if e.label.startswith(prefixo)).select(opcao)
        preencher({'Vão da viga':12000})
        preencher({'Altura d (':400,'Largura da mesa inferior':170,'Largura da mesa superior':170,
                   'Espessura da mesa inferior':12,'Espessura da mesa superior':12,'Espessura da alma':8,
                   'Momento positivo máximo de cálculo':50,'Cortante máximo de cálculo':50,
                   'Primeiro ponto de momento nulo':5000,'Segundo ponto de momento nulo':7000,
                   'Posição do máximo positivo':6000,'Momento negativo • apoio esquerdo':250,
                   'Momento negativo • apoio direito':250})
        for e in a.selectbox:
            if e.label.startswith('Condição de estabilidade') and 'apoio' in e.label:
                e.select(CENTRO)
        a.run()
        for e in a.number_input:
            if 'apoio' in e.label and e.label.startswith('Lb entre'): e.set_value(5000.)
            if 'apoio' in e.label and e.label.startswith('Cb do trecho'): e.set_value(3.)
        a.run()
        self.assertFalse(a.exception)
        self.assertEqual(sum('momento linear' in el.value for el in a.warning),2)
        df=a.dataframe[0].value
        apo=df[df['Verificação'].str.startswith('Momento negativo • apoio')]
        self.assertEqual(list(apo['Resistente ou disponível']),['226,92']*2)
        self.assertEqual(list(apo['Resultado']),['Não atende']*2)

    def test_apoios_compartilham_as_ordenadas_do_mesmo_lb(self):
        from fases import TRACIONADA
        from equilibrio import conferir_equilibrio
        perfil = Perfil.soldado(400,160,160,12,12,8)
        for espelho in (False,True):
            lado,outro = LADOS[::-1] if espelho else LADOS
            c = replace(C,perfil=perfil,vao=8000,msd=100,vsd=105,x_max=5000 if espelho else 3000,
                        nulo_esq=2000,nulo_dir=6000)
            a = {lado:dict(titulo=lado,msd=210,aco=resistencia_aco(perfil,None,345,CENTRO,lb=8000,cb=4)),
                 outro:dict(titulo=outro,msd=100,aco=dict(**resistencia_aco(perfil,None,345,TRACIONADA,
                                lb=8000,m1=-210,m2=-100,mcl=90),m_outro=-210))}
            self.assertFalse(conferir_equilibrio(c,a)["mensagem"])
            for extras in ((),((4000,90),)):
                checks,d=resultados_apoio(c,{},None,lado,a[lado],a,leituras=extras)
                self.assertLess(checks[0][2],checks[0][1])
                self.assertAlmostEqual(d['cb'],12.5*210/(2.5*210+4*90))
                self.assertAlmostEqual(d['mrd'],198.3737210923)
                self.assertEqual(d["controle_cb"]["mb_kNm"],90)
                self.assertEqual(a[lado]["aco"]["cb"],4.)

    def test_quartos_em_regioes_distintas_e_maximo_fora_de_lb(self):
        perfil = Perfil.soldado(400,115,115,9,9,6)
        c = replace(C,perfil=perfil,vao=16000,msd=240,vsd=40,x_max=8000,nulo_esq=2000,nulo_dir=14000)
        a = {lado:dict(titulo=lado,msd=80,aco=resistencia_aco(perfil,None,345,CENTRO,lb=6000,cb=2.6))
             for lado in LADOS}
        for lado in LADOS:
            checks,d=resultados_apoio(c,{},None,lado,a[lado],a)
            self.assertAlmostEqual(d['cb'],2000/920)
            self.assertAlmostEqual(d['mrd'],74.090158,5)
            self.assertLess(checks[0][2], checks[0][1])
            self.assertEqual(d['controle_cb']['mmax_kNm'],160)
            self.assertEqual(d['controle_cb']['mb_kNm'],40)
            _,t=resultados_apoio(replace(c,vsd=40.5),{},None,lado,a[lado],a)
            self.assertEqual(t["limite_cb"]["maximo_limite_kNm"],162)
            self.assertEqual(t["cb"],1.)
