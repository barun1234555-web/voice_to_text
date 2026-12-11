
import os
import unittest
import httpx


from types import SimpleNamespace
from unittest.mock import patch, MagicMock

from pydantic import BaseModel

from modules.ai.base_provider import (
    AITask,
    AICapability,
    AIRequest,
    AuthenticationError,
    InvalidResponseError,
    RateLimitError,
    ProviderUnavailableError
)

from modules.ai.gemini_provider import (
    GeminiProvider
)


MODULE = "modules.ai.gemini_provider"


class ExampleResponse(BaseModel):

    answer: str


class TestGeminiProvider(unittest.TestCase):

    def setUp(self):

        self.provider = GeminiProvider()

        self.request = AIRequest(

            task=AITask.KNOWLEDGE_EXTRACTION,

            prompt="Extract knowledge",

            text="Operating systems manage resources.",

            response_schema=ExampleResponse
        )

    def test_provider_name(self):

        self.assertEqual(
            self.provider.name,
            "gemini"
        )

    @patch.dict(
        os.environ,
        {"GEMINI_API_KEY": "mock-key"}
    )
    def test_configuration(self):

        self.assertTrue(
            self.provider.is_configured()
        )

    @patch.dict(
        os.environ,
        {"GEMINI_API_KEY": ""}
    )
    def test_missing_api_key(self):

        with self.assertRaises(
            AuthenticationError
        ):

            self.provider.generate(
                self.request
            )

    def test_supported_tasks(self):

        for task in AITask:

            self.assertTrue(
                self.provider.supports_task(task)
            )

    def test_capabilities(self):

        capabilities = (
            self.provider.get_capabilities(
                AITask.VISUAL_UNDERSTANDING
            )
        )

        self.assertIn(
            AICapability.IMAGE,
            capabilities
        )

        self.assertIn(
            AICapability.VIDEO,
            capabilities
        )

    def test_generation_config(self):

        config = self.provider._build_config(
            self.request
        )

        self.assertEqual(
            config.response_mime_type,
            "application/json"
        )

        self.assertEqual(
            config.temperature,
            0.0
        )

    @patch.dict(
        os.environ,
        {"GEMINI_API_KEY": "mock-key"}
    )
    @patch(
        MODULE + ".generate_content_with_retry"
    )
    @patch(
        MODULE + ".get_model_name",
        return_value="mock-gemini"
    )
    @patch(
        MODULE + ".get_gemini_client"
    )
    def test_structured_generation(
        self,
        mock_client,
        mock_model,
        mock_generate
    ):

        mock_generate.return_value = (
            SimpleNamespace(

                text='{"answer": "Test answer"}',

                usage_metadata=SimpleNamespace(

                    prompt_token_count=100,

                    candidates_token_count=50,

                    total_token_count=150
                )
            )
        )

        response = self.provider.generate(
            self.request
        )

        self.assertEqual(
            response.provider,
            "gemini"
        )

        self.assertEqual(
            response.model,
            "mock-gemini"
        )

        self.assertEqual(
            response.structured_data.answer,
            "Test answer"
        )

        self.assertEqual(
            response.usage.total_tokens,
            150
        )

        mock_generate.assert_called_once()

    @patch.dict(
        os.environ,
        {"GEMINI_API_KEY": "mock-key"}
    )
    @patch(
        MODULE + ".generate_content_with_retry"
    )
    @patch(
        MODULE + ".get_model_name",
        return_value="mock-gemini"
    )
    @patch(
        MODULE + ".get_gemini_client"
    )
    def test_invalid_response(
        self,
        mock_client,
        mock_model,
        mock_generate
    ):

        mock_generate.return_value = (
            SimpleNamespace(

                text="Invalid JSON",

                usage_metadata=None
            )
        )

        with self.assertRaises(
            InvalidResponseError
        ):

            self.provider.generate(
                self.request
            )

    def test_rate_limit_conversion(self):

        request = httpx.Request(
            "POST",
            "https://example.com"
        )

        response = httpx.Response(

            status_code=429,

            headers={
                "Retry-After": "30"
            },

            request=request
        )

        error = httpx.HTTPStatusError(

            message="Rate limit exceeded",

            request=request,

            response=response
        )

        converted = self.provider._convert_error(
            error
        )

        self.assertIsInstance(
            converted,
            RateLimitError
        )

        self.assertEqual(
            converted.retry_after,
            30.0
        )

        self.assertTrue(
            converted.retryable
        )

    def test_unavailable_conversion(self):

        request = httpx.Request(
            "POST",
            "https://example.com"
        )

        response = httpx.Response(

            status_code=503,

            request=request
        )

        error = httpx.HTTPStatusError(

            message="Service unavailable",

            request=request,

            response=response
        )

        converted = self.provider._convert_error(
            error
        )

        self.assertIsInstance(
            converted,
            ProviderUnavailableError
        )

        self.assertTrue(
            converted.retryable
        )

    def test_missing_usage(self):

        response = SimpleNamespace(
            usage_metadata=None
        )

        usage = self.provider._extract_usage(
            response
        )

        self.assertIsNone(
            usage.total_tokens
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
