"""
AJAX AI - Google Gemini LLM Provider
Enables high-speed reasoning via Google Gemini (Gemini 2.5, Gemini 2.0 Flash, Gemini 1.5 Flash)
using the native Google Generative Language REST API with x-goog-api-key authentication.
"""

import json
import requests
from typing import List, Dict, Any, Optional, Tuple
from ai.llm.base import BaseLLMProvider, LLMResponse
from core.logger import error_logger


class GeminiProvider(BaseLLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash-lite",
        use_openai_endpoint: bool = False,
    ):
        self.api_key = (api_key or "").strip()
        self.model = model or "gemini-2.5-flash-lite"
        self.use_openai_endpoint = use_openai_endpoint
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    @staticmethod
    def _build_native_payload(
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> Dict[str, Any]:
        """Convert OpenAI-style chat messages to Gemini native REST payload."""
        system_parts: List[str] = []
        contents: List[Dict[str, Any]] = []

        for msg in messages:
            role = (msg.get("role") or "user").lower()
            text = str(msg.get("content") or "")
            if not text.strip():
                continue
            if role == "system":
                system_parts.append(text)
            else:
                gemini_role = "model" if role == "assistant" else "user"
                contents.append({
                    "role": gemini_role,
                    "parts": [{"text": text}],
                })

        if not contents:
            contents.append({"role": "user", "parts": [{"text": "Hello"}]})

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_parts:
            payload["systemInstruction"] = {
                "parts": [{"text": "\n\n".join(system_parts)}]
            }
        return payload

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

    def generate(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        stream: bool = False,
    ) -> LLMResponse:
        url = f"{self.base_url}/models/{self.model}:generateContent"
        payload = self._build_native_payload(messages, temperature, max_tokens)

        try:
            resp = requests.post(url, headers=self._headers(), json=payload, timeout=35)
            if resp.status_code != 200:
                error_logger.error(f"Gemini API Error: {resp.status_code} - {resp.text}")
                raise Exception(f"Gemini API Error {resp.status_code}: {resp.text}")

            data = resp.json()
            candidates = data.get("candidates") or []
            content = ""
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                content = "".join(p.get("text", "") for p in parts if isinstance(p, dict))

            tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)
            return LLMResponse(
                content=content,
                tool_calls=[],
                model=self.model,
                provider="gemini",
                tokens_used=tokens,
                raw_response=data,
            )
        except Exception as e:
            error_logger.error(f"Error calling Gemini LLM: {str(e)}")
            raise

    def stream_generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ):
        """Yield real-time text chunks via Gemini native SSE streaming."""
        url = f"{self.base_url}/models/{self.model}:streamGenerateContent?alt=sse"
        payload = self._build_native_payload(messages, temperature, max_tokens)

        resp = requests.post(url, headers=self._headers(), json=payload, stream=True, timeout=35)
        if resp.status_code != 200:
            error_logger.error(f"Gemini Stream API Error: {resp.status_code} - {resp.text}")
            raise Exception(f"Gemini Stream API Error {resp.status_code}: {resp.text}")

        for line in resp.iter_lines():
            if not line:
                continue
            line_str = line.decode("utf-8", errors="ignore").strip()
            if not line_str.startswith("data: "):
                continue
            data_str = line_str[6:].strip()
            if not data_str or data_str == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
                candidates = chunk.get("candidates") or []
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    for part in parts:
                        text = part.get("text") if isinstance(part, dict) else None
                        if text:
                            yield text
            except Exception:
                continue
