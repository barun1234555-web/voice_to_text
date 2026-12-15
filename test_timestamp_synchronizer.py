
import unittest

from modules.timestamp_synchronizer import (
    synchronize_audio_visual
)


class TestTimestampSynchronizer(
    unittest.TestCase
):

    def setUp(self):

        self.notes = {

            "lecture_title": "Operating Systems",

            "topics": [

                {

                    "topic": "CPU Scheduling",

                    "subtopics": [

                        {

                            "title": "Ready Queue",

                            "definition": (
                                "Queue of ready processes"
                            ),

                            "start_seconds": 40,

                            "end_seconds": 80,

                            "source_segment_ids": [1]
                        }
                    ]
                }
            ]
        }

        self.transcript = {

            "segments": [

                {

                    "segment_id": 1,

                    "start_seconds": 40,

                    "end_seconds": 80,

                    "text": "CPU ready queue"
                }
            ]
        }

    def create_visual(self, timestamp):

        return {

            "frame_id": 1,

            "timestamp_seconds": timestamp,

            "topic": "CPU Scheduling",

            "description": "Ready queue diagram",

            "file_path": "frame_000001.jpg"
        }

    def synchronize(self, timestamp):

        return synchronize_audio_visual(

            structured_notes=self.notes,

            visual_knowledge={

                "frames": [

                    self.create_visual(timestamp)
                ]
            },

            transcript=self.transcript
        )

    def test_direct_match(self):

        result = self.synchronize(50)

        references = (

            result["topics"][0]

            ["subtopics"][0]

            ["visual_references"]
        )

        self.assertEqual(len(references), 1)

        self.assertEqual(

            references[0]["timestamp_seconds"],

            50
        )

    def test_tolerance_match(self):

        result = self.synchronize(90)

        self.assertEqual(

            result["visual_statistics"]

            ["matched_visuals"],

            1
        )

    def test_unmatched_visual(self):

        result = self.synchronize(150)

        self.assertEqual(

            len(result["unmatched_visuals"]),

            1
        )

    def test_original_notes_preserved(self):

        self.synchronize(50)

        self.assertNotIn(

            "visual_references",

            self.notes["topics"][0]

            ["subtopics"][0]
        )

    def test_source_intervals(self):

        self.notes["topics"][0]["subtopics"][0][
            "end_seconds"
        ] = 200

        result = self.synchronize(150)

        self.assertEqual(

            len(result["unmatched_visuals"]),

            1
        )

    def test_invalid_timestamp(self):

        with self.assertRaises(ValueError):

            self.synchronize(-10)


if __name__ == "__main__":

    unittest.main(verbosity=2)
