
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from modules.job_manager import JobManager
from modules.pipeline import run_stage


def main():

    with TemporaryDirectory() as directory:

        root = Path(directory)

        input_file = root / "test_input.txt"

        input_file.write_text(
            "LectureAI checkpoint test",
            encoding="utf-8"
        )

        with patch(
            "modules.job_manager.JOBS_DIRECTORY",
            root / "jobs"
        ):

            job = JobManager.create_job(
                input_file
            )

            calls = {"count": 0}

            def successful_operation():

                calls["count"] += 1

                return {
                    "message": "Test successful"
                }

            def failed_operation():

                raise RuntimeError(
                    "Simulated API failure"
                )

            # Test 1: Complete a stage

            first_result = run_stage(

                job,

                "transcription",

                "transcript.json",

                successful_operation
            )

            assert calls["count"] == 1

            # Test 2: Simulate a failure

            try:

                run_stage(

                    job,

                    "translation",

                    "transcript_english.json",

                    failed_operation
                )

            except RuntimeError:

                print(
                    "\nSimulated failure recorded."
                )

            assert (
                job.checkpoint["status"]
                == "failed"
            )

            # Test 3: Reload checkpoint

            resumed_job = JobManager(
                job.job_id
            )

            second_result = run_stage(

                resumed_job,

                "transcription",

                "transcript.json",

                successful_operation
            )

            assert calls["count"] == 1

            assert first_result == second_result

            print(
                "\nCheckpoint reuse verified."
            )

            # Test 4: Resume failed stage

            run_stage(

                resumed_job,

                "translation",

                "transcript_english.json",

                successful_operation
            )

            assert calls["count"] == 2

            print(
                "Failed stage recovery verified."
            )

            # Test 5: Modify an existing output

            transcript_path = (
                resumed_job.get_output_path(
                    "transcript.json"
                )
            )

            transcript_path.write_text(
                "Corrupted content",
                encoding="utf-8"
            )

            assert not (
                resumed_job.is_stage_completed(
                    "transcription"
                )
            )

            print(
                "Corrupted output detected."
            )

            # Test 6: Regenerate invalid stage

            run_stage(

                resumed_job,

                "transcription",

                "transcript.json",

                successful_operation
            )

            assert calls["count"] == 3

            assert not (
                resumed_job.is_stage_completed(
                    "translation"
                )
            )

            print(
                "Dependent stage invalidation "
                "verified."
            )

            print("\nALL CHECKPOINT TESTS PASSED")


if __name__ == "__main__":

    main()
