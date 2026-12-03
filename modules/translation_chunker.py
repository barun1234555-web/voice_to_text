
import os

from dotenv import load_dotenv


load_dotenv()


DEFAULT_MAX_WORDS = int(
    os.getenv(
        "TRANSLATION_MAX_WORDS",
        "1000"
    )
)

DEFAULT_MAX_SEGMENTS = int(
    os.getenv(
        "TRANSLATION_MAX_SEGMENTS",
        "100"
    )
)

DEFAULT_CONTEXT_SEGMENTS = int(
    os.getenv(
        "TRANSLATION_CONTEXT_SEGMENTS",
        "3"
    )
)


# -----------------------------------
# Count words
# -----------------------------------

def count_words(text):

    return len(text.split())


# -----------------------------------
# Validate configuration
# -----------------------------------

def validate_configuration(
    max_words,
    max_segments,
    context_segments
):

    if max_words <= 0:

        raise ValueError(
            "Maximum words must be positive"
        )

    if max_segments <= 0:

        raise ValueError(
            "Maximum segments must be positive"
        )

    if context_segments < 0:

        raise ValueError(
            "Context segments cannot be negative"
        )


# -----------------------------------
# Prepare segments with global IDs
# -----------------------------------

def prepare_segments(transcript):

    original_segments = transcript["segments"]

    if not isinstance(original_segments, list):

        raise ValueError(
            "Transcript segments must be a list"
        )

    prepared_segments = []

    for index, segment in enumerate(
        original_segments
    ):

        text = segment["text"]

        if not isinstance(text, str):

            raise ValueError(
                f"Invalid text in segment {index}"
            )

        if not text.strip():

            raise ValueError(
                f"Empty text in segment {index}"
            )

        prepared_segments.append({

            "segment_id": index,

            "text": text
        })

    return prepared_segments


# -----------------------------------
# Calculate translation boundaries
# -----------------------------------

def calculate_batch_boundaries(
    segments,
    max_words,
    max_segments
):

    validate_configuration(
        max_words,
        max_segments,
        0
    )

    boundaries = []

    start_index = 0

    current_words = 0

    current_segments = 0

    for index, segment in enumerate(
        segments
    ):

        segment_words = count_words(
            segment["text"]
        )

        exceeds_word_limit = (

            current_words + segment_words

            > max_words
        )

        exceeds_segment_limit = (

            current_segments + 1

            > max_segments
        )

        if current_segments > 0 and (

            exceeds_word_limit

            or exceeds_segment_limit
        ):

            boundaries.append({

                "start_index": start_index,

                "end_index": index
            })

            start_index = index

            current_words = 0

            current_segments = 0

        current_words += segment_words

        current_segments += 1

    if current_segments > 0:

        boundaries.append({

            "start_index": start_index,

            "end_index": len(segments)
        })

    return boundaries


# -----------------------------------
# Create individual translation batch
# -----------------------------------

def create_translation_batch(
    batch_id,
    segments,
    start_index,
    end_index,
    context_segments
):

    context_start = max(

        0,

        start_index - context_segments
    )

    context_end = min(

        len(segments),

        end_index + context_segments
    )

    previous_context = segments[
        context_start:start_index
    ]

    target_segments = segments[
        start_index:end_index
    ]

    next_context = segments[
        end_index:context_end
    ]

    target_word_count = sum(

        count_words(segment["text"])

        for segment in target_segments
    )

    context_word_count = sum(

        count_words(segment["text"])

        for segment in (
            previous_context + next_context
        )
    )

    return {

        "batch_id": batch_id,

        "start_segment_id": (
            target_segments[0]["segment_id"]
        ),

        "end_segment_id": (
            target_segments[-1]["segment_id"]
        ),

        "target_segment_count": len(
            target_segments
        ),

        "target_word_count": target_word_count,

        "context_word_count": context_word_count,

        "previous_context": previous_context,

        "target_segments": target_segments,

        "next_context": next_context
    }


# -----------------------------------
# Validate complete segment coverage
# -----------------------------------

def validate_batch_coverage(
    batches,
    total_segments
):

    expected_ids = list(
        range(total_segments)
    )

    actual_ids = []

    for batch in batches:

        actual_ids.extend(

            segment["segment_id"]

            for segment in batch[
                "target_segments"
            ]
        )

    if actual_ids != expected_ids:

        raise ValueError(

            "Translation batch validation failed: "

            "segments are missing, duplicated "

            "or reordered."
        )


# -----------------------------------
# Main translation chunking function
# -----------------------------------

def create_translation_batches(
    transcript,
    max_words=DEFAULT_MAX_WORDS,
    max_segments=DEFAULT_MAX_SEGMENTS,
    context_segments=DEFAULT_CONTEXT_SEGMENTS
):

    validate_configuration(

        max_words,

        max_segments,

        context_segments
    )

    segments = prepare_segments(
        transcript
    )

    boundaries = calculate_batch_boundaries(

        segments,

        max_words,

        max_segments
    )

    batches = []

    for batch_id, boundary in enumerate(

        boundaries,

        start=1
    ):

        batch = create_translation_batch(

            batch_id=batch_id,

            segments=segments,

            start_index=boundary[
                "start_index"
            ],

            end_index=boundary[
                "end_index"
            ],

            context_segments=context_segments
        )

        batches.append(batch)

    validate_batch_coverage(

        batches,

        len(segments)
    )

    total_target_words = sum(

        batch["target_word_count"]

        for batch in batches
    )

    total_context_words = sum(

        batch["context_word_count"]

        for batch in batches
    )

    return {

        "source_language": transcript["language"],

        "total_segments": len(segments),

        "total_batches": len(batches),

        "total_target_words": total_target_words,

        "total_context_words": total_context_words,

        "max_words": max_words,

        "max_segments": max_segments,

        "context_segments": context_segments,

        "batches": batches
    }
