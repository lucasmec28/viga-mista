"""Coerência de referências coladas na tela, JSON, Word e PDF."""
from io import BytesIO
import unittest
from zipfile import ZipFile

import test_estado_084 as fluxo
from formatacao import linha_unica
from rastreio import confirmacao_valida


class Referencias(unittest.TestCase):
    def test_colagem_e_reabertura(self):
        t = fluxo.EdicaoAposImportar()
        self.addCleanup(t.doCleanups)
        t.setUp()
        d = t.rodar(("Modelo e combinações","Memorial R02\x0bitem 18"))
        self.assertEqual(d["referencias_fechamento"]["referencias"]["modelo"],"Memorial R02 item 18")
        self.assertEqual(t.abrir(d),d)
        for nivel in ("Simplificada","Detalhada","Completa"):
            t.rodar(("Memória de cálculo",nivel))
            with ZipFile(BytesIO(t.arquivo("Baixar memória em Word")())) as word:
                self.assertIn(b"Memorial R02 item 18",word.read("word/document.xml"))
            if nivel!="Completa":
                self.assertTrue(t.arquivo("Baixar memória em PDF")().startswith(b"%PDF"))

    def test_controles_nao_validam_referencia_importada(self):
        for c in ("\x0b","\x00","\uffff","\ufffe","\t","\n"):
            ref = "Ação Ø19"+c+"R03"
            self.assertEqual(linha_unica(ref),"Ação Ø19 R03")
            self.assertFalse(confirmacao_valida(dict(assinatura="v",referencia=ref),"v"))
        self.assertTrue(confirmacao_valida(dict(assinatura="v",referencia="Ação Ø19 R03"),"v"))
