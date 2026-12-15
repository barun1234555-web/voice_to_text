
import json

from pathlib import Path

from modules.frame_filter import filter_video_frames


def main():

    manifest_path = Path(
        "output/video_frames/frames.json"
    )

    manifest = json.loads(

        manifest_path.read_text(
            encoding="utf-8"
        )
    )

    result = filter_video_frames(

        frame_manifest=manifest,

        output_path=(
            "output/video_frames/filtered_frames.json"
        ),

        hash_threshold=8,

        local_difference_threshold=0.02,

        max_gap_seconds=60
    )

    assert result["total_frames"] > 0

    assert (
        result["total_frames"]
        + result["skipped_frame_count"]
        == result["original_frame_count"]
    )

    assert (
        result["frames"][0]["frame_id"]
        == manifest["frames"][0]["frame_id"]
    )

    assert (
        result["frames"][-1]["frame_id"]
        == manifest["frames"][-1]["frame_id"]
    )

    print("\nBasic validation passed.")

    print("\nFirst retained frames:")

    for frame in result["frames"][:10]:

        print(

            frame["frame_id"],

            frame["timestamp_seconds"],

            frame["retention_reason"]
        )


if __name__ == "__main__":

    main()
