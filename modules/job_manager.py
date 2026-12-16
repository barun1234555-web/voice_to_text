
import json
import hashlib
import uuid
import re

from pathlib import Path
from datetime import datetime, timezone


JOBS_DIRECTORY = Path("output/jobs")

PIPELINE_VERSION = 2

STAGES = [

    "audio_extraction",

    "audio_chunking",

    "transcription",

    "translation",

    "chunking",

    "knowledge_extraction",

    "knowledge_consolidation",

    "notes_generation",

    "ppt_generation",

    "pdf_generation"
]

VISUAL_STAGES = [

    "video_frame_extraction",

    "frame_filtering",

    "visual_knowledge_extraction",

    "timestamp_synchronization",

    "multimodal_ppt_generation",

    "multimodal_pdf_generation"
]


PROCESSING_MODES = (

    "audio",

    "multimodal"
)


def get_stages_for_mode(mode):

    if mode == "audio":

        return list(STAGES)

    if mode == "multimodal":

        return STAGES + VISUAL_STAGES

    raise ValueError(
        f"Invalid processing mode: {mode}"
    )


def current_time():

    return datetime.now(timezone.utc).isoformat()


def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        while True:

            block = file.read(1024 * 1024)

            if not block:
                break

            sha256.update(block)

    return sha256.hexdigest()


def save_json_atomic(data, file_path):

    file_path = Path(file_path)

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = file_path.with_suffix(
        file_path.suffix + ".tmp"
    )

    temporary_path.write_text(

        json.dumps(
            data,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    temporary_path.replace(file_path)


def load_json(file_path):

    return json.loads(
        Path(file_path).read_text(
            encoding="utf-8"
        )
    )


class JobManager:

    def __init__(self, job_id):

        if not re.fullmatch(
            r"[a-f0-9]{32}",
            job_id
        ):

            raise ValueError("Invalid job ID")

        self.job_id = job_id

        self.job_directory = (
            JOBS_DIRECTORY / job_id
        )

        self.checkpoint_path = (
            self.job_directory / "checkpoint.json"
        )

        if not self.checkpoint_path.exists():

            raise FileNotFoundError(
                f"Job does not exist: {job_id}"
            )

        self.checkpoint = load_json(
            self.checkpoint_path
        )

        self.mode = self.checkpoint.get(
            "mode",
            "audio"
        )

        self.stages = get_stages_for_mode(
            self.mode
        )


    @classmethod
    def create_job(
        cls,
        input_file,
        mode="audio"
    ):

        active_stages = get_stages_for_mode(
            mode
        )

        input_file = Path(input_file).resolve()

        if not input_file.is_file():

            raise FileNotFoundError(input_file)

        if input_file.stat().st_size == 0:

            raise ValueError("Input file is empty")

        job_id = uuid.uuid4().hex

        job_directory = (
            JOBS_DIRECTORY / job_id
        )

        job_directory.mkdir(
            parents=True,
            exist_ok=False
        )

        checkpoint = {

            "job_id": job_id,

            "pipeline_version": PIPELINE_VERSION,

            "mode": mode,

            "input_file": str(input_file),

            "input_sha256": calculate_file_hash(
                input_file
            ),

            "status": "pending",

            "created_at": current_time(),

            "updated_at": current_time(),

            "current_stage": None,

            "error": None,

            "stages": {

                stage: {

                    "status": "pending",

                    "output_file": None,

                    "output_sha256": None,

                    "configuration_fingerprint": None,


                    "completed_at": None
                    


                }

                for stage in active_stages
            }
        }

        save_json_atomic(

            checkpoint,

            job_directory / "checkpoint.json"
        )

        print(f"Created job: {job_id}")

        return cls(job_id)


    def save_checkpoint(self):

        self.checkpoint["updated_at"] = (
            current_time()
        )

        save_json_atomic(

            self.checkpoint,

            self.checkpoint_path
        )


    def get_output_path(self, filename):

        return self.job_directory / filename


    def validate_input(self):

        if self.checkpoint["pipeline_version"] != (
            PIPELINE_VERSION
        ):

            raise ValueError(
                "Pipeline version has changed. "
                "Create a new job."
            )

        input_file = Path(
            self.checkpoint["input_file"]
        )

        if not input_file.is_file():

            raise FileNotFoundError(input_file)

        current_hash = calculate_file_hash(
            input_file
        )

        if current_hash != (
            self.checkpoint["input_sha256"]
        ):

            raise ValueError(
                "Original input file has changed. "
                "Create a new job."
            )

        return input_file



    def is_stage_completed(
        self,
        stage,
        configuration_fingerprint=None
    ):

        stage_data = self.checkpoint["stages"][stage]

        if stage_data["status"] != "completed":

            return False

        if configuration_fingerprint is not None:

            saved_fingerprint = stage_data.get(
                "configuration_fingerprint"
            )

            if saved_fingerprint != configuration_fingerprint:

                return False

        filename = stage_data["output_file"]

        if not filename:

            return False

        output_path = self.get_output_path(
            filename
        )

        if not output_path.is_file():

            return False

        if output_path.stat().st_size == 0:

            return False

        return calculate_file_hash(
            output_path
        ) == stage_data["output_sha256"]



    def invalidate_from(self, stage):

        start_index = self.stages.index(
            stage
        )

        for stage_name in self.stages[start_index:]:

            self.checkpoint["stages"][stage_name] = {

                "status": "pending",

                "output_file": None,

                "output_sha256": None,

                "configuration_fingerprint": None,

                "completed_at": None
            }

        self.checkpoint["status"] = "pending"

        self.checkpoint["current_stage"] = None

        self.checkpoint["error"] = None

        self.save_checkpoint()


    def mark_stage_running(self, stage):

        self.checkpoint["status"] = "running"

        self.checkpoint["current_stage"] = stage

        self.checkpoint["error"] = None

        self.checkpoint["stages"][
            stage
        ]["status"] = "running"

        self.save_checkpoint()



    def mark_stage_completed(
        self,
        stage,
        filename,
        configuration_fingerprint=None
    ):

        output_path = self.get_output_path(
            filename
        )

        if not output_path.is_file():

            raise FileNotFoundError(
                output_path
            )

        if output_path.stat().st_size == 0:

            raise ValueError(
                f"Empty output: {output_path}"
            )

        self.checkpoint["stages"][stage] = {

            "status": "completed",

            "output_file": filename,

            "output_sha256": calculate_file_hash(
                output_path
            ),

            "configuration_fingerprint": (
                configuration_fingerprint
            ),

            "completed_at": current_time()
        }

        self.save_checkpoint()



    def mark_stage_failed(self, stage, error):

        self.checkpoint["status"] = "failed"

        self.checkpoint["current_stage"] = stage

        self.checkpoint["error"] = {

            "type": type(error).__name__,

            "message": str(error)[:1000],

            "timestamp": current_time()
        }

        self.checkpoint["stages"][
            stage
        ]["status"] = "failed"

        self.save_checkpoint()


    def mark_job_completed(self):

        incomplete_stages = [

            stage

            for stage in self.stages

            if self.checkpoint["stages"][stage][
                "status"
            ] != "completed"
        ]

        if incomplete_stages:

            raise RuntimeError(

                "Cannot complete job. "
                f"Incomplete stages: {incomplete_stages}"
            )

        self.checkpoint["status"] = "completed"

        self.checkpoint["current_stage"] = None

        self.checkpoint["error"] = None

        self.save_checkpoint()


    def get_progress(self):

        completed = sum(

            1

            for stage in self.stages

            if self.checkpoint["stages"][stage][
                "status"
            ] == "completed"
        )

        total = len(self.stages)

        return {

            "job_id": self.job_id,

            "mode": self.mode,

            "status": self.checkpoint["status"],

            "completed_stages": completed,

            "total_stages": total,

            "progress_percentage": round(
                completed / total * 100,
                2
            ),

            "current_stage": self.checkpoint[
                "current_stage"
            ]
        }