
import math

from pathlib import Path

import imagehash
import numpy as np

from PIL import Image

from modules.job_manager import save_json_atomic


def prepare_frame(file_path):

    with Image.open(file_path) as image:

        image = image.convert("L")

        perceptual_hash = imagehash.phash(
            image,
            hash_size=16
        )

        resized = image.resize(
            (640, 360),
            Image.Resampling.LANCZOS
        )

        pixels = np.asarray(
            resized,
            dtype=np.float32
        )

    return perceptual_hash, pixels


def calculate_local_difference(
    first,
    second,
    block_size=40
):

    difference = np.abs(
        first - second
    ) / 255.0

    height, width = difference.shape

    maximum_difference = 0.0

    for y in range(0, height, block_size):

        for x in range(0, width, block_size):

            block = difference[
                y:y + block_size,
                x:x + block_size
            ]

            block_difference = float(
                np.mean(block)
            )

            maximum_difference = max(
                maximum_difference,
                block_difference
            )

    return maximum_difference


def filter_video_frames(
    frame_manifest,
    output_path,
    hash_threshold=8,
    local_difference_threshold=0.02,
    max_gap_seconds=60
):

    if not 0 <= hash_threshold <= 256:

        raise ValueError(
            "Invalid hash threshold"
        )

    if not 0 <= local_difference_threshold <= 1:

        raise ValueError(
            "Invalid local difference threshold"
        )

    if (
        not math.isfinite(max_gap_seconds)
        or max_gap_seconds <= 0
    ):

        raise ValueError(
            "Maximum frame gap must be positive"
        )

    frames = frame_manifest["frames"]

    if not frames:

        raise ValueError(
            "No frames available for filtering"
        )

    retained_frames = []

    skipped_frames = []

    previous_hash = None

    previous_pixels = None

    previous_timestamp = None

    last_timestamp = -1

    for index, frame in enumerate(frames):

        timestamp = frame["timestamp_seconds"]

        if (
            not math.isfinite(timestamp)
            or timestamp < 0
            or timestamp <= last_timestamp
        ):

            raise ValueError(
                "Invalid frame timestamp order"
            )

        last_timestamp = timestamp

        current_hash, current_pixels = prepare_frame(
            frame["file_path"]
        )

        reason = None

        hash_distance = None

        local_difference = None

        if previous_hash is None:

            reason = "first_frame"

        else:

            hash_distance = int(
                current_hash - previous_hash
            )

            local_difference = (
                calculate_local_difference(
                    previous_pixels,
                    current_pixels
                )
            )

            if index == len(frames) - 1:

                reason = "last_frame"

            elif (
                timestamp - previous_timestamp
                >= max_gap_seconds
            ):

                reason = "maximum_time_gap"

            elif hash_distance > hash_threshold:

                reason = "perceptual_change"

            elif (
                local_difference
                > local_difference_threshold
            ):

                reason = "local_visual_change"

        if reason is not None:

            retained_frames.append({

                **frame,

                "retention_reason": reason,

                "hash_distance": hash_distance,

                "local_difference": local_difference
            })

            previous_hash = current_hash

            previous_pixels = current_pixels

            previous_timestamp = timestamp

        else:

            skipped_frames.append({

                "frame_id": frame["frame_id"],

                "timestamp_seconds": timestamp,

                "hash_distance": hash_distance,

                "local_difference": local_difference
            })

    reduction_percentage = (

        len(skipped_frames)
        / len(frames)
        * 100
    )

    result = {

        "video_path": frame_manifest["video_path"],

        "duration_seconds": (
            frame_manifest["duration_seconds"]
        ),

        "interval_seconds": (
            frame_manifest["interval_seconds"]
        ),

        "original_frame_count": len(frames),

        "total_frames": len(retained_frames),

        "skipped_frame_count": len(skipped_frames),

        "reduction_percentage": round(
            reduction_percentage,
            2
        ),

        "filter_configuration": {

            "hash_threshold": hash_threshold,

            "local_difference_threshold": (
                local_difference_threshold
            ),

            "max_gap_seconds": max_gap_seconds
        },

        "frames": retained_frames,

        "skipped_frames": skipped_frames
    }

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    save_json_atomic(
        result,
        output_path
    )

    print("\n--- FRAME FILTERING COMPLETED ---")

    print(f"Original frames: {len(frames)}")

    print(f"Retained frames: {len(retained_frames)}")

    print(f"Skipped frames: {len(skipped_frames)}")

    print(f"Reduction: {reduction_percentage:.2f}%")

    return result
