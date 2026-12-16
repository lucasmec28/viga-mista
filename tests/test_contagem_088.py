"""Decisão inteira da interação e redimensionamento no modo Estudo."""
import json
from dataclasses import replace
from math import sqrt
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from calculo import Caso, Perfil, verifica
from catalogos import perfil_catalogo
from fechamento import atende_criterio, situacao, tensoes_elasticas_positivas
from interacao import minimo_inteiro, por_lado, verificar_lote


def exemplo():
    return Caso(perfil_catalogo("W 310 × 38,7"), 12000, 345, 30, 4760*sqrt(30),
                50, 125, 900, 900, 150, True, 19, 450, 100, 105, 20,
                1, 55, 400, 200, 0, True, None, 320, 320/3, 6000, True,
                largura_por_vao=True, fundo_livre=120)


class Contagem088(TestCase):
    def test_doze_de_treze_reprova_mesmo_com_deficit_inferior_a_um_bilionesimo(self):
        c = replace(exemplo(), vao=7320, x_max=3660, largura_esq=457.085, largura_dir=457.085,
                    altura_laje=105.17, altura_pino=95, cob_req=10, ec=27000, passo=305,
                    primeira=100, msd=159.81, vsd=140.43, exige_completa=True)
        r = verifica(c)
        self.assertEqual(r["n_integral"], 13)
        self.assertTrue(0 < 1-r["eta"] < 1e-9)
        self.assertEqual(situacao(r["checks"], [], []), "REPROVADO")
        falhas = [k for k,s,d,u,_ in r["checks"] if not atende_criterio(s,d,u)]
        self.assertEqual(falhas, ["Grau mínimo de interação"])
        with self.assertRaisesRegex(ValueError, "interação completa"):
            tensoes_elasticas_positivas(c, r, (0, 32, 32))
        lote = verificar_lote(c, [("DC-12", 0, 3660, 7320, 159.81)])
        for t in r["interacao_trechos"] + lote:
            self.assertEqual((t["n"], t["minimo_pinos"], t["atende"]), (12, 13, False))
            self.assertEqual(t["eta"], r["eta"])
        corrigido = verifica(replace(c, passo=280))
        self.assertTrue(all(t["atende"] for t in corrigido["interacao_trechos"]))
        self.assertEqual(situacao(corrigido["checks"], [], []), "ATENDE")

    def test_teto_exato_e_igualdade_aparente_por_arredondamento_binario(self):
        self.assertEqual(minimo_inteiro(.14, .01), 14)
        self.assertEqual(minimo_inteiro(.14000000000001, .01), 15)
        # O resultado decimal da fração é menor que 1 (ou 0,5), mas o
        # float mais próximo coincide com o valor mínimo requerido.
        for n, grau in ((6, 1.), (3, .5)):
            e, d = por_lado(0, 1, 2, n, n+1, .016666666666666666, .1, grau)
            self.assertEqual(e["minimo_pinos"], n+1)
            self.assertLess(e["eta"], grau)
            self.assertFalse(e["atende"])
            self.assertGreaterEqual(d["eta"], grau)
            self.assertTrue(d["atende"])
        self.assertTrue(atende_criterio(1, 1, "fração"))
        self.assertTrue(atende_criterio(1, 1-1e-10, "mm"))

    def test_estudo_recalcula_a_resistencia_com_os_pinos_candidatos(self):
        c = exemplo()
        for n, equivalente, passa in ((10, 13, False), (11, 12, False), (12, 11, True), (15, 10, True)):
            r = verifica(replace(c, passo=6000/n, primeira=3000/n))
            self.assertGreater(r["mrd"], c.msd)
            for t in r["interacao_trechos"]:
                self.assertEqual((t["n"], t["minimo_pinos"], t["atende"]), (n, equivalente, passa))
                self.assertEqual(t["n_estudo"], 12)
        completa = verifica(replace(c, exige_completa=True))
        self.assertEqual(completa["interacao_trechos"][0]["minimo_pinos"], 21)
        lote = verificar_lote(c, [("A",0,6000,12000,320), ("B",0,6000,12000,360),
                                  ("C",0,6000,12000,500)])
        self.assertEqual([t["n_estudo"] for t in lote], [12,12,15,15,None,None])

    def test_compara_com_enumeracao_e_preserva_estacoes_inteiras(self):
        for grupo in (1,2,3):
            c = replace(exemplo(), perfil=Perfil.soldado(380,230,230,12,12,8), pinos_linha=grupo,
                        afast_transv=80, bf_nervura=225, fundo_livre=220, escorada=False)
            for momento in (120, 435, 1000):
                atual = replace(c, msd=momento)
                r = verifica(atual)
                primeiro = None
                for i in range(1, (r["n_integral"]+grupo-1)//grupo + 1):
                    v = verifica(replace(atual, passo=6000/i, primeira=3000/i))
                    self.assertEqual(v["ne"], i*grupo)
                    if v["mrd"] >= momento and v["eta"] >= v["eta_min"]:
                        primeiro = i*grupo
                        break
                self.assertEqual(r["interacao_trechos"][0]["n_estudo"], primeiro)

    def test_linha_neutra_fora_do_dominio_apenas_em_candidatos_menores(self):
        c = replace(exemplo(), perfil=Perfil.soldado(360,300,100,30,30,6), passo=300, primeira=150)
        self.assertEqual(verifica(c)["interacao_trechos"][0]["n_estudo"], 18)
        with self.assertRaisesRegex(ValueError, "mesa inferior"):
            verifica(replace(c, passo=375, primeira=187.5))

    def test_doze_de_treze_tela_e_json(self):
        with patch("streamlit.download_button", return_value=False) as baixar:
            tela = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=40).run()
            for prefixo, valor in (("Vão da viga",7320.), ("Eixo a eixo até a viga • esquerdo",914.17),
                                   ("Eixo a eixo até a viga • direito",914.17), ("Altura total da laje",105.17),
                                   ("Momento positivo máximo",159.81), ("Cortante máximo de cálculo",140.43)):
                next(i for i in tela.number_input if i.label.startswith(prefixo)).set_value(valor)
            baixar.reset_mock()
            tela.run()
            self.assertFalse(tela.exception)
            d = json.loads(next(v.args[1] for v in baixar.call_args_list if v.args[0]=="Exportar caso em JSON"))
            self.assertEqual(d["situacao"], "REPROVADO")
            self.assertTrue(any("Interação mínima" in i.value and "REPROVADO" in i.value for i in tela.error))
            inter = [v for v in d["verificações"] if v["Verificação"].startswith("Interação mínima")]
            self.assertEqual([v["Resultado"] for v in inter], ["Não atende"]*2)
            self.assertEqual([(t["n"],t["minimo_pinos"],t["atende"]) for t in d["interacao_trechos"]],
                             [(12,13,False)]*2)
            quadro = next(t.value for t in tela.dataframe if "Studs disponíveis" in t.value.columns)
            self.assertEqual(quadro["Resultado"].tolist(), ["Não atende"]*2)
