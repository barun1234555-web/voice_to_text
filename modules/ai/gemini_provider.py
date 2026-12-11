
import logging
import os
import time

import httpx

from google.genai import types, errors
from pydantic import ValidationError

from modules.api_utils import (
    get_gemini_client,
    get_model_name,
    call_with_retry,
    generate_content_with_retry,
    get_error_code,
    get_retry_after
)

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


logger = logging.getLogger(__name__)


class GeminiProvider(BaseAIProvider):

    @property
    def name(self) -> str:

        return "gemini"

    def is_configured(self) -> bool:

        return bool(
            os.getenv("GEMINI_API_KEY", "").strip()
        )

    def supports_task(
        self,
        task: AITask
    ) -> bool:

        return task in set(AITask)

    def get_capabilities(
        self,
        task: AITask
    ) -> set[AICapability]:

        return {
            AICapability.TEXT,
            AICapability.AUDIO,
            AICapability.IMAGE,
            AICapability.VIDEO,
            AICapability.STRUCTURED_OUTPUT
        }

    # -----------------------------------
    # Upload and process media
    # -----------------------------------

    def _upload_media(
        self,
        client,
        media,
        uploaded_files
    ):

        uploaded_file = client.files.upload(
            file=str(media.file_path),
            config=types.UploadFileConfig(
                mime_type=media.mime_type
            )
        )

        # Track immediately for cleanup.
        uploaded_files.append(
            uploaded_file.name
        )

        deadline = time.monotonic() + 300

        while True:

            state = getattr(
                uploaded_file.state,
                "name",
                uploaded_file.state
            )

            if state == "ACTIVE":

                return uploaded_file

            if state == "FAILED":

                raise AIProviderError(
                    message="Gemini media processing failed",
                    provider=self.name
                )

            if time.monotonic() >= deadline:

                raise ProviderUnavailableError(
                    message="Gemini media processing timed out",
                    provider=self.name
                )

            time.sleep(2)

            uploaded_file = call_with_retry(

                operation=lambda: client.files.get(
                    name=uploaded_file.name
                ),

                operation_name="Gemini media processing"
            )

    # -----------------------------------
    # Build request contents
    # -----------------------------------

    def _build_contents(
        self,
        client,
        request,
        uploaded_files
    ):

        contents = [
            request.prompt
        ]

        if request.text is not None:

            contents.append(
                request.text
            )

        for media in request.media:

            if media.start_seconds is not None:

                timestamp = (
                    f"Media source starts at "
                    f"{media.start_seconds} seconds."
                )

                if media.end_seconds is not None:

                    timestamp += (
                        f" Ends at "
                        f"{media.end_seconds} seconds."
                    )

                contents.append(timestamp)

            uploaded_file = self._upload_media(

                client,
                media,
                uploaded_files
            )

            contents.append(
                uploaded_file
            )

        return contents

    # -----------------------------------
    # Generation configuration
    # -----------------------------------

    def _build_config(
        self,
        request: AIRequest
    ):

        config = {

            "temperature": request.temperature
        }

        if request.max_output_tokens is not None:

            config["max_output_tokens"] = (
                request.max_output_tokens
            )

        if request.response_schema is not None:

            config["response_mime_type"] = (
                "application/json"
            )

            config["response_schema"] = (
                request.response_schema
            )

        return types.GenerateContentConfig(
            **config
        )

    # -----------------------------------
    # Extract token usage
    # -----------------------------------

    def _extract_usage(
        self,
        response
    ) -> TokenUsage:

        usage = getattr(
            response,
            "usage_metadata",
            None
        )

        if usage is None:

            return TokenUsage()

        return TokenUsage(

            input_tokens=getattr(
                usage,
                "prompt_token_count",
                None
            ),

            output_tokens=getattr(
                usage,
                "candidates_token_count",
                None
            ),

            total_tokens=getattr(
                usage,
                "total_token_count",
                None
            )
        )

    # -----------------------------------
    # Convert Gemini errors
    # -----------------------------------


    def _convert_error(
        self,
        error
    ):

        status_code = get_error_code(error)

        if status_code == 429:

            return RateLimitError(

                message="Gemini rate limit reached",

                provider=self.name,

                retry_after=get_retry_after(error)
            )

        if status_code in {401, 403}:

            return AuthenticationError(

                message=(
                    "Gemini authentication "
                    "or permission failed"
                ),

                provider=self.name
            )

        if status_code in {
            408, 500, 502, 503, 504
        }:

            return ProviderUnavailableError(

                message=(
                    f"Gemini unavailable: "
                    f"HTTP {status_code}"
                ),

                provider=self.name
            )

        if isinstance(
            error,
            (
                httpx.TransportError,
                TimeoutError,
                ConnectionError
            )
        ):

            return ProviderUnavailableError(

                message="Gemini network request failed",

                provider=self.name
            )

        return AIProviderError(

            message=(
                f"Gemini request failed: "
                f"HTTP {status_code}"
            ),

            provider=self.name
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
                message="GEMINI_API_KEY is not configured",
                provider=self.name
            )

        if not self.supports_request(request):

            raise UnsupportedTaskError(
                message=f"Unsupported Gemini request: {request.task}",
                provider=self.name
            )

        for media in request.media:

            if not media.file_path.is_file():

                raise FileNotFoundError(
                    media.file_path
                )

        client = get_gemini_client()

        model = get_model_name()

        uploaded_files = []

        start_time = time.monotonic()

        try:

            contents = self._build_contents(

                client,
                request,
                uploaded_files
            )

            config = self._build_config(
                request
            )

            response = generate_content_with_retry(

                client=client,

                model=model,

                contents=contents,

                config=config,

                operation_name=(
                    f"Gemini {request.task.value}"
                ),

                max_attempts=1
            )

            response_text = response.text or ""

            structured_data = None

            if request.response_schema is not None:

                try:

                    structured_data = (
                        request.response_schema
                        .model_validate_json(
                            response_text
                        )
                    )

                except ValidationError as error:

                    raise InvalidResponseError(
                        message="Gemini response failed schema validation",
                        provider=self.name
                    ) from error

            elif not response_text.strip():

                raise InvalidResponseError(
                    message="Gemini returned an empty response",
                    provider=self.name
                )

            return AIResponse(

                provider=self.name,

                model=model,

                task=request.task,

                text=response_text,

                structured_data=structured_data,

                usage=self._extract_usage(
                    response
                ),

                latency_seconds=(
                    time.monotonic() - start_time
                )
            )

        except AIProviderError:

            raise

        except (
            errors.APIError,
            httpx.HTTPStatusError,
            httpx.TransportError,
            TimeoutError,
            ConnectionError
        ) as error:

            raise self._convert_error(
                error
            ) from error

        finally:

            for file_name in uploaded_files:

                try:

                    client.files.delete(
                        name=file_name
                    )

                except Exception:

                    logger.warning(
                        "Could not delete uploaded Gemini file"
                    )
