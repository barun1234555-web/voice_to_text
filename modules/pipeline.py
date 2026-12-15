
from modules.job_manager import (
    JobManager,
    save_json_atomic,
    load_json
)

from modules.audio_extractor import extract_audio

from modules.audio_chunker import (

    chunk_audio,

    validate_audio_manifest
)

from modules.chunked_transcriber import (
    transcribe_audio_chunks
)

from modules.chunked_translator import (
    translate_transcript_chunked,

    get_translation_configuration_fingerprint

)
from modules.chunker import chunk_transcript

from modules.knowledge_extractor import (
    extract_knowledge,
    get_knowledge_configuration_fingerprint

)

from modules.knowledge_consolidator import (
    consolidate_knowledge
)

from modules.notes_generator import (
    generate_notes,
    get_notes_configuration_fingerprint
)
from modules.ppt_generator import generate_ppt
from modules.pdf_generator import generate_pdf


from modules.ai.base_provider import AITask

from modules.ai.ai_service import (
    get_ai_configuration_fingerprint
)

# -----------------------------------
# Reusable stage execution
# -----------------------------------


def run_stage(
    job,
    stage,
    filename,
    operation,
    json_output=True,
    configuration_fingerprint=None
):

    output_path = job.get_output_path(
        filename
    )

    if job.is_stage_completed(

        stage,

        configuration_fingerprint=(
            configuration_fingerprint
        )
    ):

        print(
            f"[REUSED] {stage}"
        )

        if json_output:

            return load_json(
                output_path
            )

        return str(output_path)

    job.invalidate_from(stage)

    job.mark_stage_running(stage)

    print(
        f"\n[RUNNING] {stage}"
    )

    try:

        if json_output:

            result = operation()

            save_json_atomic(

                result,

                output_path
            )

        else:

            operation(
                output_path
            )

            result = str(
                output_path
            )

        job.mark_stage_completed(

            stage,

            filename,

            configuration_fingerprint=(
                configuration_fingerprint
            )
        )

        progress = job.get_progress()

        print(

            f"[COMPLETED] {stage} | "

            f"Progress: "

            f"{progress['progress_percentage']}%"
        )

        return result

    except Exception as error:

        job.mark_stage_failed(

            stage,

            error
        )

        print(
            f"[FAILED] {stage}"
        )

        print(
            f"Error: {error}"
        )

        print(
            f"Resume using job ID: {job.job_id}"
        )

        raise

# new

def validate_saved_audio_chunks(
    job,
    audio_path
):

    stage = "audio_chunking"

    if not job.is_stage_completed(stage):

        return

    manifest_path = job.get_output_path(
        "audio_chunks.json"
    )

    audio_directory = job.get_output_path(
        "audio_chunks"
    )

    try:

        manifest = load_json(
            manifest_path
        )

        valid = validate_audio_manifest(

            manifest,

            audio_path,

            audio_directory
        )

    except (
        ValueError,
        TypeError,
        KeyError,
        OSError
    ):

        valid = False

    if not valid:

        print(
            "[INVALIDATED] Audio chunk manifest "
            "or audio files have changed."
        )

        job.invalidate_from(stage)



# -----------------------------------
# Complete lecture pipeline
# -----------------------------------

def run_pipeline(
    input_file=None,
    job_id=None
):

    if job_id is not None:

        if input_file is not None:

            raise ValueError(
                "Provide input_file or job_id, "
                "not both"
            )

        job = JobManager(job_id)

        print(f"Resuming job: {job_id}")

    else:

        if input_file is None:

            raise ValueError(
                "An input file is required"
            )

        job = JobManager.create_job(
            input_file
        )

    input_file = job.validate_input()

    # Stage 1: Audio extraction


# -----------------------------------
# Stage 1: Audio extraction
# -----------------------------------

    audio_path = run_stage(

        job,

        "audio_extraction",

        "audio.wav",

        lambda path: extract_audio(

            str(input_file),

            str(path)
        ),

        json_output=False
    )


    # -----------------------------------
    # Validate existing audio chunks
    # -----------------------------------

    validate_saved_audio_chunks(

        job,

        audio_path
    )


    # -----------------------------------
    # Stage 2: Audio chunking
    # -----------------------------------

    audio_manifest = run_stage(

        job,

        "audio_chunking",

        "audio_chunks.json",

        lambda: chunk_audio(

            audio_path=audio_path,

            output_directory=job.get_output_path(
                "audio_chunks"
            )
        )
    )


    # -----------------------------------
    # Stage 3: Chunked transcription
    # -----------------------------------

    transcript = run_stage(

        job,

        "transcription",

        "transcript.json",

        lambda: transcribe_audio_chunks(

            audio_manifest=audio_manifest,

            cache_directory=job.get_output_path(
                "transcription_cache"
            )
        )
    )

    # -----------------------------------
    # Stage 4: Chunked translation
    # -----------------------------------

    translation_fingerprint = (
        get_translation_configuration_fingerprint(
            transcript
        )
    )

    english_transcript = run_stage(

        job,

        "translation",

        "transcript_english.json",

        lambda: translate_transcript_chunked(

            transcript,

            cache_directory=job.get_output_path(
                "translation_cache"
            )
        ),

        configuration_fingerprint=(
            translation_fingerprint
        )
    )

    # -----------------------------------
    # Stage 5: Chunking
    # -----------------------------------

    chunks = run_stage(

        job,

        "chunking",

        "chunks.json",

        lambda: chunk_transcript(

            english_transcript,

            max_words=1000,

            overlap_segments=2
        )
    )

    # -----------------------------------
    # Stage 6: Knowledge extraction
    # -----------------------------------

    knowledge_fingerprint = (
        get_knowledge_configuration_fingerprint()
    )

    knowledge = run_stage(

        job,

        "knowledge_extraction",

        "extracted_knowledge.json",

        lambda: extract_knowledge(

            chunks,

            cache_directory=job.get_output_path(
                "knowledge_cache"
            )
        ),

        configuration_fingerprint=(
            knowledge_fingerprint
        )
    )

    # -----------------------------------
    # Stage 7: Knowledge consolidation
    # -----------------------------------

    consolidated = run_stage(
        job,

        "knowledge_consolidation",

        "consolidated_knowledge.json",

        lambda: consolidate_knowledge(
            knowledge
        ),

        configuration_fingerprint=(
            get_ai_configuration_fingerprint(
                AITask.KNOWLEDGE_CONSOLIDATION
            )
        )
    )

    # -----------------------------------
    # Stage 8: Notes generation
    # -----------------------------------

    structured_notes = run_stage(

        job,

        "notes_generation",

        "structured_notes.json",

        lambda: generate_notes(

            consolidated,

            cache_directory=job.get_output_path(
                "notes_cache"
            )
        ),

        configuration_fingerprint=(
            get_notes_configuration_fingerprint()
        )
    )
    # -----------------------------------
    # Stage 9: PowerPoint generation
    # -----------------------------------

    ppt_path = run_stage(

        job,

        "ppt_generation",

        "lecture_slides.pptx",

        lambda path: generate_ppt(
            structured_notes,
            str(path)
        ),

        json_output=False
    )

    # -----------------------------------
    # Stage 10: PDF generation
    # -----------------------------------

    pdf_path = run_stage(

        job,

        "pdf_generation",

        "lecture_notes.pdf",

        lambda path: generate_pdf(
            structured_notes,
            str(path)
        ),

        json_output=False
    )

    job.mark_job_completed()

    return {

        "job_id": job.job_id,

        "status": "completed",

        "lecture_title": structured_notes[
            "lecture_title"
        ],

        "total_topics": structured_notes[
            "total_topics"
        ],

        "total_subtopics": structured_notes[
            "total_subtopics"
        ],

        "ppt_path": ppt_path,

        "pdf_path": pdf_path,

        "job_directory": str(
            job.job_directory
        )
    }
