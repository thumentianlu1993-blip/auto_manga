import base64
import random
from io import BytesIO
from pathlib import Path

from PIL import Image

from app.comfyui import (
    ComfyUIError,
    create_mock_candidate_image,
    download_history_images,
    inject_workflow,
    poll_history,
    submit_prompt,
    upload_image,
)
from app.generation import find_panel, relative_to_project
from app.prompt_compiler import compile_panel_prompt
from app.schemas import (
    ComfyUIConfig,
    GenerationTask,
    MaskMetadata,
    PanelCandidate,
    PanelInpaintRequest,
    Project,
    WorkflowTemplate,
)
from app.storage import (
    get_panel_candidate,
    panel_candidates_dir,
    panel_masks_dir,
    project_dir,
    save_generation_task,
    save_panel_candidate,
    save_project,
)


class PanelInpaintError(RuntimeError):
    pass


def inpaint_panel_candidate(
    project: Project,
    page_id: str,
    panel_id: str,
    request: PanelInpaintRequest,
    workflow: WorkflowTemplate,
    comfy_config: ComfyUIConfig,
) -> GenerationTask:
    panel = find_panel(project, page_id, panel_id)
    if panel is None:
        raise PanelInpaintError("分镜格不存在。")
    if not panel.selected_candidate_id:
        raise PanelInpaintError("请先选择候选图。")
    parent_candidate = get_panel_candidate(panel.selected_candidate_id)
    if parent_candidate is None or parent_candidate.project_id != project.id or parent_candidate.panel_id != panel_id:
        raise PanelInpaintError("选中的候选图不存在。")

    task = GenerationTask(
        project_id=project.id,
        page_id=page_id,
        panel_id=panel_id,
        workflow_id=workflow.id,
        requested_count=1,
    )
    base_dir = project_dir(project.id).resolve()
    source_path = (base_dir / parent_candidate.image_path).resolve()
    if base_dir not in source_path.parents and source_path != base_dir:
        raise PanelInpaintError("源候选图路径非法。")
    if not source_path.is_file():
        raise PanelInpaintError("源候选图文件不存在。")
    mask_path, mask_metadata = save_mask(project.id, panel_id, task.id, request)
    save_generation_task(task)
    task.status = "queued"
    save_generation_task(task)

    try:
        task.status = "running"
        save_generation_task(task)
        seed = random.randint(1, 2_147_483_647)
        prompt_panel = panel.model_copy(update={"visual_brief": f"{panel.visual_brief}, {request.inpaint_instruction}"})
        prompt = compile_panel_prompt(project, prompt_panel, seed=seed, width=request.width, height=request.height)
        output_dir = panel_candidates_dir(project.id, panel_id)
        workflow_json = inject_inpaint_workflow(workflow, prompt, source_path, mask_path, comfy_config)
        comfy_prompt_id, image_paths = run_inpaint_generation(
            comfy_config=comfy_config,
            workflow_json=workflow_json,
            output_dir=output_dir,
            file_stem=f"{task.id}_inpaint",
            prompt=prompt,
        )
        task.comfy_prompt_ids.append(comfy_prompt_id)
        if not image_paths:
            raise PanelInpaintError("ComfyUI 没有返回 inpaint 输出图像。")
        image_path = image_paths[0]
        candidate = PanelCandidate(
            project_id=project.id,
            page_id=page_id,
            panel_id=panel_id,
            image_path=relative_to_project(project.id, image_path),
            seed=seed,
            prompt_snapshot=prompt,
            workflow_id=workflow.id,
            comfy_prompt_id=comfy_prompt_id,
            generation_type="inpaint",
            parent_candidate_id=parent_candidate.id,
            mask_path=mask_metadata.mask_path,
            mask_metadata=mask_metadata,
            inpaint_instruction=request.inpaint_instruction,
        )
        save_panel_candidate(candidate)
        panel.selected_candidate_id = candidate.id
        save_project(project)
        task.candidate_ids.append(candidate.id)
        task.succeeded_count = 1
        task.status = "succeeded"
        return save_generation_task(task)
    except Exception as exc:  # noqa: BLE001 - preserve prior selection on inpaint failure
        task.failed_count = 1
        task.status = "failed"
        task.error_message = str(exc)
        return save_generation_task(task)


def save_mask(project_id: str, panel_id: str, task_id: str, request: PanelInpaintRequest) -> tuple[Path, MaskMetadata]:
    image = decode_mask_data_url(request.mask_data_url)
    if is_blank_mask(image):
        raise PanelInpaintError("遮罩为空，请先绘制遮罩。")
    output_dir = panel_masks_dir(project_id, panel_id)
    mask_path = output_dir / f"{task_id}.png"
    image.save(mask_path, format="PNG")
    metadata = MaskMetadata(
        mask_path=relative_to_project(project_id, mask_path),
        source_width=request.source_width,
        source_height=request.source_height,
        mask_width=image.width,
        mask_height=image.height,
        brush_size=request.brush_size,
    )
    return mask_path, metadata


def decode_mask_data_url(data_url: str) -> Image.Image:
    if "," not in data_url:
        raise PanelInpaintError("遮罩格式无效。")
    header, payload = data_url.split(",", 1)
    if "image/png" not in header:
        raise PanelInpaintError("遮罩必须是 PNG。")
    try:
        image_bytes = base64.b64decode(payload)
        return Image.open(BytesIO(image_bytes)).convert("RGBA")
    except Exception as exc:
        raise PanelInpaintError("遮罩 PNG 无法解析。") from exc


def is_blank_mask(image: Image.Image) -> bool:
    return image.getchannel("A").getbbox() is None


def inject_inpaint_workflow(
    workflow: WorkflowTemplate,
    prompt,
    source_path: Path,
    mask_path: Path,
    comfy_config: ComfyUIConfig,
) -> dict:
    if comfy_config.base_url == "mock://comfyui":
        return inject_workflow(workflow, prompt, {"input_image": source_path.name, "mask_image": mask_path.name})
    source_name = upload_image(comfy_config.base_url, source_path)
    mask_name = upload_image(comfy_config.base_url, mask_path)
    return inject_workflow(workflow, prompt, {"input_image": source_name, "mask_image": mask_name})


def run_inpaint_generation(
    comfy_config: ComfyUIConfig,
    workflow_json: dict,
    output_dir: Path,
    file_stem: str,
    prompt,
) -> tuple[str, list[Path]]:
    if comfy_config.base_url == "mock://comfyui":
        if "fail" in prompt.visual_brief.lower():
            raise PanelInpaintError("mock ComfyUI inpaint 失败。")
        image_path = create_mock_candidate_image(output_dir, file_stem, prompt)
        return f"mock_inpaint_{file_stem}", [image_path]
    try:
        prompt_id = submit_prompt(comfy_config.base_url, workflow_json)
        history = poll_history(comfy_config.base_url, prompt_id)
        image_paths = download_history_images(comfy_config.base_url, history, output_dir, file_stem)
        return prompt_id, image_paths
    except Exception as exc:
        raise ComfyUIError(f"ComfyUI inpaint 失败：{exc}") from exc
