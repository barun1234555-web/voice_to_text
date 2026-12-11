
import os
import time
import random
import re

from functools import lru_cache
from collections.abc import Mapping

import httpx

from dotenv import load_dotenv

from google import genai
from google.genai import types, errors


load_dotenv()


# -----------------------------------
# Configuration
# -----------------------------------

MAX_ATTEMPTS = int(
    os.getenv("GEMINI_MAX_ATTEMPTS", "5")
)

INITIAL_DELAY = float(
    os.getenv("GEMINI_INITIAL_DELAY", "2")
)

MAX_DELAY = float(
    os.getenv("GEMINI_MAX_DELAY", "60")
)

TIMEOUT_SECONDS = float(
    os.getenv("GEMINI_TIMEOUT_SECONDS", "300")
)


RETRYABLE_STATUS_CODES = {
    408,
    429,
    500,
    502,
    503,
    504
}


# -----------------------------------
# Validate configuration
# -----------------------------------

def validate_configuration():

    if MAX_ATTEMPTS < 1:

        raise ValueError(
            "GEMINI_MAX_ATTEMPTS must be at least 1"
        )

    if INITIAL_DELAY <= 0:

        raise ValueError(
            "GEMINI_INITIAL_DELAY must be positive"
        )

    if MAX_DELAY < INITIAL_DELAY:

        raise ValueError(
            "GEMINI_MAX_DELAY must be greater than "
            "or equal to GEMINI_INITIAL_DELAY"
        )

    if TIMEOUT_SECONDS <= 0:

        raise ValueError(
            "GEMINI_TIMEOUT_SECONDS must be positive"
        )


validate_configuration()


# -----------------------------------
# Centralized Gemini client
# -----------------------------------

@lru_cache(maxsize=1)
def get_gemini_client():

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:

        raise ValueError(
            "GEMINI_API_KEY is missing from .env"
        )

    return genai.Client(

        api_key=api_key,

        http_options=types.HttpOptions(

            timeout=int(
                TIMEOUT_SECONDS * 1000
            ),

            retry_options=types.HttpRetryOptions(
                attempts=1
            )
        )
    )


def get_model_name():

    model_name = os.getenv("GEMINI_MODEL")

    if not model_name:

        raise ValueError(
            "GEMINI_MODEL is missing from .env"
        )

    return model_name


# -----------------------------------
# Extract API error status code
# -----------------------------------

def get_error_code(error):

    if isinstance(error, errors.APIError):

        try:

            return int(error.code)

        except (TypeError, ValueError):

            return None

    if isinstance(
        error,
        httpx.HTTPStatusError
    ):

        return error.response.status_code

    return None


# -----------------------------------
# Read structured error details
# -----------------------------------

def get_error_details(error):

    details = getattr(
        error,
        "details",
        None
    )

    if isinstance(details, Mapping):

        payload = details.get(
            "error",
            details
        )

        if isinstance(payload, Mapping):

            return payload.get("details", [])

    if isinstance(details, list):

        return details

    return []


# -----------------------------------
# Detect long-term quota exhaustion
# -----------------------------------

def is_daily_quota_error(error):

    if get_error_code(error) != 429:

        return False

    details = get_error_details(error)

    quota_information = str(details).lower()

    indicators = [

        "perday",

        "per_day",

        "per day",

        "daily quota",

        "daily limit",

        "requestsperday",

        "tokensperday"
    ]

    return any(

        indicator in quota_information

        for indicator in indicators
    )


# -----------------------------------
# Extract server-suggested retry delay
# -----------------------------------

def get_retry_after(error):

    delays = []

    response = getattr(
        error,
        "response",
        None
    )

    if response is not None:

        headers = getattr(
            response,
            "headers",
            {}
        )

        retry_after = headers.get(
            "Retry-After"
        )

        if retry_after is not None:

            try:

                delays.append(
                    max(0.0, float(retry_after))
                )

            except (TypeError, ValueError):

                pass

    for detail in get_error_details(error):

        if not isinstance(detail, Mapping):

            continue

        retry_delay = detail.get(
            "retryDelay"
        )

        if isinstance(retry_delay, str):

            match = re.fullmatch(

                r"(\d+(?:\.\d+)?)s",

                retry_delay
            )

            if match:

                delays.append(
                    float(match.group(1))
                )

    return max(delays) if delays else None


# -----------------------------------
# Decide whether to retry
# -----------------------------------

def is_retryable_error(error):

    if is_daily_quota_error(error):

        return False

    error_code = get_error_code(error)

    if error_code is not None:

        return (
            error_code
            in RETRYABLE_STATUS_CODES
        )

    return isinstance(

        error,

        (
            httpx.TimeoutException,
            httpx.NetworkError,
            httpx.RemoteProtocolError,
            TimeoutError,
            ConnectionError
        )
    )


# -----------------------------------
# Calculate exponential backoff
# -----------------------------------

def calculate_delay(attempt):

    delay = min(

        MAX_DELAY,

        INITIAL_DELAY * (2 ** (attempt - 1))
    )

    jitter = random.uniform(
        0,
        delay * 0.25
    )

    return min(
        MAX_DELAY,
        delay + jitter
    )


# -----------------------------------
# Reusable retry mechanism
# -----------------------------------

def call_with_retry(
    operation,
    operation_name="Gemini request",
    max_attempts=None
):

    if max_attempts is None:

        max_attempts = MAX_ATTEMPTS

    if max_attempts < 1:

        raise ValueError(
            "max_attempts must be at least 1"
        )

    for attempt in range(
        1,
        max_attempts + 1
    ):

        try:

            return operation()

        except Exception as error:

            error_code = get_error_code(
                error
            )

            print(

                f"[API ERROR] {operation_name} | "

                f"Attempt {attempt}/{max_attempts} | "

                f"Code: {error_code} | "

                f"Type: {type(error).__name__}"
            )

            # Do not repeatedly retry daily quota errors

            if is_daily_quota_error(error):

                print(

                    "[QUOTA] Daily quota appears "

                    "to be exhausted. Resume the "

                    "job when quota is available."
                )

                raise

            # Do not retry permanent errors

            if not is_retryable_error(error):

                print(
                    "[API] Non-retryable error."
                )

                raise

            # Stop after maximum attempts

            if attempt >= max_attempts:

                print(

                    "[API] Maximum retry attempts "

                    "reached."
                )

                raise

            delay = calculate_delay(
                attempt
            )

            server_delay = get_retry_after(
                error
            )

            if server_delay is not None:

                if server_delay > MAX_DELAY:

                    print(

                        "[API] Server requested a "

                        "delay beyond the configured "

                        "limit. Resume the job later."
                    )

                    raise

                delay = max(
                    delay,
                    server_delay
                )

            print(

                f"[RETRY] Waiting {delay:.2f} "

                f"seconds before retrying..."
            )

            time.sleep(delay)


# -----------------------------------
# Centralized content generation
# -----------------------------------

def generate_content_with_retry(
    client,
    model,
    contents,
    config=None,
    operation_name="Content generation",
    max_attempts=None
):

    return call_with_retry(

        operation=lambda: (

            client.models.generate_content(

                model=model,

                contents=contents,

                config=config
            )
        ),

        operation_name=operation_name,

        max_attempts=max_attempts
    )
