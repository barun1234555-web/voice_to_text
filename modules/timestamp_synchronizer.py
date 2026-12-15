
import math
import re

from copy import deepcopy


STOP_WORDS = {
    "the", "a", "an", "is", "are", "of",
    "in", "on", "to", "for", "and", "or",
    "with", "this", "that", "it", "as",
    "by", "from", "be", "was", "were"
}


# -----------------------------------
# Extract meaningful words
# -----------------------------------

def tokenize(text):

    words = re.findall(
        r"\b\w+\b",
        text.casefold()
    )

    return {

        word for word in words

        if word not in STOP_WORDS
    }


# -----------------------------------
# Calculate textual similarity
# -----------------------------------

def calculate_text_similarity(
    first_text,
    second_text
):

    first_words = tokenize(first_text)

    second_words = tokenize(second_text)

    union = first_words | second_words

    if not union:

        return 0.0

    intersection = first_words & second_words

    return len(intersection) / len(union)


# -----------------------------------
# Validate timestamps
# -----------------------------------

def validate_time_range(start, end):

    if (
        not math.isfinite(start)
        or not math.isfinite(end)
        or start < 0
        or end < start
    ):

        raise ValueError(
            "Invalid timestamp range"
        )


# -----------------------------------
# Build source segment lookup
# -----------------------------------

def build_segment_lookup(transcript):

    lookup = {}

    for segment in transcript["segments"]:

        if "segment_id" not in segment:

            continue

        segment_id = segment["segment_id"]

        if segment_id in lookup:

            raise ValueError(
                "Duplicate source segment ID"
            )

        start = segment["start_seconds"]

        end = segment["end_seconds"]

        validate_time_range(start, end)

        lookup[segment_id] = (start, end)

    return lookup


# -----------------------------------
# Recover actual source intervals
# -----------------------------------

def get_source_intervals(
    subtopic,
    segment_lookup
):

    source_ids = subtopic.get(
        "source_segment_ids",
        []
    )

    if source_ids and all(
        segment_id in segment_lookup
        for segment_id in source_ids
    ):

        return [

            segment_lookup[segment_id]

            for segment_id in source_ids
        ]

    start = subtopic["start_seconds"]

    end = subtopic["end_seconds"]

    validate_time_range(start, end)

    return [(start, end)]


# -----------------------------------
# Distance from source intervals
# -----------------------------------

def calculate_temporal_distance(
    timestamp,
    intervals
):

    distances = []

    for start, end in intervals:

        if start <= timestamp <= end:

            distances.append(0.0)

        elif timestamp < start:

            distances.append(
                start - timestamp
            )

        else:

            distances.append(
                timestamp - end
            )

    return min(distances)


# -----------------------------------
# Prepare audio subtopics
# -----------------------------------

def prepare_audio_subtopics(
    notes,
    segment_lookup
):

    candidates = []

    for topic_index, topic in enumerate(
        notes["topics"]
    ):

        for subtopic_index, subtopic in enumerate(
            topic["subtopics"]
        ):

            subtopic["visual_references"] = []

            audio_text = " ".join([

                topic.get("topic", ""),

                subtopic.get("title", ""),

                subtopic.get("definition", ""),

                subtopic.get(
                    "detailed_explanation",
                    ""
                ),

                " ".join(
                    subtopic.get("key_points", [])
                )
            ])

            candidates.append({

                "topic_index": topic_index,

                "subtopic_index": subtopic_index,

                "text": audio_text,

                "intervals": get_source_intervals(
                    subtopic,
                    segment_lookup
                ),

                "subtopic": subtopic
            })

    return candidates


# -----------------------------------
# Find best audio match
# -----------------------------------

def find_best_match(
    visual,
    candidates,
    tolerance_seconds
):

    timestamp = visual["timestamp_seconds"]

    visual_text = " ".join([

        visual.get("topic", ""),

        visual.get("visible_text", ""),

        visual.get("description", ""),

        " ".join(
            visual.get("key_points", [])
        )
    ])

    best_candidate = None

    best_score = -1.0

    best_distance = None

    best_similarity = None

    for candidate in candidates:

        distance = calculate_temporal_distance(

            timestamp,

            candidate["intervals"]
        )

        if distance > tolerance_seconds:

            continue

        similarity = calculate_text_similarity(

            visual_text,

            candidate["text"]
        )

        temporal_score = 1.0 - (

            distance / tolerance_seconds
        )

        score = (

            0.7 * temporal_score

            + 0.3 * similarity
        )

        if score > best_score:

            best_candidate = candidate

            best_score = score

            best_distance = distance

            best_similarity = similarity

    if best_candidate is None:

        return None

    return {

        "candidate": best_candidate,

        "score": best_score,

        "temporal_distance": best_distance,

        "text_similarity": best_similarity
    }


# -----------------------------------
# Main synchronization function
# -----------------------------------

def synchronize_audio_visual(
    structured_notes,
    visual_knowledge,
    transcript,
    tolerance_seconds=15
):

    if (
        not math.isfinite(tolerance_seconds)
        or tolerance_seconds <= 0
    ):

        raise ValueError(
            "Tolerance must be positive"
        )

    combined_notes = deepcopy(
        structured_notes
    )

    segment_lookup = build_segment_lookup(
        transcript
    )

    candidates = prepare_audio_subtopics(

        combined_notes,

        segment_lookup
    )

    unmatched_visuals = []

    matched_count = 0

    seen_frame_ids = set()

    for visual in visual_knowledge["frames"]:

        frame_id = visual["frame_id"]

        timestamp = visual["timestamp_seconds"]

        if frame_id in seen_frame_ids:

            raise ValueError(
                "Duplicate visual frame ID"
            )

        seen_frame_ids.add(frame_id)

        if (
            not math.isfinite(timestamp)
            or timestamp < 0
        ):

            raise ValueError(
                "Invalid visual timestamp"
            )

        match = find_best_match(

            visual,

            candidates,

            tolerance_seconds
        )

        if match is None:

            unmatched_visuals.append(
                deepcopy(visual)
            )

            continue

        reference = {

            **deepcopy(visual),

            "matching_score": round(
                match["score"],
                4
            ),

            "temporal_distance_seconds": (
                match["temporal_distance"]
            ),

            "text_similarity": round(
                match["text_similarity"],
                4
            )
        }

        subtopic = match["candidate"]["subtopic"]

        subtopic["visual_references"].append(
            reference
        )

        matched_count += 1

    combined_notes["unmatched_visuals"] = (
        unmatched_visuals
    )

    combined_notes["visual_statistics"] = {

        "total_visuals": len(
            visual_knowledge["frames"]
        ),

        "matched_visuals": matched_count,

        "unmatched_visuals": len(
            unmatched_visuals
        ),

        "tolerance_seconds": tolerance_seconds
    }

    print("\n--- TIMESTAMP SYNCHRONIZATION ---")

    print(f"Matched visuals: {matched_count}")

    print(
        f"Unmatched visuals: "
        f"{len(unmatched_visuals)}"
    )

    return combined_notes
