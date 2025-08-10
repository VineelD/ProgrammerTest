import os
import queue
import sys
import threading
import time
from dataclasses import dataclass

import numpy as np
import sounddevice as sd
import soundfile as sf
import whisper
import pyttsx3
from dotenv import load_dotenv
from openai import OpenAI


@dataclass
class AudioConfig:
    samplerate: int = 16000
    channels: int = 1
    blocksize: int = 1024
    dtype: str = "float32"


class VoiceIO:
    def __init__(self, audio_config: AudioConfig) -> None:
        self.audio_config = audio_config
        self._audio_queue: queue.Queue[np.ndarray] = queue.Queue()
        self._recording = False

    def _audio_callback(self, indata, frames, time_info, status):
        if status:
            print(f"Audio callback status: {status}", file=sys.stderr)
        self._audio_queue.put(indata.copy())

    def record_until_silence(self, silence_seconds: float = 1.0, max_seconds: float = 15.0) -> np.ndarray:
        self._recording = True
        collected: list[np.ndarray] = []
        silence_threshold = 0.01
        silence_chunks_needed = int(silence_seconds * self.audio_config.samplerate / self.audio_config.blocksize)
        silent_chunks = 0

        with sd.InputStream(
            samplerate=self.audio_config.samplerate,
            channels=self.audio_config.channels,
            blocksize=self.audio_config.blocksize,
            dtype=self.audio_config.dtype,
            callback=self._audio_callback,
        ):
            start_time = time.time()
            while True:
                try:
                    data = self._audio_queue.get(timeout=0.5)
                    collected.append(data)

                    # VAD simple: RMS energy
                    rms = np.sqrt(np.mean(np.square(data)))
                    if rms < silence_threshold:
                        silent_chunks += 1
                    else:
                        silent_chunks = 0

                    if silent_chunks >= silence_chunks_needed and len(collected) > silence_chunks_needed:
                        break

                    if time.time() - start_time > max_seconds:
                        break
                except queue.Empty:
                    if time.time() - start_time > max_seconds:
                        break

        self._recording = False
        if not collected:
            return np.zeros((0, self.audio_config.channels), dtype=self.audio_config.dtype)
        audio = np.concatenate(collected, axis=0)
        return audio

    def save_wav(self, audio: np.ndarray, path: str) -> None:
        sf.write(path, audio, self.audio_config.samplerate)


class Transcriber:
    def __init__(self, model_name: str = "base") -> None:
        # Lazy-load model to improve startup time
        self.model_name = model_name
        self._model = None

    def _ensure_model(self):
        if self._model is None:
            self._model = whisper.load_model(self.model_name)

    def transcribe_file(self, path: str) -> str:
        self._ensure_model()
        result = self._model.transcribe(path)
        return result.get("text", "").strip()


class Chatbot:
    def __init__(self) -> None:
        load_dotenv()
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY not set. Create .env and set your key.")
        self.client = OpenAI(api_key=api_key)
        self.system_prompt = (
            "You are a concise, friendly voice assistant. Keep replies short and conversational."
        )

    def reply(self, user_text: str) -> str:
        user_text = user_text.strip()
        if not user_text:
            return "I didn't catch that. Could you repeat?"
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_text},
                ],
                temperature=0.6,
                max_tokens=200,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"There was an error getting a response: {e}"


class Speaker:
    def __init__(self) -> None:
        self.engine = pyttsx3.init()
        # Slightly faster, more natural pace
        rate = self.engine.getProperty('rate')
        self.engine.setProperty('rate', int(rate * 0.95))

    def say(self, text: str) -> None:
        self.engine.say(text)
        self.engine.runAndWait()


def main() -> None:
    print("Voice chat ready. Speak after the beep. Say 'stop' to exit.")

    audio_cfg = AudioConfig()
    voice = VoiceIO(audio_cfg)
    transcriber = Transcriber(model_name="base")
    bot = Chatbot()
    speaker = Speaker()

    while True:
        print("[beep] Listening...")
        audio = voice.record_until_silence(silence_seconds=1.0, max_seconds=15.0)
        if audio.size == 0:
            print("No audio captured. Trying again...")
            continue

        temp_wav = "temp_input.wav"
        voice.save_wav(audio, temp_wav)

        print("Transcribing...")
        text = transcriber.transcribe_file(temp_wav)
        print(f"You: {text}")

        if text.lower() in {"stop", "quit", "exit"}:
            print("Goodbye!")
            speaker.say("Goodbye!")
            break

        print("Thinking...")
        reply = bot.reply(text)
        print(f"Assistant: {reply}")

        print("Speaking...")
        speaker.say(reply)


if __name__ == "__main__":
    main()