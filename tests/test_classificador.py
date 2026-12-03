"""Testes unitários para o classificador por palavras-chave de artigos."""

from pathlib import Path
import sys
import unittest

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

from artigos.classificador import classificar_artigo, filtrar_e_classificar_artigos


class TestClassificadorArtigos(unittest.TestCase):
    """Testa a classificação das 4 categorias, pesos e descarte de itens fora do tema."""

    def test_categoria_ataques(self):
        categoria, pontuacao = classificar_artigo(
            "Shark attacks along the coast of Recife, Pernambuco",
            "Analysis of shark bite incidents near Boa Viagem.",
        )
        self.assertEqual(categoria, "ataques")
        self.assertGreaterEqual(pontuacao, 6.0)

    def test_categoria_comportamento(self):
        categoria, pontuacao = classificar_artigo(
            "Movement patterns and foraging behavior of Carcharhinus leucas",
            "Telemetry study of bull shark habitat use in estuaries.",
        )
        self.assertEqual(categoria, "comportamento")
        self.assertGreaterEqual(pontuacao, 6.0)

    def test_categoria_conservacao(self):
        categoria, pontuacao = classificar_artigo(
            "Elasmobranch conservation and bycatch mitigation in Brazil",
            "Management strategies for endangered shark species.",
        )
        self.assertEqual(categoria, "conservação")
        self.assertGreaterEqual(pontuacao, 6.0)

    def test_categoria_papel_ecologico(self):
        categoria, pontuacao = classificar_artigo(
            "Ecological role of apex predator sharks in coastal ecosystem food webs",
            "Trophic cascades and mesopredator control in coral reefs.",
        )
        self.assertEqual(categoria, "papel ecológico")
        self.assertGreaterEqual(pontuacao, 6.0)

    def test_descartar_artigos_fora_do_tema(self):
        cat1, pont1 = classificar_artigo(
            "Shark Tank: venture capital and startup pitch strategies",
            "How entrepreneurs negotiate equity with investors on television.",
        )
        cat2, pont2 = classificar_artigo(
            "Loan shark regulation and informal credit markets",
            "Economic impact of high-interest informal lending.",
        )
        self.assertEqual(cat1, "fora_do_tema")
        self.assertEqual(cat2, "fora_do_tema")
        self.assertLess(pont1, 3.0)
        self.assertLess(pont2, 3.0)

    def test_peso_titulo_maior_que_resumo(self):
        _, pont_titulo = classificar_artigo("Shark conservation", "")
        _, pont_resumo = classificar_artigo("Marine policy overview", "Focus on shark conservation.")
        self.assertGreater(pont_titulo, pont_resumo)

    def test_filtrar_lote_descarta_irrelevantes(self):
        lote = [
            {"titulo": "Incidentes com tubarões em Pernambuco", "resumo": "Dados do CEMIT."},
            {"titulo": "SharkNinja robotic vacuum review", "resumo": "Home appliance test."},
        ]
        validos, descartados = filtrar_e_classificar_artigos(lote)
        self.assertEqual(len(validos), 1)
        self.assertEqual(descartados, 1)
        self.assertEqual(validos[0]["categoria"], "ataques")
        self.assertGreater(validos[0]["relevancia"], 0.0)


if __name__ == "__main__":
    unittest.main()
