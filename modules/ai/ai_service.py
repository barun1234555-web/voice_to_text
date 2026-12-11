
import logging

from pydantic import BaseModel

from modules.ai.base_provider import (
    AITask,
    AIRequest,
    AIResponse,
    MediaInput,
    InvalidResponseError
)

from modules.ai.ai_router import get_ai_router


logger = logging.getLogger(__name__)


def generate_ai_response(
    task: AITask,
    prompt: str,
    text: str | None = None,
    media: list[MediaInput] | None = None,
    response_schema: type[BaseModel] | None = None,
    temperature: float = 0.0,
    max_output_tokens: int | None = None
) -> AIResponse:

    request = AIRequest(

        task=task,

        prompt=prompt,

        text=text,

        media=media if media is not None else [],

        response_schema=response_schema,

        temperature=temperature,

        max_output_tokens=max_output_tokens
    )

    router = get_ai_router()

    response = router.generate(request)

    logger.info(

        "Task=%s Provider=%s Model=%s Tokens=%s",

        task.value,

        response.provider,

        response.model,

        response.usage.total_tokens
    )

    return response


def generate_structured_response(
    task: AITask,
    prompt: str,
    response_schema: type[BaseModel],
    text: str | None = None,
    media: list[MediaInput] | None = None,
    temperature: float = 0.0,
    max_output_tokens: int | None = None
) -> BaseModel:

    response = generate_ai_response(

        task=task,

        prompt=prompt,

        text=text,

        media=media,

        response_schema=response_schema,

        temperature=temperature,

        max_output_tokens=max_output_tokens
    )

    if not isinstance(
        response.structured_data,
        response_schema
    ):

        raise InvalidResponseError(

            message="Structured response validation failed",

            provider=response.provider
        )

    return response.structured_data
