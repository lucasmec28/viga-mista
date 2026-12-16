"""A faixa de Cdist não limita o equilíbrio da carga uniforme declarada."""
from dataclasses import replace
from unittest import TestCase

from calculo import Caso, Perfil, verifica
from cortantes import corte_principal
from equilibrio import conferir_equilibrio, ordenada_l1
from fases import DIST_SIMPL, cdist_l1
from fechamento import situacao


def viga():
    return Caso(Perfil.soldado(240,180,180,12,12,5),6000,345,30,30000,50,130,
                950,950,120,False,19,450,100,110,15,3,50.5,200,100,76,
                False,None,240,225,3000,False,600,5400,False,True,
                passo_nervuras=200,topo_livre=140,fundo_livre=100)


def apoios(me,md,uniforme=True):
    return {lado:dict(msd=m,mista=dict(metodo=DIST_SIMPL,uniforme=uniforme))
            for lado,m in (('esquerdo',me),('direito',md))}


class CortanteUniforme(TestCase):
    def test_psi_baixo(self):
        c = viga()
        r = verifica(c)
        with self.assertRaisesRegex(ValueError,'fora do intervalo'):
            cdist_l1(6000,600,3000,5400,240,135,135)
        a = apoios(135,135)
        for v in (225,None):
            d = conferir_equilibrio(replace(c,vsd=v),a)
            self.assertTrue(d['bloqueia'])
            self.assertAlmostEqual(d['v_min_kN'],250)
            self.assertAlmostEqual(d['diagrama']['m0_kNm'],375)
            checks = corte_principal(d,r['vrd'])
            self.assertAlmostEqual(checks[0][2],225.8181818)
            self.assertEqual(situacao(r['checks']+checks,['Cdist'],[]),'REPROVADO')
        t = ordenada_l1('Seção',1500,None,a,6000,600,3000,5400,240,1.)
        self.assertAlmostEqual(t['m_esperado_kNm'],146.25)

    def test_psi_alto_e_espelho(self):
        for me,md,e,x,d in [(1200,0,4800,5400,6000),(0,1200,0,600,1200)]:
            c = replace(viga(),nulo_esq=e,x_max=x,nulo_dir=d,msd=15)
            with self.assertRaisesRegex(ValueError,'fora do intervalo'):
                cdist_l1(6000,e,x,d,15,me,md)
            resultado = conferir_equilibrio(c,apoios(me,md))
            self.assertAlmostEqual(resultado['v_min_kN'],450)
            self.assertTrue(resultado['bloqueia'])

    def test_sem_declaracao_ou_com_posicao_errada(self):
        d = conferir_equilibrio(viga(),apoios(135,135,False))
        self.assertIsNone(d['diagrama'])
        self.assertEqual(d['v_min_kN'],225)
        d = conferir_equilibrio(replace(viga(),x_max=2900),apoios(135,135))
        self.assertTrue(d['bloqueia'])
        self.assertIsNone(d['diagrama'])
