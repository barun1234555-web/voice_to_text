
from pathlib import Path
import textwrap

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

from modules.visual_output_utils import (
    format_visual_timestamp,
    get_visual_image,
    fit_image,
    get_visual_text_items
)


# -----------------------------------
# Presentation configuration
# -----------------------------------

SLIDE_WIDTH = 13.333
SLIDE_HEIGHT = 7.5

FONT_NAME = "Aptos"

NAVY = RGBColor(16, 35, 63)
BLUE = RGBColor(37, 99, 235)
LIGHT_BLUE = RGBColor(96, 165, 250)
WHITE = RGBColor(255, 255, 255)
DARK_TEXT = RGBColor(36, 54, 75)
GRAY = RGBColor(100, 116, 139)
LIGHT_GRAY = RGBColor(226, 232, 240)
PALE_BLUE = RGBColor(232, 240, 255)


# -----------------------------------
# Utility functions
# -----------------------------------

def format_timestamp(seconds):

    seconds = max(0, int(seconds))

    hours, remainder = divmod(seconds, 3600)

    minutes, seconds = divmod(remainder, 60)

    if hours:

        return (
            f"{hours:02d}:"
            f"{minutes:02d}:"
            f"{seconds:02d}"
        )

    return f"{minutes:02d}:{seconds:02d}"


def set_background(slide, color):

    fill = slide.background.fill

    fill.solid()

    fill.fore_color.rgb = color


def add_rectangle(
    slide,
    x,
    y,
    width,
    height,
    color
):

    shape = slide.shapes.add_shape(

        MSO_SHAPE.RECTANGLE,

        Inches(x),
        Inches(y),
        Inches(width),
        Inches(height)
    )

    shape.fill.solid()

    shape.fill.fore_color.rgb = color

    shape.line.fill.background()

    return shape


def add_text(
    slide,
    text,
    x,
    y,
    width,
    height,
    font_size=24,
    color=DARK_TEXT,
    bold=False,
    alignment=PP_ALIGN.LEFT
):

    textbox = slide.shapes.add_textbox(

        Inches(x),
        Inches(y),
        Inches(width),
        Inches(height)
    )

    frame = textbox.text_frame

    frame.clear()

    frame.word_wrap = True

    frame.margin_left = Inches(0)
    frame.margin_right = Inches(0)
    frame.margin_top = Inches(0)
    frame.margin_bottom = Inches(0)

    frame.vertical_anchor = MSO_ANCHOR.TOP

    paragraph = frame.paragraphs[0]

    paragraph.alignment = alignment

    run = paragraph.add_run()

    run.text = str(text)

    run.font.name = FONT_NAME

    run.font.size = Pt(font_size)

    run.font.bold = bold

    run.font.color.rgb = color

    return textbox


def add_footer(
    slide,
    slide_number,
    reference=""
):

    add_rectangle(
        slide,
        0.7,
        6.95,
        11.93,
        0.015,
        LIGHT_GRAY
    )

    add_text(
        slide,
        reference or "LectureAI",
        0.7,
        7.05,
        10.5,
        0.3,
        font_size=11,
        color=GRAY
    )

    add_text(
        slide,
        str(slide_number),
        11.8,
        7.05,
        0.8,
        0.3,
        font_size=11,
        color=GRAY,
        alignment=PP_ALIGN.RIGHT
    )


def add_header(slide, category, title):

    add_text(
        slide,
        category.upper(),
        0.7,
        0.4,
        11.9,
        0.35,
        font_size=12,
        color=BLUE,
        bold=True
    )

    add_text(
        slide,
        title,
        0.7,
        0.85,
        11.9,
        1.15,
        font_size=30,
        color=NAVY,
        bold=True
    )

    add_rectangle(
        slide,
        0.7,
        2.0,
        11.93,
        0.035,
        BLUE
    )


def add_speaker_notes(slide, text):

    if text:

        notes_frame = (
            slide.notes_slide.notes_text_frame
        )

        if notes_frame is not None:

            notes_frame.text = text


# -----------------------------------
# Content pagination
# -----------------------------------

def paginate_items(
    items,
    max_lines=9,
    max_items=5,
    chars_per_line=72
):

    pages = []

    current_page = []

    current_lines = 0

    for item in items:

        item = str(item).strip()

        if not item:
            continue

        lines = textwrap.wrap(
            item,
            width=chars_per_line,
            break_long_words=True,
            break_on_hyphens=False
        )

        # Split exceptionally long items

        for start in range(
            0,
            len(lines),
            max_lines
        ):

            part = lines[
                start:start + max_lines
            ]

            line_count = len(part)

            if current_page and (

                current_lines + line_count
                > max_lines

                or len(current_page) >= max_items
            ):

                pages.append(current_page)

                current_page = []

                current_lines = 0

            current_page.append(
                "\n".join(part)
            )

            current_lines += line_count

    if current_page:

        pages.append(current_page)

    return pages


# -----------------------------------
# Slide type 1: Title slide
# -----------------------------------

def create_title_slide(prs, notes):

    slide = prs.slides.add_slide(
        prs.slide_layouts[6]
    )

    set_background(slide, NAVY)

    add_text(
        slide,
        "LECTUREAI | STUDY PRESENTATION",
        0.9,
        1.0,
        11.5,
        0.5,
        font_size=15,
        color=LIGHT_BLUE,
        bold=True
    )

    title = notes["lecture_title"]

    title_size = 40 if len(title) < 85 else 30

    add_text(
        slide,
        title,
        0.9,
        1.8,
        11.5,
        2.5,
        font_size=title_size,
        color=WHITE,
        bold=True
    )

    add_rectangle(
        slide,
        0.9,
        4.5,
        1.2,
        0.06,
        LIGHT_BLUE
    )

    add_text(
        slide,
        "Automatically generated from lecture content",
        0.9,
        4.85,
        11.5,
        0.7,
        font_size=20,
        color=WHITE
    )

    statistics = (
        f"{notes['total_topics']} topics"
        f"  |  "
        f"{notes['total_subtopics']} concepts"
    )

    add_text(
        slide,
        statistics,
        0.9,
        6.1,
        11.5,
        0.5,
        font_size=15,
        color=LIGHT_BLUE
    )


# -----------------------------------
# Slide type 2: Table of contents
# -----------------------------------

def create_contents_slides(prs, topics):

    topic_names = [

        f"{index:02d}. {topic['topic']}"

        for index, topic in enumerate(
            topics,
            start=1
        )
    ]

    pages = paginate_items(
        topic_names,
        max_lines=9,
        max_items=6
    )

    for index, page in enumerate(pages):

        slide = prs.slides.add_slide(
            prs.slide_layouts[6]
        )

        set_background(slide, WHITE)

        title = "Table of Contents"

        if len(pages) > 1:

            title += f" ({index + 1}/{len(pages)})"

        add_header(
            slide,
            "Lecture overview",
            title
        )

        y = 2.3

        for item in page:

            lines = item.count("\n") + 1

            height = lines * 0.38 + 0.15

            add_text(
                slide,
                item,
                0.9,
                y,
                11.5,
                height,
                font_size=22,
                color=NAVY
            )

            y += height + 0.08

        add_footer(
            slide,
            len(prs.slides)
        )


# -----------------------------------
# Slide type 3: Topic divider
# -----------------------------------

def create_topic_divider(
    prs,
    topic,
    topic_number
):

    slide = prs.slides.add_slide(
        prs.slide_layouts[6]
    )

    set_background(slide, NAVY)

    add_text(
        slide,
        f"TOPIC {topic_number:02d}",
        0.9,
        1.15,
        11.5,
        0.5,
        font_size=18,
        color=LIGHT_BLUE,
        bold=True
    )

    add_text(
        slide,
        topic["topic"],
        0.9,
        1.9,
        11.5,
        2.0,
        font_size=36,
        color=WHITE,
        bold=True
    )

    overview = topic.get(
        "topic_overview",
        ""
    )

    # Keep divider text concise.
    # Full overview remains in speaker notes.

    short_overview = textwrap.shorten(
        overview,
        width=250,
        placeholder="..."
    )

    add_text(
        slide,
        short_overview,
        0.9,
        4.2,
        11.5,
        2.0,
        font_size=21,
        color=WHITE
    )

    add_speaker_notes(
        slide,
        overview
    )


# -----------------------------------
# Slide type 4: Content slides
# -----------------------------------

def create_content_slides(
    prs,
    topic_name,
    subtopic,
    slide_data
):

    bullet_points = slide_data.get(
        "bullet_points",
        []
    )

    formulas = slide_data.get(
        "formulas",
        []
    )

    items = list(bullet_points)

    items.extend([

        f"Formula: {formula}"

        for formula in formulas
    ])

    pages = paginate_items(items)

    start = format_timestamp(
        subtopic.get("start_seconds", 0)
    )

    end = format_timestamp(
        subtopic.get("end_seconds", 0)
    )

    reference = (
        f"Lecture reference: {start} - {end}"
    )

    for index, page in enumerate(pages):

        slide = prs.slides.add_slide(
            prs.slide_layouts[6]
        )

        set_background(slide, WHITE)

        title = slide_data["title"]

        if len(pages) > 1:

            title += (
                f" ({index + 1}/{len(pages)})"
            )

        add_header(
            slide,
            topic_name,
            title
        )

        y = 2.3

        for item in page:

            lines = item.count("\n") + 1

            height = lines * 0.37 + 0.08

            add_text(
                slide,
                "\u2022",
                0.8,
                y,
                0.35,
                0.4,
                font_size=23,
                color=BLUE,
                bold=True
            )

            add_text(
                slide,
                item,
                1.25,
                y,
                11.0,
                height,
                font_size=22,
                color=DARK_TEXT
            )

            y += height + 0.1

        add_footer(
            slide,
            len(prs.slides),
            reference
        )

        speaker_notes = slide_data.get(
            "speaker_notes",
            ""
        )

        source_ids = subtopic.get(
            "source_segment_ids",
            []
        )

        notes_text = (

            f"{speaker_notes}\n\n"

            f"{reference}\n"

            f"Source segment IDs: {source_ids}"
        )

        add_speaker_notes(
            slide,
            notes_text
        )

#new


def create_visual_slides(
    prs,
    topic_name,
    visual
):

    timestamp = format_visual_timestamp(
        visual["timestamp_seconds"]
    )

    reference = f"Visual reference: {timestamp}"

    title = visual.get("topic") or "Lecture Screenshot"

    short_title = textwrap.shorten(

        title,

        width=85,

        placeholder="..."
    )

    image = get_visual_image(visual)

    items = get_visual_text_items(visual)

    # Create screenshot slide

    slide = prs.slides.add_slide(
        prs.slide_layouts[6]
    )

    set_background(slide, WHITE)

    add_header(

        slide,

        "Visual Reference",

        short_title
    )

    if image is not None:

        width, height = fit_image(

            image["width"],

            image["height"],

            11.9,

            4.45
        )

        x = (SLIDE_WIDTH - width) / 2

        y = 2.2 + (4.45 - height) / 2

        slide.shapes.add_picture(

            image["path"],

            Inches(x),

            Inches(y),

            width=Inches(width),

            height=Inches(height)
        )

    else:

        add_text(

            slide,

            "Original screenshot unavailable.",

            0.9,

            3.0,

            11.5,

            1.0,

            font_size=22,

            color=GRAY,

            alignment=PP_ALIGN.CENTER
        )

    add_footer(

        slide,

        len(prs.slides),

        reference
    )

    notes_text = "\n".join([

        title,

        reference,

        *items
    ])

    add_speaker_notes(

        slide,

        notes_text
    )

    # Generate additional explanation slides

    if items:

        reference_data = {

            "start_seconds": visual["timestamp_seconds"],

            "end_seconds": visual["timestamp_seconds"],

            "source_segment_ids": []
        }

        slide_data = {

            "title": "Visual Explanation",

            "bullet_points": items,

            "formulas": [],

            "speaker_notes": notes_text
        }

        create_content_slides(

            prs,

            topic_name,

            reference_data,

            slide_data
        )


# -----------------------------------
# Slide type 5: Topic summary
# -----------------------------------

def create_summary_slides(prs, topic):

    summary = topic.get(
        "topic_summary",
        []
    )

    if not summary:
        return

    summary_slide = {

        "title": "Topic Summary",

        "bullet_points": summary,

        "formulas": [],

        "speaker_notes": "\n".join(summary)
    }

    subtopics = topic["subtopics"]

    reference_data = {

        "start_seconds": min(
            s["start_seconds"]
            for s in subtopics
        ),

        "end_seconds": max(
            s["end_seconds"]
            for s in subtopics
        ),

        "source_segment_ids": sorted({

            segment_id

            for subtopic in subtopics

            for segment_id in subtopic.get(
                "source_segment_ids",
                []
            )
        })
    }

    create_content_slides(
        prs,
        topic["topic"],
        reference_data,
        summary_slide
    )


# -----------------------------------
# Final slide
# -----------------------------------

def create_final_slide(prs, notes):

    slide = prs.slides.add_slide(
        prs.slide_layouts[6]
    )

    set_background(slide, NAVY)

    add_text(
        slide,
        "LECTURE COMPLETE",
        0.9,
        1.5,
        11.5,
        0.5,
        font_size=16,
        color=LIGHT_BLUE,
        bold=True
    )

    add_text(
        slide,
        "Review. Revise. Remember.",
        0.9,
        2.3,
        11.5,
        1.6,
        font_size=40,
        color=WHITE,
        bold=True
    )

    add_text(
        slide,
        notes["lecture_title"],
        0.9,
        4.2,
        11.5,
        1.3,
        font_size=23,
        color=WHITE
    )

    add_text(
        slide,
        "Generated by LectureAI",
        0.9,
        6.3,
        11.5,
        0.5,
        font_size=14,
        color=LIGHT_BLUE
    )


# -----------------------------------
# Main PowerPoint generator
# -----------------------------------

def generate_ppt(
    structured_notes,
    output_path="output/lecture_slides.pptx",
    include_visuals=False

):

    topics = structured_notes["topics"]

    if not topics:

        raise ValueError(
            "No topics available for PPT generation"
        )

    prs = Presentation()

    prs.slide_width = Inches(SLIDE_WIDTH)

    prs.slide_height = Inches(SLIDE_HEIGHT)

    prs.core_properties.title = (
        structured_notes["lecture_title"]
    )

    prs.core_properties.author = "LectureAI"

    # Title slide

    create_title_slide(
        prs,
        structured_notes
    )

    # Table of contents

    create_contents_slides(
        prs,
        topics
    )

    # Generate slides for each topic

    for topic_number, topic in enumerate(
        topics,
        start=1
    ):

        print(
            f"Creating slides for: {topic['topic']}"
        )

        create_topic_divider(
            prs,
            topic,
            topic_number
        )

        for subtopic in topic["subtopics"]:

            for slide_data in subtopic["slides"]:

                create_content_slides(

                    prs,

                    topic["topic"],

                    subtopic,

                    slide_data
                )

            if include_visuals:

                visuals = sorted(

                    subtopic.get("visual_references", []),

                    key=lambda visual: visual[
                        "timestamp_seconds"
                    ]
                )

                for visual in visuals:

                    create_visual_slides(

                        prs,

                        topic["topic"],

                        visual
                    )

        create_summary_slides(

            prs,

            topic
        )
    if include_visuals:

        unmatched_visuals = sorted(

            structured_notes.get(
                "unmatched_visuals",
                []
            ),

            key=lambda visual: visual[
                "timestamp_seconds"
            ]
        )

        for visual in unmatched_visuals:

            create_visual_slides(

                prs,

                "Additional Visual Content",

                visual
            )
    # Closing slide

    create_final_slide(
        prs,
        structured_notes
    )

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    prs.save(str(output_path))

    print("\nPowerPoint generated successfully.")

    print(f"Total slides: {len(prs.slides)}")

    print(f"Saved to: {output_path}")

    return str(output_path)
