import unittest
from unittest.mock import patch

from ai.core.preference import AIPreference
from ai.core.model_manager import ModelManager
from ai.core.router import AIRouter
from ai.core.schemas import AIRequest, AIResponse
from ai.providers.base import AIProvider


class FakeProvider(AIProvider):
    def __init__(self, provider, outcomes, available=True):
        self._name = provider
        self.outcomes = list(outcomes)
        self.available = available
        self.calls = 0
        self.models = []

    @property
    def name(self):
        return self._name

    def is_available(self):
        return self.available

    def generate(self, request):
        self.calls += 1
        self.models.append(request.model)
        success, text = self.outcomes.pop(0)
        return AIResponse(
            text=text if success else "",
            provider=self.name,
            model=request.model or "test-model",
            success=success,
            error=None if success else f"{self.name} failed",
        )

    def stream(self, request):
        raise NotImplementedError


def make_router(outcomes, selected=None):
    router = AIRouter()
    providers = {
        "gemini": FakeProvider("gemini", outcomes.get("gemini", [(False, "failed")])),
    }
    for provider in providers.values():
        router.register_provider(provider)
    request = AIRequest(prompt="test", capability="conversation", provider=selected)
    return router, providers, request


class AIProviderSelectionTests(unittest.TestCase):
    def test_gemini_capability_preferences_are_authoritative(self):
        manager = ModelManager()

        self.assertEqual(
            [model.name for model in manager.candidates("conversation")
             if model.provider == "gemini"][:5],
            [
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite",
            ],
        )
        self.assertEqual(
            [model.name for model in manager.candidates("fast")
             if model.provider == "gemini"][:2],
            ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
        )

        for capability in (
            "coding", "developer", "repair", "reasoning",
            "planning", "screen_vision",
        ):
            self.assertEqual(
                next(
                    model.name
                    for model in manager.candidates(capability)
                    if model.provider == "gemini"
                ),
                    "gemini-3.5-flash-lite",
            )

    def test_gemini_falls_through_models_in_preference_order(self):
        router = AIRouter()
        gemini = FakeProvider(
            "gemini",
            [(False, "3.5 lite unavailable"), (True, "3.1 lite ok")],
        )
        router.register_provider(gemini)

        response = router.generate(
            AIRequest(
                prompt="test",
                capability="conversation",
                provider="gemini",
            )
        )

        self.assertTrue(response.success)
        self.assertEqual(response.model, "gemini-3.1-flash-lite")
        self.assertEqual(
            gemini.models,
            [
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite",
            ],
        )
        self.assertEqual(len(gemini.models), len(set(gemini.models)))

    def test_auto_stops_after_gemini_models_are_exhausted(self):
        router, providers, request = make_router(
            {
                "gemini": [(False, "failed"), (False, "failed")],
                "grok": [(False, "failed")],
                "openai": [(False, "failed")],
            }
        )
        response = router.generate(request)
        self.assertFalse(response.success)
        self.assertEqual(providers["gemini"].calls, 2)

    def test_auto_stops_at_first_success(self):
        router, providers, request = make_router(
            {
                "gemini": [(True, "gemini ok")],
                "grok": [(True, "grok should not run")],
                "openai": [(True, "openai should not run")],
            }
        )
        response = router.generate(request)
        self.assertEqual(response.provider, "gemini")

    def test_manual_provider_does_not_fallback(self):
        router, providers, request = make_router(
            {
                "gemini": [(False, "failed"), (False, "failed")],
            },
            selected="gemini",
        )
        response = router.generate(request)
        self.assertFalse(response.success)
        self.assertEqual(providers["gemini"].calls, 2)

    def test_preference_modes_default_to_auto_and_persist(self):
        with patch("ai.core.preference.get_ai_provider_setting", return_value="AUTO"), \
             patch("ai.core.preference.set_ai_provider_setting") as save:
            preference = AIPreference()
            self.assertEqual(preference.mode, "auto")
            preference.set_provider("GROK")
            self.assertEqual(preference.mode, "gemini")
            save.assert_called_once_with("gemini")


if __name__ == "__main__":
    unittest.main()
