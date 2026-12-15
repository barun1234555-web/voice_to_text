from modules.video_frame_extractor import (
    extract_video_frames
)


def main():

    manifest = extract_video_frames(

        video_path="input/lecture.mp4",

        output_directory="output/video_frames",

        interval_seconds=10
    )

    print(
        "Total frames:",
        manifest["total_frames"]
    )

    print(
        "First frame:",
        manifest["frames"][0]
    )

    print(
        "Last frame:",
        manifest["frames"][-1]
    )


if __name__ == "__main__":

    main()