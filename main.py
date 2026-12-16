import argparse
import json
import uuid

from pathlib import Path

from modules.pipeline import run_pipeline
from modules.job_manager import (
    JobManager,
    PROCESSING_MODES
)
from modules.youtube_downloader import download_youtube_audio

import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s"
)


def main():

    parser = argparse.ArgumentParser(

        description=(
            "LectureAI - Automatic lecture "
            "notes and presentation generator"
        )
    )

    group = parser.add_mutually_exclusive_group()

    group.add_argument(

        "--input",

        type=str,

        help="Path to the lecture file"
    )

    group.add_argument(

        "--youtube",

        type=str,

        help="YouTube lecture URL"
    )

    group.add_argument(

        "--resume",

        type=str,

        help="Resume an existing job"
    )

    group.add_argument(

        "--status",

        type=str,

        help="Check an existing job's progress"
    )

    parser.add_argument(

        "--mode",

        choices=PROCESSING_MODES,

        default=None,

        help=(

            "Processing mode: audio or multimodal. "
            "New jobs default to audio."
        )
    )

    args = parser.parse_args()

    # Check existing job status

    if args.status:

        job = JobManager(args.status)

        print(

            json.dumps(

                job.get_progress(),

                indent=4
            )
        )

        return

    # Resume an existing job

    if args.resume:

        result = run_pipeline(
            job_id=args.resume,
            mode=args.mode

        )

    # Process a YouTube lecture

    elif args.youtube:
        if args.mode == "multimodal":

            parser.error(

                "Multimodal YouTube processing "
                "is not supported yet. "
                "Use a local video file."
            )

        print("\n--- YOUTUBE LECTURE ---")

        permission = input(
            "Do you have permission to download "
            "and process this lecture? (y/n): "
        ).strip().lower()

        if permission not in ("y", "yes"):

            print("Operation cancelled.")

            return

        download_id = uuid.uuid4().hex

        download_directory = (

            Path("input")
            / "youtube"
            / download_id
        )

        try:

            audio_path = download_youtube_audio(

                args.youtube,

                download_directory
            )

        except Exception as error:

            print(f"\nYouTube download failed: {error}")

            raise SystemExit(1) from error

        result = run_pipeline(

            input_file=(

                args.input or "input/lecture.mp4"
            ),

            mode=args.mode
        )

    # Process a local lecture file

    else:

        result = run_pipeline(

            input_file=(
                args.input or "input/lecture.mp4"
            )
        )

    print("\n" + "=" * 50)

    print("LECTUREAI PIPELINE COMPLETED")

    print("=" * 50)

    print(

        json.dumps(

            result,

            indent=4,

            ensure_ascii=False
        )
    )


if __name__ == "__main__":

    main()