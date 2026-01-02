import edge_tts
import re
from utils.formater import remove_image_sections, clean_text_for_tts

from langdetect import detect
from fastapi import APIRouter, Request, Query
from fastapi.responses import JSONResponse, StreamingResponse
from utils.docs_handler_supabase import fetch_embedded_doc

router = APIRouter(prefix='/api')


@router.get("/embedded_docs")
async def api_embedded_docs(request: Request):
    try:
        docs = fetch_embedded_doc()
        resp = JSONResponse(
            {
                "ok": True,
                "data": docs
            },
            media_type="application/json"
        )

    except Exception as e:
        resp = JSONResponse(
            {
                "ok": False,
                "error": str(e)
            },
            status_code=500,
            media_type="application/json"
        )

    return resp


#
# @router.post("/tts")
# async def text_to_speech(request: Request):
#     data = await request.json()
#     text = data.get("text", "").strip()
#
#     if not text:
#         return StreamingResponse(iter([]), media_type="audio/mpeg")
#
#     # Language detection (can be cached if needed)
#     try:
#         lang = detect(text)
#     except Exception:
#         lang = "vi"
#
#     voice = "vi-VN-HoaiMyNeural" if lang.startswith("vi") else "en-US-AriaNeural"
#
#     clear_tts = clean_text_for_tts(text)
#     clear_tts = clear_tts.rstrip("Follow-up Suggestions")
#
#     communicate = edge_tts.Communicate(
#         clear_tts,
#         voice=voice,
#         rate="+15%"
#     )
#
#     async def audio_stream():
#         async for msg in communicate.stream():
#             if msg["type"] == "audio":
#                 yield msg["data"]
#
#     return StreamingResponse(
#         audio_stream(),
#         media_type="audio/mpeg",
#         headers={
#             "Cache-Control": "no-cache",
#             "Connection": "keep-alive",
#             "Transfer-Encoding": "chunked",
#         }
#     )
#
async def generate_audio_stream(text: str):
    """
    Shared generator logic for both GET and POST endpoints.
    """
    # --- 1. Your Original Detection Logic ---
    try:
        lang = detect(text)
    except Exception:
        lang = "vi"

    voice = "vi-VN-HoaiMyNeural" if lang.startswith("vi") else "en-US-AriaNeural"

    # --- 2. Clean Text ---
    # (Assuming clean_text_for_tts is defined elsewhere or imported)
    clear_tts = clean_text_for_tts(text)
    clear_tts = clear_tts.replace("Follow-up Suggestions", "").strip()

    if not clear_tts:
        return

    # --- 3. Stream from Edge TTS ---
    communicate = edge_tts.Communicate(clear_tts, voice=voice, rate="+15%")

    async for msg in communicate.stream():
        if msg["type"] == "audio":
            yield msg["data"]


@router.get("/tts/stream")
async def tts_stream_get(text: str = Query(..., min_length=1)):
    """
    FAST PATH: Optimized GET endpoint for browser-native streaming.
    Allows <audio src="..."> to start playing immediately.
    """
    return StreamingResponse(
        generate_audio_stream(text),
        media_type="audio/mpeg",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Critical for Nginx proxies
        }
    )


@router.post("/tts")
async def text_to_speech(request: Request):
    """
    SLOW PATH: Keep POST for very long texts (>2000 chars) that
    exceed URL limits.
    """
    data = await request.json()
    text = data.get("text", "").strip()

    return StreamingResponse(
        generate_audio_stream(text),
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-cache"}
    )