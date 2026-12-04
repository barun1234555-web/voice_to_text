
import logging
import shutil
import uuid

from pathlib import Path
from threading import Lock

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    BackgroundTasks,
    HTTPException
)

from fastapi.responses import FileResponse

from pydantic import BaseModel

from modules.pipeline import run_pipeline

from modules.job_manager import (
    JobManager,
    load_json,
    current_time
)

from modules.youtube_downloader import (
    download_youtube_audio,
    validate_youtube_url
)



import os
import secrets
import base64
import binascii

from fastapi import Request
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

load_dotenv()


# -----------------------------------
# Application configuration
# -----------------------------------

api = FastAPI(
    title="LectureAI API",
    version="1.0.0",
    description=(
        "Generate educational notes and "
        "presentations from lectures."
    )
)

logger = logging.getLogger(__name__)

UPLOAD_DIRECTORY = Path(
    "input/uploads"
).resolve()

UPLOAD_DIRECTORY.mkdir(
    parents=True,
    exist_ok=True
)

MAX_UPLOAD_BYTES = 500 * 1024 * 1024

ALLOWED_EXTENSIONS = {

    ".mp4",
    ".mkv",
    ".webm",
    ".mov",
    ".avi",
    ".mp3",
    ".wav",
    ".m4a",
    ".aac",
    ".flac",
    ".ogg"
}

# Allow only one active processing job
# in this server process.

processing_lock = Lock()


# -----------------------------------
# Request schema
# -----------------------------------

class YouTubeRequest(BaseModel):

    url: str

    permission_confirmed: bool = False


# -----------------------------------
# Reserve processing slot
# -----------------------------------

def reserve_processing_slot():

    if not processing_lock.acquire(
        blocking=False
    ):

        raise HTTPException(

            status_code=409,

            detail=(
                "Another lecture is currently "
                "being processed. Try again later."
            )
        )


# -----------------------------------
# Retrieve existing job
# -----------------------------------

def get_job(job_id):

    try:

        return JobManager(job_id)

    except ValueError:

        raise HTTPException(

            status_code=400,

            detail="Invalid job ID"
        )

    except FileNotFoundError:

        raise HTTPException(

            status_code=404,

            detail="Job not found"
        )


# -----------------------------------
# Background pipeline execution
# -----------------------------------

def process_job(job_id):

    try:

        run_pipeline(
            job_id=job_id
        )

    except Exception as error:

        logger.exception(
            "Lecture processing failed: %s",
            job_id
        )

        # Handle failures occurring outside
        # the existing run_stage() function.

        try:

            job = JobManager(job_id)

            if job.checkpoint["status"] != "failed":

                job.checkpoint["status"] = "failed"

                job.checkpoint["error"] = {

                    "type": type(error).__name__,

                    "message": str(error)[:1000],

                    "timestamp": current_time()
                }

                job.save_checkpoint()

        except Exception:

            logger.exception(
                "Could not update failed job"
            )

    finally:

        processing_lock.release()


# -----------------------------------
# Health endpoint
# -----------------------------------

@api.get("/health")

def health():

    return {

        "status": "healthy",

        "service": "LectureAI",

        "processing": processing_lock.locked()
    }


# -----------------------------------
# Upload lecture
# -----------------------------------

@api.post("/jobs", status_code=202)

def create_upload_job(

    background_tasks: BackgroundTasks,

    file: UploadFile = File(...)
):

    extension = Path(
        file.filename or ""
    ).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:

        raise HTTPException(

            status_code=400,

            detail="Unsupported file format"
        )

    reserve_processing_slot()

    upload_directory = (

        UPLOAD_DIRECTORY
        / uuid.uuid4().hex
    )

    try:

        upload_directory.mkdir(
            parents=True,
            exist_ok=False
        )

        input_path = (
            upload_directory
            / f"lecture{extension}"
        )

        total_bytes = 0

        with input_path.open("wb") as destination:

            while True:

                chunk = file.file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                total_bytes += len(chunk)

                if total_bytes > MAX_UPLOAD_BYTES:

                    raise HTTPException(

                        status_code=413,

                        detail=(
                            "Maximum upload size "
                            "is 500 MiB"
                        )
                    )

                destination.write(chunk)

        if total_bytes == 0:

            raise HTTPException(

                status_code=400,

                detail="Uploaded file is empty"
            )

        job = JobManager.create_job(
            input_path
        )

        background_tasks.add_task(

            process_job,

            job.job_id
        )

        return {

            "job_id": job.job_id,

            "status": "pending",

            "message": (
                "Lecture uploaded successfully"
            )
        }

    except HTTPException:

        shutil.rmtree(
            upload_directory,
            ignore_errors=True
        )

        processing_lock.release()

        raise

    except Exception:

        logger.exception(
            "Could not create upload job"
        )

        shutil.rmtree(
            upload_directory,
            ignore_errors=True
        )

        processing_lock.release()

        raise HTTPException(

            status_code=500,

            detail="Could not create lecture job"
        )

    finally:

        file.file.close()


# -----------------------------------
# YouTube lecture
# -----------------------------------

@api.post("/jobs/youtube", status_code=202)

def create_youtube_job(

    request: YouTubeRequest,

    background_tasks: BackgroundTasks
):

    if not request.permission_confirmed:

        raise HTTPException(

            status_code=400,

            detail=(
                "Confirm that you have permission "
                "to download and process this video"
            )
        )

    try:

        url = validate_youtube_url(
            request.url
        )

    except ValueError as error:

        raise HTTPException(

            status_code=400,

            detail=str(error)
        )

    reserve_processing_slot()

    download_directory = (

        UPLOAD_DIRECTORY
        / uuid.uuid4().hex
    )

    try:

        audio_path = download_youtube_audio(

            url,

            download_directory
        )

        job = JobManager.create_job(
            audio_path
        )

        background_tasks.add_task(

            process_job,

            job.job_id
        )

        return {

            "job_id": job.job_id,

            "status": "pending",

            "message": (
                "YouTube audio downloaded successfully"
            )
        }

    except Exception:

        logger.exception(
            "YouTube download failed"
        )

        shutil.rmtree(

            download_directory,

            ignore_errors=True
        )

        processing_lock.release()

        raise HTTPException(

            status_code=422,

            detail=(
                "Could not download YouTube audio. "
                "Check the video URL, availability "
                "and duration."
            )
        )


# -----------------------------------
# Job progress
# -----------------------------------

@api.get("/jobs/{job_id}")

def job_status(job_id: str):

    job = get_job(job_id)

    progress = job.get_progress()

    progress["created_at"] = (
        job.checkpoint["created_at"]
    )

    progress["updated_at"] = (
        job.checkpoint["updated_at"]
    )

    progress["stages"] = {

        stage: data["status"]

        for stage, data in
        job.checkpoint["stages"].items()
    }

    progress["error"] = (

        "Lecture processing failed. "
        "Check the server logs."

        if job.checkpoint["error"]

        else None
    )

    return progress


# -----------------------------------
# Resume an existing job
# -----------------------------------

@api.post(
    "/jobs/{job_id}/resume",
    status_code=202
)

def resume_job(

    job_id: str,

    background_tasks: BackgroundTasks
):

    reserve_processing_slot()

    try:

        job = get_job(job_id)

        if job.checkpoint["status"] == "completed":

            raise HTTPException(

                status_code=409,

                detail="Job is already completed"
            )

        job.validate_input()

        job.checkpoint["status"] = "pending"

        job.checkpoint["error"] = None

        job.save_checkpoint()

        background_tasks.add_task(

            process_job,

            job.job_id
        )

        return {

            "job_id": job.job_id,

            "status": "pending",

            "message": "Job scheduled for resuming"
        }

    except HTTPException:

        processing_lock.release()

        raise

    except (ValueError, FileNotFoundError):

        processing_lock.release()

        raise HTTPException(

            status_code=409,

            detail="Original job input is unavailable or invalid"
        )

    except Exception:

        processing_lock.release()

        logger.exception(
            "Could not resume job"
        )

        raise HTTPException(

            status_code=500,

            detail="Could not resume job"
        )


# -----------------------------------
# Validate completed output
# -----------------------------------

def get_completed_output(

    job_id,

    stage,

    filename
):

    job = get_job(job_id)

    if not job.is_stage_completed(stage):

        raise HTTPException(

            status_code=409,

            detail=(
                "Requested output is not ready "
                "or is invalid"
            )
        )

    output_path = job.get_output_path(
        filename
    )

    if not output_path.is_file():

        raise HTTPException(

            status_code=404,

            detail="Output file not found"
        )

    return output_path


# -----------------------------------
# Structured notes
# -----------------------------------

@api.get("/jobs/{job_id}/notes")

def get_notes(job_id: str):

    output_path = get_completed_output(

        job_id,

        "notes_generation",

        "structured_notes.json"
    )

    return load_json(output_path)


# -----------------------------------
# English transcript
# -----------------------------------

@api.get("/jobs/{job_id}/transcript")

def get_transcript(job_id: str):

    output_path = get_completed_output(

        job_id,

        "translation",

        "transcript_english.json"
    )

    return load_json(output_path)


# -----------------------------------
# Download PDF
# -----------------------------------

@api.get("/jobs/{job_id}/download/pdf")

def download_pdf(job_id: str):

    output_path = get_completed_output(

        job_id,

        "pdf_generation",

        "lecture_notes.pdf"
    )

    return FileResponse(

        path=output_path,

        filename="lecture_notes.pdf",

        media_type="application/pdf"
    )


# -----------------------------------
# Download PowerPoint
# -----------------------------------

@api.get("/jobs/{job_id}/download/ppt")

def download_ppt(job_id: str):

    output_path = get_completed_output(

        job_id,

        "ppt_generation",

        "lecture_slides.pptx"
    )

    return FileResponse(

        path=output_path,

        filename="lecture_slides.pptx",

        media_type=(
            "application/vnd.openxmlformats-"
            "officedocument.presentationml.presentation"
        )
    )


from fastapi.staticfiles import StaticFiles


# -----------------------------------
# Production application
# -----------------------------------

app = FastAPI(
    title="LectureAI",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)

app.mount("/api", api)


FRONTEND_DIRECTORY = (
    Path(__file__).resolve().parent
    / "frontend"
    / "dist"
)


if FRONTEND_DIRECTORY.is_dir():

    app.mount(

        "/",

        StaticFiles(

            directory=str(FRONTEND_DIRECTORY),

            html=True
        ),

        name="frontend"
    )

else:

    @app.get("/")
    def frontend_unavailable():

        return {

            "service": "LectureAI",

            "message": "Frontend has not been built",

            "api_docs": "/api/docs"
        }



@app.middleware("http")
async def protect_application(request: Request, call_next):

    username = os.getenv("APP_USERNAME")
    password = os.getenv("APP_PASSWORD")

    # Allow Render to perform health checks
    if request.url.path == "/api/health":
        return await call_next(request)

    # Allow local development without authentication
    if not username and not password:

        if os.getenv("APP_ENV") != "production":
            return await call_next(request)

    authorization = request.headers.get(
        "Authorization", ""
    )

    if username and password and authorization.startswith("Basic "):

        try:

            encoded = authorization.split(" ", 1)[1]

            decoded = base64.b64decode(
                encoded,
                validate=True
            ).decode("utf-8")

            supplied_username, supplied_password = (
                decoded.split(":", 1)
            )

            username_valid = secrets.compare_digest(
                supplied_username.encode("utf-8"),
                username.encode("utf-8")
            )

            password_valid = secrets.compare_digest(
                supplied_password.encode("utf-8"),
                password.encode("utf-8")
            )

            if username_valid and password_valid:
                return await call_next(request)

        except (ValueError, UnicodeError, binascii.Error):
            pass

    return JSONResponse(

        status_code=401,

        content={
            "detail": "Authentication required"
        },

        headers={
            "WWW-Authenticate": 'Basic realm="LectureAI"'
        }
    )