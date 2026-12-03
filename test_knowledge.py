
import json
from pathlib import Path

from modules.knowledge_extractor import extract_knowledge


def main():

    input_file = Path("output/chunks.json")

    output_file = Path(
        "output/extracted_knowledge.json"
    )

    if not input_file.exists():

        raise FileNotFoundError(input_file)

    chunks = json.loads(
        input_file.read_text(
            encoding="utf-8"
        )
    )

    knowledge = extract_knowledge(
        chunks,
        cache_directory="output/knowledge_test_cache"

)

    output_file.write_text(

        json.dumps(
            knowledge,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    print("\n--- KNOWLEDGE EXTRACTION COMPLETE ---")

    print(
        f"Total chunks: "
        f"{knowledge['total_chunks']}"
    )

    print(
        f"Total concepts: "
        f"{knowledge['total_concepts']}"
    )

    print(f"Saved to: {output_file}")


if __name__ == "__main__":
    main()
