
def count_words(text):

    return len(text.split())


def create_chunk(chunk_id, segments):

    return {
        "chunk_id": chunk_id,

        "start_seconds": segments[0]["start_seconds"],

        "end_seconds": segments[-1]["end_seconds"],

        "word_count": sum(
            count_words(segment["text"])
            for segment in segments
        ),

        "text": " ".join(
            segment["text"]
            for segment in segments
        ),

        "segments": segments.copy()
    }


def chunk_transcript(
    transcript,
    max_words=1000,
    overlap_segments=2
):

    if max_words <= 0:
        raise ValueError("max_words must be positive")

    if overlap_segments < 0:
        raise ValueError("Overlap cannot be negative")

    segments = transcript["segments"]

    if not segments:
        return []

    chunks = []

    current_segments = []

    current_word_count = 0

    chunk_id = 1

    for index, segment in enumerate(segments):

        segment = {
            **segment,
            "segment_id": index
        }

        segment_words = count_words(
            segment["text"]
        )

        # Check whether adding this segment
        # would exceed the target word limit

        if (
            current_segments
            and current_word_count + segment_words
            > max_words
        ):

            chunks.append(
                create_chunk(
                    chunk_id,
                    current_segments
                )
            )

            chunk_id += 1

            # Preserve overlapping segments

            if overlap_segments > 0:

                current_segments = current_segments[
                    -overlap_segments:
                ]

            else:

                current_segments = []

            current_word_count = sum(
                count_words(s["text"])
                for s in current_segments
            )

            # Remove overlap if it prevents
            # the new segment from fitting

            while (
                current_segments
                and current_word_count + segment_words
                > max_words
            ):

                removed = current_segments.pop(0)

                current_word_count -= count_words(
                    removed["text"]
                )

        # Add the new segment

        current_segments.append(segment)

        current_word_count += segment_words

    # Save the final chunk

    if current_segments:

        chunks.append(
            create_chunk(
                chunk_id,
                current_segments
            )
        )

    print(f"Total chunks created: {len(chunks)}")

    return chunks
