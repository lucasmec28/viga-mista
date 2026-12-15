"""F12. Uma única lista governa o desenho, a interação e as memórias."""
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from docx.oxml.ns import qn
import streamlit as st
from streamlit.testing.v1 import AppTest

from calculo import estacoes_automaticas, verifica
from memoria import conteudo, word
from test_memorias_082 import blocos, caso, equacoes, texto_memoria


class ContagemInstalada(TestCase):
    def test_passo_fracionario_no_limite(self):
        for vao, n in ((8999.99, 43), (9000, 43), (9000.01, 44)):
            with self.subTest(vao=vao):
                xs = estacoes_automaticas(vao, 90.4, 207.2)
                self.assertEqual(len(xs), n)
                self.assertEqual(xs[-1], 9000 if n == 44 else 8792.8)
                self.assertTrue(all(0 < x < vao for x in xs))
        # 0,7 / 0,1 com início de 0,1 pode deixar o apoio dentro do vão em binário.
        self.assertEqual(estacoes_automaticas(0.7, 0.1, 0.1), (0.1, 0.2, 0.3, 0.4, 0.5, 0.6))
        self.assertEqual(len(estacoes_automaticas(5001, 1, 1)), 5000)
        with self.assertRaises(ValueError):
            estacoes_automaticas(5001.01, 1, 1)

    def test_instalados_incluem_pico_limites_e_demais_regioes(self):
        c = replace(caso(), nulo_esq=1000., nulo_dir=5000., pinos_linha=2, afast_transv=80.,
                    estacoes_reais=(300, 1000, 1200, 3250, 4000, 5000, 5100))
        r = verifica(c)
        self.assertEqual((r["ne"], r["nd"], r["n_total"]), (2, 2, 14))
        f = equacoes(blocos(c, r, r["checks"], {}))
        self.assertEqual((f["N_est"], f["n_total"]), (7, 14))

    def test_tela_json_e_word_com_passo_de_207_2(self):
        arq = Path(__file__).resolve().parents[1]/"app.py"
        with patch("streamlit.download_button", wraps=st.download_button) as baixar, \
             patch("memoria.conteudo", wraps=conteudo) as chamada:
            app = AppTest.from_file(str(arq), default_timeout=40).run()
            def campo(tipo, prefixo):
                return next(w for w in getattr(app, tipo) if w.label.startswith(prefixo))
            campo("radio","Nervuras em relação").set_value("Paralelas")
            campo("selectbox","Pinos por estação").select(2)
            campo("number_input","Vão da viga").set_value(9000.).run()
            campo("number_input","Espaçamento longitudinal").set_value(207.2)
            campo("number_input","Primeira estação").set_value(90.4)
            campo("radio","Memória de cálculo").set_value("Completa").run()
            self.assertFalse(app.exception)
            d = json.loads(next(q.args[1] for q in reversed(baixar.call_args_list)
                                if q.args[0] == "Exportar caso em JSON"))
            self.assertEqual((len(d["estações_mm"]),d["total_estacoes"],d["total_pinos_instalados"]),
                             (43,43,86))
            self.assertTrue(any("**86**" in t.value for t in app.markdown))
            for nivel in ("Simplificada", "Detalhada", "Completa"):
                saida = conteudo(*chamada.call_args.args[:-1], nivel)
                self.assertIn("86 pinos instalados", texto_memoria(saida))
            doc = Document(BytesIO(word(saida)))
            contas = ["".join(n.itertext()) for n in doc.element.findall(".//"+qn("m:oMath"))]
            self.assertTrue(any("Nest" in s and "43 estações" in s for s in contas))
            self.assertTrue(any("ntotal" in s and "86 pinos" in s for s in contas))
