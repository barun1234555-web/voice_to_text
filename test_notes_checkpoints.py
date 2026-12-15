
import unittest

from tempfile import TemporaryDirectory
from unittest.mock import patch

from modules.notes_generator import generate_notes


def create_topic(name):

    return {
        "topic": name,
        "subtopics": [
            {
                "subtopic": "Example",
                "explanation": "Example explanation",
                "source_concept_ids": [1],
                "source_segment_ids": [0],
                "start_seconds": 0,
                "end_seconds": 10
            }
        ]
    }


def fake_generate_topic_notes(topic):

    return {
        "topic": topic["topic"],
        "topic_overview": "Topic overview",
        "topic_summary": ["Summary"],
        "subtopics": [
            {
                "subtopic_id": 1,
                "title": "Example",
                "detailed_explanation": "Explanation",
                "source_concept_ids": [1],
                "source_segment_ids": [0],
                "start_seconds": 0,
                "end_seconds": 10,
                "slides": [
                    {
                        "title": "Example slide",
                        "bullet_points": ["Example point"]
                    }
                ]
            }
        ]
    }


class TestNotesCheckpoints(unittest.TestCase):

    def test_checkpoint_recovery(self):

        knowledge = {
            "lecture_title": "Test Lecture",
            "topics": [
                create_topic("Topic A"),
                create_topic("Topic B"),
                create_topic("Topic C")
            ]
        }

        with TemporaryDirectory() as directory:

            with patch(
                "modules.notes_generator."
                "get_notes_configuration_fingerprint",
                return_value="test_configuration"
            ):

                # First execution: fail at topic B

                def simulated_generation(topic):

                    if topic["topic"] == "Topic B":

                        raise RuntimeError(
                            "Simulated API failure"
                        )

                    return fake_generate_topic_notes(
                        topic
                    )

                with patch(
                    "modules.notes_generator."
                    "generate_topic_notes",
                    side_effect=simulated_generation
                ) as mock_generate:

                    with self.assertRaises(RuntimeError):

                        generate_notes(
                            knowledge,
                            delay_seconds=0,
                            cache_directory=directory
                        )

                    self.assertEqual(
                        mock_generate.call_count,
                        2
                    )

                # Resume: only B and C should run

                with patch(
                    "modules.notes_generator."
                    "generate_topic_notes",
                    side_effect=fake_generate_topic_notes
                ) as mock_generate:

                    result = generate_notes(
                        knowledge,
                        delay_seconds=0,
                        cache_directory=directory
                    )

                    self.assertEqual(
                        mock_generate.call_count,
                        2
                    )

                    self.assertEqual(
                        result["total_topics"],
                        3
                    )

                # Third execution: everything reused

                with patch(
                    "modules.notes_generator."
                    "generate_topic_notes"
                ) as mock_generate:

                    result = generate_notes(
                        knowledge,
                        delay_seconds=0,
                        cache_directory=directory
                    )

                    mock_generate.assert_not_called()

                    self.assertEqual(
                        result["total_topics"],
                        3
                    )


if __name__ == "__main__":

    unittest.main()
