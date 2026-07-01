from typing import Optional

import httpx

from app.schemas import ComfyUIConfig, ModelPreset, NodeCapabilities, WorkflowKind, WorkflowMapping

TXT2IMG_REQUIRED_FIELDS = ["positive_prompt", "negative_prompt", "seed", "width", "height"]
IMG2IMG_REQUIRED_FIELDS = TXT2IMG_REQUIRED_FIELDS + ["input_image", "denoise"]
INPAINT_REQUIRED_FIELDS = TXT2IMG_REQUIRED_FIELDS + ["input_image", "mask_image"]
CAPABILITY_REQUIRED_FIELDS = {
    "ip_adapter": ["reference_image", "ip_adapter_weight"],
    "controlnet_canny": ["control_image", "control_type", "controlnet_strength", "denoise"],
    "controlnet_lineart": ["control_image", "control_type", "controlnet_strength", "denoise"],
    "controlnet_depth": ["control_image", "control_type", "controlnet_strength", "denoise"],
    "controlnet_openpose": ["control_image", "control_type", "controlnet_strength", "denoise"],
    "mask": ["mask_image"],
}

NOOBAI_XL_PRESET = ModelPreset(
    id="noobai-xl",
    name="NoobAI-XL",
    base_model="NoobAI-XL / SDXL",
    prompt_style="tags",
    positive_prefix=(
        "masterpiece, best quality, newest, 2d, anime illustration, anime screencap, "
        "fully colored, vibrant colors, polished anime coloring, cel shading, soft shading, "
        "sharp outlines, clean composition"
    ),
    negative_prompt=(
        "lowres, worst quality, low quality, bad anatomy, extra fingers, missing fingers, "
        "bad hands, text, watermark, logo, signature, photorealistic, realistic, 3d, "
        "semi-realistic, live action, oil painting, western comic, sketch, rough sketch, "
        "unfinished, monochrome, grayscale, lineart only"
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
    if kind == "img2img":
        return IMG2IMG_REQUIRED_FIELDS
    return TXT2IMG_REQUIRED_FIELDS


def missing_workflow_fields(
    kind: WorkflowKind,
    mappings: list[WorkflowMapping],
    capabilities: Optional[list[str]] = None,
    node_capabilities: Optional[NodeCapabilities] = None,
) -> list[str]:
    mapped = {mapping.field for mapping in mappings}
    missing = [field for field in required_fields_for_workflow(kind) if field not in mapped]
    capabilities = capabilities or []
    for capability in capabilities:
        missing.extend(field for field in CAPABILITY_REQUIRED_FIELDS.get(capability, []) if field not in mapped)
    if capabilities and node_capabilities is None:
        missing.append("ComfyUI 节点能力未检查")
    elif capabilities:
        if any(capability == "ip_adapter" for capability in capabilities) and not node_capabilities.ip_adapter:
            missing.append("ComfyUI 缺少 IPAdapter 节点")
        if any(capability.startswith("controlnet_") for capability in capabilities) and not node_capabilities.controlnet:
            missing.append("ComfyUI 缺少 ControlNet 节点")
        if not node_capabilities.load_image:
            missing.append("ComfyUI 缺少 LoadImage 节点")
    return list(dict.fromkeys(missing))


def check_comfyui(config: ComfyUIConfig, timeout: float = 10.0) -> ComfyUIConfig:
    if config.base_url == "mock://comfyui":
        return ComfyUIConfig(
            base_url=config.base_url,
            reachable=True,
            last_checked_at=config.last_checked_at,
            device_summary="mock comfyui / cuda device",
            error_message=None,
            node_capabilities=NodeCapabilities(
                load_image=True,
                ip_adapter=True,
                controlnet=True,
                available_node_types=["LoadImage", "IPAdapter", "ControlNetApply"],
            ),
        )

    stats_url = f"{config.base_url.rstrip('/')}/system_stats"
    object_info_url = f"{config.base_url.rstrip('/')}/object_info"
    try:
        response = httpx.get(stats_url, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        node_capabilities = fetch_node_capabilities(object_info_url, timeout)
        return ComfyUIConfig(
            base_url=config.base_url,
            reachable=True,
            last_checked_at=config.last_checked_at,
            device_summary=summarize_system_stats(data),
            error_message=None,
            node_capabilities=node_capabilities,
        )
    except Exception as exc:  # noqa: BLE001 - user-facing local service diagnostics
        return ComfyUIConfig(
            base_url=config.base_url,
            reachable=False,
            last_checked_at=config.last_checked_at,
            device_summary=None,
            error_message=str(exc),
            node_capabilities=None,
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


def fetch_node_capabilities(object_info_url: str, timeout: float) -> NodeCapabilities:
    response = httpx.get(object_info_url, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        return NodeCapabilities()
    node_types = sorted(str(key) for key in data.keys())
    lowered = [node_type.lower() for node_type in node_types]
    return NodeCapabilities(
        load_image=any("loadimage" in node or "load image" in node for node in lowered),
        ip_adapter=any("ipadapter" in node or "ip_adapter" in node for node in lowered),
        controlnet=any("controlnet" in node or "control net" in node for node in lowered),
        available_node_types=node_types,
    )
