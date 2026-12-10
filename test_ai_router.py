
import unittest

from pydantic import BaseModel

from modules.ai.base_provider import (
    AITask,
    AICapability,
    AIRequest,
    AIResponse,
    BaseAIProvider,
    RateLimitError,
    ProviderUnavailableError,
    InvalidResponseError
)

from modules.ai.ai_router import (
    AIRouter,
    NoAvailableProviderError
)


class ExampleResponse(BaseModel):

    answer: str


# -----------------------------------
# Mock provider
# -----------------------------------

class MockProvider(BaseAIProvider):

    def __init__(
        self,
        provider_name,
        supported_tasks,
        configured=True
    ):

        self.provider_name = provider_name

        self.supported_tasks = supported_tasks

        self.configured = configured

        self.error = None

        self.invalid_response = False

        self.call_count = 0

    @property
    def name(self):

        return self.provider_name

    def is_configured(self):

        return self.configured

    def supports_task(self, task):

        return task in self.supported_tasks

    def get_capabilities(self, task):

        return {

            AICapability.TEXT,

            AICapability.AUDIO,

            AICapability.STRUCTURED_OUTPUT
        }

    def generate(self, request):

        self.call_count += 1

        if self.error is not None:

            raise self.error

        structured_data = None

        if (
            request.response_schema is not None
            and not self.invalid_response
        ):

            structured_data = ExampleResponse(
                answer="Mock answer"
            )

        return AIResponse(

            provider=self.name,

            model="mock-model",

            task=request.task,

            text="Mock answer",

            structured_data=structured_data
        )


# -----------------------------------
# Router tests
# -----------------------------------

class TestAIRouter(unittest.TestCase):

    def test_local_quota_fallback(self):

        import tempfile

        from pathlib import Path

        from modules.ai.rate_limiter import (
            RateLimiter,
            ProviderLimits
        )

        with tempfile.TemporaryDirectory() as directory:

            limiter = RateLimiter(

                Path(directory) / "usage.sqlite3",

                {

                    "gemini": ProviderLimits(5, 20),

                    "openrouter": ProviderLimits(1, 1)
                }
            )

            self.router.rate_limiter = limiter

            first = self.router.generate(
                self.request
            )

            second = self.router.generate(
                self.request
            )

            self.assertEqual(
                first.provider,
                "openrouter"
            )

            self.assertEqual(
                second.provider,
                "gemini"
            )

            self.assertEqual(
                self.openrouter.call_count,
                1
            )

            self.assertEqual(
                self.gemini.call_count,
                1
            )

    def setUp(self):

        self.gemini = MockProvider(

            provider_name="gemini",

            supported_tasks=set(AITask)
        )

        self.openrouter = MockProvider(

            provider_name="openrouter",

            supported_tasks={

                AITask.TRANSLATION,

                AITask.KNOWLEDGE_EXTRACTION,

                AITask.KNOWLEDGE_CONSOLIDATION,

                AITask.NOTES_GENERATION
            }
        )

        self.router = AIRouter(

            providers=[

                self.gemini,

                self.openrouter
            ]
        )

        self.request = AIRequest(

            task=AITask.TRANSLATION,

            prompt="Translate into English",

            text="Example text",

            response_schema=ExampleResponse
        )

    def test_primary_provider(self):

        response = self.router.generate(
            self.request
        )

        self.assertEqual(
            response.provider,
            "openrouter"
        )

        self.assertEqual(
            self.gemini.call_count,
            0
        )

    def test_transcription_routing(self):

        request = AIRequest(

            task=AITask.TRANSCRIPTION,

            prompt="Transcribe audio"
        )

        response = self.router.generate(
            request
        )

        self.assertEqual(
            response.provider,
            "gemini"
        )

    def test_rate_limit_fallback(self):

        self.openrouter.error = RateLimitError(

            message="Simulated rate limit",

            provider="openrouter",

            retry_after=120
        )

        response = self.router.generate(
            self.request
        )

        self.assertEqual(
            response.provider,
            "gemini"
        )

        self.assertTrue(
            response.metadata["fallback_used"]
        )

        self.assertFalse(

            self.router.is_provider_available(
                "openrouter"
            )
        )

    def test_cooldown_skips_provider(self):

        self.router.set_cooldown(

            "openrouter",

            60
        )

        response = self.router.generate(
            self.request
        )

        self.assertEqual(
            response.provider,
            "gemini"
        )

        self.assertEqual(
            self.openrouter.call_count,
            0
        )

    def test_unavailable_fallback(self):

        self.openrouter.error = (
            ProviderUnavailableError(

                message="Simulated outage",

                provider="openrouter"
            )
        )

        response = self.router.generate(
            self.request
        )

        self.assertEqual(
            response.provider,
            "gemini"
        )

    def test_invalid_response_fallback(self):

        self.openrouter.invalid_response = True

        response = self.router.generate(
            self.request
        )

        self.assertEqual(
            response.provider,
            "gemini"
        )

    def test_all_providers_fail(self):

        self.openrouter.error = RateLimitError(

            message="OpenRouter quota exhausted",

            provider="openrouter"
        )

        self.gemini.error = RateLimitError(

            message="Gemini quota exhausted",

            provider="gemini"
        )

        with self.assertRaises(

            NoAvailableProviderError

        ) as context:

            self.router.generate(
                self.request
            )

        self.assertTrue(
            context.exception.retryable
        )

        self.assertIsNotNone(
            context.exception.retry_after
        )

        self.assertEqual(
            len(context.exception.failures),
            2
        )

    def test_fallback_disabled(self):

        self.router.enable_fallback = False

        self.openrouter.error = RateLimitError(

            message="Simulated rate limit",

            provider="openrouter"
        )

        with self.assertRaises(
            NoAvailableProviderError
        ):

            self.router.generate(
                self.request
            )

        self.assertEqual(
            self.gemini.call_count,
            0
        )

    def test_unconfigured_provider(self):

        self.openrouter.configured = False

        response = self.router.generate(
            self.request
        )

        self.assertEqual(
            response.provider,
            "gemini"
        )

        self.assertEqual(
            self.openrouter.call_count,
            0
        )

    def test_no_configured_providers(self):

        self.openrouter.configured = False

        self.gemini.configured = False

        with self.assertRaises(
            NoAvailableProviderError
        ):

            self.router.generate(
                self.request
            )

    def test_provider_status(self):

        status = self.router.get_provider_status()

        self.assertTrue(
            status["gemini"]["available"]
        )

        self.assertTrue(
            status["openrouter"]["configured"]
        )

    def test_attempted_provider_metadata(self):

        self.openrouter.error = RateLimitError(

            message="Simulated rate limit",

            provider="openrouter"
        )

        response = self.router.generate(
            self.request
        )

        self.assertEqual(

            response.metadata["attempted_providers"],

            ["openrouter", "gemini"]
        )

    def test_longer_cooldown_preserved(self):

        self.router.set_cooldown(
            "openrouter",
            120
        )

        self.router.set_cooldown(
            "openrouter",
            10
        )

        self.assertGreater(

            self.router.get_remaining_cooldown(
                "openrouter"
            ),

            110
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
