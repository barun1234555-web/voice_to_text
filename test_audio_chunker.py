
import unittest
import tempfile
import wave

from pathlib import Path

from modules.audio_chunker import (
    calculate_chunk_boundaries,
    get_audio_duration,
    chunk_audio
)


class TestAudioChunker(unittest.TestCase):

    def test_short_audio(self):

        chunks = calculate_chunk_boundaries(

            duration=120,

            chunk_seconds=600,

            overlap_seconds=5
        )

        self.assertEqual(len(chunks), 1)

        self.assertEqual(
            chunks[0]["start_seconds"],
            0
        )

        self.assertEqual(
            chunks[0]["end_seconds"],
            120
        )


    def test_multiple_chunks(self):

        chunks = calculate_chunk_boundaries(

            duration=1500,

            chunk_seconds=600,

            overlap_seconds=5
        )

        self.assertEqual(len(chunks), 3)

        self.assertEqual(
            chunks[1]["start_seconds"],
            595
        )

        self.assertEqual(
            chunks[2]["start_seconds"],
            1190
        )

        self.assertEqual(
            chunks[-1]["end_seconds"],
            1500
        )


    def test_exact_duration(self):

        chunks = calculate_chunk_boundaries(

            duration=600,

            chunk_seconds=600,

            overlap_seconds=5
        )

        self.assertEqual(len(chunks), 1)


    def test_no_overlap(self):

        chunks = calculate_chunk_boundaries(

            duration=1200,

            chunk_seconds=600,

            overlap_seconds=0
        )

        self.assertEqual(len(chunks), 2)

        self.assertEqual(
            chunks[1]["start_seconds"],
            600
        )


    def test_invalid_overlap(self):

        with self.assertRaises(ValueError):

            calculate_chunk_boundaries(

                duration=1200,

                chunk_seconds=600,

                overlap_seconds=600
            )


    def test_invalid_chunk_duration(self):

        with self.assertRaises(ValueError):

            calculate_chunk_boundaries(

                duration=1200,

                chunk_seconds=0,

                overlap_seconds=5
            )


    def test_invalid_audio_duration(self):

        with self.assertRaises(ValueError):

            calculate_chunk_boundaries(

                duration=0,

                chunk_seconds=600,

                overlap_seconds=5
            )


    def test_actual_audio_chunking(self):

        with tempfile.TemporaryDirectory() as directory:

            root = Path(directory)

            audio_path = root / "test_audio.wav"

            output_directory = root / "chunks"

            # Generate 12 seconds of silent audio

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

            actual_duration = get_audio_duration(
                audio_path
            )

            self.assertAlmostEqual(

                actual_duration,

                12,

                places=2
            )

            result = chunk_audio(

                audio_path,

                output_directory,

                chunk_seconds=5,

                overlap_seconds=1
            )

            self.assertEqual(

                result["total_chunks"],

                3
            )

            expected_durations = [5, 5, 4]

            for chunk, expected in zip(

                result["chunks"],

                expected_durations
            ):

                chunk_path = Path(
                    chunk["file_path"]
                )

                self.assertTrue(
                    chunk_path.is_file()
                )

                self.assertAlmostEqual(

                    get_audio_duration(chunk_path),

                    expected,

                    places=2
                )


if __name__ == "__main__":

    unittest.main(verbosity=2)
