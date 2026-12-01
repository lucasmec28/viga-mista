import unittest

from calculo import Caso, Perfil, verifica


def exemplo_cbca():
    """Vol. 2, exemplo 1A. Distribuição equivalente para reproduzir a contagem do manual."""
    return Caso(Perfil(300,140,4.75,9.5,281,3995,6492e4),7500,350,20,21290,
                75,140,1250,1250,137,False,19,415,125,135,10,1,55,
                7500/22,7500/44,0,True,274,270.26,144,3750,False)


class ConferenciaCBCA(unittest.TestCase):
    def test_volumes_1_e_2(self):
        c=exemplo_cbca()
        r=verifica(c)
        self.assertEqual((r["b"],r["ne"],r["nd"]),(1875,11,11))
        for campo,valor,tolerancia in [("q",70.7,.11),("qc",74.1,.12),("mrd",284.91,.15)]:
            self.assertAlmostEqual(r[campo],valor,delta=tolerancia)
        self.assertAlmostEqual(r["curta"].ief/1e4,22697,delta=20)
        self.assertAlmostEqual(r["longa"].ief/1e4,17387,delta=15)
        sig=1e6*(43.95/(c.perfil.inercia/150)+105.48/r["curta"].wef+35.15/r["longa"].wef)
        self.assertAlmostEqual(sig,304,delta=.2)
        # NBR 8800:2024, 5.4.3 e L.2.3.1.1.2: critérios diferentes do exemplo de 2012.
        self.assertAlmostEqual(r["vrd"],272.0455,places=3)
        self.assertAlmostEqual(r["eta_min"],.37961,places=4)
