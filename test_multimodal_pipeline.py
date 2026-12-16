
import unittest

from pathlib import Path

from tempfile import TemporaryDirectory

from unittest.mock import patch

from modules.job_manager import (
    JobManager,
    STAGES,
    VISUAL_STAGES,
    save_json_atomic
)


class TestMultimodalPipeline(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name)

        self.input_file = (
            self.directory / "lecture.mp4"
        )

        self.input_file.write_bytes(
            b"test lecture data"
        )

        patcher = patch(

            "modules.job_manager.JOBS_DIRECTORY",

            self.directory / "jobs"
        )

        patcher.start()

        self.addCleanup(patcher.stop)


    def complete_stage(self, job, stage):

        filename = f"{stage}.json"

        save_json_atomic(

            {"stage": stage},

            job.get_output_path(filename)
        )

        job.mark_stage_completed(

            stage,

            filename
        )


    def test_audio_mode(self):

        job = JobManager.create_job(
            self.input_file
        )

        self.assertEqual(job.mode, "audio")

        self.assertEqual(

            job.get_progress()["total_stages"],

            10
        )


    def test_multimodal_mode(self):

        job = JobManager.create_job(

            self.input_file,

            mode="multimodal"
        )

        self.assertEqual(

            job.get_progress()["total_stages"],

            16
        )


    def test_mode_persistence(self):

        job = JobManager.create_job(

            self.input_file,

            mode="multimodal"
        )

        resumed_job = JobManager(
            job.job_id
        )

        self.assertEqual(

            resumed_job.mode,

            "multimodal"
        )


    def test_multimodal_progress(self):

        job = JobManager.create_job(

            self.input_file,

            mode="multimodal"
        )

        for stage in STAGES:

            self.complete_stage(job, stage)

        self.assertEqual(

            job.get_progress()[
                "progress_percentage"
            ],

            62.5
        )


    def test_visual_invalidation(self):

        job = JobManager.create_job(

            self.input_file,

            mode="multimodal"
        )

        for stage in job.stages:

            self.complete_stage(job, stage)

        job.invalidate_from(
            "visual_knowledge_extraction"
        )

        for stage in STAGES:

            self.assertTrue(

                job.is_stage_completed(stage)
            )

        self.assertFalse(

            job.is_stage_completed(
                "visual_knowledge_extraction"
            )
        )

        self.assertFalse(

            job.is_stage_completed(
                "multimodal_pdf_generation"
            )
        )


    def test_audio_invalidation(self):

        job = JobManager.create_job(

            self.input_file,

            mode="multimodal"
        )

        for stage in job.stages:

            self.complete_stage(job, stage)

        job.invalidate_from("translation")

        self.assertTrue(

            job.is_stage_completed(
                "transcription"
            )
        )

        for stage in VISUAL_STAGES:

            self.assertFalse(

                job.is_stage_completed(stage)
            )


    def test_incomplete_job(self):

        job = JobManager.create_job(

            self.input_file,

            mode="multimodal"
        )

        for stage in STAGES:

            self.complete_stage(job, stage)

        with self.assertRaises(RuntimeError):

            job.mark_job_completed()


    def test_complete_job(self):

        job = JobManager.create_job(

            self.input_file,

            mode="multimodal"
        )

        for stage in job.stages:

            self.complete_stage(job, stage)

        job.mark_job_completed()

        self.assertEqual(

            job.get_progress()["status"],

            "completed"
        )

        self.assertEqual(

            job.get_progress()[
                "progress_percentage"
            ],

            100.0
        )


    def test_legacy_checkpoint(self):

        job = JobManager.create_job(
            self.input_file
        )

        job.checkpoint.pop("mode")

        job.save_checkpoint()

        resumed_job = JobManager(
            job.job_id
        )

        self.assertEqual(

            resumed_job.mode,

            "audio"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
