"""AI provider routing for public-post analysis (Python stdlib only).

Default order when keys are present: Qwen (Singapore) -> DeepSeek -> Gemini.
Gemini remains the fallback and the only provider when no Chinese key is set
(or AI_PROVIDER=gemini). This module is only for analysing public posts;
personal / voice / GDPR-sensitive workloads must keep using Gemini directly.

Before any prompt is sent to a Chinese provider, e-mail addresses and phone
numbers are stripped. No API key is ever hard-coded: keys come from the
environment (GitHub Secrets / .env) via config.py.
"""

import json
import re
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from config import (
    AI_PROVIDER,
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_TIMEOUT_SECONDS,
    QWEN_API_KEY,
    QWEN_BASE_URL,
    QWEN_MODEL,
)
from gemini_client import GeminiAPIError, GeminiClient

RETRYABLE_STATUS_CODES = (429, 500, 502, 503, 504)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
# Candidate phone-like run: digits with common separators, optional leading +.
_PHONE_CANDIDATE_RE = re.compile(r"(?<![\w])\+?\d[\d\s().\-]{7,}\d(?![\w])")


def strip_pii(text: Any) -> str:
    """Remove e-mail addresses and phone numbers from a prompt.

    A digit run is treated as a phone number only when it contains 9-15
    digits, so dates (8 digits), prices and short ids are left alone.
    """
    cleaned = _EMAIL_RE.sub("[email removed]", str(text or ""))

    def _replace(match: "re.Match[str]") -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return "[phone removed]" if 9 <= len(digits) <= 15 else match.group(0)

    return _PHONE_CANDIDATE_RE.sub(_replace, cleaned)


class AIClientError(RuntimeError):
    """Raised when every configured AI provider failed (or none is set)."""


class ChineseAIError(AIClientError):
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class AIInteraction:
    """Small response wrapper compatible with GeminiInteraction fields used here."""

    def __init__(self, raw: Dict[str, Any], provider: str, output_text: Optional[str]):
        self.raw = raw
        self.provider = provider
        self.id = raw.get("id")
        self.status = "completed" if output_text else raw.get("status")
        self.model = raw.get("model")
        self.usage: Dict[str, Any] = raw.get("usage") or {}
        self._output_text = output_text

    @property
    def output_text(self) -> Optional[str]:
        return self._output_text

    def parse_json(self) -> Any:
        if not self._output_text:
            raise ValueError("AI response contains no text output.")
        cleaned = self._output_text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if len(lines) >= 2 and lines[-1].strip() == "```":
                cleaned = "\n".join(lines[1:-1]).strip()
        return json.loads(cleaned)


class OpenAICompatibleClient:
    """Qwen / DeepSeek via their OpenAI-compatible /chat/completions API."""

    def __init__(
        self,
        provider: str,
        api_key: str,
        base_url: str,
        model: str,
        timeout: int = GEMINI_TIMEOUT_SECONDS,
        max_retries: int = 1,
    ):
        self.provider = provider
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "").rstrip("/")
        self.default_model = (model or "").strip()
        self.timeout = timeout
        self.max_retries = max_retries

    def is_configured(self) -> bool:
        return bool(self.api_key and self.base_url and self.default_model)

    def create_structured_json(
        self,
        input_data: Any,
        schema: Dict[str, Any],
        model: Optional[str] = None,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = 0.4,
        **_ignored: Any,
    ) -> Tuple[Any, AIInteraction]:
        system = strip_pii(system_instruction or "You are a helpful assistant.")
        system += (
            "\nReturn only a JSON object (no markdown fences) matching this "
            f"JSON schema: {json.dumps(schema, ensure_ascii=False)}"
        )
        payload = {
            "model": model or self.default_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": strip_pii(input_data)},
            ],
            "temperature": 0.4 if temperature is None else temperature,
            "response_format": {"type": "json_object"},
        }
        interaction = self._chat(payload)
        try:
            return interaction.parse_json(), interaction
        except (ValueError, json.JSONDecodeError) as exc:
            raise ChineseAIError(f"{self.provider} returned invalid JSON: {exc}") from exc

    def health_check(self, model: Optional[str] = None) -> AIInteraction:
        return self._chat(
            {
                "model": model or self.default_model,
                "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
                "max_tokens": 16,
                "temperature": 0,
            }
        )

    def _chat(self, payload: Dict[str, Any]) -> AIInteraction:
        if not self.is_configured():
            raise ChineseAIError(f"{self.provider.upper()}_API_KEY is not configured.")
        url = f"{self.base_url}/chat/completions"
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        last_error: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                choices = raw.get("choices") or []
                message = (choices[0].get("message") or {}) if choices else {}
                text = message.get("content")
                if not isinstance(text, str) or not text.strip():
                    raise ChineseAIError(f"{self.provider} response contains no text output.")
                return AIInteraction(raw, self.provider, text)
            except urllib.error.HTTPError as exc:
                raw_err = exc.read().decode("utf-8", errors="replace")
                last_error = ChineseAIError(
                    f"{self.provider} API HTTP {exc.code}: {raw_err[:300]}", exc.code
                )
                if exc.code in RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                raise last_error from exc
            except urllib.error.URLError as exc:
                last_error = ChineseAIError(f"{self.provider} API network error: {exc.reason}")
                if attempt < self.max_retries:
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                raise last_error from exc
            except json.JSONDecodeError as exc:
                raise ChineseAIError(f"{self.provider} returned invalid JSON: {exc}") from exc
        raise last_error or ChineseAIError(f"{self.provider} API request failed.")


class AIClient:
    """Routes public-post analysis: Qwen -> DeepSeek -> Gemini (fallback).

    AI_PROVIDER env: auto (default) | chinese | qwen | deepseek | gemini.
    A named Chinese provider still falls back to Gemini on error; only
    AI_PROVIDER=gemini disables the Chinese providers entirely.
    """

    def __init__(
        self,
        gemini_client: Optional[Any] = None,
        qwen_client: Optional[Any] = None,
        deepseek_client: Optional[Any] = None,
        provider: Optional[str] = None,
        gemini_api_key: str = GEMINI_API_KEY,
        gemini_model: str = GEMINI_MODEL,
    ):
        self.gemini = gemini_client or GeminiClient(
            api_key=gemini_api_key, default_model=gemini_model
        )
        self.qwen = qwen_client or OpenAICompatibleClient(
            "qwen", QWEN_API_KEY, QWEN_BASE_URL, QWEN_MODEL
        )
        self.deepseek = deepseek_client or OpenAICompatibleClient(
            "deepseek", DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
        )
        self.provider_setting = (provider or AI_PROVIDER or "auto").strip().lower()
        self.last_provider: Optional[str] = None
        # Backwards-compatible attribute used by older callers.
        self.api_key = getattr(self.gemini, "api_key", "")

    def _chain(self) -> List[Tuple[str, Any]]:
        chinese = [("qwen", self.qwen), ("deepseek", self.deepseek)]
        if self.provider_setting == "gemini":
            ordered = [("gemini", self.gemini)]
        elif self.provider_setting == "qwen":
            ordered = [("qwen", self.qwen), ("gemini", self.gemini)]
        elif self.provider_setting == "deepseek":
            ordered = [("deepseek", self.deepseek), ("gemini", self.gemini)]
        else:  # auto / chinese / anything unknown -> Chinese first
            ordered = chinese + [("gemini", self.gemini)]
        return [(name, c) for name, c in ordered if c is not None and c.is_configured()]

    def is_configured(self) -> bool:
        return bool(self._chain())

    @property
    def provider_name(self) -> Optional[str]:
        chain = self._chain()
        return chain[0][0] if chain else None

    @property
    def default_model(self) -> Optional[str]:
        chain = self._chain()
        return getattr(chain[0][1], "default_model", None) if chain else None

    @property
    def api_version(self) -> str:
        return getattr(self.gemini, "api_version", "v1")

    def create_structured_json(self, input_data: Any, schema: Dict[str, Any], **kwargs: Any):
        chain = self._chain()
        if not chain:
            raise AIClientError(
                "No AI provider configured (set QWEN_API_KEY, DEEPSEEK_API_KEY or GEMINI_API_KEY)."
            )
        errors: List[str] = []
        for name, client in chain:
            try:
                result = client.create_structured_json(
                    input_data=input_data, schema=schema, **kwargs
                )
                self.last_provider = name
                if name != chain[0][0]:
                    print(f"[!] AI fallback: used {name} after {'; '.join(errors)}")
                return result
            except Exception as exc:  # provider error / bad JSON -> next provider
                errors.append(f"{name}: {exc}")
        raise AIClientError("All AI providers failed: " + "; ".join(errors))

    def health_check(self):
        chain = self._chain()
        if not chain:
            raise AIClientError(
                "No AI provider configured (set QWEN_API_KEY, DEEPSEEK_API_KEY or GEMINI_API_KEY)."
            )
        errors: List[str] = []
        for name, client in chain:
            try:
                result = client.health_check()
                self.last_provider = name
                return result
            except Exception as exc:
                errors.append(f"{name}: {exc}")
        raise AIClientError("All AI providers failed: " + "; ".join(errors))
