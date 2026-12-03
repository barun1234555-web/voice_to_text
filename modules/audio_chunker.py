
import os
import json
import math
import subprocess

from pathlib import Path

from dotenv import load_dotenv

from modules.job_manager import calculate_file_hash


load_dotenv()


DEFAULT_CHUNK_SECONDS = float(
    os.getenv("AUDIO_CHUNK_SECONDS", "600")
)

DEFAULT_OVERLAP_SECONDS = float(
    os.getenv("AUDIO_OVERLAP_SECONDS", "5")
)


# -----------------------------------
# Get audio duration using FFprobe
# -----------------------------------

def get_audio_duration(audio_path):

    audio_path = Path(audio_path)

    if not audio_path.is_file():

        raise FileNotFoundError(audio_path)

    command = [

        "ffprobe",

        "-v", "error",

        "-show_entries", "format=duration",

        "-of", "json",

        str(audio_path)
    ]

    result = subprocess.run(

        command,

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
            "Invalid audio duration"
        )

    return duration


# -----------------------------------
# Validate chunk configuration
# -----------------------------------

def validate_chunk_configuration(
    chunk_seconds,
    overlap_seconds
):

    if not math.isfinite(chunk_seconds):

        raise ValueError(
            "Chunk duration must be finite"
        )

    if not math.isfinite(overlap_seconds):

        raise ValueError(
            "Overlap duration must be finite"
        )

    if chunk_seconds <= 0:

        raise ValueError(
            "Chunk duration must be positive"
        )

    if overlap_seconds < 0:

        raise ValueError(
            "Overlap cannot be negative"
        )

    if overlap_seconds >= chunk_seconds:

        raise ValueError(
            "Overlap must be smaller than chunk duration"
        )


# -----------------------------------
# Calculate chunk boundaries
# -----------------------------------

def calculate_chunk_boundaries(
    duration,
    chunk_seconds,
    overlap_seconds
):

    validate_chunk_configuration(

        chunk_seconds,

        overlap_seconds
    )

    if not math.isfinite(duration) or duration <= 0:

        raise ValueError(
            "Audio duration must be positive and finite"
        )

    boundaries = []

    start_seconds = 0.0

    chunk_id = 1

    while start_seconds < duration:

        end_seconds = min(

            start_seconds + chunk_seconds,

            duration
        )

        boundaries.append({

            "chunk_id": chunk_id,

            "start_seconds": start_seconds,

            "end_seconds": end_seconds,

            "duration_seconds": (
                end_seconds - start_seconds
            )
        })

        if end_seconds >= duration:

            break

        next_start = (
            end_seconds - overlap_seconds
        )

        if next_start <= start_seconds:

            raise ValueError(
                "Chunk boundaries are not advancing"
            )

        start_seconds = next_start

        chunk_id += 1

    return boundaries


# -----------------------------------
# Extract an individual audio chunk
# -----------------------------------

def extract_audio_chunk(
    audio_path,
    output_path,
    start_seconds,
    duration_seconds
):

    audio_path = Path(audio_path)

    output_path = Path(output_path)

    output_path.parent.mkdir(

        parents=True,

        exist_ok=True
    )

    temporary_path = output_path.with_suffix(
        ".tmp.wav"
    )

    command = [

        "ffmpeg",

        "-hide_banner",

        "-loglevel", "error",

        "-y",

        "-ss", str(start_seconds),

        "-i", str(audio_path),

        "-t", str(duration_seconds),

        "-vn",

        "-ac", "1",

        "-ar", "16000",

        "-c:a", "pcm_s16le",

        str(temporary_path)
    ]

    try:

        subprocess.run(

            command,

            capture_output=True,

            text=True,

            check=True
        )

        if not temporary_path.is_file():

            raise FileNotFoundError(
                temporary_path
            )

        if temporary_path.stat().st_size == 0:

            raise ValueError(
                "Generated audio chunk is empty"
            )

        actual_duration = get_audio_duration(
            temporary_path
        )

        if abs(
            actual_duration - duration_seconds
        ) > 0.1:

            raise ValueError(
                "Generated audio chunk duration "
                "does not match expected duration"
            )

        temporary_path.replace(output_path)

    except subprocess.CalledProcessError as error:

        raise RuntimeError(

            f"FFmpeg audio chunk extraction failed: "

            f"{error.stderr}"

        ) from error

    finally:

        temporary_path.unlink(
            missing_ok=True
        )

    return str(output_path)


# -----------------------------------
# Main audio chunking function
# -----------------------------------

def chunk_audio(
    audio_path,
    output_directory,
    chunk_seconds=DEFAULT_CHUNK_SECONDS,
    overlap_seconds=DEFAULT_OVERLAP_SECONDS
):

    audio_path = Path(audio_path).resolve()

    output_directory = Path(
        output_directory
    ).resolve()

    output_directory.mkdir(

        parents=True,

        exist_ok=True
    )

    validate_chunk_configuration(

        chunk_seconds,

        overlap_seconds
    )

    duration = get_audio_duration(
        audio_path
    )

    print(
        f"Audio duration: {duration:.2f} seconds"
    )

    boundaries = calculate_chunk_boundaries(

        duration,

        chunk_seconds,

        overlap_seconds
    )

    print(
        f"Total audio chunks: {len(boundaries)}"
    )

    chunks = []

    for boundary in boundaries:

        chunk_id = boundary["chunk_id"]

        output_path = output_directory / (
            f"chunk_{chunk_id:04d}.wav"
        )

        print(

            f"Creating chunk "

            f"{chunk_id}/{len(boundaries)} | "

            f"{boundary['start_seconds']:.2f}s - "

            f"{boundary['end_seconds']:.2f}s"
        )

        extract_audio_chunk(

            audio_path,

            output_path,

            boundary["start_seconds"],

            boundary["duration_seconds"]
        )

        chunks.append({

            **boundary,

            "file_path": str(output_path),

            "file_size_bytes": (
                output_path.stat().st_size
            ),

            "file_sha256": calculate_file_hash(
                output_path
            )
        })

    return {

        "source_audio": str(audio_path),
        "source_audio_sha256": calculate_file_hash(
            audio_path
        ),

        "total_duration_seconds": duration,

        "chunk_seconds": chunk_seconds,

        "overlap_seconds": overlap_seconds,

        "total_chunks": len(chunks),

        "chunks": chunks
    }



def validate_audio_manifest(
    manifest,
    audio_path,
    output_directory,
    chunk_seconds=DEFAULT_CHUNK_SECONDS,
    overlap_seconds=DEFAULT_OVERLAP_SECONDS
):

    try:

        audio_path = Path(audio_path).resolve()

        output_directory = Path(
            output_directory
        ).resolve()

        if Path(
            manifest["source_audio"]
        ).resolve() != audio_path:

            return False

        if manifest["source_audio_sha256"] != (
            calculate_file_hash(audio_path)
        ):

            return False

        if manifest["chunk_seconds"] != chunk_seconds:

            return False

        if manifest["overlap_seconds"] != overlap_seconds:

            return False

        duration = get_audio_duration(
            audio_path
        )

        if manifest["total_duration_seconds"] != duration:

            return False

        expected_boundaries = calculate_chunk_boundaries(

            duration,

            chunk_seconds,

            overlap_seconds
        )

        chunks = manifest["chunks"]

        if not chunks:

            return False

        if len(chunks) != len(expected_boundaries):

            return False

        if manifest["total_chunks"] != len(chunks):

            return False

        for chunk, expected in zip(
            chunks,
            expected_boundaries
        ):

            for key in expected:

                if chunk[key] != expected[key]:

                    return False

            expected_path = output_directory / (
                f"chunk_{expected['chunk_id']:04d}.wav"
            )

            file_path = Path(
                chunk["file_path"]
            ).resolve()

            if file_path != expected_path.resolve():

                return False

            if not file_path.is_file():

                return False

            if file_path.stat().st_size == 0:

                return False

            if file_path.stat().st_size != (
                chunk["file_size_bytes"]
            ):

                return False

            if calculate_file_hash(file_path) != (
                chunk["file_sha256"]
            ):

                return False

        return True

    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        subprocess.CalledProcessError
    ):

        return False
