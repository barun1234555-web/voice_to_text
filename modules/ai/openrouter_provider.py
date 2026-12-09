
import os
import json
import time

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

from dotenv import load_dotenv
from pydantic import ValidationError

from modules.ai.base_provider import (
    AITask,
    AICapability,
    AIRequest,
    AIResponse,
    TokenUsage,
    BaseAIProvider,
    AIProviderError,
    RateLimitError,
    AuthenticationError,
    UnsupportedTaskError,
    ProviderUnavailableError,
    InvalidResponseError
)


load_dotenv()


OPENROUTER_URL = (
    "https://openrouter.ai/api/v1/chat/completions"
)


TEXT_TASKS = {
    AITask.TRANSLATION,
    AITask.KNOWLEDGE_EXTRACTION,
    AITask.KNOWLEDGE_CONSOLIDATION,
    AITask.NOTES_GENERATION
}


class OpenRouterProvider(BaseAIProvider):

    @property
    def name(self) -> str:

        return "openrouter"

    # -----------------------------------
    # Configuration
    # -----------------------------------

    def is_configured(self) -> bool:

        return bool(
            os.getenv(
                "OPENROUTER_API_KEY",
                ""
            ).strip()
        )

    def get_model(self) -> str:

        return os.getenv(
            "OPENROUTER_TEXT_MODEL",
            "openrouter/free"
        ).strip()

    # -----------------------------------
    # Free model enforcement
    # -----------------------------------

    def is_free_model(
        self,
        model: str
    ) -> bool:

        return (
            model == "openrouter/free"
            or model.endswith(":free")
        )

    # -----------------------------------
    # Task compatibility
    # -----------------------------------

    def supports_task(
        self,
        task: AITask
    ) -> bool:

        return (
            task in TEXT_TASKS
            and self.is_free_model(
                self.get_model()
            )
        )

    def get_capabilities(
        self,
        task: AITask
    ) -> set[AICapability]:

        if not self.supports_task(task):

            return set()

        return {
            AICapability.TEXT,
            AICapability.STRUCTURED_OUTPUT
        }

    def supports_request(
        self,
        request: AIRequest
    ) -> bool:

        return (
            super().supports_request(request)
            and not request.media
        )

    # -----------------------------------
    # HTTP request headers
    # -----------------------------------

    def _build_headers(self):

        return {

            "Authorization": (
                "Bearer "
                + os.getenv(
                    "OPENROUTER_API_KEY",
                    ""
                ).strip()
            ),

            "Content-Type": "application/json",

            "X-Title": "LectureAI"
        }

    # -----------------------------------
    # Request payload
    # -----------------------------------

    def _build_payload(
        self,
        request: AIRequest,
        model: str
    ):

        prompt = request.prompt

        if request.response_schema is not None:

            schema = (
                request.response_schema
                .model_json_schema()
            )

            prompt += (
                "\nReturn only a valid JSON object "
                "matching the following schema.\n"
                "Do not include Markdown code fences.\n"
                "Do not include explanations outside "
                "the JSON object.\n"
                + json.dumps(
                    schema,
                    ensure_ascii=False
                )
            )

        payload = {

            "model": model,

            "messages": [

                {
                    "role": "system",
                    "content": prompt
                },

                {
                    "role": "user",

                    "content": (
                        request.text
                        if request.text is not None
                        else "Complete the requested task."
                    )
                }
            ],

            "temperature": request.temperature,

            "stream": False
        }

        if request.max_output_tokens is not None:

            payload["max_tokens"] = (
                request.max_output_tokens
            )

        return payload

    # -----------------------------------
    # Retry-After header
    # -----------------------------------

    def _get_retry_after(
        self,
        response
    ):

        value = response.headers.get(
            "retry-after"
        )

        if not value:

            return None

        try:

            return max(
                0.0,
                float(value)
            )

        except ValueError:

            pass

        try:

            retry_time = (
                parsedate_to_datetime(value)
            )

            if retry_time.tzinfo is None:

                retry_time = retry_time.replace(
                    tzinfo=timezone.utc
                )

            return max(

                0.0,

                (
                    retry_time
                    - datetime.now(timezone.utc)
                ).total_seconds()
            )

        except (
            ValueError,
            TypeError,
            OverflowError
        ):

            return None

    # -----------------------------------
    # HTTP error conversion
    # -----------------------------------

    def _convert_http_error(
        self,
        response
    ):

        status = response.status_code

        if status == 429:

            return RateLimitError(

                message="OpenRouter rate limit reached",

                provider=self.name,

                retry_after=self._get_retry_after(
                    response
                )
            )

        if status in {401, 403}:

            return AuthenticationError(

                message=(
                    "OpenRouter authentication "
                    "or permission failed"
                ),

                provider=self.name
            )

        if status == 402:

            return AIProviderError(

                message=(
                    "OpenRouter payment or credit "
                    "requirement detected"
                ),

                provider=self.name,

                retryable=False
            )

        if status in {
            408, 500, 502, 503, 504
        }:

            return ProviderUnavailableError(

                message=(
                    f"OpenRouter unavailable: HTTP {status}"
                ),

                provider=self.name
            )

        return AIProviderError(

            message=(
                f"OpenRouter request failed: HTTP {status}"
            ),

            provider=self.name
        )

    # -----------------------------------
    # Response validation
    # -----------------------------------

    def _validate_response(
        self,
        request,
        response_text
    ):

        if not isinstance(
            response_text,
            str
        ) or not response_text.strip():

            raise InvalidResponseError(

                message="OpenRouter returned empty content",

                provider=self.name
            )

        if request.response_schema is None:

            return None

        try:

            return (
                request.response_schema
                .model_validate_json(
                    response_text
                )
            )

        except ValidationError as error:

            raise InvalidResponseError(

                message=(
                    "OpenRouter response failed "
                    "schema validation"
                ),

                provider=self.name

            ) from error

    # -----------------------------------
    # Parse API response
    # -----------------------------------

    def _parse_response(
        self,
        request,
        data,
        requested_model
    ):

        if not isinstance(data, dict):

            raise InvalidResponseError(
                message="Invalid OpenRouter response",
                provider=self.name
            )

        if data.get("error"):

            error = data["error"]

            code = (
                str(error.get("code", ""))
                if isinstance(error, dict)
                else ""
            )

            if code == "429":

                raise RateLimitError(
                    message="OpenRouter rate limit reached",
                    provider=self.name
                )

            if code in {
                "408", "500", "502", "503", "504"
            }:

                raise ProviderUnavailableError(
                    message="OpenRouter service unavailable",
                    provider=self.name
                )

            raise AIProviderError(

                message="OpenRouter returned an API error",

                provider=self.name
            )

        choices = data.get("choices")

        if (
            not isinstance(choices, list)
            or not choices
            or not isinstance(choices[0], dict)
        ):

            raise InvalidResponseError(

                message="OpenRouter returned no valid choices",

                provider=self.name
            )

        choice = choices[0]

        finish_reason = choice.get(
            "finish_reason"
        )

        if finish_reason in {
            "length",
            "error",
            "content_filter"
        }:

            raise InvalidResponseError(

                message=(
                    f"OpenRouter generation ended: "
                    f"{finish_reason}"
                ),

                provider=self.name
            )

        message = choice.get("message")

        if not isinstance(message, dict):

            raise InvalidResponseError(
                message="Missing OpenRouter message",
                provider=self.name
            )

        response_text = message.get(
            "content"
        )

        structured_data = self._validate_response(

            request,
            response_text
        )

        usage = data.get("usage") or {}

        if not isinstance(usage, dict):

            usage = {}

        return AIResponse(

            provider=self.name,

            model=(
                data.get("model")
                or requested_model
            ),

            task=request.task,

            text=response_text,

            structured_data=structured_data,

            usage=TokenUsage(

                input_tokens=usage.get(
                    "prompt_tokens"
                ),

                output_tokens=usage.get(
                    "completion_tokens"
                ),

                total_tokens=usage.get(
                    "total_tokens"
                )
            ),

            metadata={

                "requested_model": requested_model,

                "finish_reason": finish_reason,

                "generation_id": data.get("id")
            }
        )

    # -----------------------------------
    # Main generation method
    # -----------------------------------

    def generate(
        self,
        request: AIRequest
    ) -> AIResponse:

        if not self.is_configured():

            raise AuthenticationError(

                message=(
                    "OPENROUTER_API_KEY "
                    "is not configured"
                ),

                provider=self.name
            )

        model = self.get_model()

        if not self.is_free_model(model):

            raise UnsupportedTaskError(

                message=(
                    "Paid or unrecognized OpenRouter "
                    "model blocked"
                ),

                provider=self.name
            )

        if not self.supports_request(request):

            raise UnsupportedTaskError(

                message=(
                    f"Unsupported OpenRouter task: "
                    f"{request.task}"
                ),

                provider=self.name
            )

        start_time = time.monotonic()

        try:

            response = httpx.post(

                OPENROUTER_URL,

                headers=self._build_headers(),

                json=self._build_payload(
                    request,
                    model
                ),

                timeout=float(
                    os.getenv(
                        "OPENROUTER_TIMEOUT_SECONDS",
                        "180"
                    )
                ),

                follow_redirects=False
            )

            if not response.is_success:

                print("DEBUG HTTP STATUS:", response.status_code)
                print("DEBUG RESPONSE:", response.text)

                raise self._convert_http_error(
                    response
                )

            try:

                data = response.json()

            except ValueError as error:

                raise InvalidResponseError(

                    message=(
                        "OpenRouter returned invalid JSON"
                    ),

                    provider=self.name

                ) from error

            result = self._parse_response(

                request,

                data,

                model
            )

            result.latency_seconds = (
                time.monotonic() - start_time
            )

            return result

        except httpx.TransportError as error:

            raise ProviderUnavailableError(

                message=(
                    "OpenRouter network request failed"
                ),

                provider=self.name

            ) from error
