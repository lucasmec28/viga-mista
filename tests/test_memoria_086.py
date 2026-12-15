"""Regressões da memória nos limites de interação, resistência e equilíbrio."""
from dataclasses import replace
from io import BytesIO
from unittest import TestCase

from docx import Document
from docx.oxml.ns import qn

from calculo import Perfil, verifica
from equacoes import avaliar
from equilibrio import conferir_cortante_obra, conferir_equilibrio
from fases import CENTRAL, DIST_SIMPL, TOPO, UNIFORME, resistencia_aco
from fechamento import tensoes_elasticas_positivas
from formatacao import par, percentual, razao
from memoria import pdf, word
from test_memorias_082 import NOME, blocos, caso, equacoes, texto_memoria


class Memoria086(TestCase):
    def test_borda_e_interacao_nas_equacoes_editaveis(self):
        base = replace(caso(), vao=8000, x_max=4000, primeira=125, passo=250,
                       ec=28000, escorada=True, msd=325, vsd=162.5)
        for lado, outro in (("esquerdo","direito"), ("direito","esquerdo")):
            for excluir in (False,True):
                with self.subTest(lado=lado,excluir=excluir):
                    larg = 0 if excluir else 400
                    a,b = (larg,1000) if lado=="esquerdo" else (1000,larg)
                    c = replace(base, largura_esq=a, largura_dir=b)
                    r = verifica(c)
                    form = {"lado"+lado:"Borda livre","lado"+outro:"Viga vizinha",
                            f"Eixo até a borda • {lado} (mm)":400,"borda/excluir/"+lado:excluir,
                            f"Eixo a eixo até a viga • {outro} (mm)":2000}
                    meta = dict(formulario=form, interacao_trechos=r["interacao_trechos"])
                    itens = blocos(c,r,r["checks"],meta)
                    eq = equacoes(itens)
                    self.assertEqual((eq["b_E"],eq["b_D"]),(a,b))
                    self.assertEqual(eq["η"]==1,excluir)
                    for nome, chave in (("b","b"),("F_hd","fhd"),("η","eta"),("n_int","n_integral"),
                                        ("M_Rd","mrd"),("a","bloco"),("η_mín","eta_min")):
                        self.assertAlmostEqual(eq[nome],r[chave])
                    self.assertAlmostEqual(eq["U_M"],100*c.msd/r["mrd"])
                    for nome,atrib in (("I_ef","ief"),("W_ef","wef"),("y","ln")):
                        valores = [f.resultado for k,f in itens if k=="eq" and f.nome==nome]
                        for duracao,valor in zip(("curta","longa"),valores,strict=True):
                            self.assertAlmostEqual(valor,getattr(r[duracao],atrib),delta=1e-5)
                    doc = Document(BytesIO(word(itens)))
                    exp = ["".join(n.itertext()) for n in doc.element.findall(".//"+qn("m:oMath"))]
                    self.assertIn(f"b = {a} + {b} = {a+b} mm",exp)
                    if excluir:
                        self.assertIn("contribuição excluída",texto_memoria(itens))

    def test_arredondamento_na_tabela_resumo_e_exportacoes(self):
        self.assertEqual(par(120,180),("120,00","180,00"))
        self.assertEqual((razao(1),percentual(1)),("1,00","100,00"))
        for m,estado in ((372.02,"Aprovado"), (372.03,"Reprovado")):
            c = replace(caso(),msd=m,vsd=250,passo=120)
            r = verifica(c)
            self.assertAlmostEqual(r["mrd"],372.0288435398826)
            for nivel in ("Simplificada","Detalhada","Completa"):
                itens = blocos(c,r,r["checks"],{},nivel)
                linha = next(v[1][0] for k,v in itens if k=="tbl" and v[0][0]=="Critério")
                self.assertEqual(linha[-1],estado)
                self.assertNotEqual(linha[1],linha[2])
                self.assertNotEqual(float(linha[4].replace(",",".")),100.)
                doc = Document(BytesIO(word(itens)))
                if m==372.03:
                    self.assertIn("372,030 / 372,029 ≈ 1,000003 (100,0003%)",doc.paragraphs[3].text)
                    self.assertEqual(linha[4],"100,0003")
                if nivel!="Completa":
                    self.assertTrue(pdf(itens).startswith(b"%PDF"))

    def test_duas_mesas_ou_escopo_parcial_da_combinacao_rara(self):
        base = replace(caso(),perfil=Perfil.soldado(440,210,170,15,12,9),vao=8400,x_max=4200,
                       altura_laje=125,largura_esq=900,largura_dir=900,ec=32000)
        m = (430,15,10)
        for exige in (False,True):
            c = replace(base,exige_completa=exige)
            r = verifica(c)
            si,ss = tensoes_elasticas_positivas(c,r,m)
            self.assertLess(si,c.fy)
            self.assertLess(ss,-c.fy)
            checks = r["checks"]+[(f"Tensão de serviço no aço • mesa {l}",abs(s),c.fy,"MPa","L.1.2.3")
                                   for l,s in (("inferior",si),("superior",ss))]
            itens = blocos(c,r,checks,dict(momentos_ELS_kNm=m))
            eq = equacoes(itens)
            self.assertAlmostEqual(eq["σ_inf"],si)
            self.assertAlmostEqual(eq["σ_sup"],ss)
            for _,_,a,b,v,sol,disp,_ in (x for k,x in itens if k=="criterio"):
                self.assertAlmostEqual(avaliar(a,v),sol)
                self.assertAlmostEqual(avaliar(b,v),disp)
            self.assertIn("superior -374,79 MPa",texto_memoria(itens))
            word(itens)
            c = replace(c,passo=400)
            r = verifica(c)
            itens = blocos(c,r,r["checks"],dict(momentos_ELS_kNm=m))
            self.assertNotIn("σ_sup",equacoes(itens))
            self.assertEqual("σ" in equacoes(itens),not exige)
            self.assertIn("Interação parcial",texto_memoria(itens))

    def test_diagramas_de_carga_e_secante(self):
        c = replace(caso(),vao=3000,x_max=1500,nulo_esq=633.975,nulo_dir=2366.025,
                    msd=100,vsd=330,largura_por_vao=False)
        r = verifica(c)
        apoios = {l:dict(msd=200,mista=dict(metodo=DIST_SIMPL,uniforme=True)) for l in ("esquerdo","direito")}
        e = conferir_equilibrio(c,apoios)
        itens = blocos(c,r,r["checks"],dict(equilibrio_elu=e))
        self.assertAlmostEqual(equacoes(itens)["V_diag"],400.)
        self.assertIn("Maior |ΔM|/Δx = 315,470",texto_memoria(itens))
        self.assertIn("(4 M0 + |Me − Md|) / L = 400,000 kN",texto_memoria(itens))
        for carga,v in ((UNIFORME,200.),(CENTRAL,100.)):
            t = resistencia_aco(c.perfil,NOME,c.fy,TOPO,lb=2000,cb=1,c2=.5,zg=150,ref_c2="Projeto")
            t.update(titulo="Trecho 1",mesa="superior",msd=100,diagrama=carga)
            t["equilibrio_obra"] = conferir_cortante_obra(t,150)
            itens = blocos(c,r,r["checks"],{"resistências_por_trecho":[t]})
            self.assertEqual(equacoes(itens)["V_diag_obra"],v)
