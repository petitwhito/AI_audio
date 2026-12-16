"""Transcription Vosk : boucle d'alimentation du recognizer.

Extrait de ``main.py`` pour être testable sans Vosk ni modèle : ce module
n'importe que la bibliothèque standard et ne connaît le recognizer que par
son interface (``AcceptWaveform`` / ``Result`` / ``FinalResult``).

Point clé : ``AcceptWaveform`` ne renvoie ``True`` que lorsqu'un endpoint
(silence) est détecté. Si l'audio se termine sans silence final — cas
typique d'un podcast — le dernier segment reste dans le recognizer et n'est
récupérable que via ``FinalResult()``. Sans cet appel, la dernière phrase
est perdue, et un audio court sans aucun endpoint donne un transcript vide.
"""

import json


def _texte(resultat_json):
    """Extrait le texte d'un résultat Vosk (chaîne JSON), '' si absent/vide."""
    texte = json.loads(resultat_json).get("text", "")
    return texte.strip() if isinstance(texte, str) else ""


def transcrire(wf, rec, out, frames=4000):
    """Transcrit tout le flux ``wf`` avec ``rec``, écrit les segments dans ``out``.

    ``wf`` est un objet type ``wave.Wave_read`` (``readframes(n)`` renvoie
    ``b''`` en fin de flux), ``rec`` un recognizer type
    ``vosk.KaldiRecognizer``, ``out`` un fichier texte ouvert en écriture.

    Chaque segment non vide est écrit sur sa propre ligne. Les résultats
    vides (silence, ``FinalResult`` après un endpoint déjà consommé) sont
    ignorés : pas de ligne vide dans le transcript.

    Renvoie la liste des segments écrits, dans l'ordre.
    """
    segments = []

    def _ecrire(resultat_json):
        texte = _texte(resultat_json)
        if texte:
            out.write(texte + "\n")
            segments.append(texte)

    while True:
        data = wf.readframes(frames)
        if len(data) == 0:
            break
        if rec.AcceptWaveform(data):
            _ecrire(rec.Result())

    # Flush du segment en cours : indispensable quand l'audio se termine
    # sans silence final, sinon la dernière phrase est perdue.
    _ecrire(rec.FinalResult())

    return segments
