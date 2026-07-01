import sqlite3
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.assets import check_comfyui, get_model_preset, list_model_presets, missing_workflow_fields
from app.composition import PageCompositionError, build_default_composition, get_page, validate_composition_state
from app.exporter import PageExportError, export_page_png, export_project_pages_zip
from app.generation import PanelGenerationError, generate_panel_candidates
from app.guidance_assets import (
    ProjectAssetError,
    accept_control_asset,
    create_control_asset,
    create_reference_asset,
    create_reference_asset_from_candidate,
    generate_control_asset,
    reject_control_asset,
    replace_control_asset,
    update_reference_asset,
)
from app.inpaint import PanelInpaintError, inpaint_panel_candidate
from app.llm import ModelOutputError, ModelUnavailableError, OpenAICompatibleClient
from app.planner import plan_project
from app.schemas import (
    CandidateSelectionRequest,
    ComfyUIConfig,
    ControlAsset,
    ControlAssetCreate,
    ControlAssetGenerateRequest,
    ControlAssetReplaceRequest,
    GenerationTask,
    LLMConfig,
    LoraAsset,
    LoraAssetCreate,
    LoraAssetUpdate,
    ModelPreset,
    ModelTestResponse,
    PageCompositionState,
    PanelCandidate,
    PanelGenerationRequest,
    PanelGuidance,
    PanelInpaintRequest,
    PlanningRequest,
    PlanningSnapshot,
    Project,
    ProjectLoraBindings,
    ReferenceAsset,
    ReferenceAssetCreate,
    ReferenceAssetFromCandidateRequest,
    ReferenceAssetUpdate,
    RegenerateRequest,
    StoryboardRefinement,
    StoryboardRefinementActionResponse,
    StoryboardRefinementUpdate,
    WorkflowTemplate,
    WorkflowTemplateCreate,
    WorkflowTemplateUpdate,
    now_iso,
)
from app.settings import settings
from app.storage import (
    create_lora_asset,
    create_workflow_template,
    delete_lora_asset,
    get_comfyui_config,
    get_generation_task,
    get_llm_config,
    get_lora_asset,
    get_control_asset,
    get_panel_guidance,
    get_panel_candidate,
    get_page_composition,
    get_project,
    get_snapshot,
    get_storyboard_refinement,
    get_workflow_template,
    list_lora_assets,
    list_control_assets,
    list_panel_guidance,
    list_panel_candidates,
    list_projects,
    list_reference_assets,
    list_snapshots,
    list_storyboard_refinements,
    list_workflow_templates,
    panel_candidates_dir,
    project_dir,
    save_comfyui_config,
    save_generation_task,
    save_panel_guidance,
    save_llm_config,
    save_page_composition,
    save_project,
    save_snapshot,
    save_storyboard_refinement,
    save_workflow_template,
    set_panel_selected_candidate,
    delete_control_asset,
    delete_reference_asset,
    get_reference_asset,
    update_lora_asset,
    update_workflow_template,
)
from app.storyboard_refinement import (
    StoryboardRefinementError,
    abandon_refinement,
    accept_refinement,
    refine_page,
    refine_panel,
    update_refinement_candidates,
)

app = FastAPI(title=settings.app_name, version=settings.version)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.version,
    }


def require_project_panel(project: Project, panel_id: str) -> None:
    if not any(any(panel.id == panel_id for panel in page.panels) for page in project.pages):
        raise HTTPException(status_code=404, detail="分镜格不存在。")


def replace_panel_guidance_control(project_id: str, old_asset: ControlAsset, replacement: ControlAsset) -> None:
    if old_asset.panel_id is None:
        return
    guidance = get_panel_guidance(project_id, old_asset.panel_id)
    if guidance is None or old_asset.id not in guidance.control_asset_ids:
        return
    next_ids = []
    for asset_id in guidance.control_asset_ids:
        next_id = replacement.id if asset_id == old_asset.id else asset_id
        if next_id not in next_ids:
            next_ids.append(next_id)
    guidance.control_asset_ids = next_ids
    guidance.control_enabled = False
    save_panel_guidance(project_id, guidance)


def remove_deleted_asset_from_guidance(
    project_id: str,
    reference_asset_id: Optional[str] = None,
    control_asset_id: Optional[str] = None,
) -> None:
    for guidance in list_panel_guidance(project_id):
        changed = False
        if reference_asset_id and reference_asset_id in guidance.reference_asset_ids:
            guidance.reference_asset_ids = [asset_id for asset_id in guidance.reference_asset_ids if asset_id != reference_asset_id]
            changed = True
        if control_asset_id and control_asset_id in guidance.control_asset_ids:
            guidance.control_asset_ids = [asset_id for asset_id in guidance.control_asset_ids if asset_id != control_asset_id]
            if not guidance.control_asset_ids:
                guidance.control_enabled = False
            changed = True
        if changed:
            save_panel_guidance(project_id, guidance)


@app.get("/llm/config", response_model=Optional[LLMConfig])
def read_llm_config() -> Optional[LLMConfig]:
    return get_llm_config()


@app.put("/llm/config", response_model=LLMConfig)
def write_llm_config(config: LLMConfig) -> LLMConfig:
    return save_llm_config(config)


@app.post("/llm/test", response_model=ModelTestResponse)
def test_llm_config() -> ModelTestResponse:
    config = require_llm_config()
    try:
        message = OpenAICompatibleClient(config, timeout=20.0).test()
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ModelOutputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ModelTestResponse(ok=True, message=message, model=config.model)


@app.get("/comfyui/config", response_model=Optional[ComfyUIConfig])
def read_comfyui_config() -> Optional[ComfyUIConfig]:
    return get_comfyui_config()


@app.put("/comfyui/config", response_model=ComfyUIConfig)
def write_comfyui_config(config: ComfyUIConfig) -> ComfyUIConfig:
    return save_comfyui_config(config)


@app.post("/comfyui/check", response_model=ComfyUIConfig)
def check_comfyui_config() -> ComfyUIConfig:
    config = get_comfyui_config()
    if config is None:
        raise HTTPException(status_code=400, detail="请先配置 ComfyUI 地址。")
    config.last_checked_at = now_iso()
    checked = check_comfyui(config)
    checked.last_checked_at = config.last_checked_at
    return save_comfyui_config(checked)


@app.get("/model-presets", response_model=list[ModelPreset])
def read_model_presets() -> list[ModelPreset]:
    return list_model_presets()


@app.get("/model-presets/{preset_id}", response_model=ModelPreset)
def read_model_preset(preset_id: str) -> ModelPreset:
    preset = get_model_preset(preset_id)
    if preset is None:
        raise HTTPException(status_code=404, detail="模型预设不存在。")
    return preset


@app.get("/lora-assets", response_model=list[LoraAsset])
def read_lora_assets() -> list[LoraAsset]:
    return list_lora_assets()


@app.post("/lora-assets", response_model=LoraAsset)
def create_lora(payload: LoraAssetCreate) -> LoraAsset:
    try:
        return create_lora_asset(payload)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="LoRA 文件路径已登记。") from exc


@app.get("/lora-assets/{asset_id}", response_model=LoraAsset)
def read_lora_asset(asset_id: str) -> LoraAsset:
    asset = get_lora_asset(asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="LoRA 资产不存在。")
    return asset


@app.put("/lora-assets/{asset_id}", response_model=LoraAsset)
def update_lora(asset_id: str, payload: LoraAssetUpdate) -> LoraAsset:
    try:
        asset = update_lora_asset(asset_id, payload)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="LoRA 文件路径已登记。") from exc
    if asset is None:
        raise HTTPException(status_code=404, detail="LoRA 资产不存在。")
    return asset


@app.delete("/lora-assets/{asset_id}", status_code=204)
def delete_lora(asset_id: str) -> None:
    if not delete_lora_asset(asset_id):
        raise HTTPException(status_code=404, detail="LoRA 资产不存在。")


@app.get("/workflows", response_model=list[WorkflowTemplate])
def read_workflows() -> list[WorkflowTemplate]:
    return list_workflow_templates()


@app.post("/workflows", response_model=WorkflowTemplate)
def create_workflow(payload: WorkflowTemplateCreate) -> WorkflowTemplate:
    template = create_workflow_template(payload)
    template = validate_workflow_template(template)
    return save_workflow_template(template)


@app.get("/workflows/{template_id}", response_model=WorkflowTemplate)
def read_workflow(template_id: str) -> WorkflowTemplate:
    template = get_workflow_template(template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="workflow 不存在。")
    return template


@app.put("/workflows/{template_id}", response_model=WorkflowTemplate)
def update_workflow(template_id: str, payload: WorkflowTemplateUpdate) -> WorkflowTemplate:
    template = update_workflow_template(template_id, payload)
    if template is None:
        raise HTTPException(status_code=404, detail="workflow 不存在。")
    template = validate_workflow_template(template)
    return save_workflow_template(template)


@app.get("/projects")
def read_projects():
    return list_projects()


@app.get("/projects/{project_id}", response_model=Project)
def read_project(project_id: str) -> Project:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    return project


@app.put("/projects/{project_id}", response_model=Project)
def update_project(project_id: str, project: Project) -> Project:
    if project_id != project.id:
        raise HTTPException(status_code=400, detail="路径项目 ID 与正文不一致。")
    return save_project(project)


@app.get("/projects/{project_id}/storyboard-refinements", response_model=list[StoryboardRefinement])
def read_storyboard_refinements(project_id: str) -> list[StoryboardRefinement]:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    return list_storyboard_refinements(project_id)


@app.post("/projects/{project_id}/pages/{page_id}/storyboard-refinements", response_model=StoryboardRefinement)
def create_page_storyboard_refinement(project_id: str, page_id: str) -> StoryboardRefinement:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    config = require_llm_config()
    try:
        return refine_page(project, page_id, config)
    except StoryboardRefinementError as exc:
        raise HTTPException(status_code=404 if str(exc) == "页面不存在。" else 400, detail=str(exc)) from exc
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ModelOutputError as exc:
        raise HTTPException(status_code=422, detail=f"{exc} 未保存分镜细化。") from exc


@app.post(
    "/projects/{project_id}/pages/{page_id}/panels/{panel_id}/storyboard-refinements",
    response_model=StoryboardRefinement,
)
def create_panel_storyboard_refinement(project_id: str, page_id: str, panel_id: str) -> StoryboardRefinement:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    config = require_llm_config()
    try:
        return refine_panel(project, page_id, panel_id, config)
    except StoryboardRefinementError as exc:
        status_code = 404 if str(exc) in {"页面不存在。", "分镜格不存在。"} else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ModelOutputError as exc:
        raise HTTPException(status_code=422, detail=f"{exc} 未保存分镜细化。") from exc


@app.get("/projects/{project_id}/storyboard-refinements/{refinement_id}", response_model=StoryboardRefinement)
def read_storyboard_refinement(project_id: str, refinement_id: str) -> StoryboardRefinement:
    refinement = get_storyboard_refinement(project_id, refinement_id)
    if refinement is None:
        raise HTTPException(status_code=404, detail="分镜细化不存在。")
    return refinement


@app.put("/projects/{project_id}/storyboard-refinements/{refinement_id}", response_model=StoryboardRefinement)
def update_storyboard_refinement(
    project_id: str,
    refinement_id: str,
    request: StoryboardRefinementUpdate,
) -> StoryboardRefinement:
    refinement = get_storyboard_refinement(project_id, refinement_id)
    if refinement is None:
        raise HTTPException(status_code=404, detail="分镜细化不存在。")
    try:
        return update_refinement_candidates(refinement, request.candidate_panels)
    except StoryboardRefinementError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post(
    "/projects/{project_id}/storyboard-refinements/{refinement_id}/accept",
    response_model=StoryboardRefinementActionResponse,
)
def accept_storyboard_refinement(project_id: str, refinement_id: str) -> StoryboardRefinementActionResponse:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    refinement = get_storyboard_refinement(project_id, refinement_id)
    if refinement is None:
        raise HTTPException(status_code=404, detail="分镜细化不存在。")
    try:
        updated_project, updated_refinement = accept_refinement(project, refinement)
    except StoryboardRefinementError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return StoryboardRefinementActionResponse(refinement=updated_refinement, project=updated_project)


@app.post(
    "/projects/{project_id}/storyboard-refinements/{refinement_id}/abandon",
    response_model=StoryboardRefinementActionResponse,
)
def abandon_storyboard_refinement(project_id: str, refinement_id: str) -> StoryboardRefinementActionResponse:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    refinement = get_storyboard_refinement(project_id, refinement_id)
    if refinement is None:
        raise HTTPException(status_code=404, detail="分镜细化不存在。")
    try:
        updated = abandon_refinement(refinement)
    except StoryboardRefinementError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return StoryboardRefinementActionResponse(refinement=updated)


@app.put("/projects/{project_id}/asset-bindings", response_model=Project)
def update_project_asset_bindings(project_id: str, bindings: ProjectLoraBindings) -> Project:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    validate_project_bindings(project, bindings)
    project.asset_bindings = bindings
    return save_project(project)


@app.get("/projects/{project_id}/reference-assets", response_model=list[ReferenceAsset])
def read_reference_assets(project_id: str) -> list[ReferenceAsset]:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    return list_reference_assets(project_id)


@app.post("/projects/{project_id}/reference-assets", response_model=ReferenceAsset)
def create_project_reference_asset(project_id: str, payload: ReferenceAssetCreate) -> ReferenceAsset:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    try:
        return create_reference_asset(project_id, payload)
    except ProjectAssetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/projects/{project_id}/reference-assets/{asset_id}", response_model=ReferenceAsset)
def update_project_reference_asset(project_id: str, asset_id: str, payload: ReferenceAssetUpdate) -> ReferenceAsset:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    try:
        asset = update_reference_asset(project_id, asset_id, payload)
    except ProjectAssetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if asset is None:
        raise HTTPException(status_code=404, detail="参考图不存在。")
    return asset


@app.delete("/projects/{project_id}/reference-assets/{asset_id}", status_code=204)
def delete_project_reference_asset(project_id: str, asset_id: str) -> None:
    if not delete_reference_asset(project_id, asset_id):
        raise HTTPException(status_code=404, detail="参考图不存在。")
    remove_deleted_asset_from_guidance(project_id, reference_asset_id=asset_id)


@app.post("/projects/{project_id}/reference-assets/from-candidate", response_model=ReferenceAsset)
def create_project_reference_asset_from_candidate(
    project_id: str,
    payload: ReferenceAssetFromCandidateRequest,
) -> ReferenceAsset:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    try:
        return create_reference_asset_from_candidate(project_id, payload)
    except ProjectAssetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/projects/{project_id}/control-assets", response_model=list[ControlAsset])
def read_control_assets(project_id: str, panel_id: Optional[str] = None) -> list[ControlAsset]:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    return list_control_assets(project_id, panel_id)


@app.post("/projects/{project_id}/control-assets", response_model=ControlAsset)
def create_project_control_asset(project_id: str, payload: ControlAssetCreate) -> ControlAsset:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    if payload.panel_id is not None:
        require_project_panel(project, payload.panel_id)
    try:
        return create_control_asset(project_id, payload)
    except ProjectAssetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/projects/{project_id}/control-assets/{asset_id}/accept", response_model=ControlAsset)
def accept_project_control_asset(project_id: str, asset_id: str) -> ControlAsset:
    asset = get_control_asset(project_id, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="控制图不存在。")
    return accept_control_asset(asset)


@app.post("/projects/{project_id}/control-assets/{asset_id}/reject", response_model=ControlAsset)
def reject_project_control_asset(project_id: str, asset_id: str) -> ControlAsset:
    asset = get_control_asset(project_id, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="控制图不存在。")
    return reject_control_asset(asset)


@app.post("/projects/{project_id}/control-assets/{asset_id}/replace", response_model=ControlAsset)
def replace_project_control_asset(
    project_id: str,
    asset_id: str,
    payload: ControlAssetReplaceRequest,
) -> ControlAsset:
    asset = get_control_asset(project_id, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="控制图不存在。")
    try:
        replacement = replace_control_asset(project_id, asset, payload)
        replace_panel_guidance_control(project_id, asset, replacement)
        return replacement
    except ProjectAssetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/projects/{project_id}/control-assets/{asset_id}", status_code=204)
def delete_project_control_asset(project_id: str, asset_id: str) -> None:
    if not delete_control_asset(project_id, asset_id):
        raise HTTPException(status_code=404, detail="控制图不存在。")
    remove_deleted_asset_from_guidance(project_id, control_asset_id=asset_id)


@app.post(
    "/projects/{project_id}/pages/{page_id}/panels/{panel_id}/control-assets/generate",
    response_model=ControlAsset,
)
def generate_project_control_asset(
    project_id: str,
    page_id: str,
    panel_id: str,
    payload: ControlAssetGenerateRequest,
) -> ControlAsset:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    if not any(page.id == page_id and any(panel.id == panel_id for panel in page.panels) for page in project.pages):
        raise HTTPException(status_code=404, detail="分镜格不存在。")
    try:
        return generate_control_asset(project_id, panel_id, payload)
    except ProjectAssetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/projects/{project_id}/panels/{panel_id}/guidance", response_model=PanelGuidance)
def read_panel_guidance(project_id: str, panel_id: str) -> PanelGuidance:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    require_project_panel(project, panel_id)
    return get_panel_guidance(project_id, panel_id) or PanelGuidance(panel_id=panel_id)


@app.put("/projects/{project_id}/panels/{panel_id}/guidance", response_model=PanelGuidance)
def write_panel_guidance(project_id: str, panel_id: str, guidance: PanelGuidance) -> PanelGuidance:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    require_project_panel(project, panel_id)
    if guidance.panel_id != panel_id:
        guidance.panel_id = panel_id
    return save_panel_guidance(project_id, guidance)


@app.get("/projects/{project_id}/pages/{page_id}/composition", response_model=PageCompositionState)
def read_page_composition(project_id: str, page_id: str) -> PageCompositionState:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    page = get_page(project, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="页面不存在。")
    return get_page_composition(project_id, page_id) or build_default_composition(project, page)


@app.put("/projects/{project_id}/pages/{page_id}/composition", response_model=PageCompositionState)
def write_page_composition(project_id: str, page_id: str, state: PageCompositionState) -> PageCompositionState:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    page = get_page(project, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="页面不存在。")
    if state.project_id != project_id or state.page_id != page_id:
        raise HTTPException(status_code=400, detail="路径与页面合成状态 ID 不一致。")
    try:
        validate_composition_state(project, page, state)
    except PageCompositionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return save_page_composition(state)


@app.get("/projects/{project_id}/pages/{page_id}/export.png")
def export_project_page_png(project_id: str, page_id: str, include_text: bool = False) -> FileResponse:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    try:
        output_path = export_page_png(project, page_id, include_text=include_text)
    except PageExportError as exc:
        status_code = 404 if str(exc) == "页面不存在。" else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    page = get_page(project, page_id)
    filename = f"page-{page.index:03d}.png" if page else "page.png"
    return FileResponse(output_path, media_type="image/png", filename=filename)


@app.get("/projects/{project_id}/exports/pages.zip")
def export_project_pages_png_zip(project_id: str, include_text: bool = False) -> FileResponse:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    try:
        output_path = export_project_pages_zip(project, include_text=include_text)
    except PageExportError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return FileResponse(output_path, media_type="application/zip", filename="pages.zip")


@app.post(
    "/projects/{project_id}/pages/{page_id}/panels/{panel_id}/generation-tasks",
    response_model=GenerationTask,
)
def create_panel_generation_task(
    project_id: str,
    page_id: str,
    panel_id: str,
    request: PanelGenerationRequest,
) -> GenerationTask:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    comfy_config = get_comfyui_config()
    if comfy_config is None or not comfy_config.reachable:
        raise HTTPException(status_code=400, detail="请先配置并检查可用的 ComfyUI。")
    guidance = get_panel_guidance(project_id, panel_id)
    workflow = select_txt2img_workflow(request.workflow_id or (guidance.workflow_template_id if guidance else None))
    try:
        return generate_panel_candidates(project, page_id, panel_id, request, workflow, comfy_config)
    except PanelGenerationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/generation-tasks/{task_id}", response_model=GenerationTask)
def read_generation_task(task_id: str) -> GenerationTask:
    task = get_generation_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="生成任务不存在。")
    return task


@app.get("/projects/{project_id}/panels/{panel_id}/candidates", response_model=list[PanelCandidate])
def read_panel_candidates(project_id: str, panel_id: str) -> list[PanelCandidate]:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    return list_panel_candidates(project_id, panel_id)


@app.put("/projects/{project_id}/panels/{panel_id}/selected-candidate", response_model=Project)
def select_panel_candidate(project_id: str, panel_id: str, request: CandidateSelectionRequest) -> Project:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    candidate = get_panel_candidate(request.candidate_id)
    if candidate is None or candidate.project_id != project_id or candidate.panel_id != panel_id:
        raise HTTPException(status_code=404, detail="候选图不存在。")
    updated = set_panel_selected_candidate(project, panel_id, candidate.id)
    if updated is None:
        raise HTTPException(status_code=404, detail="分镜格不存在。")
    return updated


@app.post(
    "/projects/{project_id}/pages/{page_id}/panels/{panel_id}/inpaint-tasks",
    response_model=GenerationTask,
)
def create_panel_inpaint_task(
    project_id: str,
    page_id: str,
    panel_id: str,
    request: PanelInpaintRequest,
) -> GenerationTask:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    comfy_config = get_comfyui_config()
    if comfy_config is None or not comfy_config.reachable:
        raise HTTPException(status_code=400, detail="请先配置并检查可用的 ComfyUI。")
    workflow = select_inpaint_workflow(request.workflow_id)
    try:
        return inpaint_panel_candidate(project, page_id, panel_id, request, workflow, comfy_config)
    except PanelInpaintError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/projects/{project_id}/assets/{asset_path:path}")
def read_project_asset(project_id: str, asset_path: str) -> FileResponse:
    base_dir = project_dir(project_id).resolve()
    file_path = (base_dir / asset_path).resolve()
    if base_dir not in file_path.parents and file_path != base_dir:
        raise HTTPException(status_code=400, detail="非法文件路径。")
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在。")
    return FileResponse(file_path)


@app.post("/planning/projects", response_model=Project)
def create_planned_project(request: PlanningRequest) -> Project:
    config = require_llm_config()
    project = run_planner(request, config)
    snapshot = PlanningSnapshot(
        project_id=project.id,
        model=config.model,
        input_type=request.input_type,
        source_text=request.source_text,
        project=project,
    )
    project.active_snapshot_id = snapshot.id
    save_project(project)
    snapshot.project = project
    save_snapshot(snapshot)
    return project


@app.post("/projects/{project_id}/regenerate", response_model=Project)
def regenerate_project(project_id: str, request: RegenerateRequest) -> Project:
    existing = get_project(project_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    config = require_llm_config()
    planning_request = PlanningRequest(
        input_type=existing.source_input_type,
        source_text=existing.source_text,
        target_pages=request.target_pages or len(existing.pages),
    )
    project = run_planner(planning_request, config)
    project.id = existing.id
    project.created_at = existing.created_at
    snapshot = PlanningSnapshot(
        project_id=project.id,
        model=config.model,
        input_type=planning_request.input_type,
        source_text=planning_request.source_text,
        project=project,
    )
    project.active_snapshot_id = snapshot.id
    save_project(project)
    snapshot.project = project
    save_snapshot(snapshot)
    return project


@app.get("/projects/{project_id}/snapshots", response_model=list[PlanningSnapshot])
def read_snapshots(project_id: str) -> list[PlanningSnapshot]:
    if get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="项目不存在。")
    return list_snapshots(project_id)


@app.get("/projects/{project_id}/snapshots/{snapshot_id}", response_model=PlanningSnapshot)
def read_snapshot(project_id: str, snapshot_id: str) -> PlanningSnapshot:
    snapshot = get_snapshot(project_id, snapshot_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="快照不存在。")
    return snapshot


def require_llm_config() -> LLMConfig:
    config = get_llm_config()
    if config is None:
        raise HTTPException(status_code=400, detail="请先配置本地大模型。")
    return config


def run_planner(request: PlanningRequest, config: LLMConfig) -> Project:
    try:
        return plan_project(request, config)
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ModelOutputError as exc:
        raise HTTPException(status_code=422, detail=f"{exc} 未保存项目。") from exc


def validate_workflow_template(template: WorkflowTemplate) -> WorkflowTemplate:
    config = get_comfyui_config()
    node_capabilities = config.node_capabilities if config else None
    template.missing_fields = missing_workflow_fields(
        template.kind,
        template.mappings,
        template.capabilities,
        node_capabilities,
    )
    template.is_usable = len(template.missing_fields) == 0
    return template


def validate_project_bindings(project: Project, bindings: ProjectLoraBindings) -> None:
    if bindings.model_preset_id and get_model_preset(bindings.model_preset_id) is None:
        raise HTTPException(status_code=400, detail="模型预设不存在。")
    character_ids = {character.id for character in project.characters}
    for binding in bindings.character_loras:
        if binding.character_id not in character_ids:
            raise HTTPException(status_code=400, detail="角色不存在。")
        asset = get_lora_asset(binding.lora.asset_id)
        if asset is None:
            raise HTTPException(status_code=400, detail="角色 LoRA 不存在。")
        if asset.scope != "character":
            raise HTTPException(status_code=400, detail="角色只能绑定 character scope 的 LoRA。")
    for binding in bindings.style_loras:
        asset = get_lora_asset(binding.asset_id)
        if asset is None:
            raise HTTPException(status_code=400, detail="画风 LoRA 不存在。")
        if asset.scope != "style":
            raise HTTPException(status_code=400, detail="项目画风只能绑定 style scope 的 LoRA。")


def select_txt2img_workflow(workflow_id: Optional[str]) -> WorkflowTemplate:
    if workflow_id:
        workflow = get_workflow_template(workflow_id)
        if workflow is None:
            raise HTTPException(status_code=404, detail="workflow 不存在。")
        if workflow.kind != "txt2img" or not workflow.is_usable:
            raise HTTPException(status_code=400, detail="workflow 不是可用的 txt2img。")
        return workflow
    workflows = [workflow for workflow in list_workflow_templates() if workflow.kind == "txt2img" and workflow.is_usable]
    if not workflows:
        raise HTTPException(status_code=400, detail="没有可用的 txt2img workflow。")
    return workflows[0]


def select_inpaint_workflow(workflow_id: Optional[str]) -> WorkflowTemplate:
    if workflow_id:
        workflow = get_workflow_template(workflow_id)
        if workflow is None:
            raise HTTPException(status_code=404, detail="workflow 不存在。")
        if workflow.kind != "inpaint" or not workflow.is_usable:
            raise HTTPException(status_code=400, detail="workflow 不是可用的 inpaint。")
        return workflow
    workflows = [workflow for workflow in list_workflow_templates() if workflow.kind == "inpaint" and workflow.is_usable]
    if not workflows:
        raise HTTPException(status_code=400, detail="没有可用的 inpaint workflow。")
    return workflows[0]
