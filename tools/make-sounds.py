"""Synthesizes the notification chimes in assets/sounds/.

    python -I tools/make-sounds.py

Standard library only, and deterministic: there is no randomness, so running it again writes the
same bytes. The sounds are our own, so they carry the repository's MIT license and nothing else.

Each style is a pair: "done" (an agent finished) falls, like an answer, and "needs-you" (an agent
needs you) rises, like a question.

glass     done.wav, needs-you.wav   a soft mallet on a glass bar: E6 and B5
marimba   marimba-*.wav             a wooden bar, lower and rounder: E5, C5 and G5
bell      bell-*.wav                a small bell that rings on: D6 and A5
harp      harp-*.wav                three plucked strings: C5, E5, G5
blip      blip-*.wav                two short, plain beeps: C6 and G5

Every note is a sum of sine partials, each with its own level and decay. A partial decays faster
than the one below it, so a note starts with a little shine and settles into a pure tone.
"""

import array
import math
import os
import sys
import wave

RATE = 22050        # mono, 16-bit; every partial is far below 11025 Hz, and the exe stays small
ATTACK = 0.004      # raised-cosine ramp: long enough that the strike does not click
PEAK_DBFS = -12.0   # pleasant at normal volume, with room left for the volume setting to raise it


def pitch(semitones_from_a4):
    return 440.0 * 2.0 ** (semitones_from_a4 / 12.0)


C5, E5, G5, A5, B5 = pitch(3), pitch(7), pitch(10), pitch(12), pitch(14)
C6, D6, E6 = pitch(15), pitch(17), pitch(19)

# Per style: the file name prefix, seconds in the file (tail included), the raised-cosine fade
# over the end of the file (so it stops on exact zero), the partials as (multiple of the note's
# frequency, amplitude, decay time constant in seconds), and the notes of each sound as
# (start in seconds, frequency, level).
STYLES = [
    {
        # The last partial is slightly inharmonic, as a struck bar's upper modes are, and lasts
        # only a few milliseconds.
        "prefix": "", "length": 0.70, "fade": 0.15,
        "partials": [(1.0, 1.000, 0.170), (2.0, 0.200, 0.075), (3.0, 0.060, 0.040), (4.2, 0.025, 0.015)],
        # The answer: falling, the second note a little quieter, so it sounds settled.
        "done": [(0.0, E6, 1.0), (0.12, B5, 0.8)],
        # The question: rising. The second note is barely softer; the first one still ringing
        # under it carries the lift.
        "needs-you": [(0.0, B5, 1.0), (0.12, E6, 0.9)],
    },
    {
        # A marimba bar is tuned so its second mode sits two octaves up and its third a little
        # over three; both are gone within a few hundredths of a second, which is the "wood".
        "prefix": "marimba-", "length": 0.70, "fade": 0.15,
        "partials": [(1.0, 1.000, 0.150), (4.0, 0.220, 0.030), (10.0, 0.060, 0.008)],
        "done": [(0.0, E5, 1.0), (0.13, C5, 0.85)],
        "needs-you": [(0.0, C5, 1.0), (0.13, G5, 0.9)],
    },
    {
        # Bell partials are not harmonic: a hum an octave below, a minor third above, and
        # higher modes that fade first. The long decay is what makes it a bell.
        "prefix": "bell-", "length": 1.30, "fade": 0.35,
        "partials": [(0.5, 0.220, 0.420), (1.0, 1.000, 0.330), (1.19, 0.300, 0.240), (2.0, 0.400, 0.170),
                     (2.76, 0.140, 0.090), (4.07, 0.070, 0.045)],
        "done": [(0.0, D6, 1.0), (0.16, A5, 0.9)],
        "needs-you": [(0.0, A5, 0.9), (0.16, D6, 1.0)],
    },
    {
        # A plucked string: every harmonic, each weaker and shorter-lived than the last.
        "prefix": "harp-", "length": 0.85, "fade": 0.20,
        "partials": [(1.0, 1.000, 0.200), (2.0, 0.450, 0.120), (3.0, 0.220, 0.080), (4.0, 0.120, 0.050),
                     (5.0, 0.060, 0.030), (6.0, 0.030, 0.020)],
        "done": [(0.0, G5, 0.9), (0.09, E5, 0.9), (0.18, C5, 1.0)],
        "needs-you": [(0.0, C5, 0.9), (0.09, E5, 0.9), (0.18, G5, 1.0)],
    },
    {
        # The plainest one: nearly a pure tone, over quickly.
        "prefix": "blip-", "length": 0.40, "fade": 0.08,
        "partials": [(1.0, 1.000, 0.055), (2.0, 0.080, 0.030)],
        "done": [(0.0, C6, 1.0), (0.10, G5, 0.9)],
        "needs-you": [(0.0, G5, 1.0), (0.10, C6, 1.0)],
    },
]


def render(notes, partials, length, fade_seconds):
    count = round(length * RATE)
    out = [0.0] * count
    for start, freq, level in notes:
        first = round(start * RATE)
        for ratio, amp, tau in partials:
            f = freq * ratio
            # A sine sampled below Nyquist cannot alias; keep a wide margin anyway.
            assert f < 0.45 * RATE, f
            step = 2.0 * math.pi * f / RATE
            for i in range(count - first):
                t = i / RATE
                env = math.exp(-t / tau)
                if t < ATTACK:
                    env *= 0.5 - 0.5 * math.cos(math.pi * t / ATTACK)
                # Phase zero at the strike, where the envelope is also zero.
                out[first + i] += level * amp * env * math.sin(step * i)

    fade = round(fade_seconds * RATE)
    for k in range(fade):
        # Ends at cos(pi) = -1, so the last sample is multiplied by exactly zero.
        out[count - fade + k] *= 0.5 + 0.5 * math.cos(math.pi * (k + 1) / fade)

    peak = max(abs(x) for x in out)
    scale = 10.0 ** (PEAK_DBFS / 20.0) * 32767.0 / peak
    pcm = array.array("h", (int(round(x * scale)) for x in out))
    assert pcm[0] == 0 and pcm[-1] == 0
    return pcm


def write(path, pcm):
    data = array.array("h", pcm)
    if sys.byteorder == "big":
        data.byteswap()   # WAV samples are little-endian
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    folder = os.path.join(root, "assets", "sounds")
    os.makedirs(folder, exist_ok=True)
    sounds = [(style["prefix"] + kind + ".wav", style, style[kind]) for style in STYLES for kind in ("done", "needs-you")]
    for name, style, notes in sounds:
        pcm = render(notes, style["partials"], style["length"], style["fade"])
        path = os.path.join(folder, name)
        write(path, pcm)
        peak = max(abs(s) for s in pcm)
        mean = sum(pcm) / len(pcm)
        print("%-22s %5d samples  %.3f s  peak %.2f dBFS  mean %+.2f  %d bytes" % (
            name, len(pcm), len(pcm) / RATE, 20 * math.log10(peak / 32768.0), mean, os.path.getsize(path)))


if __name__ == "__main__":
    main()
