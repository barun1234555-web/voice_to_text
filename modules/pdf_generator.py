
from pathlib import Path
from xml.sax.saxutils import escape
import os

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle
)

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from reportlab.platypus import (
    BaseDocTemplate,
    PageTemplate,
    Frame,
    Paragraph,
    Spacer,
    PageBreak,
    ListFlowable,
    ListItem
)

from reportlab.platypus.tableofcontents import (
    TableOfContents
)

from reportlab.platypus import Image as PDFImage
from reportlab.platypus import KeepTogether

from modules.visual_output_utils import (
    format_visual_timestamp,
    get_visual_image,
    fit_image,
    get_visual_text_items
)


# -----------------------------------
# PDF configuration
# -----------------------------------

NAVY = colors.HexColor("#10233F")
BLUE = colors.HexColor("#2563EB")
DARK_TEXT = colors.HexColor("#334155")
GRAY = colors.HexColor("#64748B")
LIGHT_GRAY = colors.HexColor("#E2E8F0")
PALE_BLUE = colors.HexColor("#EFF6FF")

PAGE_WIDTH, PAGE_HEIGHT = A4

MARGIN = 20 * mm


# -----------------------------------
# Font registration
# -----------------------------------

def register_fonts():

    windows_fonts = (
        Path(os.environ.get("WINDIR", "C:/Windows"))
        / "Fonts"
    )

    regular_font = windows_fonts / "arial.ttf"

    bold_font = windows_fonts / "arialbd.ttf"

    if regular_font.exists() and bold_font.exists():

        pdfmetrics.registerFont(
            TTFont(
                "LectureRegular",
                str(regular_font)
            )
        )

        pdfmetrics.registerFont(
            TTFont(
                "LectureBold",
                str(bold_font)
            )
        )

        return "LectureRegular", "LectureBold"

    return "Helvetica", "Helvetica-Bold"


# -----------------------------------
# Utility functions
# -----------------------------------

def safe_text(value):

    return escape(
        str(value or "")
    ).replace("\n", "<br/>")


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


# -----------------------------------
# Create paragraph styles
# -----------------------------------

def create_styles():

    regular_font, bold_font = register_fonts()

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="LectureCoverLabel",
            fontName=bold_font,
            fontSize=14,
            leading=20,
            textColor=BLUE,
            spaceAfter=18
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureCoverTitle",
            fontName=bold_font,
            fontSize=32,
            leading=40,
            textColor=NAVY,
            spaceAfter=20
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureSubtitle",
            fontName=regular_font,
            fontSize=16,
            leading=23,
            textColor=GRAY,
            spaceAfter=12
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureTopic",
            fontName=bold_font,
            fontSize=22,
            leading=29,
            textColor=NAVY,
            spaceBefore=10,
            spaceAfter=14,
            keepWithNext=True
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureSubtopic",
            fontName=bold_font,
            fontSize=16,
            leading=22,
            textColor=BLUE,
            spaceBefore=16,
            spaceAfter=10,
            keepWithNext=True
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureSection",
            fontName=bold_font,
            fontSize=12,
            leading=17,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureBody",
            fontName=regular_font,
            fontSize=11,
            leading=17,
            textColor=DARK_TEXT,
            spaceAfter=9,
            splitLongWords=True
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureBullet",
            parent=styles["LectureBody"],
            spaceAfter=5
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureFormula",
            parent=styles["LectureBody"],
            backColor=LIGHT_GRAY,
            borderPadding=8,
            spaceBefore=4,
            spaceAfter=10
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureReference",
            fontName=regular_font,
            fontSize=9,
            leading=14,
            textColor=BLUE,
            backColor=PALE_BLUE,
            borderPadding=7,
            spaceBefore=8,
            spaceAfter=12
        )
    )

    styles.add(
        ParagraphStyle(
            name="LectureTOCTitle",
            fontName=bold_font,
            fontSize=24,
            leading=30,
            textColor=NAVY,
            spaceAfter=22,
            keepWithNext=True
        )
    )

    return styles


# -----------------------------------
# Header and footer
# -----------------------------------

def draw_header_footer(canvas, doc):

    canvas.saveState()

    # Do not show header/footer on cover page

    if doc.page > 1:

        canvas.setFont("Helvetica", 9)

        canvas.setFillColor(GRAY)

        canvas.drawString(
            MARGIN,
            PAGE_HEIGHT - 12 * mm,
            "LectureAI | Study Notes"
        )

        canvas.setStrokeColor(LIGHT_GRAY)

        canvas.line(
            MARGIN,
            PAGE_HEIGHT - 15 * mm,
            PAGE_WIDTH - MARGIN,
            PAGE_HEIGHT - 15 * mm
        )

        canvas.line(
            MARGIN,
            15 * mm,
            PAGE_WIDTH - MARGIN,
            15 * mm
        )

        canvas.drawString(
            MARGIN,
            10 * mm,
            "Generated by LectureAI"
        )

        canvas.drawRightString(
            PAGE_WIDTH - MARGIN,
            10 * mm,
            f"Page {doc.page}"
        )

    canvas.restoreState()


# -----------------------------------
# Custom document class
# -----------------------------------

class LectureDocument(BaseDocTemplate):

    def __init__(self, filename, **kwargs):

        super().__init__(
            filename,
            **kwargs
        )

        frame = Frame(

            self.leftMargin,

            self.bottomMargin,

            self.width,

            self.height,

            id="main_frame"
        )

        template = PageTemplate(

            id="main_template",

            frames=[frame],

            onPage=draw_header_footer
        )

        self.addPageTemplates([template])

    def afterFlowable(self, flowable):

        # Detect topic/subtopic headings and
        # register them in the table of contents.

        if not isinstance(flowable, Paragraph):

            return

        style_name = flowable.style.name

        heading_levels = {

            "LectureTopic": 0,

            "LectureSubtopic": 1
        }

        if style_name not in heading_levels:

            return

        level = heading_levels[style_name]

        heading = flowable.getPlainText()

        bookmark = getattr(
            flowable,
            "bookmark_key",
            None
        )

        if bookmark:

            self.canv.bookmarkPage(bookmark)

            self.canv.addOutlineEntry(
                heading,
                bookmark,
                level=level,
                closed=False
            )

            self.notify(
                "TOCEntry",
                (
                    level,
                    escape(heading),
                    self.page,
                    bookmark
                )
            )


# -----------------------------------
# Add normal paragraphs
# -----------------------------------

def add_paragraph(story, text, style):

    if text and str(text).strip():

        story.append(
            Paragraph(
                safe_text(text),
                style
            )
        )


# -----------------------------------
# Add bulleted/numbered lists
# -----------------------------------

# def add_list(
#     story,
#     items,
#     styles,
#     numbered=False
# ):

#     items = [
#         str(item).strip()

#         for item in items

#         if str(item).strip()
#     ]

#     if not items:

#         return

#     list_items = [

#         ListItem(

#             Paragraph(
#                 safe_text(item),
#                 styles["LectureBullet"]
#             )

#         )

#         for item in items
#     ]

#     story.append(

#         ListFlowable(

#             list_items,

#             bulletType=(
#                 "1" if numbered else "bullet"
#             ),

#             start=(
#                 "1" if numbered else "\u2022"
#             ),

#             leftIndent=18,

#             bulletFontName=(
#                 styles["LectureBody"].fontName
#             ),

#             bulletFontSize=10
#         )
#     )

#     story.append(Spacer(1, 5))
def add_list(
    story,
    items,
    styles,
    numbered=False
):

    items = [
        str(item).strip()
        for item in items
        if str(item).strip()
    ]

    if not items:
        return

    list_items = [
        ListItem(
            Paragraph(
                safe_text(item),
                styles["LectureBullet"]
            )
        )
        for item in items
    ]

    story.append(
        ListFlowable(
            list_items,

            bulletType=(
                "1" if numbered else "bullet"
            ),

            start=(
                "1" if numbered else "\u2022"
            ),

            leftIndent=18,

            bulletFontName=(
                styles["LectureBody"].fontName
            ),

            bulletFontSize=10
        )
    )

    story.append(Spacer(1, 5))

# -----------------------------------
# Add a text section
# -----------------------------------

def add_text_section(
    story,
    heading,
    text,
    styles
):

    if not text or not str(text).strip():

        return

    add_paragraph(
        story,
        heading,
        styles["LectureSection"]
    )

    add_paragraph(
        story,
        text,
        styles["LectureBody"]
    )


# -----------------------------------
# Add a list section
# -----------------------------------

def add_list_section(
    story,
    heading,
    items,
    styles
):

    if not any(
        str(item).strip()
        for item in items
    ):

        return

    add_paragraph(
        story,
        heading,
        styles["LectureSection"]
    )

    add_list(
        story,
        items,
        styles
    )


# -----------------------------------
# Add formulas
# -----------------------------------

def add_formulas(
    story,
    formulas,
    styles
):

    if not formulas:

        return

    add_paragraph(
        story,
        "Formulas",
        styles["LectureSection"]
    )

    for formula in formulas:

        add_paragraph(
            story,
            formula,
            styles["LectureFormula"]
        )


# -----------------------------------
# Add algorithm/procedure steps
# -----------------------------------

def add_procedures(
    story,
    step_sequences,
    styles
):

    sequences = [
        sequence

        for sequence in step_sequences

        if sequence
    ]

    if not sequences:

        return

    add_paragraph(
        story,
        "Procedures and Algorithm Steps",
        styles["LectureSection"]
    )

    for index, sequence in enumerate(
        sequences,
        start=1
    ):

        if len(sequences) > 1:

            add_paragraph(
                story,
                f"Procedure {index}",
                styles["LectureSection"]
            )

        add_list(
            story,
            sequence,
            styles,
            numbered=True
        )


# -----------------------------------
# Create cover page
# -----------------------------------

def create_cover_page(
    story,
    notes,
    styles
):

    story.append(
        Spacer(1, 45 * mm)
    )

    add_paragraph(
        story,
        "LECTUREAI",
        styles["LectureCoverLabel"]
    )

    add_paragraph(
        story,
        notes["lecture_title"],
        styles["LectureCoverTitle"]
    )

    add_paragraph(
        story,
        "Comprehensive Study Notes",
        styles["LectureSubtitle"]
    )

    story.append(
        Spacer(1, 15 * mm)
    )

    add_paragraph(
        story,
        f"Total topics: {notes['total_topics']}",
        styles["LectureBody"]
    )

    add_paragraph(
        story,
        f"Total concepts: {notes['total_subtopics']}",
        styles["LectureBody"]
    )

    add_paragraph(
        story,
        f"Language: {notes.get('language', 'English')}",
        styles["LectureBody"]
    )

    story.append(
        Spacer(1, 20 * mm)
    )

    add_paragraph(
        story,
        "Automatically generated from lecture content.",
        styles["LectureBody"]
    )

    story.append(PageBreak())


# -----------------------------------
# Create table of contents
# -----------------------------------

def create_table_of_contents(
    story,
    styles
):

    add_paragraph(
        story,
        "Table of Contents",
        styles["LectureTOCTitle"]
    )

    toc = TableOfContents()

    toc.levelStyles = [

        ParagraphStyle(

            name="TOCLevel1",

            fontName=(
                styles["LectureTopic"].fontName
            ),

            fontSize=12,

            leading=20,

            textColor=NAVY,

            leftIndent=0,

            firstLineIndent=0,

            spaceBefore=8
        ),

        ParagraphStyle(

            name="TOCLevel2",

            fontName=(
                styles["LectureBody"].fontName
            ),

            fontSize=10,

            leading=16,

            textColor=DARK_TEXT,

            leftIndent=18,

            firstLineIndent=0
        )
    ]

    toc.dotsMinLevel = 0

    story.append(toc)

    story.append(PageBreak())


# -----------------------------------
# Add topic/subtopic heading
# -----------------------------------

def add_bookmarked_heading(
    story,
    text,
    style,
    bookmark_key
):

    heading = Paragraph(
        safe_text(text),
        style
    )

    heading.bookmark_key = bookmark_key

    story.append(heading)


# -----------------------------------
# Add detailed subtopic notes
# -----------------------------------


def add_visual_references(
    story,
    visuals,
    styles,
    heading="Visual References"
):

    if not visuals:
        return

    add_paragraph(

        story,

        heading,

        styles["LectureSection"]
    )

    visuals = sorted(

        visuals,

        key=lambda visual: visual["timestamp_seconds"]
    )

    for visual in visuals:

        timestamp = format_visual_timestamp(
            visual["timestamp_seconds"]
        )

        image = get_visual_image(visual)

        caption = Paragraph(

            safe_text(
                f"Lecture screenshot at {timestamp}"
            ),

            styles["LectureReference"]
        )

        if image is not None:

            width, height = fit_image(

                image["width"],

                image["height"],

                PAGE_WIDTH - 2 * MARGIN - 12,

                100 * mm
            )

            picture = PDFImage(

                image["path"],

                width=width,

                height=height
            )

            picture.hAlign = "CENTER"

            story.append(

                KeepTogether([

                    picture,

                    caption
                ])
            )

        else:

            story.append(caption)

            add_paragraph(

                story,

                "Original screenshot unavailable.",

                styles["LectureBody"]
            )

        topic = visual.get("topic", "")

        if topic:

            add_paragraph(

                story,

                topic,

                styles["LectureSection"]
            )

        for item in get_visual_text_items(visual):

            add_paragraph(

                story,

                item,

                styles["LectureBody"]
            )

        story.append(
            Spacer(1, 5 * mm)
        )


def add_subtopic(
    story,
    subtopic,
    topic_number,
    subtopic_number,
    styles,
    include_visuals=False
):

    heading = (

        f"{topic_number}.{subtopic_number} "

        f"{subtopic['title']}"
    )

    add_bookmarked_heading(

        story,

        heading,

        styles["LectureSubtopic"],

        f"topic_{topic_number}_sub_{subtopic_number}"
    )

    # Definition

    add_text_section(
        story,
        "Definition",
        subtopic.get("definition", ""),
        styles
    )

    # Detailed explanation

    add_text_section(
        story,
        "Detailed Explanation",
        subtopic.get(
            "detailed_explanation",
            ""
        ),
        styles
    )

    # Key points

    add_list_section(
        story,
        "Key Points",
        subtopic.get("key_points", []),
        styles
    )

    # Examples

    add_list_section(
        story,
        "Examples and Analogies",
        subtopic.get("examples", []),
        styles
    )

    # Formulas

    add_formulas(
        story,
        subtopic.get("formulas", []),
        styles
    )

    # Procedures

    add_procedures(
        story,
        subtopic.get("step_sequences", []),
        styles
    )

    # Advantages

    add_list_section(
        story,
        "Advantages",
        subtopic.get("advantages", []),
        styles
    )

    # Disadvantages

    add_list_section(
        story,
        "Disadvantages and Limitations",
        subtopic.get("disadvantages", []),
        styles
    )

    # Revision points

    add_list_section(
        story,
        "Quick Revision",
        subtopic.get("revision_points", []),
        styles
    )

    # Visual educational content

    if include_visuals:

        add_visual_references(

            story,

            subtopic.get("visual_references", []),

            styles
        )

    # Lecture timestamps

    start = format_timestamp(
        subtopic.get("start_seconds", 0)
    )

    end = format_timestamp(
        subtopic.get("end_seconds", 0)
    )

    add_paragraph(

        story,

        f"Lecture reference: {start} - {end}",

        styles["LectureReference"]
    )

    story.append(
        Spacer(1, 5 * mm)
    )


# -----------------------------------
# Add complete topic
# -----------------------------------

def add_topic(
    story,
    topic,
    topic_number,
    styles,
    include_visuals=False
):

    add_bookmarked_heading(

        story,

        f"{topic_number}. {topic['topic']}",

        styles["LectureTopic"],

        f"topic_{topic_number}"
    )

    add_text_section(

        story,

        "Topic Overview",

        topic.get("topic_overview", ""),

        styles
    )

    for subtopic_number, subtopic in enumerate(

        topic["subtopics"],

        start=1
    ):

        add_subtopic(

            story,

            subtopic,

            topic_number,

            subtopic_number,

            styles,

            include_visuals=include_visuals
        )

    add_list_section(

        story,

        "Topic Summary",

        topic.get("topic_summary", []),

        styles
    )


# -----------------------------------
# Main PDF generator
# -----------------------------------

def generate_pdf(
    structured_notes,
    output_path="output/lecture_notes.pdf",
    include_visuals=False
):

    topics = structured_notes["topics"]

    if not topics:

        raise ValueError(
            "No topics available for PDF generation"
        )

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    styles = create_styles()

    document = LectureDocument(

        str(output_path),

        pagesize=A4,

        leftMargin=MARGIN,

        rightMargin=MARGIN,

        topMargin=22 * mm,

        bottomMargin=22 * mm,

        title=structured_notes["lecture_title"],

        author="LectureAI"
    )

    story = []

    # Cover page

    create_cover_page(
        story,
        structured_notes,
        styles
    )

    # Table of contents

    create_table_of_contents(
        story,
        styles
    )

    # Educational content

    for topic_number, topic in enumerate(

        topics,

        start=1
    ):

        print(
            f"Creating PDF notes for: "
            f"{topic['topic']}"
        )

        if topic_number > 1:

            story.append(PageBreak())

        add_topic(

            story,

            topic,

            topic_number,

            styles,
            include_visuals=include_visuals

        )

    if include_visuals:

        unmatched_visuals = structured_notes.get(
            "unmatched_visuals",
            []
        )

        if unmatched_visuals:

            story.append(PageBreak())

            add_bookmarked_heading(

                story,

                "Additional Visual Content",

                styles["LectureTopic"],

                "additional_visual_content"
            )

            add_visual_references(

                story,

                unmatched_visuals,

                styles,

                heading="Additional Lecture Screenshots"
            )

    # Multi-pass build for automatic TOC

    document.multiBuild(story)

    print("\nPDF generated successfully.")

    print(f"Total pages: {document.page}")

    print(f"Saved to: {output_path}")

    return str(output_path)
