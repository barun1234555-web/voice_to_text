
import json
import math
import subprocess

from pathlib import Path


def get_video_duration(video_path):

    result = subprocess.run(

        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            str(video_path)
        ],

        capture_output=True,
        text=True,
        check=True
    )

    metadata = json.loads(result.stdout)

    duration = float(
        metadata["format"]["duration"]
    )

    if not math.isfinite(duration) or duration <= 0:

        raise ValueError(
            "Invalid video duration"
        )

    return duration


def extract_video_frames(
    video_path,
    output_directory,
    interval_seconds=10
):

    video_path = Path(video_path)

    output_directory = Path(
        output_directory
    )

    if not video_path.is_file():

        raise FileNotFoundError(video_path)

    if (
        not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):

        raise ValueError(
            "Frame interval must be positive"
        )

    duration = get_video_duration(
        video_path
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    if any(
        output_directory.glob("frame_*.jpg")
    ):

        raise ValueError(
            "Output directory already contains frames"
        )

    output_pattern = (
        output_directory / "frame_%06d.jpg"
    )

    command = [

        "ffmpeg",

        "-hide_banner",

        "-loglevel", "error",

        "-i", str(video_path),

        "-map", "0:v:0",

        "-vf",
        (
            f"fps=1/{interval_seconds}:start_time=0,"
            "scale=1280:-2"
        ),

        "-q:v", "3",

        "-start_number", "0",

        str(output_pattern)
    ]

    print("\n--- VIDEO FRAME EXTRACTION ---")

    print(f"Duration: {duration:.2f} seconds")

    print(f"Interval: {interval_seconds} seconds")

    subprocess.run(
        command,
        check=True
    )

    frames = []

    for frame_path in sorted(
        output_directory.glob("frame_*.jpg")
    ):

        frame_id = int(
            frame_path.stem.split("_")[-1]
        )

        frames.append({

            "frame_id": frame_id,

            "timestamp_seconds": (
                frame_id * interval_seconds
            ),

            "file_path": str(frame_path)
        })

    if not frames:

        raise RuntimeError(
            "No video frames extracted"
        )

    manifest = {

        "video_path": str(video_path),

        "duration_seconds": duration,

        "interval_seconds": interval_seconds,

        "total_frames": len(frames),

        "frames": frames
    }

    manifest_path = (
        output_directory / "frames.json"
    )

    manifest_path.write_text(

        json.dumps(
            manifest,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    print(
        f"Extracted {len(frames)} frames"
    )

    return manifest
