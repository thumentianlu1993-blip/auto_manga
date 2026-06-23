from typing import Optional

import httpx

from app.schemas import ComfyUIConfig, ModelPreset, WorkflowKind, WorkflowMapping

TXT2IMG_REQUIRED_FIELDS = ["positive_prompt", "negative_prompt", "seed", "width", "height"]
INPAINT_REQUIRED_FIELDS = TXT2IMG_REQUIRED_FIELDS + ["input_image", "mask_image"]

NOOBAI_XL_PRESET = ModelPreset(
    id="noobai-xl",
    name="NoobAI-XL",
    base_model="NoobAI-XL / SDXL",
    prompt_style="tags",
    positive_prefix="masterpiece, best quality, newest, anime screencap",
    negative_prompt=(
        "lowres, worst quality, low quality, bad anatomy, extra fingers, missing fingers, "
        "bad hands, text, watermark, logo, signature"
    ),
    sampler_candidates=["Euler", "Euler a", "DPM++ 2M Karras"],
    steps_range=[28, 40],
    cfg_range=[3.5, 5.5],
    size_presets=["1024x1024", "832x1216", "1216x832"],
)


def list_model_presets() -> list[ModelPreset]:
    return [NOOBAI_XL_PRESET]


def get_model_preset(preset_id: str) -> Optional[ModelPreset]:
    return next((preset for preset in list_model_presets() if preset.id == preset_id), None)


def required_fields_for_workflow(kind: WorkflowKind) -> list[str]:
    if kind == "inpaint":
        return INPAINT_REQUIRED_FIELDS
    return TXT2IMG_REQUIRED_FIELDS


def missing_workflow_fields(kind: WorkflowKind, mappings: list[WorkflowMapping]) -> list[str]:
    mapped = {mapping.field for mapping in mappings}
    return [field for field in required_fields_for_workflow(kind) if field not in mapped]


def check_comfyui(config: ComfyUIConfig, timeout: float = 10.0) -> ComfyUIConfig:
    if config.base_url == "mock://comfyui":
        return ComfyUIConfig(
            base_url=config.base_url,
            reachable=True,
            last_checked_at=config.last_checked_at,
            device_summary="mock comfyui / cuda device",
            error_message=None,
        )

    stats_url = f"{config.base_url.rstrip('/')}/system_stats"
    try:
        response = httpx.get(stats_url, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        return ComfyUIConfig(
            base_url=config.base_url,
            reachable=True,
            last_checked_at=config.last_checked_at,
            device_summary=summarize_system_stats(data),
            error_message=None,
        )
    except Exception as exc:  # noqa: BLE001 - user-facing local service diagnostics
        return ComfyUIConfig(
            base_url=config.base_url,
            reachable=False,
            last_checked_at=config.last_checked_at,
            device_summary=None,
            error_message=str(exc),
        )


def summarize_system_stats(data: object) -> str:
    if not isinstance(data, dict):
        return "ComfyUI system_stats returned non-object data"
    devices = data.get("devices")
    if isinstance(devices, list) and devices:
        names = [str(device.get("name") or device.get("type") or "unknown") for device in devices if isinstance(device, dict)]
        if names:
            return ", ".join(names)
    system = data.get("system")
    if isinstance(system, dict):
        return str(system.get("os") or system.get("python_version") or "ComfyUI reachable")
    return "ComfyUI reachable"
