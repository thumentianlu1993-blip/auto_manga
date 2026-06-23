import copy
import html
import time
from pathlib import Path
from typing import Any, Optional

import httpx

from app.schemas import PromptSnapshot, WorkflowTemplate


class ComfyUIError(RuntimeError):
    pass


def inject_workflow(template: WorkflowTemplate, prompt: PromptSnapshot, extra_values: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    workflow = copy.deepcopy(template.workflow_json)
    values: dict[str, Any] = {
        "positive_prompt": prompt.positive_prompt,
        "negative_prompt": prompt.negative_prompt,
        "seed": prompt.seed,
        "width": prompt.width,
        "height": prompt.height,
    }
    if extra_values:
        values.update(extra_values)
    for mapping in template.mappings:
        if mapping.field not in values:
            continue
        node = workflow.setdefault(mapping.node_id, {})
        inputs = node.setdefault("inputs", {})
        inputs[mapping.input_name] = values[mapping.field]
    return workflow


def upload_image(base_url: str, image_path: Path, image_type: str = "input", timeout: float = 30.0) -> str:
    with image_path.open("rb") as file_handle:
        files = {"image": (image_path.name, file_handle, "application/octet-stream")}
        data = {"type": image_type, "overwrite": "true"}
        response = httpx.post(f"{base_url.rstrip('/')}/upload/image", data=data, files=files, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    name = payload.get("name") or payload.get("filename")
    if not name:
        raise ComfyUIError("ComfyUI 上传图片后没有返回文件名。")
    return str(name)


def submit_prompt(base_url: str, workflow: dict[str, Any], timeout: float = 30.0) -> str:
    response = httpx.post(f"{base_url.rstrip('/')}/prompt", json={"prompt": workflow}, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    prompt_id = data.get("prompt_id")
    if not prompt_id:
        raise ComfyUIError("ComfyUI 没有返回 prompt_id。")
    return str(prompt_id)


def poll_history(base_url: str, prompt_id: str, timeout_seconds: float = 300.0, interval_seconds: float = 1.0) -> dict[str, Any]:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        response = httpx.get(f"{base_url.rstrip('/')}/history/{prompt_id}", timeout=15.0)
        response.raise_for_status()
        data = response.json()
        if prompt_id in data:
            return data[prompt_id]
        time.sleep(interval_seconds)
    raise ComfyUIError("等待 ComfyUI 输出超时。")


def download_history_images(base_url: str, history: dict[str, Any], output_dir: Path, prefix: str) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    image_refs = extract_image_refs(history)
    saved_paths: list[Path] = []
    for index, image_ref in enumerate(image_refs, start=1):
        params = {
            "filename": image_ref["filename"],
            "subfolder": image_ref.get("subfolder", ""),
            "type": image_ref.get("type", "output"),
        }
        response = httpx.get(f"{base_url.rstrip('/')}/view", params=params, timeout=30.0)
        response.raise_for_status()
        suffix = Path(str(image_ref["filename"])).suffix or ".png"
        path = output_dir / f"{prefix}_{index}{suffix}"
        path.write_bytes(response.content)
        saved_paths.append(path)
    return saved_paths


def extract_image_refs(history: dict[str, Any]) -> list[dict[str, Any]]:
    outputs = history.get("outputs", {})
    refs: list[dict[str, Any]] = []
    if not isinstance(outputs, dict):
        return refs
    for output in outputs.values():
        if isinstance(output, dict) and isinstance(output.get("images"), list):
            for image in output["images"]:
                if isinstance(image, dict) and image.get("filename"):
                    refs.append(image)
    return refs


def create_mock_candidate_image(output_dir: Path, file_stem: str, prompt: PromptSnapshot) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{file_stem}.svg"
    label = html.escape(prompt.positive_prompt[:140])
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{prompt.width}" height="{prompt.height}" viewBox="0 0 {prompt.width} {prompt.height}">
  <rect width="100%" height="100%" fill="#f2f5f0"/>
  <rect x="32" y="32" width="{prompt.width - 64}" height="{prompt.height - 64}" rx="18" fill="#ffffff" stroke="#9bb7aa" stroke-width="6"/>
  <text x="64" y="96" font-family="Arial, sans-serif" font-size="32" fill="#203730">UMA Manga Mock Candidate</text>
  <text x="64" y="152" font-family="Arial, sans-serif" font-size="22" fill="#4d625a">seed: {prompt.seed}</text>
  <foreignObject x="64" y="190" width="{prompt.width - 128}" height="{prompt.height - 240}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="font-family: Arial, sans-serif; font-size: 24px; line-height: 1.4; color: #17211f;">{label}</div>
  </foreignObject>
</svg>
"""
    path.write_text(svg, encoding="utf-8")
    return path
