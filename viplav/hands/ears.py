"""Always-on listening: cut the microphone into sentences, then turn each into text locally.

`Segmenter` is the cheap part that runs on every 80 ms of audio: it watches loudness against
a moving noise floor and hands back a whole sentence once you pause. Only those sentences go
to Whisper, which runs on your own machine (faster-whisper; the model downloads once, then
works offline).
"""

import logging
import threading
from collections import deque
from collections.abc import Callable

import numpy as np

log = logging.getLogger("viplav.hands.ears")

SAMPLE_RATE = 16000
FRAME = 1280  # 80 ms

# The four Stage 1 languages. Whisper is only allowed to pick one of these.
LANGUAGES = ("en", "hi", "te", "mr")

# Example commands shown to Whisper before it listens. They nudge it to spell "Viplav" and app
# names the way the rules expect, in the right script, and to expect English words mixed in.
PROMPTS = {
    "en": "Viplav, open Chrome. Viplav, volume up.",
    "hi": "विप्लव, क्रोम खोलो। विप्लव, आवाज़ बढ़ाओ। विप्लव, WhatsApp open करो।",
    "mr": "विप्लव, क्रोम उघडा। विप्लव, आवाज वाढवा। विप्लव, WhatsApp open कर।",
    "te": "విప్లవ్, క్రోమ్ ఓపెన్ చెయ్యి. విప్లవ్, సౌండ్ పెంచు. విప్లవ్, WhatsApp open చెయ్యి.",
}


class Segmenter:
    """Feed 80 ms frames of int16 audio; get back a full sentence when the speaker pauses."""

    def __init__(self, hang_s: float = 0.6, min_speech_s: float = 0.25, max_s: float = 12.0, pre_roll: int = 4):
        frame_s = FRAME / SAMPLE_RATE
        self.hang = int(hang_s / frame_s)
        self.min_speech = int(min_speech_s / frame_s)
        self.max_frames = int(max_s / frame_s)
        self.pre = deque(maxlen=pre_roll)  # keeps the start of a word that began quietly
        self.noise = 0.006
        self.reset()

    def reset(self) -> None:
        self.frames: list[np.ndarray] = []
        self.speech = 0
        self.silence = 0

    def feed(self, frame: np.ndarray) -> np.ndarray | None:
        level = float(np.sqrt(np.mean((frame.astype(np.float32) / 32768.0) ** 2)))
        loud = level > max(0.008, self.noise * 2.5)
        if not self.frames:
            if not loud:
                self.noise = 0.95 * self.noise + 0.05 * level
                self.pre.append(frame)
                return None
            self.frames = list(self.pre)
            self.pre.clear()
        self.frames.append(frame)
        if loud:
            self.speech += 1
            self.silence = 0
        else:
            self.silence += 1
        done = self.silence >= self.hang or len(self.frames) >= self.max_frames
        if not done:
            return None
        audio, enough = np.concatenate(self.frames), self.speech >= self.min_speech
        self.reset()
        return audio if enough else None


class Transcriber:
    """Local Whisper, limited to our languages, tuned for short commands."""

    def __init__(self, model: str = "small", compute_type: str = "int8", download_root: str | None = None,
                 languages: tuple[str, ...] = LANGUAGES, language: str = "auto"):
        from faster_whisper import WhisperModel

        self.languages = languages
        # "auto" guesses per sentence (slower, and leans to English on short mixed sentences);
        # a fixed main language is faster and keeps Hindi/Telugu/Marathi in their own script.
        self.language = language
        self.model = WhisperModel(model, device="cpu", compute_type=compute_type, download_root=download_root)

    def transcribe(self, audio: np.ndarray) -> tuple[str, str]:
        samples = audio.astype(np.float32) / 32768.0 if audio.dtype == np.int16 else audio.astype(np.float32)
        lang = self.language
        if lang == "auto":
            lang, _prob, all_probs = self.model.detect_language(samples)
            if lang not in self.languages:
                allowed = [(code, p) for code, p in all_probs if code in self.languages]
                lang = max(allowed, key=lambda x: x[1])[0] if allowed else self.languages[0]
        segments, _info = self.model.transcribe(
            samples, language=lang, beam_size=1, vad_filter=True, without_timestamps=True,
            condition_on_previous_text=False, initial_prompt=PROMPTS.get(lang, "Viplav"), hotwords="Viplav",
        )
        return " ".join(s.text.strip() for s in segments).strip(), lang


class Ears(threading.Thread):
    """Listens on the default microphone and calls `on_text(text, lang)` for every sentence.

    While paused the microphone is closed, so nothing is recorded at all.
    """

    def __init__(self, transcriber: Transcriber, on_text: Callable[[str, str], None],
                 on_error: Callable[[str], None] = lambda m: None, device=None):
        super().__init__(daemon=True, name="viplav-ears")
        self.transcriber, self.on_text, self.on_error, self.device = transcriber, on_text, on_error, device
        self.listening = threading.Event()
        self.listening.set()
        self.stopped = threading.Event()

    def run(self) -> None:
        import sounddevice as sd

        seg = Segmenter()
        while not self.stopped.is_set():
            self.listening.wait()
            try:
                with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=FRAME,
                                    device=self.device) as stream:
                    while self.listening.is_set() and not self.stopped.is_set():
                        frame, _ = stream.read(FRAME)
                        audio = seg.feed(frame[:, 0].copy())
                        if audio is None:
                            continue
                        text, lang = self.transcriber.transcribe(audio)
                        if text:
                            self.on_text(text, lang)
                seg.reset()
            except Exception as exc:  # unplugged mic, permission denied: report and retry
                log.exception("Microphone problem")
                self.on_error("No microphone found, or Viplav isn't allowed to use it. Trying again…")
                self.stopped.wait(3)
