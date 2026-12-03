
import argparse
import json

from pathlib import Path

from modules.chunked_translator import (
    translate_transcript_chunked
)

from modules.job_manager import (
    save_json_atomic
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--input",

        default="output/transcript.json"
    )

    args = parser.parse_args()

    input_path = Path(args.input)

    if not input_path.is_file():

        raise FileNotFoundError(
            input_path
        )

    transcript = json.loads(

        input_path.read_text(
            encoding="utf-8"
        )
    )

    output_directory = (

        input_path.parent /

        "translation_test"
    )

    cache_directory = (

        output_directory /

        "translation_cache"
    )

    translated_transcript = (
        translate_transcript_chunked(

            transcript,

            cache_directory
        )
    )

    output_path = (

        output_directory /

        "transcript_english.json"
    )

    save_json_atomic(

        translated_transcript,

        output_path
    )

    print(

        f"\nTranslated transcript saved: "

        f"{output_path}"
    )


if __name__ == "__main__":

    main()
