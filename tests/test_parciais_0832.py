"""Decisões com cortante ausente e com Cb apenas diagnóstico."""
from dataclasses import replace
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from calculo import Caso, Perfil, verifica
from fases import CENTRO, resistencia_aco
from fechamento import situacao
from interface_fases import FIXA, resultados_apoio


def viga():
    p = Perfil.soldado(400, 200, 200, 14, 14, 8)
    return Caso(p, 8000, 345, 30, 28000, 50, 130, 1400, 1400, 160, True,
                19, 450, 105, 110, 15, 2, 50, 100, 50, 80, False, None,
                65, 72, 4000, False, 3000, 5000, exige_completa=True)


class Parciais(TestCase):
    def test_interacao_sem_cortante(self):
        with patch("streamlit.download_button", return_value=False) as saida:
            a = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'), default_timeout=60).run()
            a.selectbox("vm/0/Vínculos da viga na fase final").select(FIXA).run()
            for nome, v in {"positivo/kN·m":120., "zero_e":1000., "zero_d":5500., "xmax":3250.,
                            "esquerdo/msd/kN·m":100., "direito/msd/kN·m":100.}.items():
                a.number_input("vm/0/final/"+nome).set_value(v)
            saida.reset_mock()
            a.run()
            self.assertFalse(a.exception)
            self.assertTrue(any('Interação mínima' in t.value for t in a.error))
            j = json.loads(next(x.args[1] for x in saida.call_args_list if x.args[0]=="Exportar caso em JSON"))
            self.assertEqual(j['situacao'], 'REPROVADO')
            self.assertEqual([(x['n'], x['minimo_pinos']) for x in j['interacao_parcial_por_trecho']],
                             [(8, 17), (7, 17)])

    def test_excecao_apenas_para_interacao_completa(self):
        c = replace(viga(), msd=None, vsd=None)
        with self.assertRaises(ValueError):
            verifica(c)
        with self.assertRaises(ValueError):
            verifica(replace(c, exige_completa=False), parcial_sem_vsd=True, interacao_sem_msd=True)
        r = verifica(c, parcial_sem_vsd=True, interacao_sem_msd=True)
        self.assertAlmostEqual(r['q'], verifica(viga())['q'])
        self.assertIsNone(c.msd)
        self.assertIsNone(c.vsd)

    def test_diagnostico_nao_decide_o_apoio(self):
        c = viga()
        r = verifica(c)
        cb_real = 12.5*207/(2.5*207+6*67+4*65)
        for cb, esperado in [(1, 'REPROVADO'), (cb_real, 'ATENDE'), (4.9, 'PENDENTE')]:
            aco = resistencia_aco(c.perfil, 'soldado', 345, CENTRO, lb=8000, cb=cb)
            apoios = {lado:dict(titulo=lado, msd=207, aco=aco.copy()) for lado in ('esquerdo','direito')}
            for lado in apoios:
                checks, t = resultados_apoio(c, r, 'soldado', lado, apoios[lado], apoios,
                                               cargas_concentradas=True)
                pendencias = [t['origem_cb']] if t.get('limite_cb') else []
                self.assertEqual(situacao(checks, pendencias, []), esperado)
