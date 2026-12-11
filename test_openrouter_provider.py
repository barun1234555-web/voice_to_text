
import os
import unittest

from unittest.mock import patch

import httpx

from pydantic import BaseModel

from modules.ai.base_provider import (
    AITask,
    AIRequest,
    AuthenticationError,
    UnsupportedTaskError,
    InvalidResponseError,
    RateLimitError,
    ProviderUnavailableError,
    AIProviderError
)

from modules.ai.openrouter_provider import (
    OpenRouterProvider
)


MODULE = "modules.ai.openrouter_provider"


class ExampleResponse(BaseModel):

    answer: str


@patch.dict(
    os.environ,
    {
        "OPENROUTER_API_KEY": "mock-key",
        "OPENROUTER_TEXT_MODEL": "openrouter/free"
    }
)
class TestOpenRouterProvider(unittest.TestCase):

    def setUp(self):

        self.provider = OpenRouterProvider()

        self.request = AIRequest(

            task=AITask.KNOWLEDGE_EXTRACTION,

            prompt="Extract knowledge",

            text="Operating systems manage resources.",

            response_schema=ExampleResponse
        )

    def test_provider_name(self):

        self.assertEqual(
            self.provider.name,
            "openrouter"
        )

    def test_configuration(self):

        self.assertTrue(
            self.provider.is_configured()
        )

    def test_free_router(self):

        self.assertTrue(
            self.provider.is_free_model(
                "openrouter/free"
            )
        )

    def test_free_variant(self):

        self.assertTrue(
            self.provider.is_free_model(
                "example/model:free"
            )
        )

    @patch(MODULE + ".httpx.post")
    def test_paid_model_blocked(
        self,
        mock_post
    ):

        with patch.dict(
            os.environ,
            {
                "OPENROUTER_TEXT_MODEL":
                    "example/paid-model"
            }
        ):

            with self.assertRaises(
                UnsupportedTaskError
            ):

                self.provider.generate(
                    self.request
                )

        mock_post.assert_not_called()

    @patch(MODULE + ".httpx.post")
    def test_missing_api_key(
        self,
        mock_post
    ):

        with patch.dict(
            os.environ,
            {"OPENROUTER_API_KEY": ""}
        ):

            with self.assertRaises(
                AuthenticationError
            ):

                self.provider.generate(
                    self.request
                )

        mock_post.assert_not_called()

    def test_unsupported_transcription(self):

        self.assertFalse(
            self.provider.supports_task(
                AITask.TRANSCRIPTION
            )
        )

    def test_payload(self):

        payload = self.provider._build_payload(

            self.request,

            "openrouter/free"
        )

        # Verify the requested model
        self.assertEqual(
            payload["model"],
            "openrouter/free"
        )

        # Native JSON mode must not be forced
        self.assertNotIn(
            "response_format",
            payload
        )

        # Avoid strict provider parameter filtering
        self.assertNotIn(
            "provider",
            payload
        )

        # Verify streaming is disabled
        self.assertFalse(
            payload["stream"]
        )

        # Verify temperature
        self.assertEqual(
            payload["temperature"],
            self.request.temperature
        )

        # Verify message structure
        self.assertEqual(
            len(payload["messages"]),
            2
        )

        self.assertEqual(
            payload["messages"][0]["role"],
            "system"
        )

        self.assertEqual(
            payload["messages"][1]["role"],
            "user"
        )

        # Extract the system prompt
        system_prompt = (
            payload["messages"][0]["content"]
        )

        # Verify original task instructions
        self.assertIn(
            self.request.prompt,
            system_prompt
        )

        # Verify JSON generation instructions
        self.assertIn(
            "Return only a valid JSON object",
            system_prompt
        )

        self.assertIn(
            "Do not include Markdown code fences",
            system_prompt
        )

        # Verify that the response schema is included
        self.assertIn(
            '"answer"',
            system_prompt
        )

        # Verify original input text
        self.assertEqual(
            payload["messages"][1]["content"],
            self.request.text
        )

    @patch(MODULE + ".httpx.post")
    def test_structured_generation(
        self,
        mock_post
    ):

        mock_post.return_value = httpx.Response(

            200,

            json={

                "id": "mock-generation",

                "model": "example/model:free",

                "choices": [

                    {

                        "finish_reason": "stop",

                        "message": {

                            "content": (
                                '{"answer":"Test answer"}'
                            )
                        }
                    }
                ],

                "usage": {

                    "prompt_tokens": 100,

                    "completion_tokens": 50,

                    "total_tokens": 150
                }
            }
        )

        response = self.provider.generate(
            self.request
        )

        self.assertEqual(
            response.structured_data.answer,
            "Test answer"
        )

        self.assertEqual(
            response.usage.total_tokens,
            150
        )

        self.assertEqual(
            response.model,
            "example/model:free"
        )

        self.assertEqual(
            response.metadata["requested_model"],
            "openrouter/free"
        )

        mock_post.assert_called_once()

    @patch(MODULE + ".httpx.post")
    def test_invalid_response(
        self,
        mock_post
    ):

        mock_post.return_value = httpx.Response(

            200,

            json={

                "choices": [

                    {

                        "finish_reason": "stop",

                        "message": {

                            "content": "Invalid JSON"
                        }
                    }
                ]
            }
        )

        with self.assertRaises(
            InvalidResponseError
        ):

            self.provider.generate(
                self.request
            )

    @patch(MODULE + ".httpx.post")
    def test_rate_limit(
        self,
        mock_post
    ):

        mock_post.return_value = httpx.Response(

            429,

            headers={
                "retry-after": "30"
            }
        )

        with self.assertRaises(
            RateLimitError
        ) as context:

            self.provider.generate(
                self.request
            )

        self.assertEqual(
            context.exception.retry_after,
            30.0
        )

    @patch(MODULE + ".httpx.post")
    def test_provider_unavailable(
        self,
        mock_post
    ):

        mock_post.return_value = httpx.Response(
            503
        )

        with self.assertRaises(
            ProviderUnavailableError
        ):

            self.provider.generate(
                self.request
            )

    @patch(MODULE + ".httpx.post")
    def test_payment_required(
        self,
        mock_post
    ):

        mock_post.return_value = httpx.Response(
            402
        )

        with self.assertRaises(
            AIProviderError
        ) as context:

            self.provider.generate(
                self.request
            )

        self.assertFalse(
            context.exception.retryable
        )

    @patch(MODULE + ".httpx.post")
    def test_network_failure(
        self,
        mock_post
    ):

        mock_post.side_effect = (
            httpx.ConnectError(
                "Simulated network failure"
            )
        )

        with self.assertRaises(
            ProviderUnavailableError
        ):

            self.provider.generate(
                self.request
            )

    @patch(MODULE + ".httpx.post")
    def test_truncated_response(
        self,
        mock_post
    ):

        mock_post.return_value = httpx.Response(

            200,

            json={

                "choices": [

                    {

                        "finish_reason": "length",

                        "message": {

                            "content": '{"answer":'
                        }
                    }
                ]
            }
        )

        with self.assertRaises(
            InvalidResponseError
        ):

            self.provider.generate(
                self.request
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
