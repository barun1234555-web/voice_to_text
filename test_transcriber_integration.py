
import unittest

from pathlib import Path

from tempfile import TemporaryDirectory

from unittest.mock import patch

from modules.ai.base_provider import AITask

from modules.transcriber import (
    Segment,
    Transcript,
    transcribe_audio
)


MODULE = "modules.transcriber"


class TestTranscriberIntegration(unittest.TestCase):

    def setUp(self):

        self.directory = TemporaryDirectory()

        self.addCleanup(
            self.directory.cleanup
        )

        self.audio_path = (

            Path(self.directory.name)

            / "lecture.wav"
        )

        self.audio_path.write_bytes(
            b"mock audio"
        )

        self.transcript = Transcript(

            language="Hinglish",

            segments=[

                Segment(

                    start_seconds=0.0,

                    end_seconds=5.0,

                    text="Operating System एक system software है।"
                )
            ]
        )

    @patch(MODULE + ".generate_structured_response")
    def test_transcription(self, mock_generate):

        mock_generate.return_value = (
            self.transcript
        )

        result = transcribe_audio(
            self.audio_path
        )

        self.assertEqual(
            result,
            self.transcript
        )

        mock_generate.assert_called_once()

    @patch(MODULE + ".generate_structured_response")
    def test_request_configuration(
        self,
        mock_generate
    ):

        mock_generate.return_value = (
            self.transcript
        )

        transcribe_audio(self.audio_path)

        request = mock_generate.call_args.kwargs

        self.assertEqual(
            request["task"],
            AITask.TRANSCRIPTION
        )

        self.assertEqual(
            request["response_schema"],
            Transcript
        )

        self.assertEqual(
            request["temperature"],
            0.0
        )

        media = request["media"][0]

        self.assertEqual(
            media.file_path,
            self.audio_path
        )

        self.assertEqual(
            media.mime_type,
            "audio/wav"
        )

        self.assertIsNone(
            media.start_seconds
        )

    @patch(MODULE + ".generate_structured_response")
    def test_duration_constraint(
        self,
        mock_generate
    ):

        mock_generate.return_value = (
            self.transcript
        )

        transcribe_audio(

            self.audio_path,

            duration_seconds=600
        )

        prompt = (
            mock_generate.call_args.kwargs["prompt"]
        )

        self.assertIn(
            "600.000000",
            prompt
        )

    @patch(MODULE + ".generate_structured_response")
    def test_validation_feedback(
        self,
        mock_generate
    ):

        mock_generate.return_value = (
            self.transcript
        )

        transcribe_audio(

            self.audio_path,

            validation_feedback=(
                "Segment starts outside audio chunk"
            )
        )

        prompt = (
            mock_generate.call_args.kwargs["prompt"]
        )

        self.assertIn(

            "Segment starts outside audio chunk",

            prompt
        )

    @patch(MODULE + ".generate_structured_response")
    def test_missing_audio(self, mock_generate):

        with self.assertRaises(FileNotFoundError):

            transcribe_audio(

                Path(self.directory.name)

                / "missing.wav"
            )

        mock_generate.assert_not_called()

    @patch(MODULE + ".generate_structured_response")
    def test_unsupported_audio(self, mock_generate):

        unsupported = (

            Path(self.directory.name)

            / "lecture.txt"
        )

        unsupported.write_text("example")

        with self.assertRaises(ValueError):

            transcribe_audio(unsupported)

        mock_generate.assert_not_called()

    @patch(MODULE + ".generate_structured_response")
    def test_provider_failure(self, mock_generate):

        mock_generate.side_effect = RuntimeError(
            "Simulated provider failure"
        )

        with self.assertRaises(RuntimeError):

            transcribe_audio(self.audio_path)


if __name__ == "__main__":

    unittest.main(verbosity=2)
