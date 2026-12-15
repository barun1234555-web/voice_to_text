
import json
import unittest
import tempfile

from pathlib import Path

from unittest.mock import patch

from modules.ai.base_provider import AITask

from modules.chunked_translator import (
    translate_transcript_chunked,
    translate_batch,
    validate_translation,
    create_batch_fingerprint,
    merge_translated_segments,
    TranslationResponse,
    TRANSLATION_PROMPT
)
from modules.translation_chunker import (
    create_translation_batches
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


def create_test_batches(transcript , **kwargs):

    return create_translation_batches(

        transcript,

        max_words=100,

        max_segments=2,

        context_segments=1
    )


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


class TestChunkedTranslation(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.temp.cleanup
        )

        self.cache = Path(
            self.temp.name
        ) / "translation_cache"

        self.transcript = create_test_transcript()

        configuration_patch = patch(

            "modules.chunked_translator.get_ai_configuration_fingerprint",

            return_value="test-configuration"
        )

        self.mock_configuration = configuration_patch.start()

        self.addCleanup(
            configuration_patch.stop
        )

        generation_patch = patch(

            "modules.chunked_translator.generate_structured_response",

            side_effect=AssertionError(
                "Unexpected AI generation call"
            )
        )

        self.mock_generate = generation_patch.start()

        self.addCleanup(
            generation_patch.stop
        )

        batch_patch = patch(

            "modules.chunked_translator.create_translation_batches",

            side_effect=create_test_batches
        )

        batch_patch.start()

        self.addCleanup(
            batch_patch.stop
        )


    # -----------------------------------
    # English lectures skip translation
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch"
    )
    def test_english_skip(
        self,
        mock_translate
    ):

        self.transcript["language"] = "English"

        result = translate_transcript_chunked(

            self.transcript,

            self.cache,

            delay_seconds=0
        )

        self.assertEqual(
            result,
            self.transcript
        )

        mock_translate.assert_not_called()

        self.mock_generate.assert_not_called()

        self.mock_configuration.assert_not_called()


    # -----------------------------------
    # Validate segment IDs
    # -----------------------------------

    def test_translation_validation(self):

        targets = [

            {"segment_id": 0},

            {"segment_id": 1}
        ]

        valid = [

            {"segment_id": 0, "text": "First"},

            {"segment_id": 1, "text": "Second"}
        ]

        validate_translation(
            valid,
            targets
        )

        invalid_responses = [

            valid[:1],

            [valid[1], valid[0]],

            [valid[0], valid[0]],

            valid + [

                {
                    "segment_id": 2,
                    "text": "Context"
                }
            ],

            [

                {"segment_id": 0, "text": ""},

                valid[1]
            ]
        ]

        for response in invalid_responses:

            with self.subTest(response=response):

                with self.assertRaises(ValueError):

                    validate_translation(

                        response,

                        targets
                    )


    # -----------------------------------
    # Preserve original timestamps
    # -----------------------------------

    def test_timestamp_preservation(self):

        translated = [

            {

                "segment_id": index,

                "text": f"Translated {index}"
            }

            for index in range(6)
        ]

        result = merge_translated_segments(

            self.transcript,

            translated
        )

        self.assertEqual(

            result["language"],

            "English"
        )

        self.assertEqual(

            result["source_language"],

            "Hinglish"
        )

        for original, final in zip(

            self.transcript["segments"],

            result["segments"]
        ):

            self.assertEqual(

                original["start_seconds"],

                final["start_seconds"]
            )

            self.assertEqual(

                original["end_seconds"],

                final["end_seconds"]
            )


    # -----------------------------------
    # Validate actual API response parsing
    # -----------------------------------

    def test_translate_batch(self):

        batch = create_test_batches(
            self.transcript
        )["batches"][0]

        response = TranslationResponse(

            segments=[

                {
                    "segment_id": 0,
                    "text": "First translation"
                },

                {
                    "segment_id": 1,
                    "text": "Second translation"
                }
            ]
        )

        self.mock_generate.side_effect = None

        self.mock_generate.return_value = response

        result = translate_batch(

            None,

            "test-configuration",

            batch
        )

        self.assertEqual(

            result,

            [
                {
                    "segment_id": 0,
                    "text": "First translation"
                },
                {
                    "segment_id": 1,
                    "text": "Second translation"
                }
            ]
        )

        self.mock_generate.assert_called_once()

        request = self.mock_generate.call_args.kwargs

        self.assertEqual(
            request["task"],
            AITask.TRANSLATION
        )

        self.assertEqual(
            request["prompt"],
            TRANSLATION_PROMPT
        )

        self.assertEqual(
            request["response_schema"],
            TranslationResponse
        )

        self.assertEqual(
            request["temperature"],
            0.0
        )

        input_data = json.loads(
            request["text"]
        )

        self.assertEqual(
            input_data["target_segments"],
            batch["target_segments"]
        )

        self.assertEqual(
            input_data["previous_context"],
            batch["previous_context"]
        )

        self.assertEqual(
            input_data["next_context"],
            batch["next_context"]
        )


    # -----------------------------------
    # Complete translation
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )

    def test_complete_translation(
        self,
        mock_translate
    ):

        result = translate_transcript_chunked(

            self.transcript,

            self.cache,

            delay_seconds=0
        )

        self.assertEqual(

            mock_translate.call_count,

            3
        )

        self.assertEqual(

            len(result["segments"]),

            6
        )

        self.assertEqual(

            len(list(self.cache.glob("*.json"))),

            3
        )


    # -----------------------------------
    # Individual checkpoint recovery
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch"
    )

    def test_checkpoint_recovery(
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

            translate_transcript_chunked(

                self.transcript,

                self.cache,

                delay_seconds=0
            )

        self.assertTrue(

            (self.cache / "batch_0001.json").exists()
        )

        self.assertTrue(

            (self.cache / "batch_0002.json").exists()
        )

        self.assertFalse(

            (self.cache / "batch_0003.json").exists()
        )

        mock_translate.reset_mock()

        mock_translate.side_effect = (
            mock_translation
        )

        result = translate_transcript_chunked(

            self.transcript,

            self.cache,

            delay_seconds=0
        )

        self.assertEqual(

            mock_translate.call_count,

            1
        )

        self.assertEqual(

            len(result["segments"]),

            6
        )


    # -----------------------------------
    # All batches already cached
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )
    def test_complete_cache_reuse(
        self,
        mock_translate
    ):

        translate_transcript_chunked(

            self.transcript,

            self.cache,

            delay_seconds=0
        )

        mock_translate.reset_mock()

        self.mock_generate.reset_mock()

        translate_transcript_chunked(

            self.transcript,

            self.cache,

            delay_seconds=0
        )

        mock_translate.assert_not_called()

        self.mock_generate.assert_not_called()


    # -----------------------------------
    # Corrupted cache detection
    # -----------------------------------

    @patch(
        "modules.chunked_translator.translate_batch",
        side_effect=mock_translation
    )

    def test_corrupted_cache(
        self,
        mock_translate
    ):

        translate_transcript_chunked(

            self.transcript,

            self.cache,

            delay_seconds=0
        )

        cache_path = (
            self.cache / "batch_0002.json"
        )

        cached = json.loads(

            cache_path.read_text(
                encoding="utf-8"
            )
        )

        cached["translated_segments"][0]["text"] = (

            "Corrupted translation"
        )

        cache_path.write_text(

            json.dumps(cached),

            encoding="utf-8"
        )

        mock_translate.reset_mock()

        translate_transcript_chunked(

            self.transcript,

            self.cache,

            delay_seconds=0
        )

        self.assertEqual(

            mock_translate.call_count,

            1
        )


    # -----------------------------------
    # Context changes invalidate cache
    # -----------------------------------

    def test_context_fingerprint(self):

        batch = create_test_batches(

            self.transcript

        )["batches"][1]

        original = create_batch_fingerprint(

            batch,

            "test-model"
        )

        batch["previous_context"][0]["text"] = (

            "Modified context"
        )

        modified = create_batch_fingerprint(

            batch,

            "test-model"
        )

        self.assertNotEqual(

            original,

            modified
        )


    # -----------------------------------
    # Prompt changes invalidate cache
    # -----------------------------------

    def test_prompt_fingerprint(self):

        batch = create_test_batches(

            self.transcript

        )["batches"][0]

        original = create_batch_fingerprint(

            batch,

            "test-model"
        )

        with patch(

            "modules.chunked_translator.TRANSLATION_PROMPT",

            "Modified translation prompt"
        ):

            modified = create_batch_fingerprint(

                batch,

                "test-model"
            )

        self.assertNotEqual(

            original,

            modified
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
