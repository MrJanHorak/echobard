"""Create a louder listening copy without changing the source."""
from pathlib import Path

import numpy as np
import soundfile as sf


def make_listening_copy(source, destination):
    source, destination = Path(source), Path(destination)
    if destination.suffix.lower() != ".wav" or destination.exists():
        raise ValueError("Choose a new WAV filename.")
    audio, rate = sf.read(source, dtype="float32", always_2d=True)
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError("The source is empty or contains invalid audio.")
    peak = float(np.max(np.abs(audio)))
    if peak < 1e-6:
        raise ValueError("The source is silent; there is nothing to amplify.")
    # Never make already loud audio louder or apply unlimited gain to noise.
    audio *= min(0.8 / peak, 10.0)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        sf.write(stream, audio, rate, format="WAV", subtype="PCM_24")
    return peak
