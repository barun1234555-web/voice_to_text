
import unittest

from pathlib import Path

from tempfile import TemporaryDirectory

from unittest.mock import patch

from modules.youtube_downloader import (

    validate_youtube_url,

    check_video,

    download_youtube,

    download_youtube_video,

    validate_video_streams,

    MAX_DURATION_SECONDS
)


class TestYouTubeDownloader(unittest.TestCase):

    URL = (
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )

    def test_standard_url(self):

        self.assertEqual(

            validate_youtube_url(self.URL),

            self.URL
        )

    def test_short_url(self):

        self.assertEqual(

            validate_youtube_url(

                "https://youtu.be/dQw4w9WgXcQ"
            ),

            self.URL
        )

    def test_invalid_host(self):

        with self.assertRaises(ValueError):

            validate_youtube_url(

                "https://example.com/watch?v=dQw4w9WgXcQ"
            )

    def test_invalid_video_id(self):

        with self.assertRaises(ValueError):

            validate_youtube_url(

                "https://www.youtube.com/watch?v=abc"
            )

    def test_valid_duration(self):

        self.assertIsNone(

            check_video({"duration": 60})
        )

    def test_duration_limit(self):

        self.assertIsNotNone(

            check_video({

                "duration": MAX_DURATION_SECONDS + 1
            })
        )

    def test_live_stream(self):

        self.assertIsNotNone(

            check_video({

                "duration": 60,

                "is_live": True
            })
        )

    def test_missing_duration(self):

        self.assertIsNotNone(
            check_video({})
        )

    def test_invalid_duration(self):

        for duration in (0, -1, float("nan")):

            with self.subTest(duration=duration):

                self.assertIsNotNone(

                    check_video({

                        "duration": duration
                    })
                )

    @patch(
        "modules.youtube_downloader.download_youtube_audio"
    )
    def test_audio_mode(self, mock_download):

        mock_download.return_value = "lecture.mp3"

        result = download_youtube(

            self.URL,

            "output/test",

            mode="audio"
        )

        self.assertEqual(result, "lecture.mp3")

        mock_download.assert_called_once_with(

            self.URL,

            "output/test"
        )

    @patch(
        "modules.youtube_downloader.download_youtube_video"
    )
    def test_multimodal_mode(self, mock_download):

        mock_download.return_value = "lecture.mp4"

        result = download_youtube(

            self.URL,

            "output/test",

            mode="multimodal"
        )

        self.assertEqual(result, "lecture.mp4")

        mock_download.assert_called_once_with(

            self.URL,

            "output/test"
        )

    def test_invalid_mode(self):

        with self.assertRaises(ValueError):

            download_youtube(

                self.URL,

                "output/test",

                mode="invalid"
            )

    @patch(
        "modules.youtube_downloader.subprocess.run"
    )
    def test_valid_media_streams(self, mock_run):

        with TemporaryDirectory() as directory:

            path = Path(directory) / "lecture.mp4"

            path.write_bytes(b"mock video")

            mock_run.return_value.stdout = """

            {
                "streams": [

                    {"codec_type": "video"},

                    {"codec_type": "audio"}
                ]
            }

            """

            self.assertTrue(

                validate_video_streams(path)
            )

    @patch(
        "modules.youtube_downloader.subprocess.run"
    )
    def test_audio_only_rejected(self, mock_run):

        with TemporaryDirectory() as directory:

            path = Path(directory) / "lecture.mp3"

            path.write_bytes(b"mock audio")

            mock_run.return_value.stdout = """

            {
                "streams": [

                    {"codec_type": "audio"}
                ]
            }

            """

            with self.assertRaises(ValueError):

                validate_video_streams(path)

    @patch(
        "modules.youtube_downloader.validate_video_streams"
    )
    @patch(
        "modules.youtube_downloader.yt_dlp.YoutubeDL"
    )
    def test_video_download_configuration(
        self,
        mock_ydl,
        mock_validate
    ):

        with TemporaryDirectory() as directory:

            path = Path(directory) / "lecture.mp4"

            path.write_bytes(b"mock video")

            downloader = (
                mock_ydl.return_value
                .__enter__.return_value
            )

            downloader.extract_info.return_value = {

                "duration": 60
            }

            result = download_youtube_video(

                self.URL,

                directory
            )

            self.assertEqual(

                Path(result),

                path.resolve()
            )

            options = mock_ydl.call_args.args[0]

            self.assertTrue(options["noplaylist"])

            self.assertEqual(

                options["merge_output_format"],

                "mp4"
            )

            self.assertIn(

                "height<=1080",

                options["format"]
            )

            mock_validate.assert_called_once()


if __name__ == "__main__":

    unittest.main(verbosity=2)
