import io
import os
import zipfile
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.composition import PageCompositionError, build_default_composition, get_page, validate_composition_state
from app.schemas import Page, PageCompositionState, Panel, PanelCandidate, Project, TextObject
from app.storage import get_page_composition, get_panel_candidate, project_dir, project_exports_dir


class PageExportError(RuntimeError):
    pass


def export_page_png(project: Project, page_id: str, include_text: bool = False) -> Path:
    page = get_page(project, page_id)
    if page is None:
        raise PageExportError("页面不存在。")
    state = composition_for_page(project, page)
    png_bytes = render_page_png(project, page, state, include_text=include_text)
    output_path = page_png_path(project.id, page.index)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(png_bytes)
    return output_path


def export_project_pages_zip(project: Project, include_text: bool = False) -> Path:
    pages = sorted(project.pages, key=lambda item: item.index)
    states = [(page, composition_for_page(project, page)) for page in pages]
    for page, state in states:
        validate_export_requirements(project, page, state)

    export_dir = project_exports_dir(project.id)
    target_path = export_dir / "pages.zip"
    temp_path = export_dir / "pages.zip.tmp"
    with zipfile.ZipFile(temp_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for page, state in states:
            archive.writestr(page_filename(page.index), render_page_png(project, page, state, include_text=include_text))
    os.replace(temp_path, target_path)
    return target_path


def render_page_png(project: Project, page: Page, state: PageCompositionState, include_text: bool = False) -> bytes:
    validate_export_requirements(project, page, state)
    image = Image.new("RGBA", (state.page_width, state.page_height), "#f7f7f2")
    draw = ImageDraw.Draw(image)

    for slot in sorted(state.slots, key=lambda item: item.order):
        box = normalized_box(slot.x, slot.y, slot.width, slot.height, state)
        if slot.panel_id is None:
            draw_empty_slot(draw, box)
            continue
        panel = panel_by_id(page, slot.panel_id)
        if panel is None:
            raise PageExportError(f"页面 {page.index} 的槽位引用了不存在的分镜格。")
        candidate = selected_candidate_for_panel(project, page, panel)
        candidate_path = candidate_asset_path(project.id, candidate)
        with open_candidate_image(candidate, candidate_path) as candidate_image:
            pasted = fit_image(candidate_image.convert("RGBA"), box, slot.crop_mode)
            image.alpha_composite(pasted, (box[0], box[1]))
        draw.rectangle(box, outline="#111111", width=5)

    if include_text:
        for text_object in sorted(state.text_objects, key=lambda item: item.z_index):
            draw_text_object(draw, text_object, state)

    output = io.BytesIO()
    image.convert("RGB").save(output, format="PNG")
    return output.getvalue()


def composition_for_page(project: Project, page: Page) -> PageCompositionState:
    state = get_page_composition(project.id, page.id) or build_default_composition(project, page)
    try:
        validate_composition_state(project, page, state)
    except PageCompositionError as exc:
        raise PageExportError(str(exc)) from exc
    return state


def validate_export_requirements(project: Project, page: Page, state: PageCompositionState) -> None:
    try:
        validate_composition_state(project, page, state)
    except PageCompositionError as exc:
        raise PageExportError(str(exc)) from exc
    for slot in state.slots:
        if slot.panel_id is None:
            continue
        panel = panel_by_id(page, slot.panel_id)
        if panel is None:
            raise PageExportError(f"页面 {page.index} 的槽位引用了不存在的分镜格。")
        candidate = selected_candidate_for_panel(project, page, panel)
        candidate_asset_path(project.id, candidate)


def selected_candidate_for_panel(project: Project, page: Page, panel: Panel) -> PanelCandidate:
    if not panel.selected_candidate_id:
        raise PageExportError(f"第 {page.index} 页第 {panel.index} 格没有选中候选图。")
    candidate = get_panel_candidate(panel.selected_candidate_id)
    if candidate is None or candidate.project_id != project.id or candidate.panel_id != panel.id:
        raise PageExportError(f"第 {page.index} 页第 {panel.index} 格的选中候选图不存在。")
    return candidate


def candidate_asset_path(project_id: str, candidate: PanelCandidate) -> Path:
    base_dir = project_dir(project_id).resolve()
    file_path = (base_dir / candidate.image_path).resolve()
    if base_dir not in file_path.parents and file_path != base_dir:
        raise PageExportError(f"候选图 {candidate.id} 的图片路径不在当前项目目录内。")
    if not file_path.is_file():
        raise PageExportError(f"候选图图片不存在：{candidate.image_path}")
    return file_path


def open_candidate_image(candidate: PanelCandidate, candidate_path: Path) -> Image.Image:
    if candidate_path.suffix.lower() == ".svg":
        image = Image.new("RGB", (candidate.prompt_snapshot.width, candidate.prompt_snapshot.height), "#f2f5f0")
        draw = ImageDraw.Draw(image)
        draw.rectangle(
            [32, 32, max(33, image.width - 32), max(33, image.height - 32)],
            fill="#ffffff",
            outline="#9bb7aa",
            width=max(4, image.width // 180),
        )
        draw.text((64, 72), f"seed {candidate.seed}", fill="#203730", font=load_font(28))
        return image
    return Image.open(candidate_path)


def page_png_path(project_id: str, page_index: int) -> Path:
    return project_exports_dir(project_id) / "pages" / page_filename(page_index)


def page_filename(page_index: int) -> str:
    return f"page-{page_index:03d}.png"


def panel_by_id(page: Page, panel_id: str) -> Optional[Panel]:
    return next((panel for panel in page.panels if panel.id == panel_id), None)


def normalized_box(x: float, y: float, width: float, height: float, state: PageCompositionState) -> tuple[int, int, int, int]:
    left = round(x * state.page_width)
    top = round(y * state.page_height)
    right = round((x + width) * state.page_width)
    bottom = round((y + height) * state.page_height)
    return (left, top, max(left + 1, right), max(top + 1, bottom))


def fit_image(image: Image.Image, box: tuple[int, int, int, int], crop_mode: str) -> Image.Image:
    target_size = (box[2] - box[0], box[3] - box[1])
    if crop_mode == "contain":
        fitted = ImageOps.contain(image, target_size)
        canvas = Image.new("RGBA", target_size, "#ffffff")
        offset = ((target_size[0] - fitted.width) // 2, (target_size[1] - fitted.height) // 2)
        canvas.alpha_composite(fitted, offset)
        return canvas
    return ImageOps.fit(image, target_size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def draw_empty_slot(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int]) -> None:
    draw.rectangle(box, fill="#ecefe9", outline="#111111", width=5)
    draw.line((box[0], box[1], box[2], box[3]), fill="#b8c3bc", width=3)
    draw.line((box[2], box[1], box[0], box[3]), fill="#b8c3bc", width=3)


def draw_text_object(draw: ImageDraw.ImageDraw, text_object: TextObject, state: PageCompositionState) -> None:
    box = normalized_box(text_object.x, text_object.y, text_object.width, text_object.height, state)
    font = load_font(text_object.font_size)
    if text_object.kind == "dialogue":
        draw.ellipse(box, fill="#ffffff", outline="#111111", width=3)
    elif text_object.kind == "thought":
        draw.ellipse(box, fill="#ffffff", outline="#111111", width=2)
    elif text_object.kind == "narration":
        draw.rectangle(box, fill="#fff5cf", outline="#111111", width=3)
    elif text_object.kind == "sfx":
        pass

    inset = max(6, round(text_object.font_size * 0.25))
    text_box = (box[0] + inset, box[1] + inset, box[2] - inset, box[3] - inset)
    if text_object.writing_mode == "vertical":
        draw_vertical_text(draw, text_object.text, text_box, font, text_object.kind == "sfx")
    else:
        draw_horizontal_text(draw, text_object.text, text_box, font, text_object.kind == "sfx")


def draw_horizontal_text(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int], font: ImageFont.ImageFont, outlined: bool) -> None:
    lines = wrap_horizontal_text(text, font, max(1, box[2] - box[0]))
    line_height = text_height(font) + 6
    total_height = min(len(lines) * line_height, max(1, box[3] - box[1]))
    y = box[1] + max(0, (box[3] - box[1] - total_height) // 2)
    for line in lines:
        if y > box[3] - line_height:
            break
        line_width = text_width(line, font)
        x = box[0] + max(0, (box[2] - box[0] - line_width) // 2)
        draw_text(draw, (x, y), line, font, outlined)
        y += line_height


def draw_vertical_text(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int], font: ImageFont.ImageFont, outlined: bool) -> None:
    char_height = text_height(font) + 4
    column_width = text_width("国", font) + 8
    x = box[2] - column_width
    y = box[1]
    for char in text:
        if char == "\n":
            x -= column_width
            y = box[1]
            continue
        if y + char_height > box[3]:
            x -= column_width
            y = box[1]
        if x < box[0]:
            break
        draw_text(draw, (x, y), char, font, outlined)
        y += char_height


def draw_text(draw: ImageDraw.ImageDraw, position: tuple[int, int], text: str, font: ImageFont.ImageFont, outlined: bool) -> None:
    drawable_text = text
    try:
        font.getbbox(drawable_text)
    except UnicodeEncodeError:
        drawable_text = "?" * len(text)
    if outlined:
        draw.text(position, drawable_text, font=font, fill="#17211f", stroke_width=2, stroke_fill="#ffffff")
    else:
        draw.text(position, drawable_text, font=font, fill="#17211f")


def wrap_horizontal_text(text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines() or [""]:
        current = ""
        for char in raw_line:
            candidate = current + char
            if current and text_width(candidate, font) > max_width:
                lines.append(current)
                current = char
            else:
                current = candidate
        lines.append(current)
    return lines


def text_width(text: str, font: ImageFont.ImageFont) -> int:
    try:
        box = font.getbbox(text)
    except UnicodeEncodeError:
        box = font.getbbox("?" * len(text))
    return box[2] - box[0]


def text_height(font: ImageFont.ImageFont) -> int:
    try:
        box = font.getbbox("国")
    except UnicodeEncodeError:
        box = font.getbbox("?")
    return box[3] - box[1]


def load_font(size: int) -> ImageFont.ImageFont:
    for path in font_candidates():
        try:
            if path.is_file():
                return ImageFont.truetype(str(path), size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def font_candidates() -> list[Path]:
    return [
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/System/Library/Fonts/STHeiti Light.ttc"),
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        Path("/Library/Fonts/Arial Unicode.ttf"),
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/simsun.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
