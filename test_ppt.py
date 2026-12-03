
import json

from pathlib import Path

from modules.ppt_generator import generate_ppt


def main():

    input_file = Path(
        "output/structured_notes.json"
    )

    if not input_file.exists():

        raise FileNotFoundError(input_file)

    structured_notes = json.loads(

        input_file.read_text(
            encoding="utf-8"
        )
    )

    print("\n--- POWERPOINT GENERATION ---")

    ppt_path = generate_ppt(

        structured_notes,

        "output/lecture_slides.pptx"
    )

    print(f"\nPresentation available at: {ppt_path}")


if __name__ == "__main__":
    main()
