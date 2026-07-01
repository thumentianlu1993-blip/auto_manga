import random
from pathlib import Path
from typing import Optional

from app.comfyui import (
    ComfyUIError,
    create_mock_candidate_image,
    download_history_images,
    inject_workflow,
    poll_history,
    submit_prompt,
    upload_image,
)
from app.prompt_compiler import compile_panel_prompt
from app.schemas import (
    ComfyUIConfig,
    GenerationTask,
    GuidanceSnapshot,
    Panel,
    PanelCandidate,
    PanelGuidance,
    PanelGenerationRequest,
    Project,
    PromptSnapshot,
    WorkflowTemplate,
)
from app.storage import (
    get_control_asset,
    get_panel_guidance,
    get_reference_asset,
    panel_candidates_dir,
    project_dir,
    save_generation_task,
    save_panel_candidate,
    save_project,
)


CONTROL_CAPABILITIES_BY_KIND = {
    "layout": {"controlnet_canny", "controlnet_lineart"},
    "scribble": {"controlnet_canny", "controlnet_lineart"},
    "canny": {"controlnet_canny"},
    "lineart": {"controlnet_lineart"},
    "depth": {"controlnet_depth"},
    "openpose": {"controlnet_openpose"},
}


class PanelGenerationError(RuntimeError):
    pass


def generate_panel_candidates(
    project: Project,
    page_id: str,
    panel_id: str,
    request: PanelGenerationRequest,
    workflow: WorkflowTemplate,
    comfy_config: ComfyUIConfig,
) -> GenerationTask:
    panel = find_panel(project, page_id, panel_id)
    if panel is None:
        raise PanelGenerationError("分镜格不存在。")
    task = GenerationTask(
        project_id=project.id,
        page_id=page_id,
        panel_id=panel_id,
        workflow_id=workflow.id,
        requested_count=request.count,
    )
    guidance = get_panel_guidance(project.id, panel_id)
    guidance_snapshot = build_guidance_snapshot(project.id, panel_id, workflow.id, guidance)
    validate_workflow_supports_guidance(workflow, guidance_snapshot)
    guidance_values = guidance_extra_values(project.id, guidance_snapshot, comfy_config)
    task.guidance_snapshot = guidance_snapshot
    save_generation_task(task)
    task.status = "queued"
    save_generation_task(task)

    output_dir = panel_candidates_dir(project.id, panel_id)
    for index in range(1, request.count + 1):
        seed = random.randint(1, 2_147_483_647)
        prompt = compile_panel_prompt(project, panel, seed=seed, width=request.width, height=request.height)
        prompt = apply_guidance_prompt_overrides(prompt, guidance_snapshot)
        try:
            task.status = "running"
            save_generation_task(task)
            workflow_json = inject_workflow(workflow, prompt, guidance_values)
            comfy_prompt_id, image_paths = run_single_generation(
                comfy_config=comfy_config,
                workflow_json=workflow_json,
                output_dir=output_dir,
                file_stem=f"{task.id}_{index}",
                prompt=prompt,
            )
            task.comfy_prompt_ids.append(comfy_prompt_id)
            if not image_paths:
                raise PanelGenerationError("ComfyUI 没有返回输出图像。")
            for image_path in image_paths:
                candidate = PanelCandidate(
                    project_id=project.id,
                    page_id=page_id,
                    panel_id=panel_id,
                    image_path=relative_to_project(project.id, image_path),
                    seed=seed,
                    prompt_snapshot=prompt,
                    workflow_id=workflow.id,
                    comfy_prompt_id=comfy_prompt_id,
                    guidance_snapshot=guidance_snapshot,
                )
                save_panel_candidate(candidate)
                task.candidate_ids.append(candidate.id)
                task.succeeded_count += 1
                if not panel.selected_candidate_id:
                    panel.selected_candidate_id = candidate.id
                    save_project(project)
        except Exception as exc:  # noqa: BLE001 - per-candidate failure is part of the task result
            task.failed_count += 1
            task.error_message = str(exc)

    task.status = "succeeded" if task.succeeded_count > 0 else "failed"
    return save_generation_task(task)


def build_guidance_snapshot(
    project_id: str,
    panel_id: str,
    workflow_id: str,
    guidance: Optional[PanelGuidance],
) -> Optional[GuidanceSnapshot]:
    if guidance is None:
        return None
    if len(guidance.reference_asset_ids) > 1:
        raise PanelGenerationError("本期每个分镜格最多支持 1 张参考图。")
    if guidance.control_enabled and len(guidance.control_asset_ids) > 1:
        raise PanelGenerationError("本期每个分镜格最多支持 1 张控制图。")
    reference_assets = []
    for asset_id in guidance.reference_asset_ids:
        asset = get_reference_asset(project_id, asset_id)
        if asset is None:
            raise PanelGenerationError(f"参考图不存在：{asset_id}")
        reference_assets.append(asset)
    control_assets = []
    if guidance.control_enabled:
        for asset_id in guidance.control_asset_ids:
            asset = get_control_asset(project_id, asset_id)
            if asset is None:
                raise PanelGenerationError(f"控制图不存在：{asset_id}")
            if asset.panel_id is not None and asset.panel_id != panel_id:
                raise PanelGenerationError("控制图不属于当前分镜格。")
            if asset.status != "accepted":
                raise PanelGenerationError("请先接受控制图，再用于生成。")
            control_assets.append(asset)
    return GuidanceSnapshot(
        workflow_template_id=workflow_id,
        generation_mode=guidance.generation_mode,
        reference_assets=reference_assets,
        control_assets=control_assets,
        weights=guidance.weights,
        control_enabled=guidance.control_enabled,
        prompt_override=guidance.prompt_override,
        negative_prompt_override=guidance.negative_prompt_override,
    )


def apply_guidance_prompt_overrides(prompt: PromptSnapshot, snapshot: Optional[GuidanceSnapshot]) -> PromptSnapshot:
    if snapshot is None:
        return prompt
    updates = {}
    if snapshot.prompt_override:
        updates["positive_prompt"] = f"{prompt.positive_prompt}, {snapshot.prompt_override}"
    if snapshot.negative_prompt_override:
        updates["negative_prompt"] = f"{prompt.negative_prompt}, {snapshot.negative_prompt_override}"
    return prompt.model_copy(update=updates) if updates else prompt


def guidance_extra_values(
    project_id: str,
    snapshot: Optional[GuidanceSnapshot],
    comfy_config: ComfyUIConfig,
) -> dict[str, object]:
    if snapshot is None:
        return {}
    values: dict[str, object] = {}
    if snapshot.reference_assets:
        values["reference_image"] = comfy_image_value(project_id, snapshot.reference_assets[0].image_path, comfy_config)
        values["ip_adapter_weight"] = snapshot.weights.get("ip_adapter", 0.7)
    if snapshot.control_assets:
        control = snapshot.control_assets[0]
        values["control_image"] = comfy_image_value(project_id, control.image_path, comfy_config)
        values["control_type"] = control.kind
        values["controlnet_strength"] = snapshot.weights.get("controlnet", control.default_strength)
        values["denoise"] = snapshot.weights.get("denoise", 0.35)
    return values


def comfy_image_value(project_id: str, image_path: str, comfy_config: ComfyUIConfig) -> str:
    if comfy_config.base_url == "mock://comfyui":
        return image_path
    base_dir = project_dir(project_id).resolve()
    path = (base_dir / image_path).resolve()
    if base_dir not in path.parents and path != base_dir:
        raise PanelGenerationError("引导图片路径非法。")
    if not path.is_file():
        raise PanelGenerationError(f"引导图片文件不存在：{image_path}")
    try:
        return upload_image(comfy_config.base_url, path)
    except Exception as exc:
        raise PanelGenerationError(f"引导图片上传失败：{exc}") from exc


def validate_workflow_supports_guidance(workflow: WorkflowTemplate, snapshot: Optional[GuidanceSnapshot]) -> None:
    if snapshot is None:
        return
    if snapshot.reference_assets and "ip_adapter" not in workflow.capabilities:
        raise PanelGenerationError("当前 workflow 缺少 IP-Adapter 参考图能力。")
    workflow_capabilities = set(workflow.capabilities)
    for control in snapshot.control_assets:
        required_capabilities = CONTROL_CAPABILITIES_BY_KIND.get(control.kind)
        if required_capabilities is None:
            raise PanelGenerationError(f"当前生成链路暂不支持 {control.kind} 控制图。")
        if workflow_capabilities.isdisjoint(required_capabilities):
            raise PanelGenerationError(f"当前 workflow 不支持 {control.kind} 控制图。")


def run_single_generation(
    comfy_config: ComfyUIConfig,
    workflow_json: dict,
    output_dir: Path,
    file_stem: str,
    prompt,
) -> tuple[str, list[Path]]:
    if comfy_config.base_url == "mock://comfyui":
        if "fail" in prompt.visual_brief.lower():
            if "partial-fail" in prompt.visual_brief.lower() and not file_stem.endswith("_2"):
                image_path = create_mock_candidate_image(output_dir, file_stem, prompt)
                return f"mock_prompt_{file_stem}", [image_path]
            raise PanelGenerationError("mock ComfyUI 生成失败。")
        image_path = create_mock_candidate_image(output_dir, file_stem, prompt)
        return f"mock_prompt_{file_stem}", [image_path]

    try:
        prompt_id = submit_prompt(comfy_config.base_url, workflow_json)
        history = poll_history(comfy_config.base_url, prompt_id)
        image_paths = download_history_images(comfy_config.base_url, history, output_dir, file_stem)
        return prompt_id, image_paths
    except Exception as exc:
        raise ComfyUIError(f"ComfyUI 生成失败：{exc}") from exc


def find_panel(project: Project, page_id: str, panel_id: str) -> Optional[Panel]:
    for page in project.pages:
        if page.id != page_id:
            continue
        for panel in page.panels:
            if panel.id == panel_id:
                return panel
    return None


def relative_to_project(project_id: str, path: Path) -> str:
    marker = Path(project_id)
    parts = path.parts
    if project_id in parts:
        index = parts.index(project_id)
        return str(Path(*parts[index + 1 :]))
    return path.name
