from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import reportlab
from reportlab.graphics import renderPDF, renderSVG
from reportlab.graphics.shapes import Circle, Drawing, Image, Line, Path as ShapePath, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from app.models.ebook import EbookType
from app.utils.filesystem import export_dir_for_ebook


PAGE_WIDTH, PAGE_HEIGHT = A4
COLLECTION_LABEL = "CAPACITACIÓN DOCENTE"
SPECIALIZATION_LABEL = "CURSO DE ESPECIALIZACIÓN"
PHOTO_BACKGROUND_PATH = Path(__file__).resolve().parents[1] / "assets" / "teacher_training_photo_background.jpg"
PHOTO_PREVIEW_PATH = Path(__file__).resolve().parents[1] / "assets" / "teacher_training_photo_background_preview.jpg"
SPECIALIZATION_ASSETS_PATH = Path(__file__).resolve().parents[1] / "assets" / "specialization"
TEACHER_TRAINING_VERSION = "3"
SPECIALIZATION_VERSION = "1"

BACKGROUND_LEFT = HexColor("#16083D")
BACKGROUND_RIGHT = HexColor("#30106B")
VIOLET_DARK = HexColor("#21104F")
VIOLET = HexColor("#6E35CC")
VIOLET_LIGHT = HexColor("#8749E5")
LILAC = HexColor("#C18AFF")
WHITE = colors.white


def _register_fonts() -> tuple[str, str]:
    fonts_dir = Path(reportlab.__file__).resolve().parent / "fonts"
    regular_name = "TeacherTrainingVera"
    bold_name = "TeacherTrainingVeraBold"
    try:
        if regular_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(regular_name, str(fonts_dir / "Vera.ttf")))
        if bold_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(bold_name, str(fonts_dir / "VeraBd.ttf")))
        return regular_name, bold_name
    except Exception:
        return "Helvetica", "Helvetica-Bold"


FONT_REGULAR, FONT_BOLD = _register_fonts()


@dataclass(frozen=True)
class TitleLayout:
    lines: tuple[str, ...]
    font_size: float
    leading: float


@dataclass(frozen=True)
class CoverProfile:
    ebook_type: EbookType
    asset_name: str
    collection_label: str = SPECIALIZATION_LABEL
    version: str = SPECIALIZATION_VERSION

    @property
    def background_path(self) -> Path:
        return SPECIALIZATION_ASSETS_PATH / f"{self.asset_name}_background.jpg"

    @property
    def preview_path(self) -> Path:
        return SPECIALIZATION_ASSETS_PATH / f"{self.asset_name}_background_preview.jpg"


SPECIALIZATION_PROFILES: dict[EbookType, CoverProfile] = {
    EbookType.law: CoverProfile(EbookType.law, "law"),
    EbookType.public_management: CoverProfile(EbookType.public_management, "public_management"),
    EbookType.office: CoverProfile(EbookType.office, "office"),
    EbookType.health: CoverProfile(EbookType.health, "health"),
    EbookType.technology: CoverProfile(EbookType.technology, "technology"),
    EbookType.civil_engineering: CoverProfile(EbookType.civil_engineering, "civil_engineering"),
    EbookType.agronomy: CoverProfile(EbookType.agronomy, "agronomy"),
}


def has_collection_cover(ebook_type: str | EbookType) -> bool:
    try:
        return EbookType(ebook_type) != EbookType.standard
    except ValueError:
        return False


def _normalized_ebook_type(ebook_type: str | EbookType) -> EbookType:
    normalized = EbookType(ebook_type)
    if normalized == EbookType.standard:
        raise ValueError("El ebook estándar no utiliza una portada de colección.")
    return normalized


def _cover_version(ebook_type: str | EbookType) -> str:
    normalized = _normalized_ebook_type(ebook_type)
    version = TEACHER_TRAINING_VERSION if normalized == EbookType.teacher_training else SPECIALIZATION_VERSION
    return f"{normalized.value}:{version}"


def calculate_title_layout(topic: str, *, specialization: bool = False) -> TitleLayout:
    title = topic.strip().upper()
    words = title.split()
    if specialization and len(words) <= 3:
        starting_size = 64.0
    elif specialization and len(words) <= 7:
        starting_size = 52.0
    elif specialization and len(words) <= 11:
        starting_size = 43.0
    elif specialization:
        starting_size = 35.0
    elif len(words) <= 3:
        starting_size = 50.0
    elif len(words) <= 7:
        starting_size = 41.0
    elif len(words) <= 11:
        starting_size = 34.0
    else:
        starting_size = 28.0

    max_width = PAGE_WIDTH * 0.87
    max_height = PAGE_HEIGHT * (0.37 if specialization else 0.33)
    for font_size in _descending_sizes(starting_size, 20.0, 1.0):
        lines = _wrap_words(title, max_width, FONT_BOLD, font_size)
        leading = font_size * 1.08
        widest_line = max(pdfmetrics.stringWidth(line, FONT_BOLD, font_size) for line in lines)
        if lines and widest_line <= max_width and len(lines) * leading <= max_height:
            return TitleLayout(tuple(lines), font_size, leading)

    lines = _wrap_words(title, max_width, FONT_BOLD, 19.0)
    return TitleLayout(tuple(lines), 19.0, 20.5)


def build_collection_cover(topic: str, ebook_type: str | EbookType, *, preview: bool = False) -> Drawing:
    topic = " ".join(topic.strip().split())
    normalized_type = _normalized_ebook_type(ebook_type)
    drawing = Drawing(PAGE_WIDTH, PAGE_HEIGHT)

    is_teacher_training = normalized_type == EbookType.teacher_training
    if is_teacher_training:
        preferred_photo = PHOTO_PREVIEW_PATH if preview and PHOTO_PREVIEW_PATH.exists() else PHOTO_BACKGROUND_PATH
    else:
        profile = SPECIALIZATION_PROFILES[normalized_type]
        preferred_photo = profile.preview_path if preview and profile.preview_path.exists() else profile.background_path
    photo_path = preferred_photo if preferred_photo.exists() else None
    photo_mode = photo_path is not None
    _draw_background(drawing, photo_path)
    _draw_halftone_pattern(drawing)
    if not photo_mode and is_teacher_training:
        _draw_training_scene(drawing, topic)
        _draw_academic_desk(drawing)
    _draw_lower_waves(drawing, photo_mode)
    if is_teacher_training:
        _draw_growth_badge(drawing)
        _draw_collection_header(drawing)
    else:
        _draw_specialization_badge(drawing)
        _draw_specialization_header(drawing)
    _draw_title_and_topic(drawing, topic, specialization=not is_teacher_training)
    return drawing


def build_teacher_training_cover(topic: str, *, preview: bool = False) -> Drawing:
    return build_collection_cover(topic, EbookType.teacher_training, preview=preview)


def draw_collection_cover(pdf: canvas.Canvas, topic: str, ebook_type: str | EbookType) -> None:
    pdf.setPageSize(A4)
    renderPDF.draw(build_collection_cover(topic, ebook_type), pdf, 0, 0)


def draw_teacher_training_cover(pdf: canvas.Canvas, topic: str) -> None:
    draw_collection_cover(pdf, topic, EbookType.teacher_training)


def collection_cover_svg(topic: str, ebook_type: str | EbookType) -> bytes:
    svg = renderSVG.drawToString(build_collection_cover(topic, ebook_type, preview=True))
    svg = svg.replace(
        "font-family: TeacherTrainingVeraBold;",
        "font-family: Arial, Helvetica, sans-serif; font-weight: 800;",
    )
    svg = svg.replace(
        "font-family: TeacherTrainingVera;",
        "font-family: Arial, Helvetica, sans-serif; font-weight: 400;",
    )
    return svg.encode("utf-8")


def teacher_training_cover_svg(topic: str) -> bytes:
    return collection_cover_svg(topic, EbookType.teacher_training)


def ensure_collection_cover_svg(ebook_id: str, topic: str, ebook_type: str | EbookType) -> Path:
    output_dir = export_dir_for_ebook(ebook_id)
    path = output_dir / "cover.svg"
    version_path = output_dir / "cover.version"
    current_version = version_path.read_text(encoding="utf-8").strip() if version_path.exists() else ""
    expected_version = _cover_version(ebook_type)
    if not path.exists() or current_version != expected_version:
        path.write_bytes(collection_cover_svg(topic, ebook_type))
        version_path.write_text(expected_version, encoding="utf-8")
    return path


def ensure_teacher_training_cover_svg(ebook_id: str, topic: str) -> Path:
    return ensure_collection_cover_svg(ebook_id, topic, EbookType.teacher_training)


def collection_artifact_is_current(ebook_id: str, artifact: str, ebook_type: str | EbookType) -> bool:
    marker = export_dir_for_ebook(ebook_id) / f"{artifact}.cover-version"
    try:
        return marker.read_text(encoding="utf-8").strip() == _cover_version(ebook_type)
    except OSError:
        return False


def teacher_training_artifact_is_current(ebook_id: str, artifact: str) -> bool:
    return collection_artifact_is_current(ebook_id, artifact, EbookType.teacher_training)


def mark_collection_artifact_current(ebook_id: str, artifact: str, ebook_type: str | EbookType) -> None:
    marker = export_dir_for_ebook(ebook_id) / f"{artifact}.cover-version"
    marker.write_text(_cover_version(ebook_type), encoding="utf-8")


def mark_teacher_training_artifact_current(ebook_id: str, artifact: str) -> None:
    mark_collection_artifact_current(ebook_id, artifact, EbookType.teacher_training)


def write_collection_cover_pdf(path: Path, topic: str, ebook_type: str | EbookType) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(path), pagesize=A4)
    draw_collection_cover(pdf, topic, ebook_type)
    pdf.showPage()
    pdf.save()


def write_teacher_training_cover_pdf(path: Path, topic: str) -> None:
    write_collection_cover_pdf(path, topic, EbookType.teacher_training)


def _draw_background(drawing: Drawing, photo_path: Path | None) -> None:
    if photo_path is not None:
        drawing.add(Image(0, 0, PAGE_WIDTH, PAGE_HEIGHT, str(photo_path)))
        drawing.add(Rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, fillColor=_alpha(VIOLET_DARK, 0.12), strokeColor=None))
        overlay_bands = 36
        overlay_width = PAGE_WIDTH * 0.78 / overlay_bands + 0.5
        for index in range(overlay_bands):
            ratio = index / max(1, overlay_bands - 1)
            alpha = 0.5 * (1 - ratio) ** 1.8
            drawing.add(
                Rect(
                    index * PAGE_WIDTH * 0.78 / overlay_bands,
                    PAGE_HEIGHT * 0.35,
                    overlay_width,
                    PAGE_HEIGHT * 0.65,
                    fillColor=_alpha(BACKGROUND_LEFT, alpha),
                    strokeColor=None,
                )
            )
        return

    bands = 64
    band_width = PAGE_WIDTH / bands + 0.5
    for index in range(bands):
        ratio = index / max(1, bands - 1)
        color = _mix(BACKGROUND_LEFT, BACKGROUND_RIGHT, ratio)
        drawing.add(Rect(index * PAGE_WIDTH / bands, 0, band_width, PAGE_HEIGHT, fillColor=color, strokeColor=None))

    drawing.add(Circle(PAGE_WIDTH * 0.84, PAGE_HEIGHT * 0.78, 190, fillColor=_alpha(VIOLET_LIGHT, 0.11), strokeColor=None))
    drawing.add(Circle(PAGE_WIDTH * 0.68, PAGE_HEIGHT * 0.46, 235, fillColor=_alpha(VIOLET, 0.08), strokeColor=None))


def _draw_halftone_pattern(drawing: Drawing) -> None:
    origin_x = PAGE_WIDTH - 121
    origin_y = PAGE_HEIGHT - 57
    for row in range(6):
        for column in range(7):
            radius = 1.1 + (row + column) * 0.22
            drawing.add(
                Circle(
                    origin_x + column * 16,
                    origin_y - row * 14,
                    radius,
                    fillColor=_alpha(LILAC, 0.34),
                    strokeColor=None,
                )
            )


def _draw_collection_header(drawing: Drawing) -> None:
    center_x = PAGE_WIDTH * 0.123
    center_y = PAGE_HEIGHT * 0.9
    radius = 39
    band_x = center_x + 18
    band_y = center_y - 29
    band_width = PAGE_WIDTH * 0.56
    drawing.add(Rect(band_x, band_y, band_width, 58, 16, 16, fillColor=VIOLET, strokeColor=None))
    drawing.add(Rect(band_x + 20, band_y + 3, band_width - 26, 52, 14, 14, fillColor=_alpha(VIOLET_LIGHT, 0.46), strokeColor=None))
    drawing.add(Circle(center_x, center_y, radius, fillColor=VIOLET_DARK, strokeColor=WHITE, strokeWidth=3.0))
    drawing.add(Circle(center_x, center_y, radius - 4.2, fillColor=None, strokeColor=_alpha(LILAC, 0.24), strokeWidth=0.9))

    _draw_training_badge_icon(drawing, center_x, center_y)

    drawing.add(
        String(
            band_x + 48,
            band_y + 18.7,
            COLLECTION_LABEL,
            fontName=FONT_BOLD,
            fontSize=18.5,
            fillColor=WHITE,
        )
    )


def _draw_training_badge_icon(drawing: Drawing, center_x: float, center_y: float) -> None:
    """Draw the fixed institutional trainer-and-audience pictogram."""
    ink = WHITE
    stroke = 1.65

    # Teaching board with a small chart and a stable baseline.
    board_x = center_x - 6
    board_y = center_y + 3
    drawing.add(Rect(board_x, board_y, 27, 18, 2.3, 2.3, fillColor=None, strokeColor=ink, strokeWidth=stroke))
    drawing.add(Line(board_x + 4, board_y + 5, board_x + 10, board_y + 10, strokeColor=ink, strokeWidth=1.25))
    drawing.add(Line(board_x + 10, board_y + 10, board_x + 16, board_y + 7, strokeColor=ink, strokeWidth=1.25))
    drawing.add(Circle(board_x + 4, board_y + 5, 1.4, fillColor=ink, strokeColor=None))
    drawing.add(Circle(board_x + 10, board_y + 10, 1.4, fillColor=ink, strokeColor=None))
    drawing.add(Circle(board_x + 16, board_y + 7, 1.4, fillColor=ink, strokeColor=None))
    drawing.add(Line(board_x + 13.5, board_y, board_x + 13.5, board_y - 3.5, strokeColor=ink, strokeWidth=stroke))

    # Adult trainer: head, torso, raised arm and pointer.
    trainer_x = center_x - 19
    drawing.add(Circle(trainer_x, center_y + 16, 4.1, fillColor=None, strokeColor=ink, strokeWidth=stroke))
    trainer_body = ShapePath(fillColor=None, strokeColor=ink, strokeWidth=stroke)
    trainer_body.moveTo(trainer_x - 6.5, center_y - 4)
    trainer_body.curveTo(trainer_x - 6, center_y + 7, trainer_x - 3, center_y + 10, trainer_x, center_y + 10)
    trainer_body.curveTo(trainer_x + 3.5, center_y + 10, trainer_x + 5.5, center_y + 6, trainer_x + 5.5, center_y - 4)
    drawing.add(trainer_body)
    drawing.add(Line(trainer_x - 6.2, center_y + 5, trainer_x - 11.5, center_y - 1, strokeColor=ink, strokeWidth=stroke))
    drawing.add(Line(trainer_x + 5, center_y + 6.5, trainer_x + 13, center_y + 12.5, strokeColor=ink, strokeWidth=stroke))
    drawing.add(Line(trainer_x + 12.5, center_y + 12.5, board_x + 17, board_y + 14, strokeColor=ink, strokeWidth=1.1))

    # Three adult participants with rounded shoulder silhouettes.
    for learner_x in (center_x - 15, center_x, center_x + 15):
        drawing.add(Circle(learner_x, center_y - 10, 3.7, fillColor=None, strokeColor=ink, strokeWidth=1.5))
        shoulders = ShapePath(fillColor=None, strokeColor=ink, strokeWidth=1.5)
        shoulders.moveTo(learner_x - 7.5, center_y - 22)
        shoulders.curveTo(learner_x - 7, center_y - 16.5, learner_x - 3.7, center_y - 14.5, learner_x, center_y - 14.5)
        shoulders.curveTo(learner_x + 3.7, center_y - 14.5, learner_x + 7, center_y - 16.5, learner_x + 7.5, center_y - 22)
        drawing.add(shoulders)


def _draw_specialization_header(drawing: Drawing) -> None:
    center_x = PAGE_WIDTH * 0.123
    center_y = PAGE_HEIGHT * 0.9
    radius = 39
    band_x = center_x + 18
    band_y = center_y - 29
    band_width = PAGE_WIDTH * 0.56
    drawing.add(Rect(band_x, band_y, band_width, 58, 16, 16, fillColor=VIOLET, strokeColor=_alpha(WHITE, 0.72), strokeWidth=0.8))
    drawing.add(Rect(band_x + 20, band_y + 3, band_width - 26, 52, 14, 14, fillColor=_alpha(VIOLET_LIGHT, 0.43), strokeColor=None))
    drawing.add(Circle(center_x, center_y, radius, fillColor=VIOLET_DARK, strokeColor=WHITE, strokeWidth=3.0))
    drawing.add(Circle(center_x, center_y, radius - 4.2, fillColor=None, strokeColor=_alpha(LILAC, 0.24), strokeWidth=0.9))
    _draw_professional_badge_icon(drawing, center_x, center_y)
    drawing.add(
        String(
            band_x + 43,
            band_y + 19.4,
            SPECIALIZATION_LABEL,
            fontName=FONT_BOLD,
            fontSize=17.0,
            fillColor=WHITE,
        )
    )


def _draw_professional_badge_icon(drawing: Drawing, center_x: float, center_y: float) -> None:
    ink = WHITE
    stroke = 1.65
    person_x = center_x - 16
    drawing.add(Circle(person_x, center_y + 16, 5.2, fillColor=None, strokeColor=ink, strokeWidth=stroke))
    body = ShapePath(fillColor=None, strokeColor=ink, strokeWidth=stroke)
    body.moveTo(person_x - 10, center_y - 11)
    body.curveTo(person_x - 9, center_y + 3, person_x - 5, center_y + 9, person_x, center_y + 9)
    body.curveTo(person_x + 5, center_y + 9, person_x + 9, center_y + 3, person_x + 10, center_y - 11)
    drawing.add(body)
    drawing.add(Line(person_x - 10, center_y - 11, person_x - 10, center_y - 19, strokeColor=ink, strokeWidth=stroke))
    drawing.add(Line(person_x + 10, center_y - 11, person_x + 10, center_y - 19, strokeColor=ink, strokeWidth=stroke))
    drawing.add(Line(person_x - 10, center_y - 19, person_x + 10, center_y - 19, strokeColor=ink, strokeWidth=stroke))
    drawing.add(Line(person_x - 3, center_y + 7, person_x, center_y + 2, strokeColor=ink, strokeWidth=1.25))
    drawing.add(Line(person_x + 3, center_y + 7, person_x, center_y + 2, strokeColor=ink, strokeWidth=1.25))
    drawing.add(Line(person_x, center_y + 2, person_x, center_y - 8, strokeColor=ink, strokeWidth=1.25))

    document_x = center_x + 3
    document_y = center_y - 9
    drawing.add(Rect(document_x, document_y, 24, 30, 2.2, 2.2, fillColor=None, strokeColor=ink, strokeWidth=stroke))
    for offset in (0, 6, 12):
        drawing.add(Line(document_x + 5, document_y + 22 - offset, document_x + 19, document_y + 22 - offset, strokeColor=ink, strokeWidth=1.35))
    drawing.add(Circle(document_x + 18, document_y + 1, 5.0, fillColor=VIOLET_DARK, strokeColor=ink, strokeWidth=1.5))
    drawing.add(Polygon([document_x + 14, document_y - 2, document_x + 16, document_y - 10, document_x + 19, document_y - 6, document_x + 22, document_y - 10, document_x + 22, document_y - 2], fillColor=None, strokeColor=ink, strokeWidth=1.35))
    drawing.add(Line(document_x + 22, document_y + 29, document_x + 30, document_y + 36, strokeColor=ink, strokeWidth=1.8))
    drawing.add(Line(document_x + 30, document_y + 36, document_x + 30, document_y + 30, strokeColor=ink, strokeWidth=1.8))
    drawing.add(Line(document_x + 30, document_y + 36, document_x + 24, document_y + 36, strokeColor=ink, strokeWidth=1.8))


def _draw_title_and_topic(drawing: Drawing, topic: str, *, specialization: bool = False) -> None:
    layout = calculate_title_layout(topic, specialization=specialization)
    x = PAGE_WIDTH * 0.064
    title_top = PAGE_HEIGHT * (0.825 if specialization else 0.795)
    baseline = title_top - layout.font_size

    for line in layout.lines:
        drawing.add(String(x, baseline, line, fontName=FONT_BOLD, fontSize=layout.font_size, fillColor=WHITE))
        baseline -= layout.leading

    divider_y = baseline - 1
    divider_width = PAGE_WIDTH * (0.43 if specialization else 0.49)
    drawing.add(Line(x, divider_y, x + divider_width, divider_y, strokeColor=LILAC, strokeWidth=1.5))
    drawing.add(Circle(x + divider_width, divider_y, 4.1, fillColor=LILAC, strokeColor=None))

    topic_max_width = PAGE_WIDTH * 0.49
    topic_font_size = 11.5
    topic_lines = _wrap_words(f"Tema: {topic}", topic_max_width, FONT_REGULAR, topic_font_size)
    while len(topic_lines) > 3 and topic_font_size > 8.5:
        topic_font_size -= 0.5
        topic_lines = _wrap_words(f"Tema: {topic}", topic_max_width, FONT_REGULAR, topic_font_size)
    topic_y = divider_y - 23
    for index, line in enumerate(topic_lines[:3]):
        if index == 0 and line.startswith("Tema:"):
            prefix = "Tema:"
            remainder = line[len(prefix) :]
            drawing.add(String(x, topic_y, prefix, fontName=FONT_BOLD, fontSize=topic_font_size, fillColor=WHITE))
            drawing.add(
                String(
                    x + pdfmetrics.stringWidth(prefix + " ", FONT_BOLD, topic_font_size),
                    topic_y,
                    remainder.strip(),
                    fontName=FONT_REGULAR,
                    fontSize=topic_font_size,
                    fillColor=WHITE,
                )
            )
        else:
            drawing.add(String(x, topic_y, line, fontName=FONT_REGULAR, fontSize=topic_font_size, fillColor=WHITE))
        topic_y -= 15


def _draw_training_scene(drawing: Drawing, topic: str) -> None:
    board_x, board_y, board_w, board_h = PAGE_WIDTH * 0.56, PAGE_HEIGHT * 0.25, PAGE_WIDTH * 0.36, PAGE_HEIGHT * 0.25
    drawing.add(
        Rect(
            board_x,
            board_y,
            board_w,
            board_h,
            12,
            12,
            fillColor=_alpha(VIOLET_DARK, 0.72),
            strokeColor=_alpha(LILAC, 0.66),
            strokeWidth=1.4,
        )
    )
    drawing.add(Rect(board_x + 12, board_y + 14, board_w - 24, board_h - 28, 8, 8, fillColor=_alpha(WHITE, 0.055), strokeColor=None))
    _draw_board_concept(drawing, topic, board_x + 28, board_y + board_h * 0.57)

    # Adult trainer in front of the board.
    trainer_x = board_x + 35
    trainer_y = board_y - 7
    skin = _alpha(LILAC, 0.74)
    suit = _alpha(VIOLET_LIGHT, 0.78)
    drawing.add(Circle(trainer_x, trainer_y + 105, 12, fillColor=skin, strokeColor=None))
    drawing.add(Polygon([trainer_x - 21, trainer_y + 28, trainer_x - 14, trainer_y + 90, trainer_x + 17, trainer_y + 90, trainer_x + 27, trainer_y + 28], fillColor=suit, strokeColor=None))
    drawing.add(Line(trainer_x + 9, trainer_y + 80, board_x + 104, board_y + 117, strokeColor=skin, strokeWidth=5.2))
    drawing.add(Line(trainer_x - 10, trainer_y + 30, trainer_x - 14, trainer_y - 5, strokeColor=_alpha(WHITE, 0.58), strokeWidth=5.5))
    drawing.add(Line(trainer_x + 14, trainer_y + 30, trainer_x + 20, trainer_y - 5, strokeColor=_alpha(WHITE, 0.58), strokeWidth=5.5))

    # Adult participants, kept monochromatic and subordinate to the title.
    for index, participant_x in enumerate((board_x + 100, board_x + 145, board_x + 190)):
        participant_y = board_y - 7 + (index % 2) * 7
        drawing.add(Circle(participant_x, participant_y + 58, 11, fillColor=_alpha(LILAC, 0.57), strokeColor=None))
        drawing.add(
            Polygon(
                [participant_x - 22, participant_y + 5, participant_x - 15, participant_y + 45, participant_x + 15, participant_y + 45, participant_x + 22, participant_y + 5],
                fillColor=_alpha(VIOLET_LIGHT, 0.5),
                strokeColor=None,
            )
        )
        drawing.add(Rect(participant_x - 28, participant_y - 3, 56, 5, 2, 2, fillColor=_alpha(WHITE, 0.28), strokeColor=None))


def _draw_board_concept(drawing: Drawing, topic: str, x: float, y: float) -> None:
    normalized = topic.casefold()
    ink = _alpha(LILAC, 0.68)
    if any(word in normalized for word in ("tic", "digital", "tecnolog", "virtual", "comput")):
        drawing.add(Rect(x, y - 14, 47, 31, 3, 3, fillColor=None, strokeColor=ink, strokeWidth=1.8))
        drawing.add(Line(x + 16, y - 20, x + 31, y - 20, strokeColor=ink, strokeWidth=1.8))
        drawing.add(Line(x + 23, y - 14, x + 23, y - 20, strokeColor=ink, strokeWidth=1.8))
        drawing.add(Circle(x + 71, y + 2, 13, fillColor=None, strokeColor=ink, strokeWidth=1.6))
        drawing.add(Line(x + 47, y + 2, x + 58, y + 2, strokeColor=ink, strokeWidth=1.4))
    elif any(word in normalized for word in ("colabor", "equipo", "comunica", "grupo")):
        centers = ((x + 8, y), (x + 45, y + 18), (x + 76, y - 7))
        drawing.add(Line(centers[0][0], centers[0][1], centers[1][0], centers[1][1], strokeColor=ink, strokeWidth=1.5))
        drawing.add(Line(centers[1][0], centers[1][1], centers[2][0], centers[2][1], strokeColor=ink, strokeWidth=1.5))
        drawing.add(Line(centers[0][0], centers[0][1], centers[2][0], centers[2][1], strokeColor=ink, strokeWidth=1.5))
        for center_x, center_y in centers:
            drawing.add(Circle(center_x, center_y, 7, fillColor=None, strokeColor=ink, strokeWidth=1.8))
    elif any(word in normalized for word in ("evalu", "retroaliment", "progreso", "desempe")):
        for index in range(3):
            row_y = y + 15 - index * 18
            drawing.add(Rect(x, row_y, 10, 10, 1, 1, fillColor=None, strokeColor=ink, strokeWidth=1.5))
            drawing.add(Line(x + 18, row_y + 5, x + 79, row_y + 5, strokeColor=ink, strokeWidth=1.6))
        drawing.add(Line(x + 2, y + 20, x + 5, y + 16, strokeColor=ink, strokeWidth=1.3))
        drawing.add(Line(x + 5, y + 16, x + 11, y + 25, strokeColor=ink, strokeWidth=1.3))
    else:
        # Neutral thinking/learning constellation.
        drawing.add(Circle(x + 33, y + 2, 25, fillColor=None, strokeColor=ink, strokeWidth=1.7))
        drawing.add(Line(x + 15, y + 2, x + 51, y + 2, strokeColor=ink, strokeWidth=1.2))
        drawing.add(Line(x + 33, y - 20, x + 33, y + 24, strokeColor=ink, strokeWidth=1.2))
        for point_x, point_y in ((x + 15, y + 2), (x + 33, y + 24), (x + 51, y + 2), (x + 33, y - 20)):
            drawing.add(Circle(point_x, point_y, 3.2, fillColor=ink, strokeColor=None))


def _draw_academic_desk(drawing: Drawing) -> None:
    base_y = 49
    # Books.
    book_colors = (VIOLET_DARK, VIOLET, VIOLET_LIGHT, LILAC)
    book_specs = ((38, 123), (48, 132), (42, 126), (53, 116))
    current_y = base_y
    for index, (book_x, book_w) in enumerate(book_specs):
        drawing.add(Rect(book_x, current_y, book_w, 16, 3, 3, fillColor=book_colors[index], strokeColor=_alpha(WHITE, 0.55), strokeWidth=0.8))
        drawing.add(Line(book_x + 13, current_y + 2, book_x + 13, current_y + 14, strokeColor=_alpha(WHITE, 0.6), strokeWidth=0.8))
        current_y += 15

    # Apple with a restrained natural accent.
    apple_x, apple_y = 91, current_y + 11
    apple = ShapePath(fillColor=HexColor("#A63857"), strokeColor=_alpha(WHITE, 0.42), strokeWidth=0.7)
    apple.moveTo(apple_x, apple_y - 17)
    apple.curveTo(apple_x - 20, apple_y - 13, apple_x - 21, apple_y + 11, apple_x - 7, apple_y + 15)
    apple.curveTo(apple_x - 2, apple_y + 18, apple_x + 1, apple_y + 13, apple_x + 4, apple_y + 15)
    apple.curveTo(apple_x + 20, apple_y + 13, apple_x + 19, apple_y - 12, apple_x, apple_y - 17)
    apple.closePath()
    drawing.add(apple)
    drawing.add(Line(apple_x, apple_y + 14, apple_x + 4, apple_y + 25, strokeColor=_alpha(WHITE, 0.65), strokeWidth=1.6))
    leaf = ShapePath(fillColor=_alpha(LILAC, 0.85), strokeColor=None)
    leaf.moveTo(apple_x + 4, apple_y + 23)
    leaf.curveTo(apple_x + 15, apple_y + 30, apple_x + 19, apple_y + 20, apple_x + 7, apple_y + 18)
    leaf.closePath()
    drawing.add(leaf)

    # Pencil cup.
    drawing.add(Polygon([181, 51, 217, 51, 212, 103, 186, 103], fillColor=_alpha(VIOLET, 0.9), strokeColor=_alpha(WHITE, 0.7), strokeWidth=0.8))
    for pencil_x, top_y in ((188, 129), (197, 136), (207, 127), (215, 133)):
        drawing.add(Line(pencil_x, 98, pencil_x - 2, top_y, strokeColor=LILAC, strokeWidth=2.4))

    # Open notebook and pen.
    drawing.add(Polygon([239, 50, 317, 63, 310, 120, 236, 108], fillColor=_alpha(WHITE, 0.88), strokeColor=_alpha(LILAC, 0.7), strokeWidth=0.8))
    drawing.add(Polygon([317, 63, 390, 50, 394, 108, 320, 120], fillColor=_alpha(WHITE, 0.8), strokeColor=_alpha(LILAC, 0.7), strokeWidth=0.8))
    drawing.add(Line(317, 63, 320, 120, strokeColor=_alpha(VIOLET, 0.62), strokeWidth=1.0))
    for offset in (0, 12, 24):
        drawing.add(Line(251, 78 + offset, 303, 86 + offset, strokeColor=_alpha(VIOLET_DARK, 0.28), strokeWidth=0.7))
        drawing.add(Line(330, 86 + offset, 382, 77 + offset, strokeColor=_alpha(VIOLET_DARK, 0.28), strokeWidth=0.7))
    drawing.add(Line(286, 67, 365, 98, strokeColor=VIOLET_LIGHT, strokeWidth=3.1))
    drawing.add(Circle(365, 98, 2.3, fillColor=LILAC, strokeColor=None))


def _draw_specialization_badge(drawing: Drawing) -> None:
    center_x, center_y, radius = PAGE_WIDTH - 68, 75, 44
    drawing.add(Circle(center_x + 2.5, center_y - 2.5, radius + 1.5, fillColor=_alpha(BACKGROUND_LEFT, 0.45), strokeColor=None))
    drawing.add(Circle(center_x, center_y, radius, fillColor=VIOLET_DARK, strokeColor=WHITE, strokeWidth=3.0))
    drawing.add(Circle(center_x, center_y, radius - 4.8, fillColor=None, strokeColor=_alpha(LILAC, 0.3), strokeWidth=0.9))

    # Certificate/document.
    doc_x, doc_y = center_x - 24, center_y - 19
    drawing.add(Rect(doc_x, doc_y, 36, 45, 3, 3, fillColor=None, strokeColor=WHITE, strokeWidth=2.25))
    for offset, width in ((0, 22), (8, 19), (16, 14)):
        drawing.add(Line(doc_x + 7, doc_y + 34 - offset, doc_x + 7 + width, doc_y + 34 - offset, strokeColor=WHITE, strokeWidth=1.85))

    # Recognition seal.
    seal_x, seal_y = doc_x + 27, doc_y + 3
    drawing.add(Circle(seal_x, seal_y, 7.2, fillColor=VIOLET_DARK, strokeColor=WHITE, strokeWidth=1.9))
    drawing.add(Circle(seal_x, seal_y, 2.7, fillColor=None, strokeColor=WHITE, strokeWidth=1.35))
    drawing.add(Polygon([seal_x - 5, seal_y - 5, seal_x - 6, seal_y - 15, seal_x, seal_y - 11, seal_x + 5, seal_y - 15, seal_x + 5, seal_y - 5], fillColor=None, strokeColor=WHITE, strokeWidth=1.45))

    # Professional growth arrow.
    arrow = ShapePath(fillColor=None, strokeColor=WHITE, strokeWidth=2.6)
    arrow.moveTo(center_x + 2, center_y - 5)
    arrow.lineTo(center_x + 15, center_y + 8)
    arrow.lineTo(center_x + 23, center_y + 2)
    arrow.lineTo(center_x + 34, center_y + 18)
    drawing.add(arrow)
    drawing.add(Line(center_x + 34, center_y + 18, center_x + 26, center_y + 16, strokeColor=WHITE, strokeWidth=2.6))
    drawing.add(Line(center_x + 34, center_y + 18, center_x + 33, center_y + 10, strokeColor=WHITE, strokeWidth=2.6))


def _draw_growth_badge(drawing: Drawing) -> None:
    center_x, center_y, radius = PAGE_WIDTH - 67, 73, 41
    drawing.add(Circle(center_x, center_y, radius, fillColor=VIOLET_DARK, strokeColor=WHITE, strokeWidth=3.0))
    drawing.add(Circle(center_x, center_y, radius - 4.5, fillColor=None, strokeColor=_alpha(LILAC, 0.28), strokeWidth=0.9))

    # Open book with a strong central spine and page layers.
    book_y = center_y - 5
    left_book = ShapePath(fillColor=None, strokeColor=WHITE, strokeWidth=2.25)
    left_book.moveTo(center_x - 27, book_y + 1)
    left_book.curveTo(center_x - 18, book_y + 7, center_x - 8, book_y + 7, center_x, book_y)
    left_book.lineTo(center_x, book_y - 17)
    left_book.curveTo(center_x - 8, book_y - 11, center_x - 18, book_y - 11, center_x - 27, book_y - 16)
    left_book.closePath()
    drawing.add(left_book)
    right_book = ShapePath(fillColor=None, strokeColor=WHITE, strokeWidth=2.25)
    right_book.moveTo(center_x + 27, book_y + 1)
    right_book.curveTo(center_x + 18, book_y + 7, center_x + 8, book_y + 7, center_x, book_y)
    right_book.lineTo(center_x, book_y - 17)
    right_book.curveTo(center_x + 8, book_y - 11, center_x + 18, book_y - 11, center_x + 27, book_y - 16)
    right_book.closePath()
    drawing.add(right_book)
    drawing.add(Line(center_x - 27, book_y - 20, center_x, book_y - 23, strokeColor=WHITE, strokeWidth=1.35))
    drawing.add(Line(center_x, book_y - 23, center_x + 27, book_y - 20, strokeColor=WHITE, strokeWidth=1.35))

    # Plant with solid leaves for better recognition at thumbnail size.
    drawing.add(Line(center_x, book_y + 1, center_x, center_y + 27, strokeColor=WHITE, strokeWidth=2.25))
    left_leaf = ShapePath(fillColor=WHITE, strokeColor=None)
    left_leaf.moveTo(center_x, center_y + 17)
    left_leaf.curveTo(center_x - 5, center_y + 10, center_x - 13, center_y + 10, center_x - 16, center_y + 13)
    left_leaf.curveTo(center_x - 11, center_y + 21, center_x - 4, center_y + 22, center_x, center_y + 17)
    left_leaf.closePath()
    drawing.add(left_leaf)
    right_leaf = ShapePath(fillColor=WHITE, strokeColor=None)
    right_leaf.moveTo(center_x, center_y + 22)
    right_leaf.curveTo(center_x + 5, center_y + 15, center_x + 13, center_y + 16, center_x + 16, center_y + 19)
    right_leaf.curveTo(center_x + 11, center_y + 27, center_x + 4, center_y + 28, center_x, center_y + 22)
    right_leaf.closePath()
    drawing.add(right_leaf)


def _draw_lower_waves(drawing: Drawing, photo_mode: bool = False) -> None:
    if photo_mode:
        bands = (
            (151, 202, 122, 169, VIOLET_DARK, 0.94),
            (136, 186, 108, 154, VIOLET, 0.9),
            (121, 170, 95, 141, LILAC, 0.84),
        )
        for top_start, top_end, bottom_start, bottom_end, color, alpha in bands:
            ribbon = ShapePath(fillColor=_alpha(color, alpha), strokeColor=None)
            ribbon.moveTo(-20, top_start)
            ribbon.curveTo(PAGE_WIDTH * 0.34, top_start + 57, PAGE_WIDTH * 0.67, top_end - 43, PAGE_WIDTH + 20, top_end)
            ribbon.lineTo(PAGE_WIDTH + 20, bottom_end)
            ribbon.curveTo(PAGE_WIDTH * 0.67, bottom_end - 42, PAGE_WIDTH * 0.34, bottom_start + 54, -20, bottom_start)
            ribbon.closePath()
            drawing.add(ribbon)
        white_curve = ShapePath(fillColor=None, strokeColor=_alpha(WHITE, 0.9), strokeWidth=2.2)
        white_curve.moveTo(-20, 157)
        white_curve.curveTo(PAGE_WIDTH * 0.34, 214, PAGE_WIDTH * 0.67, 158, PAGE_WIDTH + 20, 208)
        drawing.add(white_curve)
        return

    wave_back = ShapePath(fillColor=_alpha(VIOLET_DARK, 0.96), strokeColor=None)
    wave_back.moveTo(0, 0)
    wave_back.lineTo(0, 158)
    wave_back.curveTo(150, 225, 345, 117, PAGE_WIDTH, 178)
    wave_back.lineTo(PAGE_WIDTH, 0)
    wave_back.closePath()
    drawing.add(wave_back)

    wave_middle = ShapePath(fillColor=_alpha(VIOLET, 0.88), strokeColor=None)
    wave_middle.moveTo(0, 0)
    wave_middle.lineTo(0, 115)
    wave_middle.curveTo(160, 172, 338, 83, PAGE_WIDTH, 137)
    wave_middle.lineTo(PAGE_WIDTH, 0)
    wave_middle.closePath()
    drawing.add(wave_middle)

    wave_front = ShapePath(fillColor=_alpha(LILAC, 0.52), strokeColor=None)
    wave_front.moveTo(0, 0)
    wave_front.lineTo(0, 78)
    wave_front.curveTo(160, 122, 355, 50, PAGE_WIDTH, 103)
    wave_front.lineTo(PAGE_WIDTH, 0)
    wave_front.closePath()
    drawing.add(wave_front)

    white_curve = ShapePath(fillColor=None, strokeColor=_alpha(WHITE, 0.8), strokeWidth=1.3)
    white_curve.moveTo(0, 130)
    white_curve.curveTo(175, 184, 370, 89, PAGE_WIDTH, 151)
    drawing.add(white_curve)


def _wrap_words(text: str, max_width: float, font_name: str, font_size: float) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if pdfmetrics.stringWidth(candidate, font_name, font_size) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _descending_sizes(start: float, stop: float, step: float):
    current = start
    while current >= stop:
        yield current
        current -= step


def _mix(first: Color, second: Color, ratio: float) -> Color:
    return Color(
        first.red + (second.red - first.red) * ratio,
        first.green + (second.green - first.green) * ratio,
        first.blue + (second.blue - first.blue) * ratio,
    )


def _alpha(color: Color, alpha: float) -> Color:
    return Color(color.red, color.green, color.blue, alpha=alpha)
