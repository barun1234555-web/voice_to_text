
import argparse
import json

from modules.pipeline import run_pipeline
from modules.job_manager import JobManager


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

        "--resume",

        type=str,

        help="Resume an existing job"
    )

    group.add_argument(

        "--status",

        type=str,

        help="Check an existing job's progress"
    )

    args = parser.parse_args()

    if args.status:

        job = JobManager(args.status)

        print(

            json.dumps(

                job.get_progress(),

                indent=4
            )
        )

        return

    if args.resume:

        result = run_pipeline(
            job_id=args.resume
        )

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























































# import json
# from pathlib import Path

# from modules.audio_extractor import extract_audio
# from modules.transcriber import transcribe_audio
# from modules.translator import translate_transcript
# from modules.chunker import chunk_transcript
# from modules.knowledge_extractor import extract_knowledge
# from modules.knowledge_consolidator import (
#     consolidate_knowledge
# )
# from modules.notes_generator import generate_notes
# from modules.pdf_generator import generate_pdf


# def save_json(data, path):

#     path = Path(path)

#     path.parent.mkdir(
#         parents=True,
#         exist_ok=True
#     )

#     path.write_text(
#         json.dumps(
#             data,
#             indent=4,
#             ensure_ascii=False
#         ),
#         encoding="utf-8"
#     )

#     print(f"Saved: {path}")


# def main():

#     input_file = "input/lecture.mp4"
#     audio_file = "output/audio.wav"

#     # Stage 1: Audio extraction

#     print("\n--- AUDIO EXTRACTION ---")

#     audio_path = extract_audio(
#         input_file,
#         audio_file
#     )

#     # Stage 2: Transcription

#     print("\n--- TRANSCRIPTION ---")

#     transcript = transcribe_audio(audio_path)

#     transcript_data = transcript.model_dump()

#     save_json(
#         transcript_data,
#         "output/transcript.json"
#     )

#     # Stage 3: Translation

#     print("\n--- TRANSLATION ---")

#     english_transcript = translate_transcript(
#         transcript_data
#     )

#     save_json(
#         english_transcript,
#         "output/transcript_english.json"
#     )

#     print("\nPipeline completed successfully!")

#     # Stage 4: Transcript chunking

#     print("\n--- CHUNKING ---")

#     chunks = chunk_transcript(
#         english_transcript,
#         max_words=1000,
#         overlap_segments=2
#     )

#     save_json(
#         chunks,
#         "output/chunks.json"
#     )
#     # Stage 5: Knowledge extraction

#     print("\n--- KNOWLEDGE EXTRACTION ---")

#     knowledge = extract_knowledge(chunks)

#     save_json(
#         knowledge,
#         "output/extracted_knowledge.json"
#     )
#     # Stage 6: Knowledge consolidation

#     print("\n--- KNOWLEDGE CONSOLIDATION ---")

#     consolidated_knowledge = consolidate_knowledge(
#         knowledge
#     )

#     save_json(
#         consolidated_knowledge,
#         "output/consolidated_knowledge.json"
#     )
#     # Stage 7: Structured notes generation

#     print("\n--- NOTES GENERATION ---")

#     structured_notes = generate_notes(
#         consolidated_knowledge
#     )

#     save_json(
#         structured_notes,
#         "output/structured_notes.json"
#     )
#     # Stage 9: PDF generation

#     print("\n--- PDF GENERATION ---")

#     pdf_path = generate_pdf(

#         structured_notes,

#         "output/lecture_notes.pdf"
#     )

#     print(f"PDF saved: {pdf_path}")


# if __name__ == "__main__":
#     main()
