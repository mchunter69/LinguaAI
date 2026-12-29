import hmac
import io
import os
import re
import edge_tts
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

DEFAULT_VOICE = "en-US-AriaNeural"
VOICE_RE = re.compile(r"^[a-z]{2}-[A-Z]{2}-[A-Za-z]+Neural$")
RATE_RE = re.compile(r"^[+-]\d+%$")

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "GET", "OPTIONS"],
    allow_headers=["*"],
)


class TTSRequest(BaseModel):
    text: str
    voice: str = DEFAULT_VOICE
    rate: str = "+0%"


def _get_api_key() -> str:
    return os.getenv("TTS_API_KEY", "").strip()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tts")
async def synthesize(req: TTSRequest, x_api_key: str = Header(default="")):
    api_key = _get_api_key()
    if api_key and not hmac.compare_digest(x_api_key.strip(), api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")

    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is required")
    if len(text) > 2000:
        raise HTTPException(status_code=400, detail="Text too long")

    voice = req.voice.strip()
    if not VOICE_RE.match(voice):
        raise HTTPException(status_code=400, detail="Invalid voice")

    rate = req.rate.strip()
    if not RATE_RE.match(rate):
        raise HTTPException(status_code=400, detail="Invalid rate")

    buf = io.BytesIO()
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    try:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                buf.write(chunk["data"])
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"edge-tts error: {exc}") from exc

    data = buf.getvalue()
    if not data:
        raise HTTPException(status_code=502, detail="Empty audio from edge-tts")

    return StreamingResponse(io.BytesIO(data), media_type="audio/mpeg")
