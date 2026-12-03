
import argparse
import json

from pathlib import Path

from modules.translation_chunker import (
    create_translation_batches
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

    parser.add_argument(

        "--max-words",

        type=int,

        default=1000
    )

    parser.add_argument(

        "--max-segments",

        type=int,

        default=100
    )

    parser.add_argument(

        "--context-segments",

        type=int,

        default=3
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

    result = create_translation_batches(

        transcript,

        max_words=args.max_words,

        max_segments=args.max_segments,

        context_segments=args.context_segments
    )

    output_path = Path(

        "output/translation_batches.json"
    )

    save_json_atomic(

        result,

        output_path
    )

    print("\n--- TRANSLATION CHUNKING ---")

    print(

        f"Source language: "

        f"{result['source_language']}"
    )

    print(

        f"Total segments: "

        f"{result['total_segments']}"
    )

    print(

        f"Total batches: "

        f"{result['total_batches']}"
    )

    print(

        f"Target words: "

        f"{result['total_target_words']}"
    )

    print(

        f"Context words: "

        f"{result['total_context_words']}"
    )

    for batch in result["batches"]:

        print(

            f"\nBatch {batch['batch_id']}"

            f" | Segments: "

            f"{batch['start_segment_id']}"

            f"-{batch['end_segment_id']}"

            f" | Target words: "

            f"{batch['target_word_count']}"

            f" | Context words: "

            f"{batch['context_word_count']}"
        )

    print(

        f"\nOutput saved: {output_path}"
    )


if __name__ == "__main__":

    main()
