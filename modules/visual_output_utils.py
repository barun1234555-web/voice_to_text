
import logging

from pathlib import Path

from PIL import Image


logger = logging.getLogger(__name__)


def format_visual_timestamp(seconds):

    seconds = max(0, int(seconds))

    hours, remainder = divmod(seconds, 3600)

    minutes, seconds = divmod(remainder, 60)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def get_visual_image(visual):

    file_path = visual.get("file_path")

    if not file_path:
        return None

    path = Path(file_path)

    try:

        with Image.open(path) as image:

            width, height = image.size

            image.verify()

        if width <= 0 or height <= 0:

            raise ValueError("Invalid image dimensions")

        return {

            "path": str(path),

            "width": width,

            "height": height
        }

    except (OSError, ValueError) as error:

        logger.warning(
            "Unable to load visual image %s: %s",
            path,
            error
        )

        return None


def fit_image(
    width,
    height,
    max_width,
    max_height
):

    scale = min(

        max_width / width,

        max_height / height
    )

    return width * scale, height * scale


def normalize_text_items(value):

    if not value:
        return []

    if isinstance(value, str):

        return [value.strip()] if value.strip() else []

    return [

        str(item).strip()

        for item in value

        if str(item).strip()
    ]


def get_visual_text_items(visual):

    items = []

    fields = [

        ("description", "Explanation"),

        ("visible_text", "Visible text"),

        ("key_points", "Key point"),

        ("formulas", "Formula"),

        ("diagram_description", "Diagram"),

        ("equations", "Equation")
    ]

    for field, label in fields:

        for text in normalize_text_items(
            visual.get(field)
        ):

            items.append(f"{label}: {text}")

    return items
