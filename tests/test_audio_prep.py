"""Tests de audio_prep.preparer_audio, sans pydub/ffmpeg/Vosk.

Un faux AudioSegment enregistre les appels : on vérifie que la lecture
passe par from_file (wav ET mp3, comme promis par le README), que la
normalisation couvre canaux + fréquence + largeur d'échantillon, et
surtout que l'export ne vise jamais le fichier d'entrée (avant le fix,
main.py exportait sur sys.argv[1] et détruisait l'original).

Lançables avec la bibliothèque standard seule :
    python3 -m unittest discover -s tests -v
(compatibles pytest aussi).
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import audio_prep
from audio_prep import preparer_audio


class FauxSegment:
    """Mimique l'interface pydub utilisée par preparer_audio."""

    appels = []  # journal partagé : (méthode, argument)

    @classmethod
    def from_file(cls, chemin):
        cls.appels.append(("from_file", chemin))
        return cls()

    @classmethod
    def from_wav(cls, chemin):
        cls.appels.append(("from_wav", chemin))
        return cls()

    def set_channels(self, n):
        type(self).appels.append(("set_channels", n))
        return self

    def set_frame_rate(self, hz):
        type(self).appels.append(("set_frame_rate", hz))
        return self

    def set_sample_width(self, octets):
        type(self).appels.append(("set_sample_width", octets))
        return self

    def export(self, chemin, format=None):
        type(self).appels.append(("export", chemin))
        with open(chemin, "wb") as f:
            f.write(b"RIFF-faux-wav-prepare")


class TestPreparerAudio(unittest.TestCase):
    def setUp(self):
        FauxSegment.appels = []
        fd, self.entree = tempfile.mkstemp(suffix=".mp3")
        with os.fdopen(fd, "wb") as f:
            f.write(b"contenu-original-a-ne-pas-perdre")
        self.addCleanup(lambda: os.path.exists(self.entree) and os.unlink(self.entree))

    def preparer(self):
        chemin = preparer_audio(self.entree, FauxSegment)
        self.addCleanup(lambda: os.path.exists(chemin) and os.unlink(chemin))
        return chemin

    def test_original_jamais_ecrase(self):
        chemin = self.preparer()
        self.assertNotEqual(os.path.abspath(chemin), os.path.abspath(self.entree))
        with open(self.entree, "rb") as f:
            self.assertEqual(f.read(), b"contenu-original-a-ne-pas-perdre")
        exports = [a for m, a in FauxSegment.appels if m == "export"]
        self.assertEqual(exports, [chemin])

    def test_lecture_from_file_pas_from_wav(self):
        # Le README promet .wav ou .mp3 : from_wav rejette le mp3.
        self.preparer()
        methodes = [m for m, _ in FauxSegment.appels]
        self.assertIn("from_file", methodes)
        self.assertNotIn("from_wav", methodes)
        self.assertEqual(FauxSegment.appels[0], ("from_file", self.entree))

    def test_normalisation_complete_mono_16khz_16bits(self):
        # Avant : set_channels(1) seul, donc un WAV 24 bits échouait
        # ensuite sur le contrôle sampwidth != 2 de main.py.
        self.preparer()
        self.assertIn(("set_channels", 1), FauxSegment.appels)
        self.assertIn(("set_frame_rate", 16000), FauxSegment.appels)
        self.assertIn(("set_sample_width", 2), FauxSegment.appels)

    def test_sortie_wav_temporaire(self):
        chemin = self.preparer()
        self.assertTrue(chemin.endswith(".wav"))
        self.assertTrue(os.path.exists(chemin))
        with open(chemin, "rb") as f:
            self.assertEqual(f.read(), b"RIFF-faux-wav-prepare")

    def test_nettoyage_tolere_fichier_absent(self):
        chemin = self.preparer()
        audio_prep._nettoyer(chemin)
        self.assertFalse(os.path.exists(chemin))
        audio_prep._nettoyer(chemin)  # deuxième appel : pas d'exception


if __name__ == "__main__":
    unittest.main()
