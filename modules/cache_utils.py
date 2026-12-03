
import json
import hashlib

from pathlib import Path

from modules.job_manager import save_json_atomic


def calculate_json_hash(data):

    serialized = json.dumps(
        data,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def load_cached_result(
    cache_path,
    fingerprint,
    validator=None
):

    cache_path = Path(cache_path)

    if not cache_path.is_file():
        return None

    try:

        cached = json.loads(
            cache_path.read_text(
                encoding="utf-8"
            )
        )

        if cached["fingerprint"] != fingerprint:
            return None

        result = cached["result"]

        if cached["result_sha256"] != (
            calculate_json_hash(result)
        ):

            print(
                f"[CACHE HASH MISMATCH] "
                f"{cache_path.name}"
            )

            return None

        if validator is not None:
            validator(result)

        return result

    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OverflowError,
        OSError
    ):

        print(
            f"[CACHE INVALID] "
            f"{cache_path.name}"
        )

        return None


def save_cached_result(
    cache_path,
    fingerprint,
    result
):

    save_json_atomic(

        {
            "fingerprint": fingerprint,

            "result_sha256": (
                calculate_json_hash(result)
            ),

            "result": result
        },

        cache_path
    )
