
import unittest
import tempfile
import wave

from pathlib import Path

from unittest.mock import patch, Mock

from modules import job_manager

from modules.job_manager import JobManager

from modules.pipeline import (

    run_stage,

    validate_saved_audio_chunks
)

from modules.audio_chunker import chunk_audio

from modules.chunked_transcriber import (
    transcribe_audio_chunks
)


def create_test_audio(audio_path):

    sample_rate = 16000

    duration = 12

    with wave.open(
        str(audio_path),
        "wb"
    ) as audio:

        audio.setnchannels(1)

        audio.setsampwidth(2)

        audio.setframerate(sample_rate)

        audio.writeframes(

            b"\x00\x00" *

            sample_rate *

            duration
        )


def mock_transcript(text):

    result = Mock()

    result.model_dump.return_value = {

        "language": "English",

        "segments": [

            {

                "start_seconds": 0.0,

                "end_seconds": 2.0,

                "text": text
            }
        ]
    }

    return result


class TestPipelineIntegration(unittest.TestCase):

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

        self.input_file = (
            self.root / "input.wav"
        )

        create_test_audio(
            self.input_file
        )

        self.job = JobManager.create_job(
            self.input_file
        )

        self.audio_path = self.job.get_output_path(
            "audio.wav"
        )

        self.audio_path.write_bytes(

            self.input_file.read_bytes()
        )

        self.job.mark_stage_completed(

            "audio_extraction",

            "audio.wav"
        )

    def create_chunks(self):

        return run_stage(

            self.job,

            "audio_chunking",

            "audio_chunks.json",

            lambda: chunk_audio(

                self.audio_path,

                self.job.get_output_path(
                    "audio_chunks"
                ),

                chunk_seconds=5,

                overlap_seconds=1
            )
        )

    def validate_chunks(self):

        from modules.audio_chunker import (
            validate_audio_manifest
        )

        with patch(

            "modules.pipeline.validate_audio_manifest",

            side_effect=lambda manifest, audio, directory:
                validate_audio_manifest(

                    manifest,

                    audio,

                    directory,

                    chunk_seconds=5,

                    overlap_seconds=1
                )
        ):

            validate_saved_audio_chunks(

                self.job,

                self.audio_path
            )

    # -----------------------------------
    # Test new pipeline stage
    # -----------------------------------

    def test_audio_chunking_stage(self):

        manifest = self.create_chunks()

        self.assertEqual(

            manifest["total_chunks"],

            3
        )

        self.assertTrue(

            self.job.is_stage_completed(
                "audio_chunking"
            )
        )

        progress = self.job.get_progress()

        self.assertEqual(

            progress["total_stages"],

            10
        )

        self.assertEqual(

            progress["progress_percentage"],

            20.0
        )

    # -----------------------------------
    # Test valid audio chunk reuse
    # -----------------------------------

    def test_valid_chunks_reused(self):

        self.create_chunks()

        self.validate_chunks()

        operation = Mock(

            side_effect=AssertionError(
                "Audio chunking should not rerun"
            )
        )

        run_stage(

            self.job,

            "audio_chunking",

            "audio_chunks.json",

            operation
        )

        operation.assert_not_called()

    # -----------------------------------
    # Test missing audio chunk
    # -----------------------------------

    def test_missing_chunk_invalidates_stage(self):

        manifest = self.create_chunks()

        missing_file = Path(

            manifest["chunks"][1]["file_path"]
        )

        missing_file.unlink()

        self.validate_chunks()

        self.assertFalse(

            self.job.is_stage_completed(
                "audio_chunking"
            )
        )

        self.create_chunks()

        self.assertTrue(
            missing_file.is_file()
        )

    # -----------------------------------
    # Test corrupted audio chunk
    # -----------------------------------

    def test_corrupted_chunk_invalidates_stage(self):

        manifest = self.create_chunks()

        chunk_path = Path(

            manifest["chunks"][0]["file_path"]
        )

        original = chunk_path.read_bytes()

        modified = bytearray(original)

        modified[-1] ^= 1

        chunk_path.write_bytes(modified)

        self.validate_chunks()

        self.assertFalse(

            self.job.is_stage_completed(
                "audio_chunking"
            )
        )

    # -----------------------------------
    # Test transcription recovery
    # -----------------------------------

    @patch(
        "modules.chunked_transcriber.get_model_name",
        return_value="test-model"
    )

    @patch(
        "modules.chunked_transcriber.transcribe_audio"
    )

    def test_transcription_stage_recovery(
        self,
        mock_transcribe,
        mock_model
    ):

        manifest = self.create_chunks()

        cache_directory = self.job.get_output_path(
            "transcription_cache"
        )

        mock_transcribe.side_effect = [

            mock_transcript("First chunk"),

            mock_transcript("Second chunk"),

            RuntimeError(
                "Simulated Gemini failure"
            )
        ]

        with self.assertRaises(RuntimeError):

            run_stage(

                self.job,

                "transcription",

                "transcript.json",

                lambda: transcribe_audio_chunks(

                    manifest,

                    cache_directory
                )
            )

        self.assertEqual(

            self.job.checkpoint["status"],

            "failed"
        )

        self.assertTrue(

            self.job.is_stage_completed(
                "audio_chunking"
            )
        )

        # Simulate restarting the application

        self.job = JobManager(
            self.job.job_id
        )

        self.validate_chunks()

        mock_transcribe.reset_mock()

        mock_transcribe.side_effect = None

        mock_transcribe.return_value = (
            mock_transcript("Third chunk")
        )

        transcript = run_stage(

            self.job,

            "transcription",

            "transcript.json",

            lambda: transcribe_audio_chunks(

                manifest,

                cache_directory
            )
        )

        self.assertEqual(

            mock_transcribe.call_count,

            1
        )

        self.assertEqual(

            len(transcript["segments"]),

            3
        )

        self.assertEqual(

            transcript["segments"][2]["start_seconds"],

            8.0
        )

        self.assertTrue(

            self.job.is_stage_completed(
                "transcription"
            )
        )

        self.assertEqual(

            self.job.get_progress()[
                "progress_percentage"
            ],

            30.0
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
