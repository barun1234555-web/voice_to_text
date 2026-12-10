
import os
import time
import sqlite3

from pathlib import Path
from dataclasses import dataclass
from functools import lru_cache
from contextlib import contextmanager

from dotenv import load_dotenv

from modules.ai.base_provider import RateLimitError


load_dotenv()


# -----------------------------------
# Provider limits
# -----------------------------------

@dataclass(frozen=True)
class ProviderLimits:

    requests_per_minute: int

    requests_per_day: int

    def __post_init__(self):

        if self.requests_per_minute <= 0:

            raise ValueError(
                "Minute limit must be positive"
            )

        if self.requests_per_day <= 0:

            raise ValueError(
                "Daily limit must be positive"
            )


# -----------------------------------
# Rate limiter
# -----------------------------------

class RateLimiter:

    def __init__(
        self,
        database_path,
        limits: dict[str, ProviderLimits]
    ):

        self.database_path = Path(
            database_path
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.limits = dict(limits)

        self._initialize_database()

    # -----------------------------------
    # Database connection
    # -----------------------------------

    @contextmanager
    def _connect(self):

        connection = sqlite3.connect(

            str(self.database_path),

            timeout=30
        )

        try:

            yield connection

        finally:

            connection.close()

    # -----------------------------------
    # Initialize database
    # -----------------------------------

    def _initialize_database(self):

        with self._connect() as connection:

            connection.execute(
                "PRAGMA journal_mode=WAL"
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS api_requests (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    provider TEXT NOT NULL,

                    requested_at REAL NOT NULL
                )
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_provider_timestamp

                ON api_requests (
                    provider,
                    requested_at
                )
                """
            )

            connection.commit()

    # -----------------------------------
    # Read request window
    # -----------------------------------

    def _get_window_usage(
        self,
        connection,
        provider,
        cutoff
    ):

        result = connection.execute(
            """
            SELECT COUNT(*), MIN(requested_at)

            FROM api_requests

            WHERE provider = ?

            AND requested_at > ?
            """,

            (
                provider,
                cutoff
            )
        ).fetchone()

        return result[0], result[1]

    # -----------------------------------
    # Reserve a request slot
    # -----------------------------------

    def reserve(
        self,
        provider: str
    ):

        if provider not in self.limits:

            raise ValueError(
                f"No rate limits configured for {provider}"
            )

        limits = self.limits[provider]

        with self._connect() as connection:

            try:

                # Prevent simultaneous writers from
                # reserving the same available slot.

                connection.execute(
                    "BEGIN IMMEDIATE"
                )

                now = time.time()

                minute_cutoff = now - 60

                daily_cutoff = now - 86400

                # Remove expired request records.

                connection.execute(
                    """
                    DELETE FROM api_requests

                    WHERE requested_at <= ?
                    """,

                    (daily_cutoff,)
                )

                minute_count, minute_oldest = (
                    self._get_window_usage(

                        connection,

                        provider,

                        minute_cutoff
                    )
                )

                daily_count, daily_oldest = (
                    self._get_window_usage(

                        connection,

                        provider,

                        daily_cutoff
                    )
                )

                retry_delays = []

                if (
                    minute_count
                    >= limits.requests_per_minute
                ):

                    retry_delays.append(

                        max(

                            0.0,

                            minute_oldest + 60 - now
                        )
                    )

                if (
                    daily_count
                    >= limits.requests_per_day
                ):

                    retry_delays.append(

                        max(

                            0.0,

                            daily_oldest + 86400 - now
                        )
                    )

                if retry_delays:

                    raise RateLimitError(

                        message=(
                            f"Local request budget "
                            f"exhausted for {provider}"
                        ),

                        provider=provider,

                        retry_after=max(retry_delays)
                    )

                connection.execute(
                    """
                    INSERT INTO api_requests (

                        provider,

                        requested_at
                    )

                    VALUES (?, ?)
                    """,

                    (
                        provider,

                        now
                    )
                )

                connection.commit()

            except Exception:

                connection.rollback()

                raise

    # -----------------------------------
    # Current usage
    # -----------------------------------

    def get_usage(
        self,
        provider: str
    ):

        if provider not in self.limits:

            raise ValueError(
                f"Unknown provider: {provider}"
            )

        limits = self.limits[provider]

        now = time.time()

        with self._connect() as connection:

            connection.execute("BEGIN")

            minute_count, _ = (
                self._get_window_usage(

                    connection,

                    provider,

                    now - 60
                )
            )

            daily_count, _ = (
                self._get_window_usage(

                    connection,

                    provider,

                    now - 86400
                )
            )

        return {

            "provider": provider,

            "minute_used": minute_count,

            "minute_limit": (
                limits.requests_per_minute
            ),

            "minute_remaining": max(

                0,

                limits.requests_per_minute
                - minute_count
            ),

            "daily_used": daily_count,

            "daily_limit": (
                limits.requests_per_day
            ),

            "daily_remaining": max(

                0,

                limits.requests_per_day
                - daily_count
            )
        }

    # -----------------------------------
    # All provider usage
    # -----------------------------------

    def get_all_usage(self):

        return {

            provider: self.get_usage(provider)

            for provider in self.limits
        }


# -----------------------------------
# Shared rate limiter
# -----------------------------------

@lru_cache(maxsize=1)
def get_rate_limiter():

    return RateLimiter(

        database_path=os.getenv(

            "AI_RATE_LIMIT_DATABASE",

            "output/ai_usage.sqlite3"
        ),

        limits={

            "gemini": ProviderLimits(

                requests_per_minute=int(

                    os.getenv(
                        "GEMINI_REQUESTS_PER_MINUTE",
                        "5"
                    )
                ),

                requests_per_day=int(

                    os.getenv(
                        "GEMINI_REQUESTS_PER_DAY",
                        "20"
                    )
                )
            ),

            "openrouter": ProviderLimits(

                requests_per_minute=int(

                    os.getenv(
                        "OPENROUTER_REQUESTS_PER_MINUTE",
                        "15"
                    )
                ),

                requests_per_day=int(

                    os.getenv(
                        "OPENROUTER_REQUESTS_PER_DAY",
                        "45"
                    )
                )
            )
        }
    )
