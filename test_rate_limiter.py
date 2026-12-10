
import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from modules.ai.rate_limiter import (
    RateLimiter,
    ProviderLimits
)

from modules.ai.base_provider import (
    RateLimitError
)


MODULE = "modules.ai.rate_limiter"


class TestRateLimiter(unittest.TestCase):

    def setUp(self):

        self.directory = (
            tempfile.TemporaryDirectory()
        )

        self.database_path = (

            Path(self.directory.name)

            / "test_usage.sqlite3"
        )

        self.limits = {

            "gemini": ProviderLimits(

                requests_per_minute=3,

                requests_per_day=5
            ),

            "openrouter": ProviderLimits(

                requests_per_minute=5,

                requests_per_day=10
            )
        }

        self.limiter = RateLimiter(

            self.database_path,

            self.limits
        )

    def tearDown(self):

        self.directory.cleanup()

    def test_initial_usage(self):

        usage = self.limiter.get_usage(
            "gemini"
        )

        self.assertEqual(
            usage["daily_used"],
            0
        )

    def test_request_reservation(self):

        self.limiter.reserve("gemini")

        usage = self.limiter.get_usage(
            "gemini"
        )

        self.assertEqual(
            usage["minute_used"],
            1
        )

        self.assertEqual(
            usage["daily_remaining"],
            4
        )

    def test_minute_limit(self):

        for _ in range(3):

            self.limiter.reserve(
                "gemini"
            )

        with self.assertRaises(
            RateLimitError
        ):

            self.limiter.reserve(
                "gemini"
            )

    @patch(MODULE + ".time.time")
    def test_minute_window_expiry(
        self,
        mock_time
    ):

        mock_time.return_value = 100000

        for _ in range(3):

            self.limiter.reserve(
                "gemini"
            )

        mock_time.return_value += 61

        self.limiter.reserve(
            "gemini"
        )

        usage = self.limiter.get_usage(
            "gemini"
        )

        self.assertEqual(
            usage["minute_used"],
            1
        )

        self.assertEqual(
            usage["daily_used"],
            4
        )

    @patch(MODULE + ".time.time")
    def test_daily_limit(
        self,
        mock_time
    ):

        mock_time.return_value = 100000

        for _ in range(3):

            self.limiter.reserve(
                "gemini"
            )

        mock_time.return_value += 61

        for _ in range(2):

            self.limiter.reserve(
                "gemini"
            )

        with self.assertRaises(
            RateLimitError
        ) as context:

            self.limiter.reserve(
                "gemini"
            )

        self.assertGreater(
            context.exception.retry_after,
            0
        )

    @patch(MODULE + ".time.time")
    def test_daily_window_expiry(
        self,
        mock_time
    ):

        mock_time.return_value = 100000

        self.limiter.reserve(
            "gemini"
        )

        mock_time.return_value += 86401

        self.limiter.reserve(
            "gemini"
        )

        usage = self.limiter.get_usage(
            "gemini"
        )

        self.assertEqual(
            usage["daily_used"],
            1
        )

    def test_independent_provider_limits(self):

        for _ in range(3):

            self.limiter.reserve(
                "gemini"
            )

        self.limiter.reserve(
            "openrouter"
        )

        usage = self.limiter.get_usage(
            "openrouter"
        )

        self.assertEqual(
            usage["daily_used"],
            1
        )

    def test_persistence(self):

        self.limiter.reserve(
            "gemini"
        )

        new_limiter = RateLimiter(

            self.database_path,

            self.limits
        )

        usage = new_limiter.get_usage(
            "gemini"
        )

        self.assertEqual(
            usage["daily_used"],
            1
        )

    def test_unknown_provider(self):

        with self.assertRaises(
            ValueError
        ):

            self.limiter.reserve(
                "unknown"
            )

    def test_invalid_limits(self):

        with self.assertRaises(
            ValueError
        ):

            ProviderLimits(

                requests_per_minute=0,

                requests_per_day=10
            )

    def test_concurrent_reservations(self):

        def attempt_request(_):

            try:

                self.limiter.reserve(
                    "gemini"
                )

                return True

            except RateLimitError:

                return False

        with ThreadPoolExecutor(
            max_workers=10
        ) as executor:

            results = list(

                executor.map(

                    attempt_request,

                    range(10)
                )
            )

        self.assertEqual(
            sum(results),
            3
        )

        usage = self.limiter.get_usage(
            "gemini"
        )

        self.assertEqual(
            usage["minute_used"],
            3
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
