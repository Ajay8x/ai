"""
AJAX AI - Anthropic (Claude) Provider (Jarvis-inspired)
Uses the Anthropic Messages API over HTTPS without requiring extra SDK dependencies.
"""

import requests
from typing import List, Dict, Any, Optional
from ai.llm.base import BaseLLMProvider, LLMResponse
from core.logger import error_logger


class AnthropicProvider(BaseLLMProvider):
    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-latest"):
        self.api_key = api_key
        self.model = model
        self.provider_name = "anthropic"

    def generate(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        stream: bool = False,
    ) -> LLMResponse:
        system_parts: List[str] = []
        chat_messages: List[Dict[str, str]] = []
        for m in messages:
            role = m.get("role", "user")
            content = str(m.get("content") or "")
            if role == "system":
                system_parts.append(content)
            else:
                chat_messages.append({"role": "assistant" if role == "assistant" else "user", "content": content})

        if not chat_messages:
            chat_messages = [{"role": "user", "content": "Hello"}]

        payload: Dict[str, Any] = {
            "model": self.model,
            "max_tokens": int(max_tokens or 2048),
            "temperature": float(temperature),
            "messages": chat_messages,
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        resp = requests.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload, timeout=45)
        if resp.status_code != 200:
            error_logger.error(f"Anthropic API Error: {resp.status_code} - {resp.text}")
            raise Exception(f"Anthropic API Error {resp.status_code}: {resp.text}")

        data = resp.json()
        blocks = data.get("content") or []
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        return LLMResponse(content=text, finish_reason=data.get("stop_reason", "stop"))

    def stream_generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ):
        resp = self.generate(messages=messages, temperature=temperature, max_tokens=max_tokens)
        if resp.content:
            yield resp.content
