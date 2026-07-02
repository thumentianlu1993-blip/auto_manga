from datetime import datetime, timezone
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


InputType = Literal["idea", "novel"]
LoraScope = Literal["character", "style"]
LoraStatus = Literal["ready", "missing"]
ReferenceScope = Literal["character", "costume", "scene", "style"]
ReferenceSource = Literal["uploaded", "generated", "candidate", "extracted"]
ControlKind = Literal["layout", "scribble", "canny", "lineart", "depth", "openpose", "mask"]
ControlSource = Literal["auto_layout", "uploaded", "scene_master", "candidate_extract", "manual_edit"]
ControlStatus = Literal["draft", "accepted", "rejected"]
GenerationMode = Literal["txt2img", "img2img", "inpaint"]
WorkflowKind = Literal["txt2img", "img2img", "inpaint"]
PageTemplateId = Literal["single", "two-vertical", "three-top-wide", "four-grid", "five-mixed", "six-grid"]
CompositionTextKind = Literal["dialogue", "thought", "narration", "sfx"]
CompositionWritingMode = Literal["horizontal", "vertical"]
CompositionCropMode = Literal["cover", "contain"]
StoryboardRefinementScope = Literal["page", "panel"]
StoryboardRefinementStatus = Literal["draft", "accepted", "abandoned"]
StoryboardSuggestionKind = Literal["can_keep", "can_split", "visual_risk", "dialogue_density", "pacing", "simplification"]
MangaStyleStrategy = Literal["color_illustration", "monochrome_manga"]
PageRole = Literal["unspecified", "setup", "escalation", "payoff", "transition"]
PanelRole = Literal[
    "unspecified",
    "establish_location",
    "advance_action",
    "reaction",
    "object_focus",
    "silent_pause",
    "transition",
    "suspense",
    "emotion",
    "dialogue",
    "relationship",
    "payoff",
]
CameraType = Literal["wide", "medium", "close_up", "back_view", "object_close_up", "empty_shot", "low_angle", "high_angle"]
PanelComplexity = Literal["simple", "standard", "detail"]

STYLE_STRATEGIES = {"color_illustration", "monochrome_manga"}
PAGE_ROLES = {"unspecified", "setup", "escalation", "payoff", "transition"}
PANEL_ROLES = {
    "unspecified",
    "establish_location",
    "advance_action",
    "reaction",
    "object_focus",
    "silent_pause",
    "transition",
    "suspense",
    "emotion",
    "dialogue",
    "relationship",
    "payoff",
}
CAMERA_TYPES = {"wide", "medium", "close_up", "back_view", "object_close_up", "empty_shot", "low_angle", "high_angle"}
COMPLEXITY_LEVELS = {"simple", "standard", "detail"}


def normalize_choice(value: Any, allowed: set[str], default: str) -> str:
    candidate = str(value or "").strip()
    return candidate if candidate in allowed else default


def normalize_string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        items = value
    elif isinstance(value, str):
        items = value.replace("，", "\n").replace(",", "\n").splitlines()
    else:
        items = []
    return [str(item).strip() for item in items if str(item).strip()]


class LLMConfig(BaseModel):
    base_url: str = Field(..., min_length=1)
    model: str = Field(..., min_length=1)
    api_key: Optional[str] = None

    @field_validator("base_url")
    @classmethod
    def strip_base_url(cls, value: str) -> str:
        return value.strip().rstrip("/")


class ModelTestResponse(BaseModel):
    ok: bool
    message: str
    model: str


class Character(BaseModel):
    id: str = Field(default_factory=lambda: new_id("char"))
    name: str
    aliases: list[str] = Field(default_factory=list)
    role: str = ""
    description: str = ""


class ComfyUIConfig(BaseModel):
    base_url: str = Field(..., min_length=1)
    reachable: bool = False
    last_checked_at: Optional[str] = None
    device_summary: Optional[str] = None
    error_message: Optional[str] = None
    node_capabilities: Optional["NodeCapabilities"] = None

    @field_validator("base_url")
    @classmethod
    def strip_base_url(cls, value: str) -> str:
        return value.strip().rstrip("/")


class NodeCapabilities(BaseModel):
    load_image: bool = False
    ip_adapter: bool = False
    controlnet: bool = False
    available_node_types: list[str] = Field(default_factory=list)


class ModelPreset(BaseModel):
    id: str
    name: str
    base_model: str
    prompt_style: Literal["tags", "natural_language"]
    positive_prefix: str
    negative_prompt: str
    sampler_candidates: list[str] = Field(default_factory=list)
    steps_range: list[int] = Field(default_factory=lambda: [28, 40])
    cfg_range: list[float] = Field(default_factory=lambda: [3.5, 5.5])
    size_presets: list[str] = Field(default_factory=list)


class LoraAsset(BaseModel):
    id: str = Field(default_factory=lambda: new_id("lora"))
    display_name: str
    file_path: str
    scope: LoraScope
    trigger_words: list[str] = Field(default_factory=list)
    weight_model: float = Field(default=0.8, ge=-2.0, le=2.0)
    weight_clip: float = Field(default=0.8, ge=-2.0, le=2.0)
    notes: str = ""
    status: LoraStatus = "ready"
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)


class LoraAssetCreate(BaseModel):
    display_name: str = Field(..., min_length=1)
    file_path: str = Field(..., min_length=1)
    scope: LoraScope
    trigger_words: list[str] = Field(default_factory=list)
    weight_model: float = Field(default=0.8, ge=-2.0, le=2.0)
    weight_clip: float = Field(default=0.8, ge=-2.0, le=2.0)
    notes: str = ""


class LoraAssetUpdate(BaseModel):
    display_name: Optional[str] = None
    file_path: Optional[str] = None
    scope: Optional[LoraScope] = None
    trigger_words: Optional[list[str]] = None
    weight_model: Optional[float] = Field(default=None, ge=-2.0, le=2.0)
    weight_clip: Optional[float] = Field(default=None, ge=-2.0, le=2.0)
    notes: Optional[str] = None


class LoraBinding(BaseModel):
    asset_id: str
    trigger_words: list[str] = Field(default_factory=list)
    weight_model: float = Field(default=0.8, ge=-2.0, le=2.0)
    weight_clip: float = Field(default=0.8, ge=-2.0, le=2.0)


class CharacterLoraBinding(BaseModel):
    character_id: str
    lora: LoraBinding


class ProjectLoraBindings(BaseModel):
    model_preset_id: Optional[str] = None
    character_loras: list[CharacterLoraBinding] = Field(default_factory=list)
    style_loras: list[LoraBinding] = Field(default_factory=list)


class WorkflowMapping(BaseModel):
    field: str
    node_id: str
    input_name: str
    required: bool = True


class WorkflowTemplate(BaseModel):
    id: str = Field(default_factory=lambda: new_id("workflow"))
    name: str
    kind: WorkflowKind
    workflow_json: dict[str, Any]
    mappings: list[WorkflowMapping] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    is_usable: bool = False
    missing_fields: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)


class WorkflowTemplateCreate(BaseModel):
    name: str = Field(..., min_length=1)
    kind: WorkflowKind
    workflow_json: dict[str, Any]
    mappings: list[WorkflowMapping] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)


class WorkflowTemplateUpdate(BaseModel):
    name: Optional[str] = None
    kind: Optional[WorkflowKind] = None
    workflow_json: Optional[dict[str, Any]] = None
    mappings: Optional[list[WorkflowMapping]] = None
    capabilities: Optional[list[str]] = None


class ReferenceAsset(BaseModel):
    id: str = Field(default_factory=lambda: new_id("ref"))
    project_id: str
    scope: ReferenceScope
    source: ReferenceSource
    image_path: str
    thumbnail_path: Optional[str] = None
    label: str = ""
    tags: list[str] = Field(default_factory=list)
    notes: str = ""
    character_id: Optional[str] = None
    scene_key: Optional[str] = None
    source_candidate_id: Optional[str] = None
    locked: bool = False
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)


class ReferenceAssetCreate(BaseModel):
    scope: ReferenceScope
    source: ReferenceSource
    image_path: str = Field(..., min_length=1)
    label: str = ""
    tags: list[str] = Field(default_factory=list)
    notes: str = ""
    character_id: Optional[str] = None
    scene_key: Optional[str] = None
    locked: bool = False


class ReferenceAssetUpdate(BaseModel):
    scope: Optional[ReferenceScope] = None
    image_path: Optional[str] = None
    label: Optional[str] = None
    tags: Optional[list[str]] = None
    notes: Optional[str] = None
    character_id: Optional[str] = None
    scene_key: Optional[str] = None
    locked: Optional[bool] = None


class ReferenceAssetFromCandidateRequest(BaseModel):
    candidate_id: str
    scope: ReferenceScope
    label: str = ""
    tags: list[str] = Field(default_factory=list)
    notes: str = ""
    character_id: Optional[str] = None
    scene_key: Optional[str] = None
    locked: bool = False


class ControlAsset(BaseModel):
    id: str = Field(default_factory=lambda: new_id("control"))
    project_id: str
    panel_id: Optional[str] = None
    kind: ControlKind
    source: ControlSource
    image_path: str
    source_image_path: Optional[str] = None
    source_candidate_id: Optional[str] = None
    default_strength: float = Field(default=0.65, ge=0.0, le=2.0)
    processor_settings: dict[str, Any] = Field(default_factory=dict)
    status: ControlStatus = "draft"
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)


class ControlAssetCreate(BaseModel):
    panel_id: Optional[str] = None
    kind: ControlKind
    source: ControlSource
    image_path: str = Field(..., min_length=1)
    source_image_path: Optional[str] = None
    source_candidate_id: Optional[str] = None
    default_strength: float = Field(default=0.65, ge=0.0, le=2.0)
    processor_settings: dict[str, Any] = Field(default_factory=dict)


class ControlAssetReplaceRequest(BaseModel):
    image_path: str = Field(..., min_length=1)
    source: ControlSource = "manual_edit"


class ControlAssetGenerateRequest(BaseModel):
    kind: ControlKind
    width: int = Field(default=832, ge=256, le=2048)
    height: int = Field(default=1216, ge=256, le=2048)
    source_candidate_id: Optional[str] = None
    processor_settings: dict[str, Any] = Field(default_factory=dict)


class PanelGuidance(BaseModel):
    panel_id: str = ""
    reference_asset_ids: list[str] = Field(default_factory=list)
    control_asset_ids: list[str] = Field(default_factory=list)
    workflow_template_id: Optional[str] = None
    generation_mode: GenerationMode = "txt2img"
    weights: dict[str, float] = Field(default_factory=dict)
    control_enabled: bool = True
    prompt_override: Optional[str] = None
    negative_prompt_override: Optional[str] = None
    notes: str = ""
    updated_at: str = Field(default_factory=now_iso)


class GuidanceSnapshot(BaseModel):
    workflow_template_id: Optional[str] = None
    generation_mode: GenerationMode = "txt2img"
    reference_assets: list[ReferenceAsset] = Field(default_factory=list)
    control_assets: list[ControlAsset] = Field(default_factory=list)
    weights: dict[str, float] = Field(default_factory=dict)
    control_enabled: bool = True
    prompt_override: Optional[str] = None
    negative_prompt_override: Optional[str] = None
    created_at: str = Field(default_factory=now_iso)


class Panel(BaseModel):
    id: str = Field(default_factory=lambda: new_id("panel"))
    index: int = Field(..., ge=1)
    beat: str
    characters: list[str] = Field(default_factory=list)
    visual_brief: str
    dialogue_draft: str = ""
    selected_candidate_id: Optional[str] = None
    guidance: Optional[PanelGuidance] = None
    panel_role: PanelRole = "unspecified"
    visual_focus: str = ""
    must_show: list[str] = Field(default_factory=list)
    avoid_show: list[str] = Field(default_factory=list)
    camera: CameraType = "medium"
    complexity: PanelComplexity = "standard"
    pacing: str = ""
    style_notes: str = ""
    manga_style_strategy: Optional[MangaStyleStrategy] = None

    @field_validator("panel_role", mode="before")
    @classmethod
    def normalize_panel_role(cls, value: Any) -> str:
        return normalize_choice(value, PANEL_ROLES, "unspecified")

    @field_validator("camera", mode="before")
    @classmethod
    def normalize_camera(cls, value: Any) -> str:
        return normalize_choice(value, CAMERA_TYPES, "medium")

    @field_validator("complexity", mode="before")
    @classmethod
    def normalize_complexity(cls, value: Any) -> str:
        return normalize_choice(value, COMPLEXITY_LEVELS, "standard")

    @field_validator("manga_style_strategy", mode="before")
    @classmethod
    def normalize_panel_style(cls, value: Any) -> Optional[str]:
        if value is None or value == "":
            return None
        return normalize_choice(value, STYLE_STRATEGIES, "color_illustration")

    @field_validator("must_show", "avoid_show", mode="before")
    @classmethod
    def normalize_panel_lists(cls, value: Any) -> list[str]:
        return normalize_string_list(value)


class Page(BaseModel):
    id: str = Field(default_factory=lambda: new_id("page"))
    index: int = Field(..., ge=1)
    summary: str
    panels: list[Panel] = Field(default_factory=list, min_length=1)
    page_role: PageRole = "unspecified"
    emotional_state: str = ""
    key_event: str = ""
    page_turn_hook: str = ""
    style_notes: str = ""

    @field_validator("page_role", mode="before")
    @classmethod
    def normalize_page_role(cls, value: Any) -> str:
        return normalize_choice(value, PAGE_ROLES, "unspecified")


class Project(BaseModel):
    id: str = Field(default_factory=lambda: new_id("project"))
    title: str
    summary: str
    source_input_type: InputType
    source_text: str
    manga_style_strategy: MangaStyleStrategy = "color_illustration"
    characters: list[Character] = Field(default_factory=list)
    pages: list[Page] = Field(..., min_length=15, max_length=30)
    asset_bindings: ProjectLoraBindings = Field(default_factory=ProjectLoraBindings)
    active_snapshot_id: Optional[str] = None
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)

    @field_validator("manga_style_strategy", mode="before")
    @classmethod
    def normalize_project_style(cls, value: Any) -> str:
        return normalize_choice(value, STYLE_STRATEGIES, "color_illustration")


class ProjectSummary(BaseModel):
    id: str
    title: str
    summary: str
    page_count: int
    character_count: int
    updated_at: str


class TailTarget(BaseModel):
    slot_id: str
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)


class PanelSlot(BaseModel):
    slot_id: str
    panel_id: Optional[str] = None
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    width: float = Field(..., gt=0.0, le=1.0)
    height: float = Field(..., gt=0.0, le=1.0)
    crop_mode: CompositionCropMode = "cover"
    order: int = Field(..., ge=1)

    @model_validator(mode="after")
    def validate_bounds(self) -> "PanelSlot":
        if self.x + self.width > 1.000001 or self.y + self.height > 1.000001:
            raise ValueError("槽位坐标和尺寸必须位于页面范围内。")
        return self


class TextObject(BaseModel):
    id: str = Field(default_factory=lambda: new_id("text"))
    kind: CompositionTextKind
    text: str = ""
    writing_mode: CompositionWritingMode = "vertical"
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    width: float = Field(..., gt=0.0, le=1.0)
    height: float = Field(..., gt=0.0, le=1.0)
    font_size: int = Field(default=32, ge=8, le=96)
    z_index: int = Field(default=10, ge=0, le=1000)
    style_preset: str = Field(default="dialogue", min_length=1)
    tail_target: Optional[TailTarget] = None

    @model_validator(mode="after")
    def validate_bounds(self) -> "TextObject":
        if self.x + self.width > 1.000001 or self.y + self.height > 1.000001:
            raise ValueError("文字对象坐标和尺寸必须位于页面范围内。")
        return self


class PageCompositionState(BaseModel):
    project_id: str
    page_id: str
    page_width: int = Field(default=1200, ge=1)
    page_height: int = Field(default=1800, ge=1)
    template_id: PageTemplateId
    reading_direction: Literal["rtl"] = "rtl"
    slots: list[PanelSlot] = Field(default_factory=list)
    text_objects: list[TextObject] = Field(default_factory=list)
    updated_at: str = Field(default_factory=now_iso)


class PlanningRequest(BaseModel):
    input_type: InputType
    source_text: str = Field(..., min_length=1)
    target_pages: int = Field(default=15, ge=15, le=30)


class RegenerateRequest(BaseModel):
    target_pages: Optional[int] = Field(default=None, ge=15, le=30)


class PlanningSnapshot(BaseModel):
    id: str = Field(default_factory=lambda: new_id("snapshot"))
    project_id: str
    model: str
    input_type: InputType
    source_text: str
    status: Literal["accepted", "failed"] = "accepted"
    validation_status: str = "ok"
    project: Project
    created_at: str = Field(default_factory=now_iso)


class StoryboardSuggestion(BaseModel):
    id: str = Field(default_factory=lambda: new_id("suggestion"))
    kind: StoryboardSuggestionKind
    message: str
    panel_index: Optional[int] = Field(default=None, ge=1)
    alternative_summary: str = ""


class StoryboardRefinement(BaseModel):
    id: str = Field(default_factory=lambda: new_id("refinement"))
    project_id: str
    page_id: str
    source_panel_id: Optional[str] = None
    scope: StoryboardRefinementScope
    status: StoryboardRefinementStatus = "draft"
    source_summary: str = ""
    candidate_panels: list[Panel] = Field(default_factory=list, min_length=1)
    suggestions: list[StoryboardSuggestion] = Field(default_factory=list)
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)


class StoryboardRefinementUpdate(BaseModel):
    candidate_panels: list[Panel] = Field(..., min_length=1)


class StoryboardRefinementActionResponse(BaseModel):
    refinement: StoryboardRefinement
    project: Optional[Project] = None


class PromptSnapshot(BaseModel):
    visual_brief: str
    positive_prompt: str
    negative_prompt: str
    model_preset_id: str
    character_triggers: list[str] = Field(default_factory=list)
    style_triggers: list[str] = Field(default_factory=list)
    lora_bindings: list[LoraBinding] = Field(default_factory=list)
    width: int
    height: int
    seed: int
    panel_role: PanelRole = "unspecified"
    visual_focus: str = ""
    must_show: list[str] = Field(default_factory=list)
    avoid_show: list[str] = Field(default_factory=list)
    camera: CameraType = "medium"
    complexity: PanelComplexity = "standard"
    manga_style_strategy: MangaStyleStrategy = "color_illustration"

    @field_validator("panel_role", mode="before")
    @classmethod
    def normalize_snapshot_panel_role(cls, value: Any) -> str:
        return normalize_choice(value, PANEL_ROLES, "unspecified")

    @field_validator("camera", mode="before")
    @classmethod
    def normalize_snapshot_camera(cls, value: Any) -> str:
        return normalize_choice(value, CAMERA_TYPES, "medium")

    @field_validator("complexity", mode="before")
    @classmethod
    def normalize_snapshot_complexity(cls, value: Any) -> str:
        return normalize_choice(value, COMPLEXITY_LEVELS, "standard")

    @field_validator("manga_style_strategy", mode="before")
    @classmethod
    def normalize_snapshot_style(cls, value: Any) -> str:
        return normalize_choice(value, STYLE_STRATEGIES, "color_illustration")

    @field_validator("must_show", "avoid_show", mode="before")
    @classmethod
    def normalize_snapshot_lists(cls, value: Any) -> list[str]:
        return normalize_string_list(value)


class MaskMetadata(BaseModel):
    mask_path: str
    source_width: int
    source_height: int
    mask_width: int
    mask_height: int
    brush_size: int


class PanelCandidate(BaseModel):
    id: str = Field(default_factory=lambda: new_id("candidate"))
    project_id: str
    page_id: str
    panel_id: str
    image_path: str
    thumbnail_path: Optional[str] = None
    seed: int
    prompt_snapshot: PromptSnapshot
    workflow_id: str
    comfy_prompt_id: str
    generation_type: Literal["txt2img", "inpaint"] = "txt2img"
    parent_candidate_id: Optional[str] = None
    mask_path: Optional[str] = None
    mask_metadata: Optional[MaskMetadata] = None
    inpaint_instruction: Optional[str] = None
    guidance_snapshot: Optional[GuidanceSnapshot] = None
    created_at: str = Field(default_factory=now_iso)


class PanelGenerationRequest(BaseModel):
    count: int = Field(default=4, ge=1, le=8)
    workflow_id: Optional[str] = None
    width: int = Field(default=1024, ge=256, le=2048)
    height: int = Field(default=1024, ge=256, le=2048)


class CandidateSelectionRequest(BaseModel):
    candidate_id: str


class PanelInpaintRequest(BaseModel):
    mask_data_url: str = Field(..., min_length=1)
    inpaint_instruction: str = Field(..., min_length=1)
    workflow_id: Optional[str] = None
    brush_size: int = Field(default=24, ge=1, le=256)
    source_width: int = Field(default=1024, ge=1)
    source_height: int = Field(default=1024, ge=1)
    width: int = Field(default=1024, ge=256, le=2048)
    height: int = Field(default=1024, ge=256, le=2048)


class GenerationTask(BaseModel):
    id: str = Field(default_factory=lambda: new_id("generation"))
    project_id: str
    page_id: str
    panel_id: str
    workflow_id: str
    status: Literal["pending", "queued", "running", "succeeded", "failed"] = "pending"
    requested_count: int
    succeeded_count: int = 0
    failed_count: int = 0
    candidate_ids: list[str] = Field(default_factory=list)
    comfy_prompt_ids: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    guidance_snapshot: Optional[GuidanceSnapshot] = None
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)
