
import json

from pathlib import Path

from modules.chunked_transcriber import (
    transcribe_audio_chunks
)

from modules.job_manager import (
    save_json_atomic
)


def main():

    manifest_path = Path(

        "output/audio_chunks/audio_chunks.json"
    )

    if not manifest_path.is_file():

        raise FileNotFoundError(
            manifest_path
        )

    audio_manifest = json.loads(

        manifest_path.read_text(
            encoding="utf-8"
        )
    )

    cache_directory = Path(

        "output/audio_chunks/transcription_cache"
    )

    transcript = transcribe_audio_chunks(

        audio_manifest,

        cache_directory
    )

    output_path = Path(

        "output/transcript_chunked.json"
    )

    save_json_atomic(

        transcript,

        output_path
    )

    print(

        f"\nTranscript saved: {output_path}"
    )


if __name__ == "__main__":

    main()
