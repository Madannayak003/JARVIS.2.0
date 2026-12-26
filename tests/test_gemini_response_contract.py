import unittest
from types import SimpleNamespace

from ai.core.model_manager import ModelDefinition
from ai.core.router import AIRouter
from ai.core.schemas import AIRequest
from ai.providers.gemini import GeminiProvider


class FakeGeminiClient:
    def __init__(self, responses):
        self.responses = responses
        self.models = self

    def generate_content(self, *, model, contents, config):
        return SimpleNamespace(text=self.responses[model])


class FocusedModelManager:
    def candidates(self, capability):
        return [
            ModelDefinition("model-a", "gemini", [capability], priority=1),
            ModelDefinition("model-b", "gemini", [capability], priority=2),
        ]


class GeminiResponseContractTests(unittest.TestCase):
    def provider(self, text):
        provider = GeminiProvider(api_key="test-key", model="model-a")
        provider._client = FakeGeminiClient({"model-a": text})
        return provider

    def test_non_empty_response_remains_successful(self):
        response = self.provider("valid generated response").generate(
            AIRequest(prompt="test", model="model-a")
        )
        self.assertTrue(response.success)
        self.assertEqual(response.text, "valid generated response")

    def test_empty_response_is_unsuccessful(self):
        response = self.provider("").generate(
            AIRequest(prompt="test", model="model-a")
        )
        self.assertFalse(response.success)
        self.assertEqual(response.error, "Gemini returned an empty response.")
        self.assertEqual(response.provider, "gemini")
        self.assertEqual(response.model, "model-a")

    def test_whitespace_response_is_unsuccessful(self):
        response = self.provider("   \n\t").generate(
            AIRequest(prompt="test", model="model-a")
        )
        self.assertFalse(response.success)

    def test_genuine_provider_error_remains_an_error(self):
        provider = GeminiProvider(api_key="test-key", model="model-a")

        class FailingClient:
            models = None

            def __init__(self):
                self.models = self

            def generate_content(self, **kwargs):
                raise RuntimeError("service failure")

        provider._client = FailingClient()
        response = provider.generate(AIRequest(prompt="test", model="model-a"))
        self.assertFalse(response.success)
        self.assertEqual(response.error, "service failure")

    def test_empty_model_response_uses_existing_router_fallback(self):
        provider = GeminiProvider(api_key="test-key")
        provider._client = FakeGeminiClient(
            {"model-a": "", "model-b": "valid generated response"}
        )
        router = AIRouter(FocusedModelManager())
        router.register_provider(provider)

        response = router.generate(
            AIRequest(prompt="test", capability="conversation", provider="gemini")
        )

        self.assertTrue(response.success)
        self.assertEqual(response.model, "model-b")
        self.assertEqual(response.text, "valid generated response")


if __name__ == "__main__":
    unittest.main()
