import os
from dotenv import load_dotenv
import re

from pathlib import Path
from urllib.parse import urlparse, parse_qs

import yt_dlp

import json
import subprocess
import math

# V1 lecture duration limit
load_dotenv()

MAX_DURATION_SECONDS = int(
    os.getenv(
        "MAX_VIDEO_DURATION_SECONDS",
        "10800"
    )
)

if MAX_DURATION_SECONDS <= 0:
    raise ValueError(
        "Maximum video duration must be positive"
    )


# -----------------------------------
# Validate YouTube URL
# -----------------------------------

def validate_youtube_url(url):

    parsed = urlparse(url.strip())

    allowed_hosts = {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtu.be"
    }

    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() not in allowed_hosts
    ):

        raise ValueError(
            "Provide a valid HTTPS YouTube URL"
        )

    if parsed.hostname == "youtu.be":

        video_id = parsed.path.strip("/")

    elif parsed.path == "/watch":

        video_id = parse_qs(
            parsed.query
        ).get("v", [""])[0]

    elif parsed.path.startswith("/shorts/"):

        video_id = parsed.path.split("/")[2]

    else:

        raise ValueError(
            "Unsupported YouTube URL"
        )

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{11}",
        video_id
    ):

        raise ValueError(
            "Invalid YouTube video ID"
        )

    return (
        "https://www.youtube.com/watch?v="
        + video_id
    )


# -----------------------------------
# Validate video metadata
# -----------------------------------

def check_video(info, *, incomplete=False):

    if incomplete:
        return None

    if info.get("is_live"):

        return "Live streams are not supported"

    if info.get("live_status") == "is_upcoming":

        return "Upcoming live streams are not supported"

    duration = info.get("duration")

    if duration is None:

        return "Video duration is unavailable"

    if (
        not isinstance(duration, (int, float))
        or not math.isfinite(duration)
        or duration <= 0
    ):

        return "Invalid video duration"

    if duration > MAX_DURATION_SECONDS:

        return (
            f"Video exceeds the "
            f"{MAX_DURATION_SECONDS / 3600:g}-hour limit"
        )

    return None

# -----------------------------------
# Download YouTube audio
# -----------------------------------

def download_youtube_audio(
    url,
    output_directory
):

    url = validate_youtube_url(url)

    output_directory = Path(
        output_directory
    ).resolve()

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    options = {

        "js_runtimes": {
            "node": {}
        },

        "format": "bestaudio/best",

        "outtmpl": str(
            output_directory / "lecture.%(ext)s"
        ),

        "noplaylist": True,

        "quiet": False,

        "socket_timeout": 30,

        "retries": 3,

        "fragment_retries": 3,

        "match_filter": check_video,

        "postprocessors": [

            {
                "key": "FFmpegExtractAudio",

                "preferredcodec": "mp3",

                "preferredquality": "128"
            }
        ]
    }

    print("\n--- YOUTUBE AUDIO DOWNLOAD ---")

    with yt_dlp.YoutubeDL(options) as downloader:

        downloader.extract_info(
            url,
            download=True
        )

    audio_path = (
        output_directory / "lecture.mp3"
    )

    if not audio_path.is_file():

        raise FileNotFoundError(
            "YouTube audio download did not complete"
        )

    if audio_path.stat().st_size == 0:

        raise ValueError(
            "Downloaded audio file is empty"
        )

    print(
        f"Audio downloaded: {audio_path}"
    )

    return str(audio_path)



# -----------------------------------
# Validate downloaded video streams
# -----------------------------------

def validate_video_streams(file_path):

    file_path = Path(file_path)

    if not file_path.is_file():

        raise FileNotFoundError(file_path)

    if file_path.stat().st_size == 0:

        raise ValueError("Video file is empty")

    command = [

        "ffprobe",

        "-v", "error",

        "-show_streams",

        "-of", "json",

        str(file_path)
    ]

    result = subprocess.run(

        command,

        capture_output=True,

        text=True,

        check=True
    )

    metadata = json.loads(result.stdout)

    streams = metadata.get("streams", [])

    has_video = any(

        stream.get("codec_type") == "video"

        and not stream.get(
            "disposition", {}
        ).get("attached_pic", 0)

        for stream in streams
    )

    has_audio = any(

        stream.get("codec_type") == "audio"

        for stream in streams
    )

    if not has_video:

        raise ValueError(

            "Multimodal processing requires "
            "a video stream"
        )

    if not has_audio:

        raise ValueError(

            "Multimodal processing requires "
            "an audio stream"
        )

    return True



# -----------------------------------
# Download YouTube video
# -----------------------------------

def download_youtube_video(
    url,
    output_directory
):

    url = validate_youtube_url(url)

    output_directory = Path(
        output_directory
    ).resolve()

    output_directory.mkdir(

        parents=True,

        exist_ok=True
    )

    options = {

        "js_runtimes": {
            "node": {}
        },

        "format": (

            "bestvideo[height<=1080][ext=mp4]"
            "+bestaudio[ext=m4a]/"

            "best[height<=1080][ext=mp4]/"

            "bestvideo[height<=1080]"
            "+bestaudio/"

            "best[height<=1080]"
        ),

        "merge_output_format": "mp4",

        "outtmpl": str(

            output_directory / "lecture.%(ext)s"
        ),

        "noplaylist": True,

        "quiet": False,

        "socket_timeout": 30,

        "retries": 3,

        "fragment_retries": 3,

        "match_filter": check_video,

        "postprocessors": [

            {

                "key": "FFmpegVideoRemuxer",

                "preferedformat": "mp4"
            }
        ]
    }

    print("\n--- YOUTUBE VIDEO DOWNLOAD ---")

    with yt_dlp.YoutubeDL(options) as downloader:

        info = downloader.extract_info(

            url,

            download=True
        )

    if info is None:

        raise ValueError(

            "YouTube video was unavailable "
            "or rejected by validation"
        )

    video_path = (

        output_directory / "lecture.mp4"
    )

    if not video_path.is_file():

        raise FileNotFoundError(

            "YouTube video download "
            "did not complete"
        )

    validate_video_streams(video_path)

    print(

        f"Video downloaded: {video_path}"
    )

    return str(video_path)


# -----------------------------------
# Unified YouTube downloader
# -----------------------------------

def download_youtube(
    url,
    output_directory,
    mode="audio"
):

    if mode == "audio":

        return download_youtube_audio(

            url,

            output_directory
        )

    if mode == "multimodal":

        return download_youtube_video(

            url,

            output_directory
        )

    raise ValueError(

        f"Invalid processing mode: {mode}"
    )