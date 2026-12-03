
import json
from pathlib import Path

from modules.chunker import chunk_transcript


def main():

    input_file = Path(
        "output/transcript_english.json"
    )

    output_file = Path(
        "output/chunks.json"
    )

    if not input_file.exists():
        raise FileNotFoundError(input_file)

    transcript = json.loads(
        input_file.read_text(
            encoding="utf-8"
        )
    )

    chunks = chunk_transcript(
        transcript,
        max_words=1000,
        overlap_segments=2
    )

    output_file.write_text(
        json.dumps(
            chunks,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("\n--- CHUNK DETAILS ---")

    for chunk in chunks:

        print(
            f"Chunk {chunk['chunk_id']} | "
            f"{chunk['start_seconds']}s - "
            f"{chunk['end_seconds']}s | "
            f"{chunk['word_count']} words"
        )

    print(f"\nSaved to: {output_file}")


if __name__ == "__main__":
    main()
