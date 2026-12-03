
import json
import unittest

from unittest.mock import patch

from modules.knowledge_consolidator import (

    ConceptGroup,

    ConsolidationResponse,

    consolidate_knowledge,

    create_concept_summary,

    create_consolidation_batches,

    expand_consolidated_groups,

    validate_groups,

    unique_strings
)


def create_test_knowledge(count):

    concepts = []

    for index in range(count):

        concepts.append({

            "topic": "Operating Systems",

            "subtopic": (
                "Paging"
                if index % 2 == 0
                else "Segmentation"
            ),

            "definition": (
                f"Definition {index}"
            ),

            "explanation": (
                f"Explanation {index}"
            ),

            "key_points": [
                f"Point {index}"
            ],

            "examples": [],

            "formulas": [],

            "steps": [],

            "advantages": [],

            "disadvantages": [],

            "source_segment_ids": [index],

            "start_seconds": index * 10,

            "end_seconds": (index + 1) * 10
        })

    return {

        "language": "English",

        "total_chunks": 1,

        "total_concepts": count,

        "chunks": [

            {
                "chunk_id": 1,

                "concepts": concepts
            }
        ]
    }


def mock_consolidation(
    client,
    model_name,
    summaries,
    operation_name
):

    groups = {}

    for summary in summaries:

        subtopic = summary["subtopic"]

        if subtopic not in groups:

            groups[subtopic] = []

        groups[subtopic].append(
            summary["concept_id"]
        )

    return ConsolidationResponse(

        lecture_title="Memory Management",

        groups=[

            ConceptGroup(

                topic="Operating Systems",

                subtopic=subtopic,

                source_concept_ids=ids
            )

            for subtopic, ids in groups.items()
        ]
    )


class TestKnowledgeConsolidation(unittest.TestCase):

    def setUp(self):

        patches = [

            patch(
                "modules.knowledge_consolidator.get_gemini_client"
            ),

            patch(
                "modules.knowledge_consolidator.get_model_name",
                return_value="test-model"
            )
        ]

        for item in patches:

            item.start()

            self.addCleanup(item.stop)


    # Test 1: Short lecture uses one request.

    @patch(
        "modules.knowledge_consolidator.request_consolidation",
        side_effect=mock_consolidation
    )

    def test_short_lecture(self, mock_request):

        result = consolidate_knowledge(
            create_test_knowledge(10)
        )

        self.assertEqual(
            mock_request.call_count,
            1
        )

        self.assertEqual(
            result["original_concept_count"],
            10
        )

        self.assertEqual(
            result["consolidated_concept_count"],
            2
        )


    # Test 2: Long lecture uses batching.

    @patch(
        "modules.knowledge_consolidator.MAX_CONCEPTS_PER_BATCH",
        10
    )

    @patch(
        "modules.knowledge_consolidator.request_consolidation",
        side_effect=mock_consolidation
    )

    def test_long_lecture(self, mock_request):

        result = consolidate_knowledge(
            create_test_knowledge(30)
        )

        self.assertGreater(
            mock_request.call_count,
            1
        )

        self.assertEqual(
            result["original_concept_count"],
            30
        )

        self.assertEqual(
            result["consolidated_concept_count"],
            2
        )

        original_ids = []

        for topic in result["topics"]:

            for subtopic in topic["subtopics"]:

                original_ids.extend(
                    subtopic["source_concept_ids"]
                )

        self.assertEqual(

            sorted(original_ids),

            list(range(1, 31))
        )


    # Test 3: Empty lecture.

    def test_empty_knowledge(self):

        result = consolidate_knowledge(
            create_test_knowledge(0)
        )

        self.assertEqual(
            result["total_topics"],
            0
        )


    # Test 4: Batch count limit.

    @patch(
        "modules.knowledge_consolidator.MAX_CONCEPTS_PER_BATCH",
        3
    )

    def test_batch_limit(self):

        summaries = [

            {
                "concept_id": index,
                "topic": "Test"
            }

            for index in range(8)
        ]

        batches = create_consolidation_batches(
            summaries
        )

        self.assertEqual(

            [len(batch) for batch in batches],

            [3, 3, 2]
        )


    # Test 5: Character payload limit.

    @patch(
        "modules.knowledge_consolidator.MAX_BATCH_CHARACTERS",
        100
    )

    def test_character_limit(self):

        summaries = [

            {
                "concept_id": index,
                "text": "A" * 30
            }

            for index in range(5)
        ]

        batches = create_consolidation_batches(
            summaries
        )

        self.assertGreater(len(batches), 1)

        for batch in batches:

            self.assertLessEqual(

                len(json.dumps(
                    batch,
                    ensure_ascii=False
                )),

                100
            )


    # Test 6: Restore original concept IDs.

    def test_group_expansion(self):

        group_map = {

            1: ConceptGroup(

                topic="Memory",

                subtopic="Paging",

                source_concept_ids=[1, 3, 5]
            ),

            2: ConceptGroup(

                topic="Memory",

                subtopic="Paging mechanism",

                source_concept_ids=[2, 4]
            )
        }

        groups = [

            ConceptGroup(

                topic="Memory",

                subtopic="Paging",

                source_concept_ids=[1, 2]
            )
        ]

        expanded = expand_consolidated_groups(

            groups,

            group_map
        )

        self.assertEqual(

            expanded[0].source_concept_ids,

            [1, 2, 3, 4, 5]
        )


    # Test 7: Reject missing concept IDs.

    def test_missing_concept_ids(self):

        concepts = [

            {"concept_id": 1},

            {"concept_id": 2}
        ]

        groups = [

            ConceptGroup(

                topic="Memory",

                subtopic="Paging",

                source_concept_ids=[1]
            )
        ]

        with self.assertRaises(ValueError):

            validate_groups(
                groups,
                concepts
            )


    # Test 8: Preserve case-sensitive formulas.

    def test_case_sensitive_strings(self):

        result = unique_strings([

            "A = 10",

            "a = 10",

            "A = 10"
        ])

        self.assertEqual(

            result,

            ["A = 10", "a = 10"]
        )


    # Test 9: Summary does not modify original.

    def test_summary_preservation(self):

        concept = {

            "concept_id": 1,

            "topic": "Memory",

            "subtopic": "Paging",

            "definition": "A" * 2000,

            "explanation": "B" * 5000
        }

        summary = create_concept_summary(
            concept
        )

        self.assertEqual(
            len(summary["definition"]),
            500
        )

        self.assertEqual(
            len(summary["explanation"]),
            1000
        )

        self.assertEqual(
            len(concept["definition"]),
            2000
        )

        self.assertEqual(
            len(concept["explanation"]),
            5000
        )


    # Test 10: Stop if no duplicate reduction occurs.

    @patch(
        "modules.knowledge_consolidator.MAX_CONCEPTS_PER_BATCH",
        3
    )

    @patch(
        "modules.knowledge_consolidator.generate_lecture_title",
        return_value="Test Lecture"
    )

    @patch(
        "modules.knowledge_consolidator.request_consolidation"
    )

    def test_no_reduction(
        self,
        mock_request,
        mock_title
    ):

        def keep_separate(
            client,
            model_name,
            summaries,
            operation_name
        ):

            return ConsolidationResponse(

                lecture_title="Test Lecture",

                groups=[

                    ConceptGroup(

                        topic=summary["topic"],

                        subtopic=summary["subtopic"],

                        source_concept_ids=[
                            summary["concept_id"]
                        ]
                    )

                    for summary in summaries
                ]
            )

        mock_request.side_effect = keep_separate

        result = consolidate_knowledge(
            create_test_knowledge(8)
        )

        self.assertEqual(
            result["consolidated_concept_count"],
            8
        )

        # Three local batches and three global
        # batches before stopping.

        self.assertEqual(
            mock_request.call_count,
            6
        )

        mock_title.assert_called_once()


if __name__ == "__main__":

    unittest.main(verbosity=2)
