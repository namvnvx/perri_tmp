import asyncio
import json
import edge_tts
import chainlit as cl
from langdetect import detect
from chainlit.context import init_ws_context
from processor.llm_answering import answer_streaming_ui
from configs.model_loader import llm
from utils.formater import clean_text_for_tts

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

class ConversationManager:
    def __init__(self, websocket, session):
        self.websocket = websocket
        self.current_task = None  # tracks LLM/TTS task
        self.session = session
        self.is_bot_speaking = False
        
    async def interrupt(self):
        """Cancels the current LLM/TTS task immediately."""
        
        if self.current_task and not self.current_task.done():
            print("🛑 BARGE-IN: Cancelling current task!")
            self.current_task.cancel()
            
            try:
                await self.current_task
            except asyncio.CancelledError:
                pass  # expected
            self.current_task = None
            
        if self.is_bot_speaking:
            print("🛑 BARGE-IN: Sending stop command to frontend")
            await self.websocket.send_text("Control:StopAudio")
            self.is_bot_speaking = False
            
    async def run_llm_response(self, text_input : str, llm_handle_callback):
        """ 
        LLM processing -> Answer -> Stream Audio:
        - llm_handle_callback: main logic call llm to handle **Query -> Answer** (Thinking Processing)
        """
        
        try:
            init_ws_context(self.session)
            print(f"🤖 LLM Thinking about: {text_input}")
            
            #1. call LLM to thinking
            answer, refs, suggests = await llm_handle_callback(text_input, [])
            
            ## string-force
            if isinstance(answer, list):
                answer = " ".join(str(x) for x in answer)
            elif isinstance(answer, dict):
                answer = json.dumps(answer, ensure_ascii = False)
                
            
            #2. TTS & Audio stream
            lang = detect(answer) if answer else "vi"
            voice = "vi-VN-HoaiMyNeural" if lang.startswith("vi") else "en-US-AriaNeural"
            clear_tts = clean_text_for_tts(answer)
            clear_tts = clear_tts.replace("Follow-up Suggestions", "").strip()

            if not clear_tts:
                return
            communicate = edge_tts.Communicate(clear_tts, voice = voice, rate = "+15%")
            
            ## 2.1 logic stream answer lên UI -> lưu vào DB
            msg = cl.Message(content="", elements=[suggests])
            
            await answer_streaming_ui(msg, answer, refs)
            is_first_chunk = True
            
            ## 2.2 Stream Audio
            buffer_accumulator = b""
            MIN_CHUNK_SIZE = 4096  
            
            
            try:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        buffer_accumulator += chunk["data"]
                        
                        # Low threshold for start (e.g. 512 bytes), high threshold for stability (e.g. 8192 bytes)
                        threshold = 512 if is_first_chunk else 8192
                        
                        if len(buffer_accumulator) >= threshold:
                            await self.websocket.send_bytes(buffer_accumulator)
                            buffer_accumulator = b""  # reset
                            is_first_chunk = False

                            if not self.is_bot_speaking:
                                self.is_bot_speaking = True
                
                # async for chunk in communicate.stream():
                #     if chunk["type"] == "audio":
                #         data = chunk["data"]
                #         await self.websocket.send_bytes(data)
                                
                if buffer_accumulator:
                    await self.websocket.send_bytes(buffer_accumulator)
                
            except (GeneratorExit, asyncio.CancelledError):
                print("⚠️ TTS Stream interrupted or cancelled.")
                return
            
            except Exception as e:
                print(f"Streaming error: {e}")
                
            print("✅ Bot Finished Speaking")
            
            # update_title
            await update_title(text_input)
            
        except asyncio.CancelledError:
            print("❌ LLM/TTS Task Cancelled by Barge-In")
            raise  # Re-raise to clean up
        
        except Exception as e:
            print(f"Error in LLM response: {e}")
            self.is_bot_speaking = False
        
        
        