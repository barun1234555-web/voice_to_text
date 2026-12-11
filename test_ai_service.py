
import unittest

from unittest.mock import patch

from pydantic import BaseModel

from modules.ai.base_provider import (
    AITask,
    AIResponse,
    TokenUsage,
    InvalidResponseError
)

from modules.ai.ai_service import (
    generate_ai_response,
    generate_structured_response
)


MODULE = "modules.ai.ai_service"


class ExampleResponse(BaseModel):

    answer: str


class TestAIService(unittest.TestCase):

    @patch(MODULE + ".get_ai_router")
    def test_text_generation(self, mock_router):

        mock_router.return_value.generate.return_value = (
            AIResponse(

                provider="openrouter",

                model="mock-model",

                task=AITask.TRANSLATION,

                text="Translated text",

                usage=TokenUsage(
                    total_tokens=100
                )
            )
        )

        response = generate_ai_response(

            task=AITask.TRANSLATION,

            prompt="Translate",

            text="Example"
        )

        self.assertEqual(
            response.text,
            "Translated text"
        )

        self.assertEqual(
            response.provider,
            "openrouter"
        )

    @patch(MODULE + ".get_ai_router")
    def test_structured_generation(self, mock_router):

        mock_router.return_value.generate.return_value = (
            AIResponse(

                provider="openrouter",

                model="mock-model",

                task=AITask.KNOWLEDGE_EXTRACTION,

                structured_data=ExampleResponse(
                    answer="Test answer"
                )
            )
        )

        result = generate_structured_response(

            task=AITask.KNOWLEDGE_EXTRACTION,

            prompt="Extract knowledge",

            response_schema=ExampleResponse
        )

        self.assertEqual(
            result.answer,
            "Test answer"
        )

    @patch(MODULE + ".get_ai_router")
    def test_request_forwarding(self, mock_router):

        mock_router.return_value.generate.return_value = (
            AIResponse(

                provider="gemini",

                model="mock-model",

                task=AITask.TRANSLATION,

                text="Translated"
            )
        )

        generate_ai_response(

            task=AITask.TRANSLATION,

            prompt="Translate",

            text="Example text",

            temperature=0.2,

            max_output_tokens=500
        )

        request = (
            mock_router.return_value.generate
            .call_args.args[0]
        )

        self.assertEqual(
            request.task,
            AITask.TRANSLATION
        )

        self.assertEqual(
            request.text,
            "Example text"
        )

        self.assertEqual(
            request.temperature,
            0.2
        )

        self.assertEqual(
            request.max_output_tokens,
            500
        )

    @patch(MODULE + ".get_ai_router")
    def test_invalid_structured_response(
        self,
        mock_router
    ):

        mock_router.return_value.generate.return_value = (
            AIResponse(

                provider="openrouter",

                model="mock-model",

                task=AITask.KNOWLEDGE_EXTRACTION,

                text="Invalid response",

                structured_data=None
            )
        )

        with self.assertRaises(
            InvalidResponseError
        ):

            generate_structured_response(

                task=AITask.KNOWLEDGE_EXTRACTION,

                prompt="Extract knowledge",

                response_schema=ExampleResponse
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
