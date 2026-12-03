
import json
import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch

from modules import job_manager

from modules.job_manager import JobManager

from modules.pipeline import run_stage

from modules.knowledge_extractor import (

    extract_knowledge,

    validate_chunk_knowledge,

    create_knowledge_chunk_fingerprint,

    get_knowledge_configuration_fingerprint
)


def create_test_chunks():

    chunks = []

    for index in range(3):

        start = index * 10

        end = start + 10

        chunks.append({

            "chunk_id": index + 1,

            "start_seconds": start,

            "end_seconds": end,

            "word_count": 3,

            "text": f"Educational concept {index}",

            "segments": [

                {

                    "segment_id": index,

                    "start_seconds": start,

                    "end_seconds": end,

                    "text": (
                        f"Educational concept {index}"
                    )
                }
            ]
        })

    return chunks


def mock_knowledge(
    client,
    model_name,
    chunk
):

    segment = chunk["segments"][0]

    return {

        "chunk_id": chunk["chunk_id"],

        "start_seconds": chunk["start_seconds"],

        "end_seconds": chunk["end_seconds"],

        "concepts": [

            {

                "topic": "Operating Systems",

                "subtopic": (
                    f"Concept {chunk['chunk_id']}"
                ),

                "definition": "Test definition",

                "explanation": "Test explanation",

                "key_points": ["Test point"],

                "examples": [],

                "formulas": [],

                "steps": [],

                "advantages": [],

                "disadvantages": [],

                "source_segment_ids": [

                    segment["segment_id"]
                ],

                "start_seconds": (
                    segment["start_seconds"]
                ),

                "end_seconds": (
                    segment["end_seconds"]
                )
            }
        ]
    }


class TestKnowledgeCheckpoints(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.cache = self.root / "knowledge_cache"

        self.chunks = create_test_chunks()

        patches = [

            patch(
                "modules.knowledge_extractor.get_model_name",
                return_value="test-model"
            ),

            patch(
                "modules.knowledge_extractor.get_gemini_client"
            ),

            patch.object(
                job_manager,
                "JOBS_DIRECTORY",
                self.root / "jobs"
            )
        ]

        for item in patches:

            item.start()

            self.addCleanup(item.stop)


    def extract(self):

        return extract_knowledge(

            self.chunks,

            delay_seconds=0,

            cache_directory=self.cache
        )


    # Test 1: Complete extraction

    @patch(
        "modules.knowledge_extractor.extract_chunk_knowledge",
        side_effect=mock_knowledge
    )

    def test_complete_extraction(self, mock_extract):

        result = self.extract()

        self.assertEqual(
            mock_extract.call_count,
            3
        )

        self.assertEqual(
            result["total_concepts"],
            3
        )

        self.assertEqual(
            len(list(self.cache.glob("*.json"))),
            3
        )


    # Test 2: Complete cache reuse

    @patch(
        "modules.knowledge_extractor.extract_chunk_knowledge",
        side_effect=mock_knowledge
    )

    def test_cache_reuse(self, mock_extract):

        first = self.extract()

        mock_extract.reset_mock()

        second = self.extract()

        mock_extract.assert_not_called()

        self.assertEqual(first, second)


    # Test 3: Recover after API failure

    @patch(
        "modules.knowledge_extractor.extract_chunk_knowledge"
    )

    def test_checkpoint_recovery(self, mock_extract):

        def simulate_failure(
            client,
            model_name,
            chunk
        ):

            if chunk["chunk_id"] == 3:

                raise RuntimeError(
                    "Simulated Gemini failure"
                )

            return mock_knowledge(
                client,
                model_name,
                chunk
            )

        mock_extract.side_effect = simulate_failure

        with self.assertRaises(RuntimeError):

            self.extract()

        self.assertTrue(
            (self.cache / "chunk_0001.json").exists()
        )

        self.assertTrue(
            (self.cache / "chunk_0002.json").exists()
        )

        self.assertFalse(
            (self.cache / "chunk_0003.json").exists()
        )

        mock_extract.reset_mock()

        mock_extract.side_effect = mock_knowledge

        result = self.extract()

        self.assertEqual(
            mock_extract.call_count,
            1
        )

        self.assertEqual(
            result["total_concepts"],
            3
        )


    # Test 4: Detect corrupted cache

    @patch(
        "modules.knowledge_extractor.extract_chunk_knowledge",
        side_effect=mock_knowledge
    )

    def test_corrupted_cache(self, mock_extract):

        self.extract()

        cache_path = (
            self.cache / "chunk_0002.json"
        )

        cached = json.loads(
            cache_path.read_text(
                encoding="utf-8"
            )
        )

        cached["result"]["concepts"][0][
            "explanation"
        ] = "Corrupted explanation"

        cache_path.write_text(

            json.dumps(cached),

            encoding="utf-8"
        )

        mock_extract.reset_mock()

        self.extract()

        self.assertEqual(
            mock_extract.call_count,
            1
        )


    # Test 5: Detect modified input

    @patch(
        "modules.knowledge_extractor.extract_chunk_knowledge",
        side_effect=mock_knowledge
    )

    def test_modified_chunk(self, mock_extract):

        self.extract()

        self.chunks[1]["text"] = "Modified text"

        self.chunks[1]["segments"][0][
            "text"
        ] = "Modified text"

        mock_extract.reset_mock()

        self.extract()

        self.assertEqual(
            mock_extract.call_count,
            1
        )


    # Test 6: Invalid source references

    def test_invalid_source_ids(self):

        chunk = self.chunks[0]

        knowledge = mock_knowledge(
            None,
            "test-model",
            chunk
        )

        knowledge["concepts"][0][
            "source_segment_ids"
        ] = [999]

        with self.assertRaises(ValueError):

            validate_chunk_knowledge(
                knowledge,
                chunk
            )


    # Test 7: Invalid timestamps

    def test_invalid_timestamps(self):

        chunk = self.chunks[0]

        knowledge = mock_knowledge(
            None,
            "test-model",
            chunk
        )

        knowledge["concepts"][0][
            "end_seconds"
        ] = 999

        with self.assertRaises(ValueError):

            validate_chunk_knowledge(
                knowledge,
                chunk
            )


    # Test 8: Prompt fingerprint

    def test_prompt_fingerprint(self):

        chunk = self.chunks[0]

        original = (
            create_knowledge_chunk_fingerprint(
                chunk,
                "test-model"
            )
        )

        with patch(

            "modules.knowledge_extractor.KNOWLEDGE_PROMPT",

            "Modified prompt"
        ):

            modified = (
                create_knowledge_chunk_fingerprint(
                    chunk,
                    "test-model"
                )
            )

        self.assertNotEqual(
            original,
            modified
        )


    # Test 9: Pipeline-level recovery

    @patch(
        "modules.knowledge_extractor.extract_chunk_knowledge",
        side_effect=mock_knowledge
    )

    def test_pipeline_stage_recovery(
        self,
        mock_extract
    ):

        input_file = self.root / "input.txt"

        input_file.write_text(
            "Test lecture",
            encoding="utf-8"
        )

        job = JobManager.create_job(
            input_file
        )

        def run_knowledge_stage():

            return run_stage(

                job,

                "knowledge_extraction",

                "extracted_knowledge.json",

                lambda: extract_knowledge(

                    self.chunks,

                    delay_seconds=0,

                    cache_directory=job.get_output_path(
                        "knowledge_cache"
                    )
                ),

                configuration_fingerprint=(
                    get_knowledge_configuration_fingerprint()
                )
            )

        first = run_knowledge_stage()

        self.assertEqual(
            mock_extract.call_count,
            3
        )

        mock_extract.reset_mock()

        # Simulate application restart.

        job = JobManager(job.job_id)

        second = run_knowledge_stage()

        mock_extract.assert_not_called()

        self.assertEqual(first, second)

        # Delete final output but retain chunk caches.

        job.get_output_path(
            "extracted_knowledge.json"
        ).unlink()

        third = run_knowledge_stage()

        mock_extract.assert_not_called()

        self.assertEqual(first, third)

        # Change prompt and invalidate old results.

        with patch(

            "modules.knowledge_extractor.KNOWLEDGE_PROMPT",

            "Updated extraction prompt"
        ):

            run_knowledge_stage()

        self.assertEqual(
            mock_extract.call_count,
            3
        )


    # Test 10: Valid chunk without concepts

    def test_empty_concepts(self):

        chunk = self.chunks[0]

        knowledge = {

            "chunk_id": chunk["chunk_id"],

            "start_seconds": chunk["start_seconds"],

            "end_seconds": chunk["end_seconds"],

            "concepts": []
        }

        validate_chunk_knowledge(
            knowledge,
            chunk
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
