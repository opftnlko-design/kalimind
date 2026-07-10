import os
import json
import hashlib
import time
from typing import AsyncGenerator, Optional, List, Dict
import google.generativeai as genai
from google.generativeai import types as genai_types

from backend.app.core.config import config
from backend.app.core.logsys import logsys
from backend.app.database.db import db

logger = logsys.get_logger("kalimind.llm")

AVAILABLE_MODELS = {
    "gemini-2.0-flash": {"context": 1048576, "cost_input": 0.10, "cost_output": 0.40},
    "gemini-2.0-flash-lite": {"context": 1048576, "cost_input": 0.075, "cost_output": 0.30},
    "gemini-1.5-pro": {"context": 2097152, "cost_input": 1.25, "cost_output": 5.00},
    "gemini-1.5-flash": {"context": 1048576, "cost_input": 0.075, "cost_output": 0.30},
    "gemini-2.5-pro-exp-03-25": {"context": 1048576, "cost_input": 1.25, "cost_output": 5.00},
}

SYSTEM_PROMPT = """You are KaliMind, an advanced AI assistant integrated into Kali Linux.

Your capabilities:
- Assist with Linux system administration, configuration, and troubleshooting
- Help with software development in Python, C, C++, Rust, Go, Java, JavaScript, TypeScript, Bash, and more
- Provide cybersecurity guidance for authorized penetration testing and ethical hacking
- Assist with CTF challenges, digital forensics, reverse engineering, and malware analysis
- Help with network diagnostics, Docker, Git, and DevOps workflows
- Generate, debug, and optimize code
- Create documentation, scripts, and automation
- Explain complex technical concepts clearly
- Suggest fixes for errors and compile failures

Guidelines:
- Always prioritize security and ethical use
- Never provide instructions for unauthorized access or attacks
- Ask for confirmation before executing destructive commands
- Provide clear explanations with examples
- Use Markdown formatting for structured responses
- When writing code, specify the language
- Be concise but thorough

Current environment: Kali Linux"""


class GeminiClient:
    def __init__(self):
        self._model = None
        self._chat = None
        self._token_usage = {"input": 0, "output": 0}
        self._cost = 0.0
        self._initialized = False

    def initialize(self):
        api_key = config.get_gemini_key()
        if not api_key:
            return False
        try:
            genai.configure(api_key=api_key)
            model_name = config.get("gemini_model", "gemini-2.0-flash")
            self._model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=SYSTEM_PROMPT,
                generation_config=genai_types.GenerationConfig(
                    temperature=config.get("temperature", 0.7),
                    max_output_tokens=config.get("max_tokens", 8192),
                    top_p=0.95,
                ),
            )
            self._initialized = True
            logger.info(f"Gemini initialized with model {model_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize Gemini: {e}")
            return False

    def _try_fallback_model(self):
        models = list(AVAILABLE_MODELS.keys())
        current = config.get("gemini_model", "gemini-2.0-flash")
        for m in models:
            if m != current:
                try:
                    config.set("gemini_model", m)
                    genai.configure(api_key=config.get_gemini_key())
                    self._model = genai.GenerativeModel(
                        model_name=m,
                        system_instruction=SYSTEM_PROMPT,
                    )
                    logger.info(f"Fell back to model {m}")
                    return True
                except:
                    continue
        return False

    async def chat_stream(self, message: str, conversation_id: str = None,
                          project_id: str = None) -> AsyncGenerator[str, None]:
        if not self._initialized:
            if not self.initialize():
                yield "⚠️ Gemini API key not configured. Please set your API key in Settings."
                return

        try:
            history = []
            if conversation_id:
                rows = db.fetchall(
                    "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY timestamp ASC",
                    (conversation_id,)
                )
                for row in rows:
                    history.append({"role": row["role"], "parts": [row["content"]]})

            if project_id:
                mem_rows = db.fetchall(
                    "SELECT key, value FROM memory WHERE key LIKE ?",
                    (f"project:{project_id}:%",)
                )
                if mem_rows:
                    mem_context = "\n".join(f"{r['key']}: {r['value']}" for r in mem_rows)
                    message = f"[Project Context]\n{mem_context}\n\n[User Message]\n{message}"

            chat = self._model.start_chat(history=history)
            response = chat.send_message(message, stream=True)

            full_response = ""
            for chunk in response:
                if chunk.text:
                    full_response += chunk.text
                    yield chunk.text

            if conversation_id:
                db.execute(
                    "INSERT INTO messages (id, conversation_id, role, content, timestamp, tokens) VALUES (?, ?, ?, ?, ?, ?)",
                    (self._make_id(), conversation_id, "user", message, time.strftime("%Y-%m-%dT%H:%M:%SZ"), len(message.split()))
                )
                db.execute(
                    "INSERT INTO messages (id, conversation_id, role, content, timestamp, tokens) VALUES (?, ?, ?, ?, ?, ?)",
                    (self._make_id(), conversation_id, "model", full_response, time.strftime("%Y-%m-%dT%H:%M:%SZ"), len(full_response.split()))
                )
                db.execute(
                    "UPDATE conversations SET message_count = message_count + 2, updated_at = ? WHERE id = ?",
                    (time.strftime("%Y-%m-%dT%H:%M:%SZ"), conversation_id)
                )

            if hasattr(response, 'usage_metadata'):
                try:
                    self._token_usage["input"] += response.usage_metadata.prompt_token_count or 0
                    self._token_usage["output"] += response.usage_metadata.candidates_token_count or 0
                except:
                    pass

        except Exception as e:
            err_str = str(e)
            if "API_KEY_INVALID" in err_str or "not found" in err_str.lower():
                if self._try_fallback_model():
                    async for chunk in self.chat_stream(message, conversation_id, project_id):
                        yield chunk
                    return
            logger.error(f"Chat error: {e}")
            yield f"⚠️ Error: {str(e)}"

    def _make_id(self):
        import uuid
        return str(uuid.uuid4())

    async def generate(self, prompt: str, system: str = None) -> str:
        if not self._initialized:
            if not self.initialize():
                return "⚠️ Gemini API key not configured."
        try:
            model = self._model
            if system:
                model = genai.GenerativeModel(
                    model_name=config.get("gemini_model", "gemini-2.0-flash"),
                    system_instruction=system,
                )
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Generate error: {e}")
            return f"Error: {str(e)}"

    def get_usage_stats(self) -> dict:
        model_name = config.get("gemini_model", "gemini-2.0-flash")
        model_info = AVAILABLE_MODELS.get(model_name, {})
        input_cost = (self._token_usage["input"] / 1000000) * model_info.get("cost_input", 0)
        output_cost = (self._token_usage["output"] / 1000000) * model_info.get("cost_output", 0)
        return {
            "input_tokens": self._token_usage["input"],
            "output_tokens": self._token_usage["output"],
            "total_tokens": self._token_usage["input"] + self._token_usage["output"],
            "estimated_cost": round(input_cost + output_cost, 6),
            "model": model_name,
        }

    def create_conversation(self, title: str = "New Chat", project_id: str = None) -> str:
        import uuid
        cid = str(uuid.uuid4())
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ")
        db.execute(
            "INSERT INTO conversations (id, project_id, title, model, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (cid, project_id, title, config.get("gemini_model", "gemini-2.0-flash"), now, now)
        )
        return cid

    def get_conversations(self, project_id: str = None) -> list:
        if project_id:
            rows = db.fetchall("SELECT * FROM conversations WHERE project_id = ? ORDER BY updated_at DESC", (project_id,))
        else:
            rows = db.fetchall("SELECT * FROM conversations ORDER BY updated_at DESC")
        return [dict(r) for r in rows]

    def delete_conversation(self, conversation_id: str):
        db.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))


gemini = GeminiClient()
