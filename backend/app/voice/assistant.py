import os
import json
import queue
import threading
from pathlib import Path
from typing import Optional, Callable

from backend.app.core.logsys import logsys
from backend.app.core.config import config

logger = logsys.get_logger("kalimind.voice")


class VoiceAssistant:
    def __init__(self):
        self._listening = False
        self._speaking = False
        self._audio_queue = queue.Queue()
        self._thread = None
        self._wake_word = config.get("voice_wake_word", "kalimind")
        self._language = config.get("voice_language", "en-US")
        self._push_to_talk = config.get("voice_push_to_talk", True)
        self._on_command: Optional[Callable] = None

    def start_listening(self):
        if self._listening:
            return
        self._listening = True
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()
        logger.info("Voice assistant started listening")

    def stop_listening(self):
        self._listening = False
        if self._thread:
            self._thread.join(timeout=2)
        logger.info("Voice assistant stopped")

    def _listen_loop(self):
        try:
            import speech_recognition as sr
            recognizer = sr.Recognizer()
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                while self._listening:
                    try:
                        audio = recognizer.listen(source, timeout=1, phrase_time_limit=10)
                        text = recognizer.recognize_google(audio, language=self._language)
                        text = text.lower()

                        if self._wake_word in text and not self._push_to_talk:
                            command = text.replace(self._wake_word, "", 1).strip()
                            if command and self._on_command:
                                self._on_command(command)
                        elif self._push_to_talk:
                            if self._on_command:
                                self._on_command(text)
                    except sr.WaitTimeoutError:
                        continue
                    except sr.UnknownValueError:
                        continue
                    except Exception as e:
                        logger.error(f"Voice recognition error: {e}")
        except ImportError:
            logger.warning("speech_recognition not installed. Voice disabled.")
        except Exception as e:
            logger.error(f"Voice loop error: {e}")

    def speak(self, text: str):
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
        except ImportError:
            try:
                import subprocess
                subprocess.run(["espeak", text], capture_output=True, timeout=10)
            except:
                logger.warning("TTS not available")
        except Exception as e:
            logger.error(f"TTS error: {e}")

    def set_command_callback(self, callback: Callable):
        self._on_command = callback

    def is_listening(self) -> bool:
        return self._listening

    def is_speaking(self) -> bool:
        return self._speaking


voice = VoiceAssistant()
