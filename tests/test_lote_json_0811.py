"""Portabilidade do caso e das confirmações quando o lote excede 8 MB."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from arquivos import FORMATO, LIMITE, VERSAO, ler_caso, serializar_caso
from interacao import MODELO_CORTE, MODELO_CRITICAS
from rastreio import META_IMPORTACAO, origem_json

APP = Path(__file__).resolve().parents[1] / "app.py"
CASO = "Exportar caso em JSON"
CONSULTA = "Baixar JSON completo apenas para consulta (sem reimportação)"


class ExportacaoJSON(unittest.TestCase):
    def test_preserva_o_formato_e_mede_bytes_utf8_inclusive_na_fronteira(self):
        dados = {"formato": FORMATO, "versão": VERSAO, "formulario": {"Viga": "Seção α"},
                 "resultados": [1, 2, 3]}
        comum = json.dumps(dados, ensure_ascii=False, indent=2)
        compacto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
        self.assertEqual(serializar_caso(dados), (comum, None))
        with patch("arquivos.LIMITE", len(compacto.encode())):
            self.assertEqual(serializar_caso(dados), (compacto, None))
        with patch("arquivos.LIMITE", len(compacto.encode()) - 1):
            caso, consulta = serializar_caso(dados)
            self.assertEqual(consulta, compacto)
            self.assertEqual(ler_caso(caso.encode())[0], dados["formulario"])
            self.assertNotIn("resultados", json.loads(caso))
        with patch("arquivos.LIMITE", len(caso.encode()) - 1):
            self.assertEqual(serializar_caso(dados), (None, compacto))

    def test_todas_as_origens_do_importador_sem_resultados(self):
        dados = {"formato": FORMATO, "versão": VERSAO, "formulario": {"Viga": "V1"},
                 **{k: "registro" for k in META_IMPORTACAO}, "resultados": "X" * 5000}
        with patch("arquivos.LIMITE", 4000):
            caso, consulta = serializar_caso(dados)
            self.assertEqual(origem_json(caso), origem_json(consulta))
            self.assertEqual(json.loads(consulta), dados)
            self.assertNotIn("resultados", json.loads(caso))

    def test_reabre_3000_regioes_e_secoes_e_recalcula_com_as_mesmas_confirmacoes(self):
        baixar = self.enterContext(patch("streamlit.download_button", return_value=False))

        def rodar(tela, *edicoes):
            for tipo, prefixo, valor in edicoes:
                next(w for w in tela.get(tipo) if w.label.startswith(prefixo)).set_value(valor)
            baixar.reset_mock()
            tela.run()
            self.assertFalse(tela.exception)
            return {c.args[0]: c.args[1] for c in baixar.call_args_list if c.args[0] in (CASO, CONSULTA)}

        # Identificadores hierárquicos válidos. O JSON escapa cada barra invertida.
        nomes = [("ELU-V1" + "A01\\" * 16 + f"{i:04d}") for i in range(3000)]
        lote = MODELO_CORTE + "\n".join(f"{nome};0;3250.123;6500;120;90" for nome in nomes)
        secoes = MODELO_CRITICAS + "\n".join(f"{nome};3250.123;1625.445;80" for nome in nomes)
        self.assertLessEqual(max(len(csv.encode()) for csv in (lote, secoes)), 300_000)
        tela = AppTest.from_file(str(APP), default_timeout=90)
        self.assertEqual(set(rodar(tela)), {CASO})
        rodar(tela, ("checkbox", "Verificar a armadura", True), ("checkbox", "Há cargas concentradas", True),
              ("text_area", "Regiões positivas", MODELO_CORTE + "T;0;3250;6500;120;90"))
        rodar(tela, ("text_area", "Regiões positivas", lote), ("text_area", "Seções críticas", secoes))
        saida = rodar(tela, ("checkbox", "Confirmei todas as seções críticas", True),
                      ("checkbox", "Confirmei no modelo", True))
        caso, consulta = saida[CASO].encode(), saida[CONSULTA].encode()
        self.assertLessEqual(len(caso), LIMITE)
        self.assertGreater(len(consulta), LIMITE)
        with self.assertRaisesRegex(ValueError, "8 MB"):
            ler_caso(consulta)
        entradas = json.loads(caso)
        self.assertNotIn("interacao_lote", entradas)
        self.assertEqual(entradas["regioes_positivas_elu"], lote)
        self.assertEqual(entradas["secoes_criticas_lote_csv"], secoes)
        self.assertTrue(entradas["cobertura_interacao_elu"])
        self.assertTrue(entradas["cobertura_secoes_criticas_lote"])

        # Nova sessão, sem dados anteriores que possam mascarar perda de entradas.
        outra = AppTest.from_file(str(APP), default_timeout=90)
        rodar(outra)
        outra.file_uploader[0].upload("lote.json", caso, "application/json")
        rodar(outra)
        next(b for b in outra.button if b.label == "Importar caso").click()
        volta = rodar(outra)
        self.assertEqual(json.loads(volta[CASO]), entradas)
        recalculado = json.loads(volta[CONSULTA])
        self.assertEqual(len(recalculado["interacao_lote"]), 6000)
        self.assertEqual(len(recalculado["secoes_criticas_lote"]), 3000)
        self.assertEqual(len(recalculado["costura"]["trechos"]), 6002)
        self.assertEqual(recalculado, json.loads(consulta))


if __name__ == "__main__":
    unittest.main()
