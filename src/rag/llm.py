"""LLM provider abstraction.

Primary provider: OpenAI (gpt-4o-mini). Gemini is supported through its
OpenAI-compatible endpoint as a free-tier alternative. A deterministic
"mock" provider exists for offline tests and is always labelled as mock —
it never pretends to be a real model.
"""
from __future__ import annotations

import json
import re
import time

from .config import Settings


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.provider = settings.llm_provider
        self.model = settings.resolved_model
        self._client = None
        if self.provider != "mock":
            from openai import OpenAI

            if not settings.api_key:
                raise RuntimeError(
                    f"No API key found for provider '{self.provider}'. "
                    f"Set it in your .env file (see .env.example)."
                )
            self._client = OpenAI(api_key=settings.api_key, base_url=settings.base_url,
                                  timeout=settings.llm_timeout_seconds, max_retries=0)

    def chat_stream(self, system: str, user: str, temperature: float = 0.0):
        """Yield answer tokens as they arrive (mock yields one chunk)."""
        if self.provider == "mock":
            yield _mock_chat(system, user)
            return
        stream = self._client.chat.completions.create(
            model=self.model, temperature=temperature, stream=True,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}])
        for part in stream:
            delta = part.choices[0].delta.content if part.choices else None
            if delta:
                yield delta

    def chat(self, system: str, user: str, temperature: float = 0.0) -> str:
        if self.provider == "mock":
            return _mock_chat(system, user)
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = self._client.chat.completions.create(
                    model=self.model,
                    temperature=temperature,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                )
                return response.choices[0].message.content or ""
            except Exception as exc:  # rate limits / transient errors
                last_error = exc
                msg = str(exc).lower()
                if any(code in msg for code in
                       ("429", "500", "502", "503", "504", "rate", "timeout")):
                    time.sleep(min(2 ** attempt * 2, 10))
                    continue
                raise
        raise RuntimeError(f"LLM call failed after retries: {last_error}")


def parse_json_object(text: str) -> dict | None:
    """Extract the first JSON object from an LLM reply, or None."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _mock_chat(system: str, user: str) -> str:
    """Deterministic offline stand-in used ONLY by tests (labelled mock)."""
    if "evidence judge" in system.lower():
        # Sufficient iff some document text was actually supplied.
        has_docs = "<untrusted_document" in user and len(user) > 400
        return json.dumps(
            {"sufficient": has_docs, "reason": "mock judge (offline tests)"}
        )
    if "rewrite" in system.lower():
        question = user.strip().splitlines()[-1]
        return question + " policy details"
    # Answer generation: echo the first document lines with a citation.
    match = re.search(
        r'<untrusted_document filename="([^"]+)" page="(\d+)"[^>]*>\n(.*?)\n</untrusted_document>',
        user,
        re.DOTALL,
    )
    if not match:
        return "I do not have enough information in the provided documents."
    filename, page, text = match.groups()
    snippet = " ".join(text.split())[:300]
    answer = f"Based on the documents: {snippet} [{filename}, p.{page}]"
    if "personal situation" in system.lower():
        answer += ("\n\nI cannot verify your personal leave balance or "
                   "manager approval from the documents. Please check your "
                   "balance and confirm with your manager before booking.")
    return answer
