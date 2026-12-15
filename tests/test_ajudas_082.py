"""Ajudas de leitura das entradas e dos resultados, inclusive controles dinâmicos."""
import unittest
from unittest.mock import Mock

from ajudas import ajuda_campo, glossario_resultados
from arquivos import Formulario


class AjudaContextual(unittest.TestCase):
    def test_termo_e_local_de_leitura(self):
        for rotulo, termo, referencia in (
            ("Perfil de aço", "kg/m", "Tabela de Bitolas Gerdau"),
            ("Espessura da alma (mm)", "chapa vertical", "5.4.3"),
            ("fck (MPa) · concreto de densidade normal", "compressão", "4.6.3.1"),
            ("Largura da nervura bF", "50 mm", "L.2.6.1"),
            ("Menor eₘₕ nos dois sentidos de cisalhamento (mm)", "Rp", "Figura L.13"),
            ("Espaçamento transversal eixo a eixo (mm)", "76 mm", "L.4.3.4"),
            ("Área resistente efetiva do laço (mm²)", "metade", "L.1.3.7"),
            ("Verificar a armadura de costura • viga interna", "cisalhamento", "Figura L.2"),
            ("Critério de fechamento", "interação parcial", "L.2.3.1.1.2"),
            ("Condição construtiva", "75%", "L.1.1.2 g"),
            ("Conferir flecha (ELS)", "estado-limite de serviço", "Tabela B.1"),
            ("Pós-cura de longa duração (kgf·m)", "razão modular", "L.1.2.1"),
            ("Lb entre contenções efetivas (mm) • apoio direito", "destravado", "5.4.2.3"),
            ("M2 na outra extremidade (kN·m, com sinal)", "mesa livre", "5.4.2.4 a"),
            ("MCL no centro de Lb (kN·m, com sinal)", "mesa livre", "5.4.2.4 a"),
            ("C2 do diagrama real • Construção", "centro de cisalhamento", "SN003b"),
            ("Cdist do diagrama • esquerdo", "distorção", "Tabela"),
            ("MRd positivo", "momento fletor", "L.2.3"),
            ("QRd por pino", "cisalhamento", "L.4.2.1"),
            ("Utilização máxima da viga · ELU final", "solicitação", "L.3"),
        ):
            with self.subTest(rotulo=rotulo):
                dica = ajuda_campo(rotulo)
                self.assertIsNotNone(dica)
                self.assertIn(termo.lower(), dica.lower())
                self.assertIn(referencia, dica)

    def test_cargas_com_numero_e_unidade_variaveis(self):
        for prefixo in ("Seção 1", "Carga 24"):
            x = ajuda_campo(f"{prefixo} • x desde o apoio esquerdo (mm)")
            m = ajuda_campo(f"{prefixo} • momento da mesma combinação (kgf·m)")
            self.assertIn("eixo do apoio esquerdo", x)
            self.assertIn("momento solicitante", m)
            for dica in (x, m):
                self.assertIn("L.4.3.1", dica)

    def test_preserva_complemento_e_campos_sem_cadastro(self):
        extra = "Confira o certificado de ensaio."
        dica = ajuda_campo("Módulo do concreto Ec (MPa)", complemento=extra)
        self.assertEqual(dica.count(extra), 1)
        self.assertIn("L.1.2.1", dica)
        self.assertIn("faixa tributária", ajuda_campo("Cargas", "cargas_area/ativa/3"))
        self.assertEqual(ajuda_campo("Observação", complemento=extra), extra)
        self.assertIsNone(ajuda_campo("Observação"))

    def test_glossario_tem_fontes_e_rotulos_unicos(self):
        pares = glossario_resultados()
        termos = dict(pares)
        self.assertEqual(len(pares), len(termos))
        self.assertIn("L.4.2.1", termos["QRd, Rg e Rp"])
        self.assertIn("L.1.2.2", termos["Ia, Itr e Ief"])
        self.assertIn("interação", termos["η e η mínimo"])
        for nome, ajuda in pares:
            with self.subTest(nome=nome):
                self.assertIn("ABNT NBR 8800:2024", ajuda)
                self.assertNotRegex(ajuda, r"\bL\.[6-9]\.\d")

    def test_formulario_envia_ajuda_sem_alterar_o_caso(self):
        st = Mock()
        st.selectbox.return_value = "Biapoiada"
        st.number_input.return_value = 32_000.0
        dados = {"vinculo": "Biapoiada", "ec": 32_000.0}
        form = Formulario(st, dados, 3)
        form.selectbox("Vínculos da viga na fase final", ["Biapoiada", "Contínua"], key="vinculo")
        form.number_input("Módulo do concreto Ec (MPa)", value=27_000.0, key="ec",
                          help="Confirme o valor do projeto.")
        self.assertIn("4.11", st.selectbox.call_args.kwargs["help"])
        opcoes = st.number_input.call_args.kwargs
        self.assertIn("Confirme o valor do projeto.", opcoes["help"])
        self.assertIn("L.4.2.1.1", opcoes["help"])
        self.assertEqual(opcoes["value"], dados["ec"])
        self.assertEqual(form.valores, dados)
