
from pydantic import BaseModel

from modules.ai.base_provider import (
    AITask,
    AIRequest
)

from modules.ai.openrouter_provider import (
    OpenRouterProvider
)


class TranslationResponse(BaseModel):

    translation: str


def main():

    provider = OpenRouterProvider()

    request = AIRequest(

        task=AITask.TRANSLATION,

        prompt=(
            "Translate the following Hinglish sentence "
            "into English. Preserve technical terms "
            "and the original meaning."
        ),

        text=(
            "Operating system ka main kaam "
            "resources ko manage karna hai."
        ),

        response_schema=TranslationResponse,

        max_output_tokens=512
    )

    response = provider.generate(
        request
    )

    print("\n--- OPENROUTER TEST ---")

    print("Provider:", response.provider)

    print("Model:", response.model)

    print(
        "Requested model:",
        response.metadata["requested_model"]
    )

    print(
        "Translation:",
        response.structured_data.translation
    )

    print(
        "Input tokens:",
        response.usage.input_tokens
    )

    print(
        "Output tokens:",
        response.usage.output_tokens
    )

    print(
        "Total tokens:",
        response.usage.total_tokens
    )

    print(
        "Latency:",
        round(response.latency_seconds, 2),
        "seconds"
    )

    print("\nOPENROUTER TEST PASSED")


if __name__ == "__main__":

    main()
