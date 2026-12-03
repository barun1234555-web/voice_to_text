
import argparse
import json

from pathlib import Path

from modules.audio_chunker import chunk_audio


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input",
        default="output/audio.wav"
    )

    parser.add_argument(
        "--chunk-seconds",
        type=float,
        default=600
    )

    parser.add_argument(
        "--overlap-seconds",
        type=float,
        default=5
    )

    args = parser.parse_args()

    output_directory = Path(
        "output/audio_chunks"
    )

    result = chunk_audio(

        audio_path=args.input,

        output_directory=output_directory,

        chunk_seconds=args.chunk_seconds,

        overlap_seconds=args.overlap_seconds
    )

    manifest_path = output_directory / (
        "audio_chunks.json"
    )

    manifest_path.write_text(

        json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    print("\n--- AUDIO CHUNKING COMPLETED ---")

    print(
        f"Total chunks: {result['total_chunks']}"
    )

    print(
        f"Manifest saved: {manifest_path}"
    )


if __name__ == "__main__":

    main()
