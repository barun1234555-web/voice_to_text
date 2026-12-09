
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel


# -----------------------------------
# AI tasks
# -----------------------------------

class AITask(str, Enum):

    TRANSCRIPTION = "transcription"

    TRANSLATION = "translation"

    KNOWLEDGE_EXTRACTION = "knowledge_extraction"

    KNOWLEDGE_CONSOLIDATION = "knowledge_consolidation"

    NOTES_GENERATION = "notes_generation"

    VISUAL_UNDERSTANDING = "visual_understanding"

    MULTIMODAL_UNDERSTANDING = "multimodal_understanding"


# -----------------------------------
# Provider capabilities
# -----------------------------------

class AICapability(str, Enum):

    TEXT = "text"

    AUDIO = "audio"

    IMAGE = "image"

    VIDEO = "video"

    STRUCTURED_OUTPUT = "structured_output"


# -----------------------------------
# Media input
# -----------------------------------

@dataclass(frozen=True)
class MediaInput:

    file_path: Path

    mime_type: str

    start_seconds: float | None = None

    end_seconds: float | None = None


# -----------------------------------
# AI request
# -----------------------------------

@dataclass
class AIRequest:

    task: AITask

    prompt: str

    text: str | None = None

    media: list[MediaInput] = field(
        default_factory=list
    )

    response_schema: type[BaseModel] | None = None

    temperature: float = 0.0

    max_output_tokens: int | None = None

    metadata: dict[str, Any] = field(
        default_factory=dict
    )


# -----------------------------------
# Token usage
# -----------------------------------

@dataclass
class TokenUsage:

    input_tokens: int | None = None

    output_tokens: int | None = None

    total_tokens: int | None = None


# -----------------------------------
# Unified AI response
# -----------------------------------

@dataclass
class AIResponse:

    provider: str

    model: str

    task: AITask

    text: str = ""

    structured_data: BaseModel | None = None

    usage: TokenUsage = field(
        default_factory=TokenUsage
    )

    latency_seconds: float | None = None

    metadata: dict[str, Any] = field(
        default_factory=dict
    )


# -----------------------------------
# Provider exceptions
# -----------------------------------

class AIProviderError(Exception):

    def __init__(
        self,
        message: str,
        provider: str,
        retryable: bool = False,
        retry_after: float | None = None
    ):

        super().__init__(message)

        self.provider = provider

        self.retryable = retryable

        self.retry_after = retry_after


class RateLimitError(AIProviderError):

    def __init__(
        self,
        message: str,
        provider: str,
        retry_after: float | None = None
    ):

        super().__init__(
            message=message,
            provider=provider,
            retryable=True,
            retry_after=retry_after
        )


class ProviderUnavailableError(AIProviderError):

    def __init__(
        self,
        message: str,
        provider: str
    ):

        super().__init__(
            message=message,
            provider=provider,
            retryable=True
        )


class AuthenticationError(AIProviderError):

    pass


class UnsupportedTaskError(AIProviderError):

    pass


class InvalidResponseError(AIProviderError):

    pass


# -----------------------------------
# Abstract AI provider
# -----------------------------------

class BaseAIProvider(ABC):

    @property
    @abstractmethod
    def name(self) -> str:

        pass

    @abstractmethod
    def is_configured(self) -> bool:

        pass

    @abstractmethod
    def get_capabilities(
        self,
        task: AITask
    ) -> set[AICapability]:

        pass

    @abstractmethod
    def supports_task(
        self,
        task: AITask
    ) -> bool:

        pass

    @abstractmethod
    def generate(
        self,
        request: AIRequest
    ) -> AIResponse:

        pass

    def supports_request(
        self,
        request: AIRequest
    ) -> bool:

        if not self.is_configured():

            return False

        if not self.supports_task(request.task):

            return False

        capabilities = self.get_capabilities(
            request.task
        )

        if request.response_schema is not None:

            if (
                AICapability.STRUCTURED_OUTPUT
                not in capabilities
            ):

                return False

        if request.text is not None:

            if AICapability.TEXT not in capabilities:

                return False

        for media in request.media:

            mime_type = media.mime_type.lower()

            if mime_type.startswith("audio/"):

                required = AICapability.AUDIO

            elif mime_type.startswith("image/"):

                required = AICapability.IMAGE

            elif mime_type.startswith("video/"):

                required = AICapability.VIDEO

            else:

                return False

            if required not in capabilities:

                return False

        return True
