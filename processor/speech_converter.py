import whisper                # Speech -> Text
import edge_tts               # Text -> Speech
import io
import soundfile as sf
import re, unicodedata

class SpeechConverter:
    """ 
    Định nghĩa mô hình và các chuyển đổi biệt lập:
        STT - speech to text: bytes -> text
        TTS - text to speech: text -> bytes
        
    * TTS chuyển về định dạng bytes mà AudioPipeline có thể hiểu được
    """
    
    def __init__(self, lang = "vi-VN", stt_model = "base", voice = "vi-VN-NamMinhNeural"):
        self.record = whisper.load_model(stt_model)
        self.lang = lang
        self.voice = voice
        
    async def speech_to_text(self, audio_bytes : bytes) -> str:
        """Speech to Text"""
        
        try:
            audio_buffer = io.BytesIO(audio_bytes)
            audio_data, _ = sf.read(audio_buffer, dtype="float32")
                
            # transcribe
            result = self.record.transcribe(audio_data, language="vi")
            return result.get("text", "")
        
        except Exception as e:
            return f"[STT] error: {str(e)}"
               
    async def text_to_speech(self, text : str) -> bytes:
        """Text to Speech"""
        
        try:
            communicate = edge_tts.Communicate(text = text, voice = self.voice)
            mp3_stream = io.BytesIO()
            
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    mp3_stream.write(chunk["data"])
                    
            mp3_stream.seek(0)
            return mp3_stream.read()
        
        except Exception as e:
            return f"[TTS] error: {str(e)}"
        
    def clean_text_for_voice(self, text : str) -> str:
        text = unicodedata.normalize("NFC", text)
        
        # bỏ markdown, ký tự điều khiển, emoji, non-print
        text = re.sub(r"[\*_`#>\-\+=~^{}\[\]\(\)<>]", " ", text)
        text = re.sub(r"[^\w\s,.!?;:'\"À-ỹà-ỹ]", " ", text, flags=re.UNICODE)
        
        # bỏ url, mention, hashtag
        text = re.sub(r"https?://\S+|www\.\S+", " ", text)
        text = re.sub(r"[@#]\w+", " ", text)
        
        # 4. Bỏ xuống dòng, tab → khoảng trắng
        text = re.sub(r"[\r\n\t]+", " ", text)
        
        # 5. Gom dấu câu thừa (tránh “...” hay “!!”)
        text = re.sub(r"([.!?]){2,}", r"\1", text)
        
        # 6. Xóa khoảng trắng thừa
        text = re.sub(r"\s{2,}", " ", text).strip()
        
        # 7. Viết hoa chữ đầu (tùy chọn)
        if text:
            text = text[0].upper() + text[1:]
            
        return text
    
    async def voice_answer(self, answer : str) -> bytes:
        return await self.text_to_speech(text = answer)
    
    async def voice_cleanAnswer(self, answer : str) -> bytes:
        """Return Voice-bytes after clean Text-answer"""
        
        clean_answer = self.clean_text_for_voice(text = answer)
        return await self.text_to_speech(text = clean_answer)
    
### Initial
speech_converter = SpeechConverter(lang="vi-VN", stt_model="small")
