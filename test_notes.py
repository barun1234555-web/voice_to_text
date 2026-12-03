
import json

from pathlib import Path

from modules.notes_generator import generate_notes


def main():

    input_file = Path(
        "output/consolidated_knowledge.json"
    )

    output_file = Path(
        "output/structured_notes.json"
    )

    if not input_file.exists():

        raise FileNotFoundError(input_file)

    consolidated_knowledge = json.loads(

        input_file.read_text(
            encoding="utf-8"
        )
    )

    notes = generate_notes(
        consolidated_knowledge
    )

    output_file.write_text(

        json.dumps(

            notes,

            indent=4,

            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    print("\n--- NOTES GENERATION COMPLETE ---")

    print(
        f"Lecture title: "
        f"{notes['lecture_title']}"
    )

    print(
        f"Total topics: "
        f"{notes['total_topics']}"
    )

    print(
        f"Total subtopics: "
        f"{notes['total_subtopics']}"
    )

    print(
        f"Total content slides: "
        f"{notes['total_content_slides']}"
    )

    print("\n--- GENERATED CONTENT ---")

    for topic in notes["topics"]:

        print(f"\n{topic['topic']}")

        for subtopic in topic["subtopics"]:

            print(
                f"  - {subtopic['title']} "
                f"({len(subtopic['slides'])} slides)"
            )

    print(f"\nSaved to: {output_file}")


if __name__ == "__main__":
    main()
