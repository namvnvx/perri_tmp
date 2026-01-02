import chainlit as cl
import asyncio
import torch
import base64
import numpy as np
import os

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from chainlit.session import WebsocketSession
from chainlit.context import init_ws_context
from langchain_core.messages import HumanMessage

# --- Custom Module ---
from services.vad_service import VADBuffer, vad_model, executor, process_vad_chunk
from processor.conversation import ConversationManager
from configs.model_loader import transcribe_llm
from processor.llm_answering import enhanced_llm_answer as llm_callback

router = APIRouter()

# in-memory
_USER_MANAGERS = {}
_VAD_STATES = {}


async def transcription_worker(manager: ConversationManager, filename):
    try:
        init_ws_context(manager.session)

        with open(filename, 'rb') as audio_file:
            b64 = base64.b64encode(audio_file.read()).decode('utf-8')

        msg = HumanMessage(
            content=[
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

        await manager.interrupt()
        resp = await transcribe_llm.ainvoke([msg])
        text = resp.content.strip()

        if text and text != "None":
            print(f"📝 Transcript: {text}")
            await manager.websocket.send_text(f"Transcript: {text}")

            # send transcript to UI as user query
            await cl.Message(
                author="You",
                type="user_message",
                content=text
            ).send()

            # CRITICAL: Interrupt logic

            ## if bot already do s.t -> cancel / stop
            await manager.interrupt()

            ## save task into manager to stop later (if user interrupt more)
            manager.current_task = asyncio.create_task(
                manager.run_llm_response(text, llm_callback)
            )

    except Exception as e:
        print(f"Transcription error: {str(e)}")


@router.websocket("/ws/audio")
async def audio_websocket(websocket: WebSocket):
    await websocket.accept()

    # init chainlit context
    session_id = websocket.cookies.get("X-Chainlit-Session-id")
    session = WebsocketSession.get_by_id(session_id)

    if not session:
        print("❌ Session not found or expired. Closing connection.")
        await websocket.close(code=4003, reason="Session not found")
        return

    init_ws_context(session)

    conn_id = id(websocket)

    # Init state for user
    _VAD_STATES[conn_id] = VADBuffer(min_silence_duration_ms=1000, speech_pad_ms=500)
    _USER_MANAGERS[conn_id] = ConversationManager(websocket, session)

    barge_in_counter = 0
    BARGE_IN_THRESHOLD = 5
    input_buffer = bytearray()
    CHUNK_SIZE = 2048

    print(f"Client {conn_id} connected")

    ## data layer
    dl = cl.data.get_data_layer()
    if dl:
        uid = session.user.id if session.user else None
        try:
            await dl.update_thread(
                thread_id=session.thread_id,
                user_id=uid
            )

            print(f"✅ Thread {session.thread_id} persisted/updated.")
        except Exception as e:
            print(f"⚠️ Failed to persist thread: {e}")

    try:
        while True:
            message = await websocket.receive()

            # ----- handle audio binary -----
            if "bytes" in message:
                data = message["bytes"]
                input_buffer.extend(data)

                while len(input_buffer) >= CHUNK_SIZE:
                    chunk_bytes = input_buffer[:CHUNK_SIZE]
                    input_buffer = input_buffer[CHUNK_SIZE:]

                    audio_int16 = np.frombuffer(chunk_bytes, dtype=np.int16)
                    audio_float32 = torch.from_numpy(audio_int16.astype(np.float32) / 32768.0)

                    # run VAD in executor for not block Event loop
                    loop = asyncio.get_running_loop()
                    speech_probs = await loop.run_in_executor(
                        executor, process_vad_chunk, vad_model, audio_float32, 16000
                    )

                    manager = _USER_MANAGERS[conn_id]

                    # Barge-in
                    if speech_probs > 0.5:
                        barge_in_counter += 1
                    else:
                        barge_in_counter = 0

                        # 2. Check if we should interrupt
                    if barge_in_counter >= BARGE_IN_THRESHOLD:
                        # Check if the bot is actually doing something worth stopping
                        is_thinking = (manager.current_task and not manager.current_task.done())
                        is_talking = manager.is_bot_speaking

                        if is_talking:
                            await manager.interrupt()

                            # Reset counter so we don't spam the interrupt command
                            # (Wait for silence before allowing another interrupt)
                            barge_in_counter = 0

                    # Vad process
                    vad_buffer = _VAD_STATES[conn_id]
                    complete_turn_audio = vad_buffer.process(chunk_bytes, speech_probs)

                    if complete_turn_audio:
                        # save WAV
                        filename = vad_buffer.save_to_wav(complete_turn_audio)

                        # send to UI (transcript)
                        asyncio.create_task(
                            transcription_worker(manager, filename)
                        )

                    if speech_probs > 0.5:
                        await websocket.send_text(f"IsSpeech:YES:Prob:{speech_probs:.2f}")
                    else:
                        await websocket.send_text("IsSpeech:NO")

            if "text" in message:
                text = message["text"]

                if text == "Status:AudioFinished":
                    # FE báo rằng audio playback đã xong
                    print("Client finished receiving audio")
                    if manager:
                        manager.is_bot_speaking = False

            elif "text" in message:
                text_data = message["text"]
                print(f"Received text: {text_data}")

                if text_data == "Status:AudioFinished":
                    manager = _USER_MANAGERS[conn_id]
                    if manager.is_bot_speaking:
                        print("✅ Client finished playing audio. Bot state -> Idle.")
                        manager.is_bot_speaking = False

    except WebSocketDisconnect:
        print(f"Client {conn_id} disconnected")

    except Exception as e:
        print(f"Error in WebSocket Loop: {str(e)}")

    finally:
        # Cleanup
        if conn_id in _USER_MANAGERS:
            manager = _USER_MANAGERS[conn_id]
            await manager.interrupt()
            del _USER_MANAGERS[conn_id]

        if conn_id in _VAD_STATES:
            del _VAD_STATES[conn_id]

        try:
            os.remove(filename)
        except:
            print(f"can't remove file {filename}")

        print(f"Cleanup client {conn_id} completed.")