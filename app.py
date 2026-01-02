import os, re
from dotenv import load_dotenv
import scipy.signal

from configs.model_loader import llm, transcribe_llm

from gtts import gTTS
from langdetect import detect
import io, wave
import base64, webrtcvad
from langchain_core.messages import HumanMessage
import speech_recognition as sr
import numpy as np

import chainlit as cl
from chainlit.config import config
from chainlit.types import ThreadDict

from typing import Dict, Optional, List, Any
# from chainlit.data.sql_alchemy import SQLAlchemyDataLayer
from processor.custom_datalayer import CustomSQLAlchemyDataLayer
from processor.llm_answering import enhanced_llm_answer, answer_streaming_ui

from fastapi import Request, Response
from utils.formater import remove_image_sections

from agent_builder import hydrate_memory_from_metadata, invalidate_thread

from openai import OpenAI

from fastapi import HTTPException
import urllib.parse

#============================================== Init ==========================================
load_dotenv()
SILENCE_THRESHOLD = 800
SILENCE_TIMEOUT = 1000  # 1.2 seconds of silence triggers the end
VAD_FRAME_MS = 30       # WebRTC VAD needs 10, 20, or 30ms frames
VAD_SAMPLE_RATE = 16000 # We will resample down to this for detection
INPUT_SAMPLE_RATE = 24000
BASE_URL = os.getenv("FPT_URL")
API_KEY = os.getenv("FPT_API_KEY")

fpt_client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

DEFAULT_ROLE = "user"
DEFAULT_TOOLS_ALLOW : List[str]= ["retrieve_CultureQA"]

#============================================== Profile ======================================================

# chat_profiles = [
#     cl.ChatProfile(
        
#     )
# ]

#============================================== Support function =============================================

def get_current_user() -> Optional[Any]:
    user = cl.user_session.get("user")
    if user:
        return user

    ctx = getattr(cl, "context", None)
    if ctx and getattr(ctx, "session", None):
        return getattr(ctx.session, "user", None)
    return None

def get_current_userMetadata() -> Dict[str, Any]:
    user = get_current_user()

    if isinstance(user, dict):
        return (user.get("metadata") or {}) if isinstance(user.get("metadata"), dict) else {}

    meta = getattr(user, "metadata", None)
    return meta if isinstance(meta, dict) else {}

def hydrate_UserPolicy_for_session():
    meta = get_current_userMetadata()

    role = meta.get("role", DEFAULT_ROLE) if meta else DEFAULT_ROLE
    tools_allow = meta.get("tools_allow", DEFAULT_TOOLS_ALLOW) if meta else DEFAULT_TOOLS_ALLOW
    tools_allow = [str(x) for x in (tools_allow or [])]

    if role == "admin":
        tools_allow = ["*"]

    cl.user_session.set("role", role)
    cl.user_session.set("tools_allow", tools_allow)

def chainlit_root_build():
    root = config.run.root_path or os.getenv("CHAINLIT_ROOT_PATH", "") or ""
    if root.endswith("/") and root != "/":
        root = root[:-1]
    return root

#=================================== OAuth | P-Auth | Logout ==========================================

async def custom_oauth_callback(provider_id : str,
                                token : str,
                                raw_user_data : Dict[str, str],
                                default_user : cl.User,
                                id_token: Optional[str] = None) -> Optional[cl.User]:

    root = chainlit_root_build()
    email = (raw_user_data.get("email") or "").strip().lower()
    
    # throw exception
    if not email:
        msg = urllib.parse.quote("No email return by the provider")
        raise HTTPException(status_code=302, headers={"Location": f"{root}/login?error={msg}"})

    # Authorize the user
    dl = cl.data.get_data_layer()
    existing_user = await dl.get_user(email)
    
    provider_meta = {
        "provider": provider_id,
        "email": email,
        "name": raw_user_data.get("name"),
        "picture": raw_user_data.get("picture"),
        "given_name": raw_user_data.get("given_name", ""),
        "family_name": raw_user_data.get("family_name", "")
        # add more if you need, but DON'T include role/tools_allow here
    }
    
    session_meta = dict(raw_user_data or {})
    session_meta["provider"] = provider_id

    # 1. user is already existed in DataBase
    if existing_user:
        db_meta = existing_user.metadata or {}
        
        role = db_meta.get("role", DEFAULT_ROLE)
        tools_allow = db_meta.get("tools_allow", DEFAULT_TOOLS_ALLOW)

        # setup ss meta
        session_meta = {**db_meta, **provider_meta}
        session_meta["role"] = role
        session_meta["tools_allow"] = tools_allow

        return cl.User(identifier = email, metadata = session_meta)

    # 2. if not exist the existing_user -> create DEFAULT USER {role: user | tools_allow: 1 (id) - culture (value)}
    session_meta = {
        **provider_meta,
        "role": DEFAULT_ROLE,
        "tools_allow": DEFAULT_TOOLS_ALLOW,
    }
    
    new_user = cl.User(identifier = email, metadata = session_meta)
    await dl.create_user(new_user)
    return new_user

config.code.oauth_callback = custom_oauth_callback

USERS = {
    "admin": {
        "password": "admin",
        "role": "admin",
        "tools_allow": ["*"]
    },
    "hradmin": {
        "password": "hr123456",
        "role": "user",
        "tools_allow": ["retrieve_CultureQA", "HR_QA"]
    }
}

@cl.password_auth_callback
def auth_callback(username: str, password: str):
    """ 
    Fetch the user matching username from your database\n
    Compare the hashed password with the value stored in the database
    """
    
    user = USERS.get(username)
    if user and password == user["password"]:
        return cl.User(
            identifier = username,
            metadata = {
                "role": user["role"],
                "tools_allow": user["tools_allow"],
                "provider": "credentials"
            }
        )
    return None

@cl.on_logout
def on_logout(request: Request, response: Response):
    """Tide up resources"""
    
    cl.user_session.clear() 
    
    # for cookie_name in request.cookies.keys():
    #     response.delete_cookie(cookie_name)
        
#=============================================== Datalayer ===========================================
        
@cl.data_layer
def get_data_layer():
    conn = os.getenv("DATABASE_URL")
    if not conn:
        raise RuntimeError("DATABASE_URL is not set")
    
    return CustomSQLAlchemyDataLayer(conninfo = conn)
    
#=========================================== Start | Stop | Resume ========================================

@cl.on_chat_start
async def start():
    # try:
    #     from config_editor import create_config_settings
    #     await create_config_settings()
    # except ImportError:
    #     pass
    
    hydrate_UserPolicy_for_session()
    cl.user_session.set("first_chat", True)
    print("Role:", cl.user_session.get("role"))
    print("Tools allow:", cl.user_session.get("tools_allow"))
    # await setup_commands()
    
@cl.on_chat_resume
async def resume(thread : ThreadDict):
    # get policy
    hydrate_UserPolicy_for_session()
    
    # get saved (chat history & summry) in thread-metadata
    thread_id = thread.get("id")
    metadata = thread.get("metadata") or {}
    
    await hydrate_memory_from_metadata(thread_id, metadata)
    invalidate_thread(thread_id)

    cl.user_session.set("first_chat", False)

@cl.on_chat_end
async def on_chat_end():
    ### clear cache
    thread_id = cl.context.session.thread_id
    invalidate_thread(thread_id, drop_memory=True)
        
#=========================================== Audio | Voice  ======================================== 

@cl.step(name = "Chuyển văn bản thành âm thanh.")
async def speech_to_text(audio_file_tuple):
    filename, audio_data, mime_type = audio_file_tuple
    
    with open(filename, 'wb') as f:
        f.write(audio_data)
        
    recognizer = sr.Recognizer()
    with sr.AudioFile(filename) as source:
        audio = recognizer.record(source)

    try:
        text = recognizer.recognize_google(audio, language="vi-VN")
        return text
    except sr.UnknownValueError:
        raise ValueError("Không thể nhận diện giọng nói.")
    except sr.RequestError as e:
        raise ValueError(f"Lỗi nhận diện: {e}")
    
@cl.step(name = "Chuyển âm thanh thành văn bản.")
async def text_to_speech(text: str, mime_type: str = "audio/mpeg"):
    cl.user_session.set("step_status", cl.context.current_step)

    # Optional preprocessing
    text = remove_image_sections(text)
    text = text.replace('*', '')
    text = re.sub(r'\n+', '\n', text)
    text = text.strip()

    # Detect language
    try: lang = detect(text) 
    except: lang = "vi"

    # Split into smaller chunks if too long
    def split_text(text, max_length=500):
        words = text.split()
        chunks, current_chunk = [], ""
        for word in words:
            if len(current_chunk) + len(word) + 1 <= max_length:
                current_chunk += (word + " ")
            else:
                chunks.append(current_chunk.strip())

                current_chunk = word + " "
        if current_chunk:
            chunks.append(current_chunk.strip())
        return chunks

    text_chunks = split_text(text)
    combined_audio = io.BytesIO()

    if lang == 'en':
        for chunk in text_chunks:
            if not chunk:
                continue
            buffer = io.BytesIO()
            try:
                tts = gTTS(text=chunk, lang=lang, slow=False)
                tts.write_to_fp(buffer)
                buffer.seek(0)
                combined_audio.write(buffer.read())
            except Exception as e:
                print(f"Error processing chunk: {e}")
                continue
    elif lang == 'vi':
        for chunk in text_chunks:
            if not chunk:
                continue

            try:
                response = fpt_client.audio.speech.create(
                    model='FPT.AI-VITs',
                    voice='Kim Ngan',
                    input=chunk,
                    speed=1.1
                )
                audio_bytes = response.read()
                combined_audio.write(audio_bytes)

            except Exception as e:
                print(f"Error processing chunk: {e}")
                continue
    step = cl.user_session.get("step_status", cl.context.current_step)
    await step.remove() if step else None
    combined_audio.seek(0)
    return combined_audio.read()

async def transcribe(wav_bytes : bytes) -> str:
    """Transform **Audio** (Voice - bytes) into **Text**."""  
    
    b64 = base64.b64encode(wav_bytes).decode("utf-8")
    msg = HumanMessage(
        content = [
            {
                "type": "text",
                "text": "Transcript the speech in this audio accurately. (Language is often Vietnamese or English), return 'None' if transcription has no meaning"
            },
            {
                "type": "input_audio",
                "input_audio": {"data": b64, "format": "wav"}
            }
        ]
    )
    resp = await transcribe_llm.ainvoke([msg])
    return resp.content.strip()

@cl.on_audio_start
async def on_audio_start():
    # State tracking
    cl.user_session.set("is_speaking", False)
    cl.user_session.set("silent_chunks_count", 0)
    cl.user_session.set("audio_buffer", [])  # Stores raw 24k audio for STT

    # VAD specific buffer (to handle frame alignment)
    cl.user_session.set("vad_buffer", b"")

    # Aggressiveness 3 is very strict (good for noisy environments)
    # Aggressiveness 1 is more lenient (better if user pauses a lot)
    cl.user_session.set("vad", webrtcvad.Vad(3))

    return True

@cl.on_audio_chunk
async def on_audio_chunk(chunk: cl.InputAudioChunk):
    # 1. Store Raw 24k Data for Transcription
    # ------------------------------------------------
    # Convert input to Int16 numpy array
    audio_int16 = np.frombuffer(chunk.data, dtype=np.int16)

    # Append to the main buffer (for final processing)
    audio_buffer = cl.user_session.get("audio_buffer")
    audio_buffer.append(audio_int16)
    cl.user_session.set("audio_buffer", audio_buffer)

    # 2. Prepare Data for VAD (Resample 24k -> 16k)
    # ------------------------------------------------
    # 24000 * (2/3) = 16000. We use resample_poly for efficiency.
    # Note: If you want to avoid scipy, you can try slicing but it's inaccurate.
    resampled_data = scipy.signal.resample_poly(audio_int16, 2, 3).astype(np.int16)

    # Add to VAD buffer (bytes)
    vad_buffer = cl.user_session.get("vad_buffer") + resampled_data.tobytes()

    # 3. Process VAD Frames (16k Hz, 30ms = 960 bytes / 480 samples)
    # ------------------------------------------------
    vad = cl.user_session.get("vad")
    FRAME_SIZE_BYTES = int(VAD_SAMPLE_RATE * VAD_FRAME_MS / 1000) * 2  # *2 for 16-bit

    speech_detected_in_chunk = False

    # Loop while we have enough data for a full frame
    while len(vad_buffer) >= FRAME_SIZE_BYTES:
        frame = vad_buffer[:FRAME_SIZE_BYTES]
        vad_buffer = vad_buffer[FRAME_SIZE_BYTES:]

        # Check if this 30ms frame contains speech
        is_speech = vad.is_speech(frame, VAD_SAMPLE_RATE)
        if is_speech:
            speech_detected_in_chunk = True

    # Save leftover bytes for next chunk
    cl.user_session.set("vad_buffer", vad_buffer)

    # 4. The "Voice Mode" Logic State Machine
    # ------------------------------------------------
    is_speaking = cl.user_session.get("is_speaking")

    # We calculate silence based on chunks to avoid complex ms math,
    # but you can use time.time() if preferred.
    # Approx: 8192 bytes @ 24k (48k bytes/sec) is ~170ms per chunk.
    CHUNK_DURATION_MS = (len(chunk.data) / 2) / 24  # samples / khz

    if speech_detected_in_chunk:
        # User is talking: Reset silence timer
        cl.user_session.set("silent_duration_ms", 0)

        # If this is the FIRST time we hear them, mark state
        if not is_speaking:
            cl.user_session.set("is_speaking", True)
            print("User started speaking...")

    else:
        # User is silent in this chunk
        if is_speaking:
            current_silence = cl.user_session.get("silent_duration_ms", 0)
            new_silence = current_silence + CHUNK_DURATION_MS
            cl.user_session.set("silent_duration_ms", new_silence)

            # TRIGGER: Silence Threshold Reached
            if new_silence >= SILENCE_TIMEOUT:
                print(f"Silence detected ({new_silence}ms). Processing...")
                await process_audio()

@cl.on_audio_end
async def process_audio():
    # Prevent double-firing
    if not cl.user_session.get("is_speaking"):
        return

    cl.user_session.set("is_speaking", False)
    cl.user_session.set("silent_duration_ms", 0)
    cl.user_session.set("vad_buffer", b"")  # Clear VAD buffer

    audio_chunks = cl.user_session.get("audio_buffer")
    if not audio_chunks:
        return

    # Combine 24k chunks
    audio_data = np.concatenate(audio_chunks)
    cl.user_session.set("audio_buffer", [])  # Reset main buffer

    # Write 24k WAV for transcription
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(24000)  # Keep high quality for STT
        wav_file.writeframes(audio_data.tobytes())

    wav_bytes = wav_buffer.getvalue()

    # --- Send to API ---
    await cl.context.emitter.update_audio_connection("off")
    try:
        transcription = await transcribe(wav_bytes)
        if transcription == "None":
            await cl.context.emitter.send_toast(type="error", message=f'Error: Không nhận diện được')
            return
        else:
            await cl.context.emitter.send_window_message({
                "type": "transcription_result",
                "text": transcription
            })
    except ValueError as e:
        await cl.context.emitter.send_toast(type="error", message=f'Error: {e}')
        return

#============================================ Step =================================================

#-------------------------------------Generate answer-----------------------------------------------
async def update_title(content: str):
    first_chat = cl.user_session.get("first_chat", False)
    dl = cl.data.get_data_layer()
    if first_chat:
        summary = cl.user_session.get("summary", content)
        prompt = f"""Summarize main topic of this chat (focus on user query) into a short title (3-6 word without markdown).
        Use the same language of the content (Refer Vietnamese or English if can't decide which language - Default Vietnamese). This is the content:
        {summary if summary else content}
        """
        
        title = await llm.ainvoke(prompt)
        await dl.update_thread(thread_id = cl.context.session.thread_id, name = title.content)
        cl.user_session.set("first_chat", False)
#============================================ On Message =====================================

@cl.on_message
async def on_message(message : cl.Message):
    elements = []
    answer, refs, suggests = await enhanced_llm_answer(message.content, message.elements)
    elements.append(suggests)
    
    # agent message
    msg = cl.Message(content = "", elements = elements)
    
    await answer_streaming_ui(msg, answer, refs)
    await update_title(message.content)
    