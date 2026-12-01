import wave

import numpy as np


def write_speechlike_wav(path, seconds=9.0, silences=((3.9, 4.1),), rate=16000):
    t = np.arange(int(seconds * rate)) / rate
    data = (np.sin(2 * np.pi * 220 * t) * 6000).astype(np.int16)
    for start, end in silences:
        data[int(start * rate):int(end * rate)] = 0
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return path
