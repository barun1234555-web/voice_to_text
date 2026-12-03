
import unittest
import tempfile

from pathlib import Path

from unittest.mock import patch, Mock

from modules import job_manager

from modules.job_manager import JobManager

from modules.pipeline import run_stage

from modules.chunked_translator import (

    translate_transcript_chunked,

    get_translation_configuration_fingerprint
)


def create_test_transcript():

    return {

        "language": "Hinglish",

        "segments": [

            {

                "start_seconds": index * 5,

                "end_seconds": (index + 1) * 5,

                "text": f"Original segment {index}"
            }

            for index in range(6)
        ]
    }


def mock_translation(
    client,
    model_name,
    batch
):

    return [

        {

            "segment_id": segment["segment_id"],

            "text": (

                f"Translated segment "

                f"{segment['segment_id']}"
            )
        }

        for segment in batch["target_segments"]
    ]


class TestTranslationIntegration(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.temp.cleanup
        )

        self.root = Path(
            self.temp.name
        )

        directory_patch = patch.object(

            job_manager,

            "JOBS_DIRECTORY",

            self.root / "jobs"
        )

        directory_patch.start()

        self.addCleanup(
            directory_patch.stop
        )

        input_file = self.root / "input.txt"

        input_file.write_text(

            "Test lecture",

            encoding="utf-8"
        )

        self.job = JobManager.create_job(
            input_file
        )

        self.transcript = create_test_transcript()

        self.cache = self.job.get_output_path(
            "translation_cache"
        )

        patches = [

            patch(
                "modules.chunked_translator.get_model_name",
                return_value="test-model"
            ),

            patch(
                "modules.chunked_translator.get_gemini_client"
            ),

            patch(
                "modules.chunked_translator.DEFAULT_MAX_WORDS",
                100
            ),

            patch(
                "modules.chunked_translator.DEFAULT_MAX_SEGMENTS",
                2
            ),

            patch(
                "modules.chunked_translator.DEFAULT_CONTEXT_SEGMENTS",
                1
            )
        ]

        for item in patches:

            item.start()

            self.addCleanup(
                item.stop
            )


    def run_translation(self):

        fingerprint = (
            get_translation_configuration_fingerprint(
                self.transcript
            )
        )

        return run_stage(

            self.job,

            "translation",

            "transcript_english.json",

            lambda: translate_transcript_chunked(

                self.transcript,

                self.cache,

                delay_seconds=0
            ),

            configuration_fingerprint=fingerprint
        )


    # -----------------------------------
    # Complete translation stage
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )

    def test_translation_stage(
        self,
        mock_translate
    ):

        result = self.run_translation()

        self.assertEqual(

            mock_translate.call_count,

            3
        )

        self.assertEqual(

            result["language"],

            "English"
        )

        fingerprint = (
            get_translation_configuration_fingerprint(
                self.transcript
            )
        )

        self.assertTrue(

            self.job.is_stage_completed(

                "translation",

                configuration_fingerprint=fingerprint
            )
        )


    # -----------------------------------
    # Complete stage reuse
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )

    def test_completed_stage_reuse(
        self,
        mock_translate
    ):

        first = self.run_translation()

        mock_translate.reset_mock()

        self.job = JobManager(
            self.job.job_id
        )

        second = self.run_translation()

        self.assertEqual(
            first,
            second
        )

        mock_translate.assert_not_called()


    # -----------------------------------
    # Recover failed translation stage
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch"
    )

    def test_failed_stage_recovery(
        self,
        mock_translate
    ):

        def simulate_failure(
            client,
            model_name,
            batch
        ):

            if batch["batch_id"] == 3:

                raise RuntimeError(
                    "Simulated API failure"
                )

            return mock_translation(

                client,

                model_name,

                batch
            )

        mock_translate.side_effect = (
            simulate_failure
        )

        with self.assertRaises(RuntimeError):

            self.run_translation()

        self.assertEqual(

            self.job.checkpoint["status"],

            "failed"
        )

        self.job = JobManager(
            self.job.job_id
        )

        mock_translate.reset_mock()

        mock_translate.side_effect = (
            mock_translation
        )

        result = self.run_translation()

        self.assertEqual(

            mock_translate.call_count,

            1
        )

        self.assertEqual(

            len(result["segments"]),

            6
        )

        self.assertTrue(

            self.job.is_stage_completed(
                "translation"
            )
        )


    # -----------------------------------
    # Recover deleted final transcript
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )

    def test_deleted_output_recovery(
        self,
        mock_translate
    ):

        first = self.run_translation()

        output_path = self.job.get_output_path(
            "transcript_english.json"
        )

        output_path.unlink()

        mock_translate.reset_mock()

        second = self.run_translation()

        self.assertTrue(
            output_path.is_file()
        )

        self.assertEqual(
            first,
            second
        )

        mock_translate.assert_not_called()


    # -----------------------------------
    # Prompt change invalidates translation
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )

    def test_prompt_change(
        self,
        mock_translate
    ):

        self.run_translation()

        mock_translate.reset_mock()

        with patch(

            "modules.chunked_translator.TRANSLATION_PROMPT",

            "Updated translation prompt"
        ):

            self.run_translation()

        self.assertEqual(

            mock_translate.call_count,

            3
        )


    # -----------------------------------
    # Model change invalidates translation
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )

    def test_model_change(
        self,
        mock_translate
    ):

        self.run_translation()

        mock_translate.reset_mock()

        with patch(

            "modules.chunked_translator.get_model_name",

            return_value="different-model"
        ):

            self.run_translation()

        self.assertEqual(

            mock_translate.call_count,

            3
        )


    # -----------------------------------
    # Downstream stage invalidation
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )

    def test_downstream_invalidation(
        self,
        mock_translate
    ):

        self.run_translation()

        run_stage(

            self.job,

            "chunking",

            "chunks.json",

            lambda: {"test": "chunks"}
        )

        self.assertTrue(

            self.job.is_stage_completed(
                "chunking"
            )
        )

        with patch(

            "modules.chunked_translator.TRANSLATION_PROMPT",

            "New prompt"
        ):

            self.run_translation()

        self.assertFalse(

            self.job.is_stage_completed(
                "chunking"
            )
        )


    # -----------------------------------
    # English lecture skips Gemini
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch"
    )

    def test_english_lecture(
        self,
        mock_translate
    ):

        self.transcript["language"] = "English"

        result = self.run_translation()

        self.assertEqual(

            result,

            self.transcript
        )

        mock_translate.assert_not_called()

        self.assertFalse(
            self.cache.exists()
        )


    # -----------------------------------
    # English translation is model independent
    # -----------------------------------

    def test_english_fingerprint(self):

        self.transcript["language"] = "English"

        original = (
            get_translation_configuration_fingerprint(
                self.transcript
            )
        )

        with patch(

            "modules.chunked_translator.get_model_name",

            return_value="another-model"
        ):

            modified = (
                get_translation_configuration_fingerprint(
                    self.transcript
                )
            )

        self.assertEqual(

            original,

            modified
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
