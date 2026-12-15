
import json

from pathlib import Path

from modules.visual_knowledge_extractor import (
    extract_visual_knowledge
)

from modules.job_manager import (
    save_json_atomic
)


def main():

    manifest_path = Path(
        "output/video_frames/filtered_frames.json"
    )

    manifest = json.loads(

        manifest_path.read_text(
            encoding="utf-8"
        )
    )

    # Analyze only five images initially
    # to conserve API quota.

    manifest["frames"] = (
        manifest["frames"][:5]
    )

    result = extract_visual_knowledge(

        filtered_manifest=manifest,

        cache_directory=(
            "output/video_frames/visual_cache"
        ),

        batch_size=5
    )

    save_json_atomic(

        result,

        Path(
            "output/video_frames/"
            "visual_knowledge.json"
        )
    )

    print(

        json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        )
    )


if __name__ == "__main__":

    main()
