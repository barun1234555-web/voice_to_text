
import json
import math
import hashlib
import unicodedata

from pathlib import Path
from collections import Counter

from modules.transcriber import transcribe_audio

from modules.api_utils import get_model_name

from modules.job_manager import (
    calculate_file_hash,
    save_json_atomic
)


TRANSCRIPTION_CACHE_VERSION = 2

TIMESTAMP_TOLERANCE = 2.0

MAX_TRANSCRIPTION_ATTEMPTS = 2


# -----------------------------------
# Normalize text for duplicate checking
# -----------------------------------

def normalize_text(text):

    text = unicodedata.normalize(
        "NFC",
        text
    ).casefold()

    return " ".join(text.split())


# -----------------------------------
# Generate cache fingerprint
# -----------------------------------

def create_chunk_fingerprint(
    chunk,
    model_name
):

    fingerprint_data = {

        "cache_version": (
            TRANSCRIPTION_CACHE_VERSION
        ),

        "model": model_name,

        "audio_sha256": calculate_file_hash(
            chunk["file_path"]
        ),

        "start_seconds": (
            chunk["start_seconds"]
        ),

        "end_seconds": (
            chunk["end_seconds"]
        )
    }

    serialized = json.dumps(

        fingerprint_data,

        sort_keys=True
    )

    return hashlib.sha256(

        serialized.encode("utf-8")

    ).hexdigest()


# -----------------------------------
# Validate individual transcription
# -----------------------------------

def validate_transcript(
    transcript,
    chunk_duration
):

    language = transcript.get("language")

    if not isinstance(language, str):

        raise ValueError(
            "Invalid transcript language"
        )

    if not language.strip():

        raise ValueError(
            "Transcript language is empty"
        )

    segments = transcript.get("segments")

    if not isinstance(segments, list):

        raise ValueError(
            "Transcript segments must be a list"
        )

    previous_start = -1.0

    for segment in segments:

        start = float(
            segment["start_seconds"]
        )

        end = float(
            segment["end_seconds"]
        )

        text = segment["text"]

        if not math.isfinite(start):

            raise ValueError(
                "Invalid segment start timestamp"
            )

        if not math.isfinite(end):

            raise ValueError(
                "Invalid segment end timestamp"
            )

        if start < 0 or end <= start:

            raise ValueError(
                "Invalid segment timestamp range"
            )

        if start < previous_start:

            raise ValueError(
                "Segments are not chronological"
            )

        if start >= chunk_duration:

            raise ValueError(
                f"Segment starts outside audio chunk: "
                f"start={start:.3f}s, "
                f"end={end:.3f}s, "
                f"chunk_duration={chunk_duration:.3f}s"
            )

        if end > (
            chunk_duration + TIMESTAMP_TOLERANCE
        ):

            raise ValueError(
                f"Segment exceeds audio chunk duration: "
                f"start={start:.3f}s, "
                f"end={end:.3f}s, "
                f"chunk_duration={chunk_duration:.3f}s, "
                f"excess={end - chunk_duration:.3f}s, "
                f"tolerance={TIMESTAMP_TOLERANCE:.3f}s"
            )

        if not isinstance(text, str):

            raise ValueError(
                "Invalid segment text"
            )

        if not text.strip():

            raise ValueError(
                "Empty transcription segment"
            )

        previous_start = start

# new

def calculate_transcript_hash(transcript):

    serialized = json.dumps(

        transcript,

        sort_keys=True,

        ensure_ascii=False,

        separators=(",", ":"),

        allow_nan=False
    )

    return hashlib.sha256(

        serialized.encode("utf-8")

    ).hexdigest()


# -----------------------------------
# Load previously completed chunk
# -----------------------------------


def load_cached_transcript(
    cache_path,
    fingerprint,
    chunk_duration
):

    if not cache_path.is_file():

        return None

    try:

        cached = json.loads(

            cache_path.read_text(
                encoding="utf-8"
            )
        )

        if cached["fingerprint"] != fingerprint:

            return None

        transcript = cached["transcript"]

        if cached["transcript_sha256"] != (
            calculate_transcript_hash(transcript)
        ):

            print(
                f"[CACHE HASH MISMATCH] "
                f"{cache_path.name}"
            )

            return None

        validate_transcript(

            transcript,

            chunk_duration
        )

        return transcript

    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OSError
    ):

        print(
            f"[CACHE INVALID] {cache_path.name}"
        )

        return None



# -----------------------------------
# Transcribe or reuse one audio chunk
# -----------------------------------


def transcribe_chunk(
    chunk,
    cache_directory,
    model_name
):

    chunk_id = chunk["chunk_id"]

    chunk_duration = chunk["duration_seconds"]

    cache_path = cache_directory / (

        f"chunk_{chunk_id:04d}.json"
    )

    fingerprint = create_chunk_fingerprint(

        chunk,

        model_name
    )

    cached = load_cached_transcript(

        cache_path,

        fingerprint,

        chunk_duration
    )

    if cached is not None:

        print(
            f"[REUSED] Audio chunk {chunk_id}"
        )

        return cached

    validation_feedback = None

    # -----------------------------------
    # Transcription with validation retries
    # -----------------------------------

    for attempt in range(
        1,
        MAX_TRANSCRIPTION_ATTEMPTS + 1
    ):

        print(

            f"[TRANSCRIBING] Audio chunk {chunk_id} | "

            f"Attempt {attempt}/"
            f"{MAX_TRANSCRIPTION_ATTEMPTS}"
        )

        result = transcribe_audio(

            chunk["file_path"],

            duration_seconds=chunk_duration,

            validation_feedback=validation_feedback
        )

        transcript = result.model_dump()

        try:

            validate_transcript(

                transcript,

                chunk_duration
            )

        except ValueError as error:

            validation_feedback = str(error)

            print(

                f"[INVALID TRANSCRIPT] "

                f"Audio chunk {chunk_id}: "

                f"{validation_feedback}"
            )

            if attempt == MAX_TRANSCRIPTION_ATTEMPTS:

                raise ValueError(

                    f"Audio chunk {chunk_id} failed "

                    f"transcript validation after "

                    f"{MAX_TRANSCRIPTION_ATTEMPTS} attempts: "

                    f"{validation_feedback}"

                ) from error

            print(
                "[RETRY] Regenerating transcript "
                "with validation feedback..."
            )

            continue

        # -----------------------------------
        # Save only successfully validated data
        # -----------------------------------

        save_json_atomic(

            {

                "fingerprint": fingerprint,

                "chunk_id": chunk_id,

                "model": model_name,

                "transcript_sha256": (
                    calculate_transcript_hash(
                        transcript
                    )
                ),

                "transcript": transcript
            },

            cache_path
        )

        print(
            f"[SAVED] {cache_path.name}"
        )

        return transcript

# -----------------------------------
# Convert local timestamps to global
# -----------------------------------

def correct_timestamps(
    transcript,
    chunk
):

    offset = chunk["start_seconds"]

    chunk_duration = (
        chunk["duration_seconds"]
    )

    corrected_segments = []

    for segment in transcript["segments"]:

        start = float(
            segment["start_seconds"]
        )

        end = min(

            float(segment["end_seconds"]),

            chunk_duration
        )

        corrected_segments.append({

            "start_seconds": round(
                start + offset,
                6
            ),

            "end_seconds": round(
                end + offset,
                6
            ),

            "text": segment["text"],

            "source_chunk_id": (
                chunk["chunk_id"]
            )
        })

    return corrected_segments


# -----------------------------------
# Check whether two segments duplicate
# each other near an audio boundary
# -----------------------------------

def is_duplicate_segment(
    first,
    second
):

    if (
        first["source_chunk_id"]
        == second["source_chunk_id"]
    ):

        return False

    overlap = min(

        first["end_seconds"],

        second["end_seconds"]

    ) - max(

        first["start_seconds"],

        second["start_seconds"]
    )

    if overlap <= 0:

        return False

    first_duration = (

        first["end_seconds"]
        - first["start_seconds"]
    )

    second_duration = (

        second["end_seconds"]
        - second["start_seconds"]
    )

    shorter_duration = min(

        first_duration,

        second_duration
    )

    if shorter_duration <= 0:

        return False

    if overlap / shorter_duration < 0.5:

        return False

    first_text = normalize_text(
        first["text"]
    )

    second_text = normalize_text(
        second["text"]
    )

    return first_text == second_text


# -----------------------------------
# Remove conservative duplicates
# -----------------------------------

def remove_duplicate_segments(
    segments
):

    segments = sorted(

        segments,

        key=lambda segment: (

            segment["start_seconds"],

            segment["end_seconds"]
        )
    )

    unique_segments = []

    active_segments = []

    duplicates_removed = 0

    for segment in segments:

        active_segments = [

            previous

            for previous in active_segments

            if previous["end_seconds"] > (
                segment["start_seconds"]
            )
        ]

        duplicate = any(

            is_duplicate_segment(
                previous,
                segment
            )

            for previous in active_segments
        )

        if duplicate:

            duplicates_removed += 1

            continue

        unique_segments.append(segment)

        active_segments.append(segment)

    print(

        f"Duplicate segments removed: "

        f"{duplicates_removed}"
    )

    return unique_segments


# -----------------------------------
# Determine overall lecture language
# -----------------------------------

def determine_language(languages):

    aliases = {

        "en": "english",

        "hi": "hindi"
    }

    normalized = []

    for language in languages:

        language = language.strip().lower()

        normalized.append(

            aliases.get(
                language,
                language
            )
        )

    if not normalized:

        return "Unknown"

    unique_languages = set(normalized)

    if unique_languages == {"english"}:

        return "English"

    if unique_languages == {"hindi"}:

        return "Hindi"

    if unique_languages.issubset({

        "english",

        "hindi",

        "hinglish"
    }):

        return "Hinglish"

    if len(unique_languages) == 1:

        return normalized[0].title()

    return "Mixed"


# -----------------------------------
# Main chunked transcription function
# -----------------------------------

def transcribe_audio_chunks(
    audio_manifest,
    cache_directory
):

    chunks = audio_manifest["chunks"]

    if not chunks:

        raise ValueError(
            "No audio chunks available"
        )

    cache_directory = Path(
        cache_directory
    )

    cache_directory.mkdir(

        parents=True,

        exist_ok=True
    )

    model_name = get_model_name()

    all_segments = []

    languages = []

    for index, chunk in enumerate(chunks):

        print(

            f"\n--- AUDIO CHUNK "

            f"{index + 1}/{len(chunks)} ---"
        )

        transcript = transcribe_chunk(

            chunk,

            cache_directory,

            model_name
        )

        languages.append(
            transcript["language"]
        )

        corrected_segments = correct_timestamps(

            transcript,

            chunk
        )

        all_segments.extend(
            corrected_segments
        )

    merged_segments = remove_duplicate_segments(
        all_segments
    )

    if not merged_segments:

        raise ValueError(
            "No speech segments were transcribed"
        )

    # Preserve compatibility with existing
    # translator.py and chunker.py

    final_segments = [

        {

            "start_seconds": (
                segment["start_seconds"]
            ),

            "end_seconds": (
                segment["end_seconds"]
            ),

            "text": segment["text"]
        }

        for segment in merged_segments
    ]

    result = {

        "language": determine_language(
            languages
        ),

        "segments": final_segments
    }

    print("\n--- TRANSCRIPTION COMPLETED ---")

    print(
        f"Language: {result['language']}"
    )

    print(
        f"Total audio chunks: {len(chunks)}"
    )

    print(
        f"Total segments: {len(final_segments)}"
    )

    return result
