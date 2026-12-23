"""Préparation de l'audio d'entrée pour Vosk, sans détruire l'original.

Avant, ``main.py`` faisait :

    sound = AudioSegment.from_wav(sys.argv[1])   # .mp3 promis par le README
    sound = sound.set_channels(1)                # ni fréquence, ni largeur
    sound.export(sys.argv[1], format="wav")      # écrase le fichier d'entrée

Trois problèmes : un .mp3 ne passe pas ``from_wav`` ; l'export sur le même
chemin remplace définitivement l'enregistrement d'origine (stéréo, haute
qualité...) par sa version mono ; et un WAV non-16-bits (24 bits, 8 bits...)
traversait la conversion puis faisait échouer le contrôle
``wf.getsampwidth() != 2`` de ``main.py`` — après avoir déjà écrasé
l'original.

``preparer_audio`` lit le fichier avec ``from_file`` (wav, mp3, ...),
normalise en mono / 16 kHz / 16 bits (le format attendu par les modèles
Vosk français) et écrit le résultat dans un fichier temporaire séparé,
supprimé à la fin du processus. Le fichier d'entrée n'est jamais modifié.
"""

import atexit
import os
import tempfile

FREQUENCE_VOSK = 16000  # Hz, fréquence des modèles Vosk français
LARGEUR_VOSK = 2  # octets, PCM 16 bits


def _nettoyer(chemin):
    try:
        os.unlink(chemin)
    except OSError:
        pass  # déjà supprimé : rien à faire


def preparer_audio(chemin_entree, segment_cls=None):
    """Convertit ``chemin_entree`` en WAV mono 16 kHz 16 bits temporaire.

    Retourne le chemin du fichier temporaire (supprimé à la sortie du
    processus). ``segment_cls`` permet d'injecter un faux ``AudioSegment``
    dans les tests, sans pydub ni ffmpeg.
    """
    if segment_cls is None:
        from pydub import AudioSegment as segment_cls

    sound = segment_cls.from_file(chemin_entree)
    sound = (
        sound.set_channels(1)
        .set_frame_rate(FREQUENCE_VOSK)
        .set_sample_width(LARGEUR_VOSK)
    )

    fd, chemin_prepare = tempfile.mkstemp(prefix="ai_audio_", suffix=".wav")
    os.close(fd)
    # Enregistré avant l'export : même si l'export échoue à mi-chemin,
    # le fichier temporaire ne traînera pas.
    atexit.register(_nettoyer, chemin_prepare)
    sound.export(chemin_prepare, format="wav")
    return chemin_prepare
