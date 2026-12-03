
import unittest

from unittest.mock import patch, Mock

import httpx

from modules.api_utils import (
    call_with_retry,
    calculate_delay,
    get_retry_after,
    is_retryable_error
)


def create_http_error(
    status_code,
    headers=None
):

    request = httpx.Request(

        "POST",

        "https://example.com/test"
    )

    response = httpx.Response(

        status_code,

        request=request,

        headers=headers
    )

    return httpx.HTTPStatusError(

        f"Simulated HTTP {status_code}",

        request=request,

        response=response
    )


class TestAPIUtils(unittest.TestCase):

    # -----------------------------------
    # Test temporary failure recovery
    # -----------------------------------

    @patch("modules.api_utils.time.sleep")
    def test_temporary_failure(self, mock_sleep):

        operation = Mock(

            side_effect=[

                create_http_error(503),

                create_http_error(500),

                {"status": "success"}
            ]
        )

        result = call_with_retry(

            operation,

            operation_name="Temporary failure test",

            max_attempts=5
        )

        self.assertEqual(

            result,

            {"status": "success"}
        )

        self.assertEqual(
            operation.call_count,
            3
        )

        self.assertEqual(
            mock_sleep.call_count,
            2
        )


    # -----------------------------------
    # Test permanent error
    # -----------------------------------

    @patch("modules.api_utils.time.sleep")
    def test_permanent_failure(self, mock_sleep):

        operation = Mock(

            side_effect=create_http_error(400)
        )

        with self.assertRaises(
            httpx.HTTPStatusError
        ):

            call_with_retry(

                operation,

                max_attempts=5
            )

        self.assertEqual(
            operation.call_count,
            1
        )

        mock_sleep.assert_not_called()


    # -----------------------------------
    # Test retry exhaustion
    # -----------------------------------

    @patch("modules.api_utils.time.sleep")
    def test_max_attempts(self, mock_sleep):

        operation = Mock(

            side_effect=create_http_error(503)
        )

        with self.assertRaises(
            httpx.HTTPStatusError
        ):

            call_with_retry(

                operation,

                max_attempts=3
            )

        self.assertEqual(
            operation.call_count,
            3
        )

        self.assertEqual(
            mock_sleep.call_count,
            2
        )


    # -----------------------------------
    # Test network timeout
    # -----------------------------------

    @patch("modules.api_utils.time.sleep")
    def test_network_timeout(self, mock_sleep):

        operation = Mock(

            side_effect=[

                httpx.ReadTimeout(
                    "Simulated timeout"
                ),

                "Recovered successfully"
            ]
        )

        result = call_with_retry(

            operation,

            max_attempts=3
        )

        self.assertEqual(

            result,

            "Recovered successfully"
        )

        self.assertEqual(
            operation.call_count,
            2
        )


    # -----------------------------------
    # Test rate-limit delay
    # -----------------------------------

    @patch("modules.api_utils.MAX_DELAY", 60)
    @patch("modules.api_utils.time.sleep")
    def test_retry_after(self, mock_sleep):

        error = create_http_error(

            429,

            headers={
                "Retry-After": "10"
            }
        )

        operation = Mock(

            side_effect=[
                error,
                "Success"
            ]
        )

        self.assertEqual(
            get_retry_after(error),
            10
        )

        call_with_retry(

            operation,

            max_attempts=3
        )

        actual_delay = (
            mock_sleep.call_args.args[0]
        )

        self.assertGreaterEqual(
            actual_delay,
            10
        )


    # -----------------------------------
    # Test excessive retry delay
    # -----------------------------------

    @patch("modules.api_utils.MAX_DELAY", 60)
    @patch("modules.api_utils.time.sleep")
    def test_excessive_delay(self, mock_sleep):

        operation = Mock(

            side_effect=create_http_error(

                429,

                headers={
                    "Retry-After": "3600"
                }
            )
        )

        with self.assertRaises(
            httpx.HTTPStatusError
        ):

            call_with_retry(

                operation,

                max_attempts=5
            )

        self.assertEqual(
            operation.call_count,
            1
        )

        mock_sleep.assert_not_called()


    # -----------------------------------
    # Test exponential backoff
    # -----------------------------------

    @patch("modules.api_utils.INITIAL_DELAY", 2)
    @patch("modules.api_utils.MAX_DELAY", 60)
    @patch(
        "modules.api_utils.random.uniform",
        return_value=0
    )
    def test_backoff(self, mock_random):

        self.assertEqual(
            calculate_delay(1),
            2
        )

        self.assertEqual(
            calculate_delay(2),
            4
        )

        self.assertEqual(
            calculate_delay(3),
            8
        )

        self.assertEqual(
            calculate_delay(10),
            60
        )


    # -----------------------------------
    # Test error classification
    # -----------------------------------

    def test_error_classification(self):

        self.assertTrue(

            is_retryable_error(
                create_http_error(503)
            )
        )

        self.assertTrue(

            is_retryable_error(
                create_http_error(429)
            )
        )

        self.assertFalse(

            is_retryable_error(
                create_http_error(401)
            )
        )

        self.assertFalse(

            is_retryable_error(
                ValueError("Invalid input")
            )
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
