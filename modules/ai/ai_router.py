
import os
import time
import math
import logging

from threading import Lock
from functools import lru_cache

from dotenv import load_dotenv

from modules.ai.base_provider import (
    AITask,
    AIRequest,
    AIResponse,
    BaseAIProvider,
    AIProviderError,
    RateLimitError,
    AuthenticationError,
    UnsupportedTaskError,
    ProviderUnavailableError,
    InvalidResponseError
)

from modules.ai.rate_limiter import (
    RateLimiter,
    get_rate_limiter
)


load_dotenv()

logger = logging.getLogger(__name__)


# -----------------------------------
# Provider priority
# -----------------------------------

TASK_PROVIDER_PRIORITY = {

    AITask.TRANSCRIPTION: (
        "gemini",
    ),

    AITask.TRANSLATION: (
        "openrouter",
        "gemini"
    ),

    AITask.KNOWLEDGE_EXTRACTION: (
        "openrouter",
        "gemini"
    ),

    AITask.KNOWLEDGE_CONSOLIDATION: (
        "openrouter",
        "gemini"
    ),

    AITask.NOTES_GENERATION: (
        "openrouter",
        "gemini"
    ),

    AITask.VISUAL_UNDERSTANDING: (
        "gemini",
    ),

    AITask.MULTIMODAL_UNDERSTANDING: (
        "gemini",
    )
}


# -----------------------------------
# Router exceptions
# -----------------------------------

class NoAvailableProviderError(AIProviderError):

    def __init__(
        self,
        message,
        failures=None,
        retry_after=None,
        retryable=False
    ):

        super().__init__(

            message=message,

            provider="router",

            retryable=retryable,

            retry_after=retry_after
        )

        self.failures = (
            failures if failures is not None else {}
        )


# -----------------------------------
# AI Router
# -----------------------------------

class AIRouter:

    def __init__(
        self,
        providers: list[BaseAIProvider],
        enable_fallback: bool = True,
        rate_limit_cooldown: float = 60.0,
        unavailable_cooldown: float = 30.0,
        rate_limiter: RateLimiter | None = None
    ):
        self.rate_limiter = rate_limiter
        self.providers = {
            provider.name: provider
            for provider in providers
        }

        if len(self.providers) != len(providers):

            raise ValueError(
                "Duplicate AI provider names"
            )

        for value in (
            rate_limit_cooldown,
            unavailable_cooldown
        ):

            if not math.isfinite(value) or value < 0:

                raise ValueError(
                    "Cooldown must be finite and non-negative"
                )

        self.enable_fallback = enable_fallback

        self.rate_limit_cooldown = (
            rate_limit_cooldown
        )

        self.unavailable_cooldown = (
            unavailable_cooldown
        )

        self._cooldowns = {}

        self._lock = Lock()

    # -----------------------------------
    # Provider ordering
    # -----------------------------------

    def get_candidate_providers(
        self,
        request: AIRequest
    ) -> list[BaseAIProvider]:

        priority = TASK_PROVIDER_PRIORITY.get(
            request.task,
            ()
        )

        candidates = []

        for provider_name in priority:

            provider = self.providers.get(
                provider_name
            )

            if provider is None:

                continue

            if not provider.supports_request(
                request
            ):

                continue

            candidates.append(provider)

        if not self.enable_fallback:

            return candidates[:1]

        return candidates

    # -----------------------------------
    # Cooldown management
    # -----------------------------------

    def get_remaining_cooldown(
        self,
        provider_name: str
    ) -> float:

        with self._lock:

            available_at = self._cooldowns.get(
                provider_name,
                0.0
            )

            return max(

                0.0,

                available_at - time.monotonic()
            )

    def is_provider_available(
        self,
        provider_name: str
    ) -> bool:

        return (
            self.get_remaining_cooldown(
                provider_name
            ) <= 0
        )

    def set_cooldown(
        self,
        provider_name: str,
        seconds: float
    ):

        if not math.isfinite(seconds) or seconds < 0:

            raise ValueError(
                "Invalid cooldown duration"
            )

        with self._lock:

            available_at = (
                time.monotonic() + seconds
            )

            existing = self._cooldowns.get(
                provider_name,
                0.0
            )

            self._cooldowns[provider_name] = max(

                existing,

                available_at
            )

    # -----------------------------------
    # Error handling
    # -----------------------------------

    def _handle_provider_error(
        self,
        provider_name,
        error
    ):

        if isinstance(error, RateLimitError):

            cooldown = self.rate_limit_cooldown

            if error.retry_after is not None:

                delay = error.retry_after

                if math.isfinite(delay) and delay >= 0:

                    cooldown = max(
                        cooldown,
                        delay
                    )

            self.set_cooldown(

                provider_name,

                cooldown
            )

        elif isinstance(
            error,
            ProviderUnavailableError
        ):

            self.set_cooldown(

                provider_name,

                self.unavailable_cooldown
            )

    # -----------------------------------
    # Unified response validation
    # -----------------------------------

    def _validate_response(
        self,
        request,
        response,
        provider_name
    ):

        if not isinstance(response, AIResponse):

            raise InvalidResponseError(

                message="Invalid AI response object",

                provider=provider_name
            )

        if response.provider != provider_name:

            raise InvalidResponseError(

                message="Response provider mismatch",

                provider=provider_name
            )

        if response.task != request.task:

            raise InvalidResponseError(

                message="Response task mismatch",

                provider=provider_name
            )

        if request.response_schema is not None:

            if not isinstance(

                response.structured_data,

                request.response_schema
            ):

                raise InvalidResponseError(

                    message="Structured response mismatch",

                    provider=provider_name
                )

        elif not response.text.strip():

            raise InvalidResponseError(

                message="Empty AI response",

                provider=provider_name
            )

    # -----------------------------------
    # Main routing method
    # -----------------------------------

    def generate(
        self,
        request: AIRequest
    ) -> AIResponse:

        candidates = self.get_candidate_providers(
            request
        )

        if not candidates:

            raise NoAvailableProviderError(

                message=(
                    f"No configured provider supports "
                    f"{request.task.value}"
                )
            )

        failures = {}

        attempted_providers = []

        retryable_failure = False

        for provider in candidates:

            provider_name = provider.name

            remaining = self.get_remaining_cooldown(
                provider_name
            )

            if remaining > 0:

                failures[provider_name] = (
                    f"Cooldown active: "
                    f"{remaining:.1f} seconds remaining"
                )

                retryable_failure = True

                continue



            logger.info(

                "Routing %s to %s",

                request.task.value,

                provider_name
            )

            try:

                if self.rate_limiter is not None:

                    self.rate_limiter.reserve(
                        provider_name
                    )
                attempted_providers.append(
                    provider_name
                )

                response = provider.generate(
                    request
                )

                self._validate_response(

                    request,

                    response,

                    provider_name
                )

                response.metadata[
                    "attempted_providers"
                ] = attempted_providers.copy()

                response.metadata[
                    "fallback_used"
                ] = (
                    provider_name != candidates[0].name
                )

                response.metadata[
                    "provider_failures"
                ] = failures.copy()

                return response

            except AIProviderError as error:

                self._handle_provider_error(

                    provider_name,

                    error
                )

                failures[provider_name] = (
                    type(error).__name__
                )

                retryable_failure = (
                    retryable_failure
                    or error.retryable
                )

                logger.warning(

                    "Provider %s failed for %s: %s",

                    provider_name,

                    request.task.value,

                    type(error).__name__
                )

        # -----------------------------------
        # All compatible providers failed
        # -----------------------------------

        remaining_cooldowns = []

        for provider in candidates:

            remaining = self.get_remaining_cooldown(
                provider.name
            )

            if remaining > 0:

                remaining_cooldowns.append(
                    remaining
                )

        retry_after = (

            min(remaining_cooldowns)

            if remaining_cooldowns

            else None
        )

        raise NoAvailableProviderError(

            message=(
                f"All compatible providers failed for "
                f"{request.task.value}"
            ),

            failures=failures,

            retry_after=retry_after,

            retryable=retryable_failure
        )

    # -----------------------------------
    # Provider status
    # -----------------------------------

    def get_provider_status(self):

        status = {}

        for name, provider in self.providers.items():

            remaining = self.get_remaining_cooldown(
                name
            )

            configured = provider.is_configured()

            status[name] = {

                "configured": configured,

                "available": (
                    configured and remaining <= 0
                ),

                "cooldown_seconds": round(
                    remaining,
                    2
                )
            }
            if self.rate_limiter is not None:

                status[name]["quota"] = (
                    self.rate_limiter.get_usage(name)
                )

        return status


# -----------------------------------
# Shared router instance
# -----------------------------------

@lru_cache(maxsize=1)
def get_ai_router() -> AIRouter:

    from modules.ai.gemini_provider import (
        GeminiProvider
    )

    from modules.ai.openrouter_provider import (
        OpenRouterProvider
    )

    return AIRouter(
        rate_limiter=get_rate_limiter(),
        providers=[

            GeminiProvider(),

            OpenRouterProvider()
        ],

        enable_fallback=(

            os.getenv(

                "ENABLE_PROVIDER_FALLBACK",

                "true"

            ).lower() == "true"
        ),

        rate_limit_cooldown=float(

            os.getenv(

                "AI_RATE_LIMIT_COOLDOWN_SECONDS",

                "60"
            )
        ),

        unavailable_cooldown=float(

            os.getenv(

                "AI_UNAVAILABLE_COOLDOWN_SECONDS",

                "30"
            )
        )
    )
