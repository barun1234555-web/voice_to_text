
import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch, Mock

from modules.chunked_transcriber import (

    transcribe_audio_chunks,

    correct_timestamps,

    remove_duplicate_segments,

    determine_language,

    validate_transcript
)


def create_mock_transcript(
    text,
    language="English"
):

    result = Mock()

    result.model_dump.return_value = {

        "language": language,

        "segments": [

            {

                "start_seconds": 0.0,

                "end_seconds": 4.0,

                "text": text
            }
        ]
    }

    return result


def create_test_manifest(directory):

    chunks = []

    for index in range(3):

        audio_path = directory / (

            f"chunk_{index + 1}.wav"
        )

        # Dummy files for fingerprint testing.
        # No real audio processing is performed.

        audio_path.write_bytes(

            f"audio-{index}".encode()
        )

        start = index * 9

        chunks.append({

            "chunk_id": index + 1,

            "start_seconds": start,

            "end_seconds": start + 10,

            "duration_seconds": 10,

            "file_path": str(audio_path)
        })

    return {

        "total_chunks": 3,

        "chunks": chunks
    }


class TestChunkedTranscription(
    unittest.TestCase
):

    # -----------------------------------
    # Timestamp correction
    # -----------------------------------

    def test_timestamp_correction(self):

        transcript = {

            "language": "English",

            "segments": [

                {

                    "start_seconds": 10,

                    "end_seconds": 20,

                    "text": "Test segment"
                }
            ]
        }

        chunk = {

            "chunk_id": 2,

            "start_seconds": 595,

            "duration_seconds": 600
        }

        corrected = correct_timestamps(

            transcript,

            chunk
        )

        self.assertEqual(

            corrected[0]["start_seconds"],

            605
        )

        self.assertEqual(

            corrected[0]["end_seconds"],

            615
        )


    # -----------------------------------
    # Duplicate removal
    # -----------------------------------

    def test_duplicate_removal(self):

        segments = [

            {

                "start_seconds": 595,

                "end_seconds": 599,

                "text": "Operating system",

                "source_chunk_id": 1
            },

            {

                "start_seconds": 595,

                "end_seconds": 599,

                "text": "Operating system",

                "source_chunk_id": 2
            },

            {

                "start_seconds": 599,

                "end_seconds": 605,

                "text": "Memory management",

                "source_chunk_id": 2
            }
        ]

        result = remove_duplicate_segments(
            segments
        )

        self.assertEqual(len(result), 2)


    # -----------------------------------
    # Preserve legitimate repeated text
    # -----------------------------------

    def test_preserve_repeated_text(self):

        segments = [

            {

                "start_seconds": 10,

                "end_seconds": 15,

                "text": "Operating system",

                "source_chunk_id": 1
            },

            {

                "start_seconds": 30,

                "end_seconds": 35,

                "text": "Operating system",

                "source_chunk_id": 2
            }
        ]

        result = remove_duplicate_segments(
            segments
        )

        self.assertEqual(len(result), 2)


    # -----------------------------------
    # Language detection
    # -----------------------------------

    def test_language_detection(self):

        self.assertEqual(

            determine_language(
                ["English", "en"]
            ),

            "English"
        )

        self.assertEqual(

            determine_language(
                ["Hindi", "English"]
            ),

            "Hinglish"
        )

        self.assertEqual(

            determine_language(
                ["Hindi", "hi"]
            ),

            "Hindi"
        )


    # -----------------------------------
    # Invalid timestamps
    # -----------------------------------

    def test_invalid_timestamps(self):

        transcript = {

            "language": "English",

            "segments": [

                {

                    "start_seconds": 15,

                    "end_seconds": 20,

                    "text": "Invalid segment"
                }
            ]
        }

        with self.assertRaises(ValueError):

            validate_transcript(

                transcript,

                chunk_duration=10
            )


    # -----------------------------------
    # Individual checkpoint recovery
    # -----------------------------------

    @patch(
        "modules.chunked_transcriber.get_model_name",
        return_value="test-model"
    )

    @patch(
        "modules.chunked_transcriber.transcribe_audio"
    )

    def test_checkpoint_recovery(
        self,
        mock_transcribe,
        mock_model
    ):

        with tempfile.TemporaryDirectory() as directory:

            root = Path(directory)

            manifest = create_test_manifest(
                root
            )

            cache = root / "cache"

            mock_transcribe.side_effect = [

                create_mock_transcript(
                    "First chunk"
                ),

                create_mock_transcript(
                    "Second chunk"
                ),

                RuntimeError(
                    "Simulated API failure"
                )
            ]

            with self.assertRaises(RuntimeError):

                transcribe_audio_chunks(

                    manifest,

                    cache
                )

            self.assertTrue(

                (cache / "chunk_0001.json").exists()
            )

            self.assertTrue(

                (cache / "chunk_0002.json").exists()
            )

            self.assertFalse(

                (cache / "chunk_0003.json").exists()
            )

            mock_transcribe.reset_mock()

            mock_transcribe.side_effect = None

            mock_transcribe.return_value = (

                create_mock_transcript(
                    "Third chunk"
                )
            )

            result = transcribe_audio_chunks(

                manifest,

                cache
            )

            self.assertEqual(

                mock_transcribe.call_count,

                1
            )

            self.assertEqual(

                len(result["segments"]),

                3
            )

            mock_transcribe.reset_mock()

            transcribe_audio_chunks(

                manifest,

                cache
            )

            mock_transcribe.assert_not_called()


    # -----------------------------------
    # Audio modification invalidates cache
    # -----------------------------------

    @patch(
        "modules.chunked_transcriber.get_model_name",
        return_value="test-model"
    )

    @patch(
        "modules.chunked_transcriber.transcribe_audio"
    )

    def test_cache_invalidation(
        self,
        mock_transcribe,
        mock_model
    ):

        with tempfile.TemporaryDirectory() as directory:

            root = Path(directory)

            manifest = create_test_manifest(
                root
            )

            cache = root / "cache"

            mock_transcribe.return_value = (

                create_mock_transcript(
                    "Test transcription"
                )
            )

            transcribe_audio_chunks(

                manifest,

                cache
            )

            mock_transcribe.reset_mock()

            modified_audio = Path(

                manifest["chunks"][1]["file_path"]
            )

            modified_audio.write_bytes(
                b"modified audio content"
            )

            transcribe_audio_chunks(

                manifest,

                cache
            )

            self.assertEqual(

                mock_transcribe.call_count,

                1
            )

            mock_transcribe.assert_called_once_with(

                str(modified_audio),
                    duration_seconds=10,
                    validation_feedback=None
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
