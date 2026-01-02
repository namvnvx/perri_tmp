import torch
import numpy as np
import collections
import os
import wave
import uuid

from concurrent.futures import ThreadPoolExecutor

#============================================== Singleton Init =======================================

print("⏳ Loading VAD Model...")
vad_model, _ = torch.hub.load(repo_or_dir="snakers4/silero-vad:v6.0", model="silero_vad", force_reload=False, trust_repo=True)

print("✅ VAD Model Loaded")
executor = ThreadPoolExecutor(max_workers=4)

def process_vad_chunk(model, audio_float32, sample_rate):
    window_size = 512
    if len(audio_float32) != 1024: return 0.0
    
    chunks = torch.split(audio_float32, window_size)
    probs = [model(chunk, sample_rate).item() for chunk in chunks if len(chunk) == window_size]
    
    return max(probs) if probs else 0.0

class VADBuffer:
    def __init__(self, sample_rate=16000, threshold=0.5, min_silence_duration_ms=1000, speech_pad_ms=500):
        self.sample_rate = sample_rate
        self.threshold = threshold
        self.min_silence_samples = min_silence_duration_ms * sample_rate / 1000
        self.speech_pad_samples = speech_pad_ms * sample_rate / 1000
        self.triggered = False
        self.temp_end = 0
        self.current_speech = []
        self.maxlen = int(self.speech_pad_samples / 512)
        self.ring_buffer = collections.deque(maxlen=self.maxlen)
        if not os.path.exists("recordings"): os.makedirs("recordings")

    def process(self, audio_chunk_bytes, speech_prob):
        """Return audio-bytes if speech is done, otherwise None"""
        
        if speech_prob >= self.threshold:
            self.triggered = True
            self.temp_end = 0
            
            if not self.current_speech and len(self.ring_buffer) > 0:
                for past_chunk in self.ring_buffer: 
                    self.current_speech.append(past_chunk)
                self.ring_buffer.clear()
                
            self.current_speech.append(audio_chunk_bytes)
            return None
        
        if self.triggered and speech_prob < self.threshold:
            samples_in_chunk = len(audio_chunk_bytes) // 2
            self.temp_end += samples_in_chunk
            self.current_speech.append(audio_chunk_bytes)
            
            if self.temp_end > self.min_silence_samples:
                self.triggered = False
                self.temp_end = 0
                final_audio = b''.join(self.current_speech)
                self.current_speech = []
                self.ring_buffer.clear()
                return final_audio
            return None
        
        if not self.triggered:
            self.ring_buffer.append(audio_chunk_bytes)
            return None

    def save_to_wav(self, audio_bytes, filename=None):
        if filename is None: 
            filename = f"turn_{uuid.uuid4().hex[:8]}.wav"
            
        filepath = os.path.join(os.getcwd(), "recordings", filename)
        
        with wave.open(filepath, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(audio_bytes)
        return filepath
        
