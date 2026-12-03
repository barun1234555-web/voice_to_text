
import json
from pathlib import Path

from modules.translator import translate_transcript


def main():

    input_file = Path("output/transcript.json")

    output_file = Path(
        "output/transcript_english.json"
    )

    if not input_file.exists():
        raise FileNotFoundError(input_file)

    transcript = json.loads(
        input_file.read_text(encoding="utf-8")
    )

    translated = translate_transcript(transcript)

    output_file.write_text(
        json.dumps(
            translated,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print(f"Saved to: {output_file}")


if __name__ == "__main__":
    main()
