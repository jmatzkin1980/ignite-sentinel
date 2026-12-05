import unittest

from sentinel.core.grounding import normalize_for_grounding, resolve_quote

TEXT = "Linea uno.\nEl alumno debe realizar la inscripción al curso antes del cierre.\nOtra línea."


class GroundingTests(unittest.TestCase):
    def test_exact(self):
        g = resolve_quote(TEXT, "  realizar la inscripción al curso ")
        self.assertEqual((g.match, g.ok, g.occurrences, g.line), ("exact", True, 1, 2))
        self.assertEqual(TEXT[g.start:g.end], "realizar la inscripción al curso")

    def test_accents_and_case(self):
        g = resolve_quote(TEXT, "REALIZAR LA INSCRIPCION AL CURSO")
        self.assertEqual((g.match, g.ok), ("normalized", True))
        self.assertEqual(TEXT[g.start:g.end], "realizar la inscripción al curso")

    def test_smart_quotes_dashes_nbsp_newline(self):
        hay = "Dijo “hola mundo” — y luego se\nfue de ahí"
        for quote in ('"hola mundo" - y luego se fue', "“hola mundo” — y luego se fue de ahi"):
            g = resolve_quote(hay, quote)
            self.assertEqual((g.match, g.ok, g.line), ("normalized", True, 1), quote)

    def test_repeated_quote(self):
        hay = "x\nel cierre es hoy\ny\nel cierre es hoy"
        g = resolve_quote(hay, "el cierre es hoy")
        self.assertEqual((g.occurrences, g.line, g.start), (2, 2, 2))
        g2 = resolve_quote(hay, "EL CIERRE ES HOY")
        self.assertEqual((g2.match, g2.occurrences, g2.line), ("normalized", 2, 2))

    def test_fuzzy_rejected_with_hint(self):
        g = resolve_quote(TEXT, "realizar la inscripcion a cursos antes del cierre")
        self.assertEqual((g.match, g.ok), ("fuzzy", False))
        self.assertIn("realizar la inscripción al curso antes del cierre", g.hint)
        self.assertIn("verbatim", g.hint)

    def test_none_and_empty(self):
        g = resolve_quote(TEXT, "algo completamente distinto que no está")
        self.assertEqual((g.match, g.ok, g.hint), ("none", False, ""))
        self.assertEqual(resolve_quote(TEXT, "   ").match, "none")

    def test_min_chars(self):
        g = resolve_quote(TEXT, "alumno", min_chars=20)
        self.assertTrue(g.too_short)
        self.assertFalse(g.ok)

    def test_offsets_map_back_with_accents_before_match(self):
        hay = "ÁÉÍÓÚ ñandú  —  canción\n\nTexto   final  aquí"
        g = resolve_quote(hay, "texto final aqui")
        self.assertEqual(hay[g.start:g.end], "Texto   final  aquí")
        self.assertEqual(g.line, 3)

    def test_fuzzy_is_bounded_and_can_be_disabled(self):
        import time

        hay = ("el alumno debe realizar la inscripcion al curso antes del cierre. " * 5000)
        long_quote = "el alumno debe realizar una inscripcion distinta al curso " * 60
        start = time.perf_counter()
        g = resolve_quote(hay, long_quote)
        medium = resolve_quote(hay, "el alumno debe realizar una inscripcion distinta al curso " * 6)
        self.assertLess(time.perf_counter() - start, 2.0)
        self.assertFalse(g.ok)
        self.assertFalse(medium.ok)
        self.assertEqual(resolve_quote(TEXT, "realizar la inscripcion a cursos antes del cierre", fuzzy=False).match, "none")

    def test_normalizer(self):
        self.assertEqual(normalize_for_grounding("  Inscripción “X”  "), 'inscripcion "x"')


if __name__ == "__main__":
    unittest.main()
