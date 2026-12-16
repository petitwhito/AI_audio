"""Tests de transcription.transcrire, sans Vosk ni modèle (faux recognizer).

Lançables avec la bibliothèque standard seule :
    python3 -m unittest discover -s tests -v
(compatibles pytest aussi).
"""

import io
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from transcription import transcrire


class FauxWav:
    """Flux audio factice : sert les chunks un par un, puis b''."""

    def __init__(self, chunks):
        self._chunks = list(chunks)

    def readframes(self, n):
        return self._chunks.pop(0) if self._chunks else b""


class FauxRecognizer:
    """Recognizer factice mimant l'interface Vosk.

    ``endpoints`` : liste de booléens renvoyés par AcceptWaveform, un par
    chunk. ``resultats`` : textes renvoyés par Result() à chaque endpoint.
    ``final`` : texte renvoyé par FinalResult() (le segment restant).
    """

    def __init__(self, endpoints, resultats=(), final=""):
        self._endpoints = list(endpoints)
        self._resultats = list(resultats)
        self._final = final
        self.appels_final = 0

    def AcceptWaveform(self, data):
        return self._endpoints.pop(0)

    def Result(self):
        return json.dumps({"text": self._resultats.pop(0)})

    def FinalResult(self):
        self.appels_final += 1
        return json.dumps({"text": self._final})


class TestTranscrire(unittest.TestCase):
    def lancer(self, chunks, rec):
        out = io.StringIO()
        segments = transcrire(FauxWav(chunks), rec, out)
        return segments, out.getvalue()

    def test_dernier_segment_sans_silence_final_est_recupere(self):
        # Podcast qui se termine en pleine phrase : un endpoint au milieu,
        # puis plus aucun silence -> la fin n'existe que dans FinalResult.
        rec = FauxRecognizer(
            endpoints=[True, False, False],
            resultats=["bonjour à tous"],
            final="et merci de votre écoute",
        )
        segments, contenu = self.lancer([b"a", b"b", b"c"], rec)
        self.assertEqual(segments, ["bonjour à tous", "et merci de votre écoute"])
        self.assertEqual(contenu, "bonjour à tous\net merci de votre écoute\n")
        self.assertEqual(rec.appels_final, 1)

    def test_audio_court_sans_aucun_endpoint(self):
        # Aucun endpoint : avant le fix, transcript vide.
        rec = FauxRecognizer(endpoints=[False, False], final="phrase unique")
        segments, contenu = self.lancer([b"a", b"b"], rec)
        self.assertEqual(segments, ["phrase unique"])
        self.assertEqual(contenu, "phrase unique\n")

    def test_final_vide_apres_endpoint_pas_de_ligne_vide(self):
        # L'audio finit sur un silence : FinalResult est vide, il ne doit
        # ni dupliquer le dernier segment ni ajouter de ligne vide.
        rec = FauxRecognizer(endpoints=[True], resultats=["fin"], final="")
        segments, contenu = self.lancer([b"a"], rec)
        self.assertEqual(segments, ["fin"])
        self.assertEqual(contenu, "fin\n")

    def test_resultats_vides_ignores(self):
        # Silence détecté comme endpoint, texte vide ou blanc : ignorés.
        rec = FauxRecognizer(
            endpoints=[True, True, True],
            resultats=["", "   ", "vrai texte"],
            final="",
        )
        segments, contenu = self.lancer([b"a", b"b", b"c"], rec)
        self.assertEqual(segments, ["vrai texte"])
        self.assertEqual(contenu, "vrai texte\n")

    def test_segments_multiples_dans_l_ordre(self):
        rec = FauxRecognizer(
            endpoints=[True, False, True, False],
            resultats=["un", "deux"],
            final="trois",
        )
        segments, contenu = self.lancer([b"a", b"b", b"c", b"d"], rec)
        self.assertEqual(segments, ["un", "deux", "trois"])
        self.assertEqual(contenu, "un\ndeux\ntrois\n")

    def test_audio_vide(self):
        rec = FauxRecognizer(endpoints=[], final="")
        segments, contenu = self.lancer([], rec)
        self.assertEqual(segments, [])
        self.assertEqual(contenu, "")
        self.assertEqual(rec.appels_final, 1)

    def test_cle_text_absente(self):
        # Robustesse : un résultat sans clé "text" ne doit pas planter
        # (l'ancien code levait KeyError).
        class RecSansTexte(FauxRecognizer):
            def Result(self):
                return json.dumps({"result": []})

            def FinalResult(self):
                self.appels_final += 1
                return json.dumps({})

        rec = RecSansTexte(endpoints=[True])
        segments, contenu = self.lancer([b"a"], rec)
        self.assertEqual(segments, [])
        self.assertEqual(contenu, "")


if __name__ == "__main__":
    unittest.main()
