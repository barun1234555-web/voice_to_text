
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from modules.pdf_generator import generate_pdf
from modules.ppt_generator import generate_ppt


class TestMultimodalGeneration(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name)

        self.image_path = self.directory / "frame.jpg"

        image = Image.new(
            "RGB",
            (1280, 720),
            "white"
        )

        draw = ImageDraw.Draw(image)

        draw.rectangle(

            (100, 200, 500, 400),

            outline="blue",

            width=5
        )

        draw.text(

            (150, 250),

            "CPU Ready Queue",

            fill="black"
        )

        image.save(self.image_path)

        self.visual = {

            "frame_id": 1,

            "timestamp_seconds": 50,

            "file_path": str(self.image_path),

            "topic": "Ready Queue Diagram",

            "description": "Processes waiting for CPU.",

            "visible_text": "Ready Queue",

            "key_points": [

                "Processes wait for execution."
            ],

            "formulas": []
        }

        self.notes = {

            "lecture_title": "Operating Systems",

            "language": "English",

            "total_topics": 1,

            "total_subtopics": 1,

            "total_content_slides": 1,

            "topics": [

                {

                    "topic": "CPU Scheduling",

                    "topic_overview": (
                        "Introduction to CPU scheduling."
                    ),

                    "topic_summary": [

                        "Scheduling allocates CPU time."
                    ],

                    "subtopics": [

                        {

                            "title": "Ready Queue",

                            "definition": (
                                "Queue of ready processes."
                            ),

                            "detailed_explanation": (
                                "Processes wait for CPU allocation."
                            ),

                            "key_points": [

                                "Processes wait in a queue."
                            ],

                            "start_seconds": 40,

                            "end_seconds": 80,

                            "source_segment_ids": [1],

                            "visual_references": [

                                self.visual
                            ],

                            "slides": [

                                {

                                    "title": "Ready Queue",

                                    "bullet_points": [

                                        "Contains ready processes."
                                    ],

                                    "formulas": [],

                                    "speaker_notes": (
                                        "Explain the ready queue."
                                    )
                                }
                            ]
                        }
                    ]
                }
            ],

            "unmatched_visuals": []
        }

    def count_pictures(self, path):

        presentation = Presentation(str(path))

        return sum(

            shape.shape_type == MSO_SHAPE_TYPE.PICTURE

            for slide in presentation.slides

            for shape in slide.shapes
        )

    def test_audio_pdf(self):

        path = self.directory / "audio.pdf"

        generate_pdf(self.notes, str(path))

        self.assertTrue(path.is_file())

        self.assertTrue(
            path.read_bytes().startswith(b"%PDF")
        )

    def test_multimodal_pdf(self):

        path = self.directory / "multimodal.pdf"

        generate_pdf(

            self.notes,

            str(path),

            include_visuals=True
        )

        self.assertTrue(path.is_file())

        self.assertIn(

            b"/Subtype /Image",

            path.read_bytes()
        )

    def test_audio_ppt(self):

        path = self.directory / "audio.pptx"

        generate_ppt(self.notes, str(path))

        self.assertTrue(path.is_file())

        self.assertEqual(
            self.count_pictures(path),
            0
        )

    def test_multimodal_ppt(self):

        path = self.directory / "multimodal.pptx"

        generate_ppt(

            self.notes,

            str(path),

            include_visuals=True
        )

        self.assertTrue(path.is_file())

        self.assertEqual(
            self.count_pictures(path),
            1
        )

    def test_missing_image(self):

        self.visual["file_path"] = str(
            self.directory / "missing.jpg"
        )

        pdf_path = self.directory / "missing.pdf"

        ppt_path = self.directory / "missing.pptx"

        generate_pdf(

            self.notes,

            str(pdf_path),

            include_visuals=True
        )

        generate_ppt(

            self.notes,

            str(ppt_path),

            include_visuals=True
        )

        self.assertTrue(pdf_path.is_file())

        self.assertTrue(ppt_path.is_file())

        self.assertEqual(
            self.count_pictures(ppt_path),
            0
        )

    def test_unmatched_visuals(self):

        self.notes["topics"][0]["subtopics"][0][
            "visual_references"
        ] = []

        self.notes["unmatched_visuals"] = [
            self.visual
        ]

        path = self.directory / "unmatched.pptx"

        generate_ppt(

            self.notes,

            str(path),

            include_visuals=True
        )

        self.assertEqual(
            self.count_pictures(path),
            1
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
