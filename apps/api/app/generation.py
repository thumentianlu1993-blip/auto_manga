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
)
from app.prompt_compiler import compile_panel_prompt
from app.schemas import (
    ComfyUIConfig,
    GenerationTask,
    Panel,
    PanelCandidate,
    PanelGenerationRequest,
    Project,
    WorkflowTemplate,
)
from app.storage import (
    panel_candidates_dir,
    save_generation_task,
    save_panel_candidate,
    save_project,
)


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
    save_generation_task(task)
    task.status = "queued"
    save_generation_task(task)

    output_dir = panel_candidates_dir(project.id, panel_id)
    for index in range(1, request.count + 1):
        seed = random.randint(1, 2_147_483_647)
        prompt = compile_panel_prompt(project, panel, seed=seed, width=request.width, height=request.height)
        try:
            task.status = "running"
            save_generation_task(task)
            workflow_json = inject_workflow(workflow, prompt)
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
