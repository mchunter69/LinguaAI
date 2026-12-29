import io
import os
import edge_tts
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

API_KEY = os.getenv("TTS_API_KEY", "")
DEFAULT_VOICE = "en-US-AriaNeural"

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


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tts")
async def synthesize(req: TTSRequest, x_api_key: str = Header(default="")):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")

    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is required")
    if len(text) > 2000:
        raise HTTPException(status_code=400, detail="Text too long")

    buf = io.BytesIO()
    communicate = edge_tts.Communicate(text=text, voice=req.voice, rate=req.rate)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            buf.write(chunk["data"])

    data = buf.getvalue()
    if not data:
        raise HTTPException(status_code=502, detail="Empty audio from edge-tts")

    return StreamingResponse(io.BytesIO(data), media_type="audio/mpeg")
