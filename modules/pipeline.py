import shutil

from modules.youtube_downloader import (
    validate_video_streams
)

from modules.video_frame_extractor import (
    extract_video_frames
)

from modules.frame_filter import (
    filter_video_frames
)

from modules.visual_knowledge_extractor import (
    extract_visual_knowledge,
    get_visual_configuration_fingerprint
)

from modules.timestamp_synchronizer import (
    synchronize_audio_visual
)

from modules.cache_utils import (
    calculate_json_hash
)

from modules.job_manager import (
    calculate_file_hash
)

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

# new

FRAME_INTERVAL_SECONDS = 10

VISUAL_BATCH_SIZE = 5

FRAME_FILTER_CONFIGURATION = {

    "hash_threshold": 8,

    "local_difference_threshold": 0.02,

    "max_gap_seconds": 60
}

SYNCHRONIZATION_TOLERANCE = 15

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

# new
def extract_job_video_frames(job, input_file):

    frame_directory = job.get_output_path(
        "video_frames"
    )

    # Remove incomplete extraction output
    # before restarting the extraction stage.

    if frame_directory.exists():

        shutil.rmtree(frame_directory)

    manifest = extract_video_frames(

        video_path=input_file,

        output_directory=frame_directory,

        interval_seconds=FRAME_INTERVAL_SECONDS
    )

    for frame in manifest["frames"]:

        frame["sha256"] = calculate_file_hash(
            frame["file_path"]
        )

    return manifest


def validate_saved_video_frames(job):

    stage = "video_frame_extraction"

    if not job.is_stage_completed(stage):

        return

    try:

        manifest = load_json(

            job.get_output_path(
                "video_frames.json"
            )
        )

        frames = manifest["frames"]

        valid = (

            bool(frames)

            and len(frames) == manifest["total_frames"]

            and all(

                calculate_file_hash(
                    frame["file_path"]
                ) == frame["sha256"]

                for frame in frames
            )
        )

    except (
        OSError,
        ValueError,
        TypeError,
        KeyError
    ):

        valid = False

    if not valid:

        print(

            "[INVALIDATED] Video frame files "
            "are missing or have changed."
        )

        job.invalidate_from(stage)


def run_visual_pipeline(
    job,
    input_file,
    structured_notes,
    english_transcript
):

    # -----------------------------------
    # Validate existing video frames
    # -----------------------------------

    validate_saved_video_frames(job)

    # -----------------------------------
    # Stage 11: Video frame extraction
    # -----------------------------------

    frame_manifest = run_stage(

        job,

        "video_frame_extraction",

        "video_frames.json",

        lambda: extract_job_video_frames(

            job,

            input_file
        ),

        configuration_fingerprint=(
            calculate_json_hash({

                "version": 1,

                "interval_seconds": (
                    FRAME_INTERVAL_SECONDS
                ),

                "image_width": 1280
            })
        )
    )

    # -----------------------------------
    # Stage 12: Frame filtering
    # -----------------------------------

    filtered_manifest = run_stage(

        job,

        "frame_filtering",

        "filtered_frames.json",

        lambda: filter_video_frames(

            frame_manifest=frame_manifest,

            output_path=job.get_output_path(
                "filtered_frames.json"
            ),

            **FRAME_FILTER_CONFIGURATION
        ),

        configuration_fingerprint=(
            calculate_json_hash({

                "version": 1,

                **FRAME_FILTER_CONFIGURATION
            })
        )
    )

    # -----------------------------------
    # Stage 13: Visual knowledge extraction
    # -----------------------------------

    visual_knowledge = run_stage(

        job,

        "visual_knowledge_extraction",

        "visual_knowledge.json",

        lambda: extract_visual_knowledge(

            filtered_manifest=filtered_manifest,

            cache_directory=job.get_output_path(
                "visual_cache"
            ),

            batch_size=VISUAL_BATCH_SIZE
        ),

        configuration_fingerprint=(
            get_visual_configuration_fingerprint(
                VISUAL_BATCH_SIZE
            )
        )
    )

    # -----------------------------------
    # Stage 14: Timestamp synchronization
    # -----------------------------------

    combined_notes = run_stage(

        job,

        "timestamp_synchronization",

        "combined_notes.json",

        lambda: synchronize_audio_visual(

            structured_notes=structured_notes,

            visual_knowledge=visual_knowledge,

            transcript=english_transcript,

            tolerance_seconds=(
                SYNCHRONIZATION_TOLERANCE
            )
        ),

        configuration_fingerprint=(
            calculate_json_hash({

                "version": 1,

                "tolerance_seconds": (
                    SYNCHRONIZATION_TOLERANCE
                )
            })
        )
    )

    # -----------------------------------
    # Stage 15: Multimodal PPT
    # -----------------------------------

    multimodal_ppt_path = run_stage(

        job,

        "multimodal_ppt_generation",

        "multimodal_slides.pptx",

        lambda path: generate_ppt(

            combined_notes,

            str(path),

            include_visuals=True
        ),

        json_output=False
    )

    # -----------------------------------
    # Stage 16: Multimodal PDF
    # -----------------------------------

    multimodal_pdf_path = run_stage(

        job,

        "multimodal_pdf_generation",

        "multimodal_notes.pdf",

        lambda path: generate_pdf(

            combined_notes,

            str(path),

            include_visuals=True
        ),

        json_output=False
    )

    return {

        "multimodal_ppt_path": (
            multimodal_ppt_path
        ),

        "multimodal_pdf_path": (
            multimodal_pdf_path
        ),

        "combined_notes_path": str(

            job.get_output_path(
                "combined_notes.json"
            )
        ),

        "visual_statistics": (
            combined_notes["visual_statistics"]
        )
    }


# -----------------------------------
# Complete lecture pipeline
# -----------------------------------

def run_pipeline(
    input_file=None,
    job_id=None,
    mode=None
):

    if job_id is not None:

        if input_file is not None:

            raise ValueError(
                "Provide input_file or job_id, "
                "not both"
            )

        job = JobManager(job_id)
        if mode is not None and mode != job.mode:

            raise ValueError(

                "Cannot change processing mode "
                "when resuming an existing job."
            )

        print(f"Resuming job: {job_id}")

    else:

        if input_file is None:

            raise ValueError(
                "An input file is required"
            )

        job = JobManager.create_job(
            input_file,
            mode=mode if mode is not None else "audio"

        )

    input_file = job.validate_input()

    if job.mode == "multimodal":

        validate_video_streams(input_file)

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

    visual_outputs = {}

    if job.mode == "multimodal":

        visual_outputs = run_visual_pipeline(

            job=job,

            input_file=input_file,

            structured_notes=structured_notes,

            english_transcript=english_transcript
        )

    job.mark_job_completed()

    return {

        "job_id": job.job_id,

        "mode": job.mode,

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
        ),

        **visual_outputs
    }