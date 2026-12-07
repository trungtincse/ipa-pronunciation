"""Local English pronunciation app: IPA transcription + American TTS via Kokoro-82M."""

import base64
import io
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from kokoro import KPipeline
from pydantic import BaseModel, Field

from ipa import misaki_to_ipa, misaki_to_mw
import translate as gtranslate

SAMPLE_RATE = 24_000
STATIC_DIR = Path(__file__).parent / "static"

# American English voices shipped with Kokoro-82M (lang_code 'a').
VOICES = {
    "af_heart": "Heart (female)",
    "af_bella": "Bella (female)",
    "af_nicole": "Nicole (female, whisper)",
    "af_aoede": "Aoede (female)",
    "af_kore": "Kore (female)",
    "af_sarah": "Sarah (female)",
    "af_sky": "Sky (female)",
    "am_michael": "Michael (male)",
    "am_fenrir": "Fenrir (male)",
    "am_puck": "Puck (male)",
    "am_echo": "Echo (male)",
    "am_adam": "Adam (male)",
}
DEFAULT_VOICE = "af_heart"

pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
# G2P-only pipeline: phonemes without running the TTS model (fast)
g2p_pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", model=False)
_lock = threading.Lock()  # the pipeline/model is not thread-safe
_g2p_lock = threading.Lock()
SPLIT = r"\n+"

app = FastAPI(title="IPA Pronunciation")


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class SpeakRequest(TextRequest):
    voice: str = DEFAULT_VOICE
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


def _wav_base64(audio: np.ndarray) -> str:
    buf = io.BytesIO()
    sf.write(buf, audio, SAMPLE_RATE, format="WAV", subtype="PCM_16")
    return base64.b64encode(buf.getvalue()).decode("ascii")


@lru_cache(maxsize=256)
def _synthesize(text: str, voice: str, speed: float) -> str:
    silence = np.zeros(int(SAMPLE_RATE * 0.25), dtype=np.float32)
    with _lock:
        results = list(pipeline(text, voice=voice, speed=speed, split_pattern=SPLIT))
    chunks = []
    for r in results:
        if r.audio is not None:
            if chunks:
                chunks.append(silence)
            chunks.append(r.audio.cpu().numpy().astype(np.float32))
    if not chunks:
        raise HTTPException(422, "Không tạo được âm thanh cho đoạn văn bản này.")
    return _wav_base64(np.concatenate(chunks))


@lru_cache(maxsize=512)
def _analyze(text: str) -> dict:
    with _g2p_lock:
        results = list(g2p_pipeline(text, split_pattern=SPLIT))

    segments = []
    for r in results:
        words = []
        for t in r.tokens or []:
            ps = t.phonemes or ""
            is_word = any(c.isalnum() for c in t.text)
            words.append({
                "text": t.text,
                "ipa": misaki_to_ipa(ps) if is_word and ps else "",
                "mw": misaki_to_mw(ps) if is_word and ps else "",
                "is_word": is_word,
                "ws": t.whitespace,
            })
        segments.append({
            "text": r.graphemes,
            "phonemes": r.phonemes,
            "ipa": misaki_to_ipa(r.phonemes),
            "mw": misaki_to_mw(r.phonemes),
            "words": words,
        })
    return {"segments": segments}


class TranslateRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=50)


@lru_cache(maxsize=1024)
def _translate_one(text: str) -> str:
    return gtranslate.translate([text])[0]


@app.post("/api/translate")
def translate(req: TranslateRequest):
    try:
        return {"translations": [_translate_one(t[:2000]) for t in req.texts]}
    except Exception as e:  # network error, rate limit, bad response
        raise HTTPException(502, f"Google Translate lỗi: {e}") from e


@app.get("/api/voices")
def voices():
    return {"default": DEFAULT_VOICE, "voices": VOICES}


def _clean(text: str) -> str:
    text = text.strip()
    if not text:
        raise HTTPException(400, "Text is empty")
    return text


@app.post("/api/analyze")
def analyze(req: TextRequest):
    """IPA / Merriam-Webster transcription only — no audio."""
    return _analyze(_clean(req.text))


@app.post("/api/speak")
def speak(req: SpeakRequest):
    """Audio only (base64 WAV)."""
    if req.voice not in VOICES:
        raise HTTPException(400, f"Unknown voice: {req.voice}")
    return {"audio": _synthesize(_clean(req.text), req.voice, round(req.speed, 2))}


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
