
import unittest

from pathlib import Path

from pydantic import BaseModel

from modules.ai.base_provider import (
    AITask,
    AICapability,
    AIRequest,
    AIResponse,
    MediaInput,
    TokenUsage,
    BaseAIProvider,
    RateLimitError
)


class ExampleResponse(BaseModel):

    answer: str


# -----------------------------------
# Mock provider
# -----------------------------------

class MockProvider(BaseAIProvider):

    @property
    def name(self):

        return "mock"

    def is_configured(self):

        return True

    def get_capabilities(self, task):

        return {
            AICapability.TEXT,
            AICapability.STRUCTURED_OUTPUT
        }

    def supports_task(self, task):

        return task in {
            AITask.TRANSLATION,
            AITask.KNOWLEDGE_EXTRACTION
        }

    def generate(self, request):

        return AIResponse(

            provider=self.name,

            model="mock-model",

            task=request.task,

            text="Test response",

            usage=TokenUsage(
                input_tokens=100,
                output_tokens=50,
                total_tokens=150
            )
        )


# -----------------------------------
# Tests
# -----------------------------------

class TestBaseProvider(unittest.TestCase):

    def setUp(self):

        self.provider = MockProvider()

    def test_provider_name(self):

        self.assertEqual(
            self.provider.name,
            "mock"
        )

    def test_configuration(self):

        self.assertTrue(
            self.provider.is_configured()
        )

    def test_supported_task(self):

        self.assertTrue(
            self.provider.supports_task(
                AITask.TRANSLATION
            )
        )

    def test_unsupported_task(self):

        self.assertFalse(
            self.provider.supports_task(
                AITask.TRANSCRIPTION
            )
        )

    def test_text_request(self):

        request = AIRequest(

            task=AITask.TRANSLATION,

            prompt="Translate into English",

            text="Namaste"
        )

        self.assertTrue(
            self.provider.supports_request(
                request
            )
        )

    def test_structured_request(self):

        request = AIRequest(

            task=AITask.KNOWLEDGE_EXTRACTION,

            prompt="Extract knowledge",

            text="Operating systems manage resources.",

            response_schema=ExampleResponse
        )

        self.assertTrue(
            self.provider.supports_request(
                request
            )
        )

    def test_unsupported_media(self):

        request = AIRequest(

            task=AITask.KNOWLEDGE_EXTRACTION,

            prompt="Analyze the image",

            media=[
                MediaInput(
                    file_path=Path("example.jpg"),
                    mime_type="image/jpeg"
                )
            ]
        )

        self.assertFalse(
            self.provider.supports_request(
                request
            )
        )

    def test_response_generation(self):

        request = AIRequest(

            task=AITask.TRANSLATION,

            prompt="Translate",

            text="Example"
        )

        response = self.provider.generate(
            request
        )

        self.assertEqual(
            response.provider,
            "mock"
        )

        self.assertEqual(
            response.usage.total_tokens,
            150
        )

    def test_rate_limit_error(self):

        error = RateLimitError(

            message="Rate limit exceeded",

            provider="mock",

            retry_after=30
        )

        self.assertTrue(error.retryable)

        self.assertEqual(
            error.retry_after,
            30
        )

    def test_independent_request_defaults(self):

        request_one = AIRequest(
            task=AITask.TRANSLATION,
            prompt="First request"
        )

        request_two = AIRequest(
            task=AITask.TRANSLATION,
            prompt="Second request"
        )

        request_one.metadata["test"] = True

        self.assertNotIn(
            "test",
            request_two.metadata
        )

    def test_abstract_provider(self):

        with self.assertRaises(TypeError):

            BaseAIProvider()


if __name__ == "__main__":

    unittest.main(verbosity=2)
