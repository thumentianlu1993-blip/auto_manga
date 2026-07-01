import hashlib
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from app.schemas import (
    ControlAsset,
    ControlAssetCreate,
    ControlAssetGenerateRequest,
    ControlAssetReplaceRequest,
    ReferenceAsset,
    ReferenceAssetCreate,
    ReferenceAssetFromCandidateRequest,
    ReferenceAssetUpdate,
    new_id,
    now_iso,
)
from app.storage import (
    control_assets_dir,
    get_panel_candidate,
    get_reference_asset,
    project_dir,
    save_control_asset,
    save_reference_asset,
    thumbnails_dir,
)


class ProjectAssetError(RuntimeError):
    pass


def resolve_project_asset_path(project_id: str, image_path: str, must_exist: bool = True) -> Path:
    root = project_dir(project_id).resolve()
    path = (root / image_path).resolve()
    if root not in path.parents and path != root:
        raise ProjectAssetError("图片路径不在当前项目目录内。")
    if must_exist and not path.exists():
        raise ProjectAssetError(f"图片文件不存在：{image_path}")
    return path


def relative_to_project(project_id: str, path: Path) -> str:
    return str(path.resolve().relative_to(project_dir(project_id).resolve()))


def make_thumbnail(project_id: str, image_path: str) -> Optional[str]:
    source = resolve_project_asset_path(project_id, image_path)
    digest = hashlib.sha1(image_path.encode("utf-8")).hexdigest()[:10]
    target = thumbnails_dir(project_id) / f"{Path(image_path).stem}_{digest}_thumb.png"
    try:
        with Image.open(source) as image:
            image.thumbnail((256, 256))
            canvas = Image.new("RGB", image.size, "#ffffff")
            if image.mode == "RGBA":
                canvas.paste(image, mask=image.getchannel("A"))
            else:
                canvas.paste(image.convert("RGB"))
            canvas.save(target)
    except Exception:
        return None
    return relative_to_project(project_id, target)


def create_reference_asset(project_id: str, payload: ReferenceAssetCreate) -> ReferenceAsset:
    resolve_project_asset_path(project_id, payload.image_path)
    asset = ReferenceAsset(
        project_id=project_id,
        scope=payload.scope,
        source=payload.source,
        image_path=payload.image_path,
        thumbnail_path=make_thumbnail(project_id, payload.image_path),
        label=payload.label,
        tags=payload.tags,
        notes=payload.notes,
        character_id=payload.character_id,
        scene_key=payload.scene_key,
        locked=payload.locked,
    )
    return save_reference_asset(asset)


def update_reference_asset(project_id: str, asset_id: str, payload: ReferenceAssetUpdate) -> Optional[ReferenceAsset]:
    asset = get_reference_asset(project_id, asset_id)
    if asset is None:
        return None
    update_data = payload.model_dump(exclude_unset=True)
    if "image_path" in update_data and update_data["image_path"] is not None:
        resolve_project_asset_path(project_id, update_data["image_path"])
        update_data["thumbnail_path"] = make_thumbnail(project_id, update_data["image_path"])
    for key, value in update_data.items():
        setattr(asset, key, value)
    return save_reference_asset(asset)


def create_reference_asset_from_candidate(project_id: str, payload: ReferenceAssetFromCandidateRequest) -> ReferenceAsset:
    candidate = get_panel_candidate(payload.candidate_id)
    if candidate is None or candidate.project_id != project_id:
        raise ProjectAssetError("候选图不存在。")
    resolve_project_asset_path(project_id, candidate.image_path)
    asset = ReferenceAsset(
        project_id=project_id,
        scope=payload.scope,
        source="candidate",
        image_path=candidate.image_path,
        thumbnail_path=make_thumbnail(project_id, candidate.image_path),
        label=payload.label,
        tags=payload.tags,
        notes=payload.notes,
        character_id=payload.character_id,
        scene_key=payload.scene_key,
        source_candidate_id=candidate.id,
        locked=payload.locked,
    )
    return save_reference_asset(asset)


def create_control_asset(project_id: str, payload: ControlAssetCreate) -> ControlAsset:
    resolve_project_asset_path(project_id, payload.image_path)
    asset = ControlAsset(
        project_id=project_id,
        panel_id=payload.panel_id,
        kind=payload.kind,
        source=payload.source,
        image_path=payload.image_path,
        source_image_path=payload.source_image_path,
        source_candidate_id=payload.source_candidate_id,
        default_strength=payload.default_strength,
        processor_settings=payload.processor_settings,
    )
    return save_control_asset(asset)


def accept_control_asset(asset: ControlAsset) -> ControlAsset:
    asset.status = "accepted"
    return save_control_asset(asset)


def reject_control_asset(asset: ControlAsset) -> ControlAsset:
    asset.status = "rejected"
    return save_control_asset(asset)


def replace_control_asset(project_id: str, old_asset: ControlAsset, payload: ControlAssetReplaceRequest) -> ControlAsset:
    resolve_project_asset_path(project_id, payload.image_path)
    replacement = old_asset.model_copy(
        update={
            "id": new_id("control"),
            "source": payload.source,
            "image_path": payload.image_path,
            "source_image_path": None,
            "source_candidate_id": None,
            "processor_settings": {},
            "status": "draft",
            "created_at": now_iso(),
            "updated_at": now_iso(),
        }
    )
    return save_control_asset(replacement)


def generate_control_asset(
    project_id: str,
    panel_id: str,
    request: ControlAssetGenerateRequest,
) -> ControlAsset:
    if request.kind in {"layout", "scribble"}:
        image_path = draw_layout_control(project_id, panel_id, request)
        payload = ControlAssetCreate(
            panel_id=panel_id,
            kind=request.kind,
            source="auto_layout",
            image_path=image_path,
            processor_settings=request.processor_settings,
        )
        return create_control_asset(project_id, payload)
    if request.kind in {"canny", "lineart"}:
        if not request.source_candidate_id:
            raise ProjectAssetError("从候选图提取控制图需要 source_candidate_id。")
        candidate = get_panel_candidate(request.source_candidate_id)
        if candidate is None or candidate.project_id != project_id or candidate.panel_id != panel_id:
            raise ProjectAssetError("候选图不存在。")
        image_path = extract_edge_control(
            project_id,
            panel_id,
            candidate.image_path,
            request,
            candidate.prompt_snapshot.width,
            candidate.prompt_snapshot.height,
        )
        payload = ControlAssetCreate(
            panel_id=panel_id,
            kind=request.kind,
            source="candidate_extract",
            image_path=image_path,
            source_image_path=candidate.image_path,
            source_candidate_id=candidate.id,
            processor_settings=request.processor_settings,
        )
        return create_control_asset(project_id, payload)
    raise ProjectAssetError(f"暂未支持 {request.kind} 控制图自动生成。")


def draw_layout_control(project_id: str, panel_id: str, request: ControlAssetGenerateRequest) -> str:
    output_dir = control_assets_dir(project_id, panel_id)
    path = output_dir / f"{request.kind}_{new_id('map')}.png"
    image = Image.new("RGB", (request.width, request.height), "#ffffff")
    draw = ImageDraw.Draw(image)
    margin_x = max(24, int(request.width * 0.12))
    margin_y = max(24, int(request.height * 0.10))
    draw.rectangle(
        [margin_x, margin_y, request.width - margin_x, request.height - margin_y],
        outline="#1b1b1b",
        width=max(4, request.width // 160),
    )
    draw.line(
        [request.width // 2, margin_y + 24, request.width // 2, request.height - margin_y - 24],
        fill="#666666",
        width=max(2, request.width // 240),
    )
    image.save(path)
    return relative_to_project(project_id, path)


def extract_edge_control(
    project_id: str,
    panel_id: str,
    source_image_path: str,
    request: ControlAssetGenerateRequest,
    source_width: int,
    source_height: int,
) -> str:
    source = resolve_project_asset_path(project_id, source_image_path)
    output_dir = control_assets_dir(project_id, panel_id)
    path = output_dir / f"{request.kind}_{new_id('map')}.png"
    try:
        image = open_control_source_image(source, source_width, source_height)
    except Exception as exc:
        raise ProjectAssetError(f"候选图无法用于控制图提取：{source_image_path}") from exc
    with image:
        grayscale = ImageOps.grayscale(image)
        edges = grayscale.filter(ImageFilter.FIND_EDGES)
        inverted = ImageOps.invert(edges)
        inverted.save(path)
    return relative_to_project(project_id, path)


def open_control_source_image(source: Path, width: int, height: int) -> Image.Image:
    if source.suffix.lower() == ".svg":
        image = Image.new("RGB", (width, height), "#ffffff")
        draw = ImageDraw.Draw(image)
        margin_x = max(12, width // 8)
        margin_y = max(12, height // 8)
        draw.rectangle([margin_x, margin_y, width - margin_x, height - margin_y], outline="#111111", width=max(2, width // 80))
        draw.line([margin_x, margin_y, width - margin_x, height - margin_y], fill="#555555", width=max(1, width // 160))
        return image
    return Image.open(source)
