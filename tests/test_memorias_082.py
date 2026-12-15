"""Concordância entre verificações, resumo, PDF e equações do Word."""
from dataclasses import replace
from io import BytesIO
from unittest import TestCase

from docx import Document
from docx.oxml.ns import qn

from calculo import Caso, costura_transversal, verifica
from catalogos import perfil_catalogo
from equacoes import avaliar, desenvolvimento
from fases import DIST_SIMPL, negativo_misto
from interacao import verificar_lote
from memoria import conteudo, criterio_governante_viga, pdf, utilizacao, word
from test_calculo import referencia


NOME = "W 310 × 38,7"


def caso():
    return Caso(perfil_catalogo(NOME), 6500, 345, 30, 27000, 50, 110, 812.5, 812.5,
                134, True, 19, 450, 95, 105, 10, 1, 0, 100, 100, 0, False, 100,
                120, 90, 3250, False, largura_por_vao=True, exige_completa=True)


def blocos(c, r, checks, meta, nivel="Completa"):
    dados = dict(viga="V1", perfil=NOME, pino="Ø19", deck="Fôrma de aço", **meta)
    itens = conteudo(c, r, checks, dados, [], (None, None), nivel)
    return [(tipo, item) for tipo, item in itens if tipo != "img"]


def equacoes(itens):
    return {v.nome: v.resultado for tipo, v in itens if tipo == "eq"}


def texto_memoria(itens):
    return " ".join(str(v) for tipo, v in itens if tipo in ("p", "tbl", "sub"))


class Memorias(TestCase):
    def test_lote_governa_flexao_outro_pico_governa_interacao(self):
        c = caso()
        r = verifica(c)
        lote = verificar_lote(c, [("ELU1", 0, 600, 6500, 70), ("ELU2", 0, 3250, 6500, 380)])
        pico = lote[2]
        meta = dict(interacao_trechos=r["interacao_trechos"], interacao_lote=lote,
                    interacao_lote_critico=lote[0], interacao_lote_flexao=pico)
        checks = r["checks"] + [("Momento positivo • ELU2", 380, pico["mrd_kNm"], "kN·m", "L.2.3.1.1")]
        for nivel in ("Simplificada", "Detalhada", "Completa"):
            with self.subTest(nivel=nivel):
                itens = blocos(c, r, checks, meta, nivel)
                doc = Document(BytesIO(word(itens)))
                texto = " ".join(p.text for p in doc.paragraphs)
                self.assertIn("ELU2 (pico em x = 3250 mm)", doc.paragraphs[3].text)
                self.assertIn("102,14%", doc.paragraphs[3].text)
                self.assertIn("pico da combinação ELU1", texto)
                self.assertIn("lado esquerdo", texto)
                self.assertIn("lado direito", texto)
                if nivel != "Completa":
                    self.assertTrue(pdf(itens).startswith(b"%PDF"))
                    continue
                self.assertIn("Critério governante após a cura • Momento positivo • ELU2", texto)
                usos = equacoes(itens)
                self.assertAlmostEqual(usos["U_viga"], 102.14, delta=.005)
                self.assertEqual(usos["U_viga"], usos["U_lote1"])
                self.assertAlmostEqual(usos["U_M"], 32.26, delta=.005)
                ultima = doc.element.findall(".//"+qn("m:oMath"))[-1]
                self.assertIn("102,14", "".join(ultima.itertext()))

    def test_governante_entre_apoios_cortante_lote_e_principal(self):
        for titulo in ("Momento positivo", "Cortante vertical", "Momento negativo • apoio esquerdo",
                       "Momento negativo • apoio direito", "Momento positivo • ELU3"):
            with self.subTest(titulo=titulo):
                c = caso()
                r = verifica(c)
                base = r["checks"] + [(nome, 12, 150, "kN·m", "") for nome in
                                      ("Momento negativo • apoio esquerdo", "Momento negativo • apoio direito",
                                       "Momento positivo • ELU3")]
                # Geometria pode reprovar, mas não entra na utilização em flexão e cortante.
                base.append(("Ocupação no fundo da nervura", 125, 50, "mm", "Geometria"))
                checks = [(n, 1.15*d if n == titulo else s, d, u, ref) for n, s, d, u, ref in base]
                gov = criterio_governante_viga(checks)
                self.assertEqual(gov[0], titulo)
                usos = equacoes(desenvolvimento(c, r, checks, {}))
                self.assertAlmostEqual(usos["U_viga"], 100 * utilizacao(gov))

    def test_costura_externa_sem_equacoes_mesmo_com_entradas_residuais(self):
        c = referencia()
        r = verifica(c)
        arm = dict(At_mm2_m=75, fy_MPa=600, densidade_kg_m3=2400)
        for nivel in ("Simplificada", "Detalhada", "Completa"):
            for externa in (False, True):
                meta = dict(costura=arm if externa else None, costura_externa=externa)
                itens = blocos(c, r, r["checks"], meta, nivel)
                self.assertNotIn("v_Rd", equacoes(itens))
                self.assertIn("não calculou a resistência", texto_memoria(itens))
                self.assertNotIn("At/s por plano", texto_memoria(itens))
        checks = r["checks"] + costura_transversal(c, r, 75, 600, 2400)
        itens = blocos(c, r, checks, dict(costura=arm))
        self.assertAlmostEqual(equacoes(itens)["v_Rd"], checks[-2][2])
        self.assertNotIn("não calculou a resistência", texto_memoria(itens))

    def test_rigidez_homogeneizada_identificada_em_todos_os_niveis(self):
        c = replace(caso(), nulo_esq=1100., nulo_dir=5400., largura_por_vao=False)
        r = verifica(c)
        t = negativo_misto(c, r, NOME, "esquerdo", 500., 500., 30., DIST_SIMPL, cdist=1.3)
        meta = {"resistências_por_trecho": [dict(t, titulo="Apoio esquerdo", mesa="inferior")]}
        for nivel in ("Simplificada", "Detalhada", "Completa"):
            itens = blocos(c, r, r["checks"], meta, nivel)
            self.assertIn("I fissurada = 11.203,31 cm⁴", texto_memoria(itens))
            self.assertIn("210,00 GPa", texto_memoria(itens))
            self.assertIn("200,00 GPa", texto_memoria(itens))
        self.assertEqual(equacoes(itens)["A_eq"], 525)
        self.assertAlmostEqual(equacoes(itens)["I_neg"], t["ineg"])

    def test_intervalos_reais_cotas_de_nervura_e_criterio_de_flecha(self):
        real = replace(referencia(), estacoes_reais=(250, 524, 1072, 2716, 6552))
        pendente = replace(real, fixacoes_adicionais=True, passo_fix_forma=None)
        paralela = replace(caso(), pinos_linha=2, afast_transv=130, fundo_livre=155, topo_livre=100)
        for c in (real, pendente, paralela):
            r = verifica(c)
            meta = {"criterio_flecha": dict(divisor=350, limite_mm=c.vao/350)}
            itens = blocos(c, r, r["checks"], meta)
            texto = texto_memoria(itens)
            self.assertIn("L / 350,00", texto)
            if c is pendente:
                self.assertIn("Informar o maior intervalo", texto)
                self.assertNotIn("Fixações da fôrma contra arrancamento", texto)
            elif c is real:
                self.assertIn("3.836,00 mm", texto)
                self.assertIn("fixações intermediárias", texto)
            else:
                self.assertIn("155,00 mm no fundo e 100,00 mm no topo", texto)
                self.assertIn("149,00 mm", texto)
                self.assertIn("Faixa geométrica de 76,00 a 81,00 mm", texto)
            for _, _, a, b, vals, sol, res, _ in (v for tipo, v in itens if tipo == "criterio"):
                self.assertAlmostEqual(avaliar(a, vals), sol)
                self.assertAlmostEqual(avaliar(b, vals), res)

    def test_limite_fixo_pendente_e_origem_da_fla(self):
        c = caso()
        r = verifica(c)
        meta = dict(criterio_flecha=dict(divisor=None, limite_mm=14.286, pendente=True,
                                        vao_confirmado_mm=5000.),
                    pendente=["Rever limite de flecha."], Ma_Rd_FLA_kNm=125,
                    origem_Ma_Rd_FLA="Verificação externa, documento V1.")
        itens = blocos(c, r, r["checks"], meta, "Simplificada")
        texto = texto_memoria(itens)
        self.assertIn("PENDENTE", next(v for k,v in itens if k == "status"))
        self.assertIn("Falta confirmar o limite", texto)
        self.assertIn("14,286 mm", texto)
        self.assertIn("5.000,00 mm", texto)
        self.assertIn("Verificação externa, documento V1", texto)
