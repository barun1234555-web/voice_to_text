
import json

from pathlib import Path

from modules.pdf_generator import generate_pdf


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

    print("\n--- PDF GENERATION ---")

    pdf_path = generate_pdf(

        structured_notes,

        "output/lecture_notes.pdf"
    )

    print(
        f"\nPDF available at: {pdf_path}"
    )


if __name__ == "__main__":
    main()
