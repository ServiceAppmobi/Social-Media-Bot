"""Unit tests for ai_client provider routing (HTTP mocked, no network/keys)."""
import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from ai_client import AIClient, AIClientError, OpenAICompatibleClient, strip_pii

SCHEMA = {"type": "object", "properties": {"intent": {"type": "string"}}, "required": ["intent"]}


class FakeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")
    def read(self):
        return self._body
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False


def chat_payload(text='{"intent": "SERVICE_SEEKER", "draft_reply": "Ola!"}', model="qwen-flash"):
    return {"id": "x", "model": model, "choices": [{"message": {"content": text}}],
            "usage": {"total_tokens": 12}}


class FakeGemini:
    api_key = "gemini-test"
    api_version = "v1"
    default_model = "gemini-3.5-flash-lite"
    def __init__(self, configured=True):
        self._configured = configured
        self.calls = 0
    def is_configured(self):
        return self._configured
    def create_structured_json(self, input_data, schema, **kwargs):
        self.calls += 1
        return {"intent": "WORK_SEEKER", "draft_reply": "gemini"}, object()
    def health_check(self):
        self.calls += 1
        return object()


def qwen(key="qwen-test"):
    return OpenAICompatibleClient("qwen", key, "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "qwen-flash", max_retries=0)

def deepseek(key="deepseek-test"):
    return OpenAICompatibleClient("deepseek", key, "https://api.deepseek.com", "deepseek-chat", max_retries=0)


class StripPiiTest(unittest.TestCase):
    def test_strips_email_and_phones_keeps_dates_and_prices(self):
        text = "Mail joao.silva@example.com, tel +55 11 98765-4321 ou (11) 3456-7890, em 2026-12-16, R$ 1.000"
        out = strip_pii(text)
        self.assertNotIn("joao.silva@example.com", out)
        self.assertNotIn("98765", out)
        self.assertNotIn("3456-7890", out)
        self.assertIn("2026-12-16", out)
        self.assertIn("R$ 1.000", out)


class RoutingTest(unittest.TestCase):
    def test_qwen_first_and_pii_stripped_from_prompt(self):
        captured = {}
        def fake_urlopen(req, timeout=None):
            captured["url"] = req.full_url
            captured["auth"] = req.headers.get("Authorization")
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return FakeResponse(chat_payload())
        client = AIClient(gemini_client=FakeGemini(), qwen_client=qwen(), deepseek_client=deepseek())
        with patch("ai_client.urllib.request.urlopen", side_effect=fake_urlopen):
            parsed, _ = client.create_structured_json(
                input_data="Preciso de encanador, joao@example.com, +55 11 98765-4321",
                schema=SCHEMA, system_instruction="Classify. Contact admin@example.com")
        self.assertEqual(parsed["intent"], "SERVICE_SEEKER")
        self.assertEqual(client.last_provider, "qwen")
        self.assertEqual(captured["url"], "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions")
        self.assertEqual(captured["auth"], "Bearer qwen-test")
        self.assertEqual(captured["body"]["model"], "qwen-flash")
        sent = json.dumps(captured["body"])
        self.assertNotIn("joao@example.com", sent)
        self.assertNotIn("98765", sent)
        self.assertNotIn("admin@example.com", sent)

    def test_deepseek_when_no_qwen_key(self):
        urls = []
        def fake_urlopen(req, timeout=None):
            urls.append(req.full_url)
            return FakeResponse(chat_payload(model="deepseek-chat"))
        client = AIClient(gemini_client=FakeGemini(), qwen_client=qwen(""), deepseek_client=deepseek())
        with patch("ai_client.urllib.request.urlopen", side_effect=fake_urlopen):
            client.create_structured_json(input_data="x", schema=SCHEMA)
        self.assertEqual(client.last_provider, "deepseek")
        self.assertEqual(urls, ["https://api.deepseek.com/chat/completions"])

    def test_fallback_to_gemini_on_chinese_error(self):
        def fake_urlopen(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 500, "err", {}, io.BytesIO(b"boom"))
        gemini = FakeGemini()
        client = AIClient(gemini_client=gemini, qwen_client=qwen(), deepseek_client=deepseek(""))
        with patch("ai_client.urllib.request.urlopen", side_effect=fake_urlopen):
            parsed, _ = client.create_structured_json(input_data="x", schema=SCHEMA)
        self.assertEqual(parsed["intent"], "WORK_SEEKER")
        self.assertEqual(client.last_provider, "gemini")
        self.assertEqual(gemini.calls, 1)

    def test_no_chinese_key_uses_gemini(self):
        gemini = FakeGemini()
        client = AIClient(gemini_client=gemini, qwen_client=qwen(""), deepseek_client=deepseek(""))
        parsed, _ = client.create_structured_json(input_data="x", schema=SCHEMA)
        self.assertEqual(client.last_provider, "gemini")

    def test_ai_provider_gemini_skips_chinese(self):
        gemini = FakeGemini()
        client = AIClient(gemini_client=gemini, qwen_client=qwen(), deepseek_client=deepseek(), provider="gemini")
        self.assertEqual(client.provider_name, "gemini")
        client.create_structured_json(input_data="x", schema=SCHEMA)
        self.assertEqual(client.last_provider, "gemini")

    def test_nothing_configured_raises(self):
        client = AIClient(gemini_client=FakeGemini(False), qwen_client=qwen(""), deepseek_client=deepseek(""))
        self.assertFalse(client.is_configured())
        with self.assertRaises(AIClientError):
            client.create_structured_json(input_data="x", schema=SCHEMA)


if __name__ == "__main__":
    unittest.main()
