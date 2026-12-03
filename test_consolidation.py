
import json

from pathlib import Path

from modules.knowledge_consolidator import (
    consolidate_knowledge
)


def main():

    input_file = Path(
        "output/extracted_knowledge.json"
    )

    output_file = Path(
        "output/consolidated_knowledge.json"
    )

    if not input_file.exists():

        raise FileNotFoundError(input_file)

    knowledge = json.loads(
        input_file.read_text(
            encoding="utf-8"
        )
    )

    consolidated = consolidate_knowledge(
        knowledge
    )

    output_file.write_text(

        json.dumps(
            consolidated,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    print("\n--- CONSOLIDATION RESULTS ---")

    print(
        f"Lecture title: "
        f"{consolidated['lecture_title']}"
    )

    print(
        f"Original concepts: "
        f"{consolidated['original_concept_count']}"
    )

    print(
        f"Consolidated concepts: "
        f"{consolidated['consolidated_concept_count']}"
    )

    print(
        f"Total topics: "
        f"{consolidated['total_topics']}"
    )

    print("\n--- TOPICS ---")

    for topic in consolidated["topics"]:

        print(f"\n{topic['topic']}")

        for subtopic in topic["subtopics"]:

            print(f"  - {subtopic['subtopic']}")

    print(f"\nSaved to: {output_file}")


if __name__ == "__main__":
    main()
