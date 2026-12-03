
import unittest

from modules.translation_chunker import (

    create_translation_batches,

    validate_batch_coverage
)


def create_test_transcript(
    total_segments,
    words_per_segment=10
):

    return {

        "language": "Hinglish",

        "segments": [

            {

                "start_seconds": index * 5,

                "end_seconds": (index + 1) * 5,

                "text": " ".join(

                    ["word"] * words_per_segment
                )
            }

            for index in range(total_segments)
        ]
    }


class TestTranslationChunker(
    unittest.TestCase
):

    def test_single_batch(self):

        transcript = create_test_transcript(
            5
        )

        result = create_translation_batches(

            transcript,

            max_words=100,

            max_segments=20,

            context_segments=2
        )

        self.assertEqual(
            result["total_batches"],
            1
        )

        self.assertEqual(
            result["total_segments"],
            5
        )

        self.assertEqual(
            result["total_context_words"],
            0
        )


    def test_word_limit(self):

        transcript = create_test_transcript(
            10,
            words_per_segment=10
        )

        result = create_translation_batches(

            transcript,

            max_words=30,

            max_segments=100,

            context_segments=0
        )

        self.assertEqual(
            result["total_batches"],
            4
        )

        counts = [

            batch["target_segment_count"]

            for batch in result["batches"]
        ]

        self.assertEqual(
            counts,
            [3, 3, 3, 1]
        )


    def test_segment_limit(self):

        transcript = create_test_transcript(
            10
        )

        result = create_translation_batches(

            transcript,

            max_words=1000,

            max_segments=4,

            context_segments=0
        )

        counts = [

            batch["target_segment_count"]

            for batch in result["batches"]
        ]

        self.assertEqual(
            counts,
            [4, 4, 2]
        )


    def test_context_segments(self):

        transcript = create_test_transcript(
            9
        )

        result = create_translation_batches(

            transcript,

            max_words=30,

            max_segments=100,

            context_segments=2
        )

        middle_batch = result["batches"][1]

        previous_ids = [

            segment["segment_id"]

            for segment in middle_batch[
                "previous_context"
            ]
        ]

        target_ids = [

            segment["segment_id"]

            for segment in middle_batch[
                "target_segments"
            ]
        ]

        next_ids = [

            segment["segment_id"]

            for segment in middle_batch[
                "next_context"
            ]
        ]

        self.assertEqual(
            previous_ids,
            [1, 2]
        )

        self.assertEqual(
            target_ids,
            [3, 4, 5]
        )

        self.assertEqual(
            next_ids,
            [6, 7]
        )


    def test_complete_segment_coverage(self):

        transcript = create_test_transcript(
            25
        )

        result = create_translation_batches(

            transcript,

            max_words=40,

            max_segments=5,

            context_segments=3
        )

        target_ids = [

            segment["segment_id"]

            for batch in result["batches"]

            for segment in batch[
                "target_segments"
            ]
        ]

        self.assertEqual(

            target_ids,

            list(range(25))
        )


    def test_empty_transcript(self):

        transcript = {

            "language": "English",

            "segments": []
        }

        result = create_translation_batches(
            transcript
        )

        self.assertEqual(
            result["total_batches"],
            0
        )

        self.assertEqual(
            result["total_segments"],
            0
        )


    def test_oversized_segment(self):

        transcript = create_test_transcript(

            2,

            words_per_segment=150
        )

        result = create_translation_batches(

            transcript,

            max_words=100,

            max_segments=10,

            context_segments=0
        )

        self.assertEqual(
            result["total_batches"],
            2
        )

        self.assertEqual(

            result["batches"][0][
                "target_word_count"
            ],

            150
        )


    def test_invalid_configuration(self):

        transcript = create_test_transcript(
            5
        )

        with self.assertRaises(ValueError):

            create_translation_batches(

                transcript,

                max_words=0
            )

        with self.assertRaises(ValueError):

            create_translation_batches(

                transcript,

                max_segments=0
            )

        with self.assertRaises(ValueError):

            create_translation_batches(

                transcript,

                context_segments=-1
            )


    def test_invalid_coverage(self):

        batches = [

            {

                "target_segments": [

                    {"segment_id": 0},

                    {"segment_id": 2}
                ]
            }
        ]

        with self.assertRaises(ValueError):

            validate_batch_coverage(

                batches,

                total_segments=3
            )


    def test_original_transcript_unchanged(self):

        import copy

        transcript = create_test_transcript(
            10
        )

        original = copy.deepcopy(
            transcript
        )

        create_translation_batches(

            transcript,

            max_words=30,

            max_segments=5,

            context_segments=2
        )

        self.assertEqual(
            transcript,
            original
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
