from typing import Optional

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.comfyui import inject_workflow
from app.generation import PanelGenerationError, guidance_extra_values
from app.main import app
from app.prompt_compiler import compile_panel_prompt
from app.schemas import ComfyUIConfig, ControlAsset, GuidanceSnapshot, ReferenceAsset, WorkflowTemplate


def make_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    return TestClient(app)


def configure_model(client: TestClient) -> None:
    assert client.put("/llm/config", json={"base_url": "mock://local", "model": "qwen3:8b"}).status_code == 200


def configure_comfyui(client: TestClient) -> None:
    assert client.put("/comfyui/config", json={"base_url": "mock://comfyui"}).status_code == 200
    assert client.post("/comfyui/check").status_code == 200


def create_project(client: TestClient) -> dict:
    configure_model(client)
    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "分镜生成测试", "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def create_txt2img_workflow(client: TestClient) -> dict:
    fields = ["positive_prompt", "negative_prompt", "seed", "width", "height"]
    response = client.post(
        "/workflows",
        json={
            "name": "txt2img 测试",
            "kind": "txt2img",
            "workflow_json": {"1": {"inputs": {}}},
            "mappings": [{"field": field, "node_id": "1", "input_name": field} for field in fields],
        },
    )
    assert response.status_code == 200
    assert response.json()["is_usable"] is True
    return response.json()


def create_guided_workflow(client: TestClient, capabilities: Optional[list[str]] = None) -> dict:
    capabilities = capabilities or ["ip_adapter", "controlnet_canny"]
    fields = [
        "positive_prompt",
        "negative_prompt",
        "seed",
        "width",
        "height",
        "reference_image",
        "ip_adapter_weight",
        "control_image",
        "control_type",
        "controlnet_strength",
        "denoise",
    ]
    if "mask" in capabilities:
        fields.append("mask_image")
    response = client.post(
        "/workflows",
        json={
            "name": "参考控制 txt2img",
            "kind": "txt2img",
            "workflow_json": {"1": {"inputs": {}}},
            "capabilities": capabilities,
            "mappings": [{"field": field, "node_id": "1", "input_name": field} for field in fields],
        },
    )
    assert response.status_code == 200
    assert response.json()["is_usable"] is True
    return response.json()


def test_prompt_compiler_uses_character_and_style_triggers(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    character_lora = client.post(
        "/lora-assets",
        json={"display_name": "角色 LoRA", "file_path": str(tmp_path / "char.safetensors"), "scope": "character", "trigger_words": ["char_tag"]},
    ).json()
    style_lora = client.post(
        "/lora-assets",
        json={"display_name": "画风 LoRA", "file_path": str(tmp_path / "style.safetensors"), "scope": "style", "trigger_words": ["style_tag"]},
    ).json()
    project = client.put(
        f"/projects/{project['id']}/asset-bindings",
        json={
            "model_preset_id": "noobai-xl",
            "character_loras": [
                {
                    "character_id": project["characters"][0]["id"],
                    "lora": {"asset_id": character_lora["id"], "trigger_words": ["char_tag"]},
                }
            ],
            "style_loras": [{"asset_id": style_lora["id"], "trigger_words": ["style_tag"]}],
        },
    ).json()

    panel = project_model_panel(project)
    prompt = compile_panel_prompt(project_from_api(project), panel, seed=123, width=1024, height=1024)

    assert "char_tag" in prompt.positive_prompt
    assert "style_tag" in prompt.positive_prompt
    assert "lowres" in prompt.negative_prompt


def test_prompt_compiler_filters_non_visible_character_lora(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    payload = sample_project_payload()
    payload["characters"] = [
        {"id": "char_hishi", "name": "菱钻奇宝", "aliases": ["奇宝"], "role": "主角", "description": ""},
        {"id": "char_trainer", "name": "训练员", "aliases": ["训练员先生"], "role": "主角", "description": ""},
    ]
    payload["pages"][0]["panels"][0]["characters"] = ["char_hishi", "char_trainer"]
    payload["pages"][0]["panels"][0]["beat"] = "训练员按门铃，门内传来脚步声。"
    payload["pages"][0]["panels"][0]["visual_brief"] = "门外视角，训练员站在门前，手刚离开门铃。"
    project = client.put(f"/projects/{payload['id']}", json=payload).json()
    character_lora = client.post(
        "/lora-assets",
        json={"display_name": "奇宝 LoRA", "file_path": str(tmp_path / "hishi.safetensors"), "scope": "character", "trigger_words": ["hishi_tag"]},
    ).json()
    project = client.put(
        f"/projects/{project['id']}/asset-bindings",
        json={
            "model_preset_id": "noobai-xl",
            "character_loras": [
                {
                    "character_id": "char_hishi",
                    "lora": {"asset_id": character_lora["id"], "trigger_words": ["hishi_tag"]},
                }
            ],
            "style_loras": [],
        },
    ).json()

    prompt = compile_panel_prompt(project_from_api(project), project_from_api(project).pages[0].panels[0], seed=1, width=832, height=1216)

    assert "hishi_tag" not in prompt.positive_prompt
    assert "adult man" in prompt.positive_prompt

    panel_with_hishi = project_from_api(project).pages[0].panels[0].model_copy(
        update={"visual_brief": "奇宝打开门，训练员站在门外。", "beat": "奇宝开门迎接训练员。"}
    )
    hishi_prompt = compile_panel_prompt(project_from_api(project), panel_with_hishi, seed=1, width=832, height=1216)

    assert "hishi_tag" in hishi_prompt.positive_prompt


def test_prompt_compiler_translates_cjk_visual_brief_to_tags() -> None:
    project = project_from_api(sample_project_payload())
    panel = project.pages[0].panels[0].model_copy(
        update={
            "characters": [project.characters[0].id],
            "visual_brief": "全景走廊，训练员背影，阳光从右侧窗户斜射入，在地面形成明亮光斑。镜头低角度，突出纵深感。",
        }
    )

    prompt = compile_panel_prompt(project, panel, seed=1, width=832, height=1216)

    assert "2d" in prompt.positive_prompt
    assert "cel shading" in prompt.positive_prompt
    assert "apartment hallway" in prompt.positive_prompt
    assert "from behind" in prompt.positive_prompt
    assert "全景走廊" not in prompt.positive_prompt
    assert "photorealistic" in prompt.negative_prompt
    assert "3d" in prompt.negative_prompt


def test_prompt_compiler_translates_hishi_doorway_scene_to_tags() -> None:
    project = project_from_api(sample_project_payload())
    project.characters[0].name = "菱钻奇宝"
    project.characters[0].aliases = ["奇宝"]
    panel = project.pages[0].panels[0].model_copy(
        update={
            "characters": [project.characters[0].id],
            "visual_brief": "门完全打开，奇宝站在门口，身穿围裙，手持锅铲，眼睛弯成月牙，笑容灿烂。背景是暖色调客厅。",
        }
    )

    prompt = compile_panel_prompt(project, panel, seed=1, width=832, height=1216)

    assert "hishi miracle (umamusume)" in prompt.positive_prompt
    assert "apron" in prompt.positive_prompt
    assert "spatula" in prompt.positive_prompt
    assert "warm lighting" in prompt.positive_prompt
    assert "门完全打开" not in prompt.positive_prompt


def test_workflow_mapping_injection_writes_required_inputs() -> None:
    template = WorkflowTemplate(
        name="txt2img",
        kind="txt2img",
        workflow_json={"1": {"inputs": {}}},
        mappings=[
            {"field": "positive_prompt", "node_id": "1", "input_name": "text"},
            {"field": "negative_prompt", "node_id": "1", "input_name": "negative"},
            {"field": "seed", "node_id": "1", "input_name": "seed"},
            {"field": "width", "node_id": "1", "input_name": "width"},
            {"field": "height", "node_id": "1", "input_name": "height"},
        ],
        is_usable=True,
    )
    project = project_from_api(sample_project_payload())
    panel = project.pages[0].panels[0]
    prompt = compile_panel_prompt(project, panel, seed=456, width=832, height=1216)

    workflow = inject_workflow(template, prompt)

    assert workflow["1"]["inputs"]["text"] == prompt.positive_prompt
    assert workflow["1"]["inputs"]["negative"] == prompt.negative_prompt
    assert workflow["1"]["inputs"]["seed"] == 456
    assert workflow["1"]["inputs"]["width"] == 832
    assert workflow["1"]["inputs"]["height"] == 1216


def test_panel_generation_creates_candidates_and_auto_selects_first(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_txt2img_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 2, "workflow_id": workflow["id"], "width": 1024, "height": 1024},
    )

    assert response.status_code == 200
    task = response.json()
    assert task["status"] == "succeeded"
    assert task["succeeded_count"] == 2
    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()
    assert len(candidates) == 2
    assert candidates[0]["image_path"].endswith(".svg")
    loaded = client.get(f"/projects/{project['id']}").json()
    assert loaded["pages"][0]["panels"][0]["selected_candidate_id"] == candidates[0]["id"]
    asset_response = client.get(f"/projects/{project['id']}/assets/{candidates[0]['image_path']}")
    assert asset_response.status_code == 200


def test_generation_appends_without_replacing_existing_selection(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_txt2img_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    url = f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks"

    client.post(url, json={"count": 1, "workflow_id": workflow["id"]})
    first_selected = client.get(f"/projects/{project['id']}").json()["pages"][0]["panels"][0]["selected_candidate_id"]
    client.post(url, json={"count": 1, "workflow_id": workflow["id"]})

    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()
    loaded = client.get(f"/projects/{project['id']}").json()
    assert len(candidates) == 2
    assert loaded["pages"][0]["panels"][0]["selected_candidate_id"] == first_selected


def test_candidate_selection_replaces_selected_candidate(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_txt2img_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 2, "workflow_id": workflow["id"]},
    )
    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()

    response = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/selected-candidate",
        json={"candidate_id": candidates[1]["id"]},
    )

    assert response.status_code == 200
    assert response.json()["pages"][0]["panels"][0]["selected_candidate_id"] == candidates[1]["id"]


def test_generation_requires_usable_workflow(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    page = project["pages"][0]
    panel = page["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1},
    )

    assert response.status_code == 400
    assert "workflow" in response.json()["detail"]


def test_generation_records_partial_failure(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    project["pages"][0]["panels"][0]["visual_brief"] = "partial-fail"
    project = client.put(f"/projects/{project['id']}", json=project).json()
    configure_comfyui(client)
    workflow = create_txt2img_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 3, "workflow_id": workflow["id"]},
    )

    assert response.status_code == 200
    task = response.json()
    assert task["status"] == "succeeded"
    assert task["succeeded_count"] == 2
    assert task["failed_count"] == 1
    assert task["error_message"]


def test_guided_generation_uses_reference_and_accepted_control_snapshots(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    reference_path = tmp_path / project["id"] / "references" / "character.png"
    control_path = tmp_path / project["id"] / "controls" / "layout.png"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (96, 96), "#f0b6c6").save(reference_path)
    Image.new("RGB", (96, 96), "#ffffff").save(control_path)
    reference_response = client.post(
        f"/projects/{project['id']}/reference-assets",
        json={
            "scope": "character",
            "character_id": project["characters"][0]["id"],
            "source": "uploaded",
            "image_path": str(reference_path.relative_to(tmp_path / project["id"])),
            "label": "角色参考",
        },
    )
    assert reference_response.status_code == 200
    reference = reference_response.json()
    control_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": panel["id"],
            "kind": "layout",
            "source": "uploaded",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
            "default_strength": 0.6,
        },
    )
    assert control_response.status_code == 200
    control = control_response.json()
    accepted_control = client.post(f"/projects/{project['id']}/control-assets/{control['id']}/accept").json()
    guidance_response = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "reference_asset_ids": [reference["id"]],
            "control_asset_ids": [accepted_control["id"]],
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
            "weights": {"ip_adapter": 0.72, "controlnet": 0.6, "denoise": 0.4},
            "control_enabled": True,
        },
    )
    assert guidance_response.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"], "width": 832, "height": 1216},
    )

    assert response.status_code == 200
    task = response.json()
    assert task["guidance_snapshot"]["reference_assets"][0]["id"] == reference["id"]
    assert task["guidance_snapshot"]["control_assets"][0]["id"] == accepted_control["id"]
    assert task["guidance_snapshot"]["weights"]["ip_adapter"] == 0.72
    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()
    assert candidates[0]["guidance_snapshot"]["workflow_template_id"] == workflow["id"]
    assert candidates[0]["guidance_snapshot"]["control_assets"][0]["status"] == "accepted"
    assert candidates[0]["prompt_snapshot"]["visual_brief"]


def test_generation_uses_panel_guidance_workflow_when_request_omits_workflow_id(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    guided_workflow = create_guided_workflow(client)
    create_txt2img_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    reference_path = tmp_path / project["id"] / "references" / "character.png"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (96, 96), "#f0b6c6").save(reference_path)
    reference_response = client.post(
        f"/projects/{project['id']}/reference-assets",
        json={
            "scope": "character",
            "character_id": project["characters"][0]["id"],
            "source": "uploaded",
            "image_path": str(reference_path.relative_to(tmp_path / project["id"])),
            "label": "角色参考",
        },
    )
    assert reference_response.status_code == 200
    guidance_response = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "reference_asset_ids": [reference_response.json()["id"]],
            "workflow_template_id": guided_workflow["id"],
            "generation_mode": "txt2img",
        },
    )
    assert guidance_response.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1},
    )

    assert response.status_code == 200
    task = response.json()
    assert task["workflow_id"] == guided_workflow["id"]
    assert task["guidance_snapshot"]["workflow_template_id"] == guided_workflow["id"]


def test_guided_generation_does_not_use_draft_or_disabled_control(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    control_path = tmp_path / project["id"] / "controls" / "draft.png"
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (96, 96), "#ffffff").save(control_path)
    draft_control_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": panel["id"],
            "kind": "layout",
            "source": "uploaded",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
        },
    )
    assert draft_control_response.status_code == 200
    draft_control = draft_control_response.json()

    draft_guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": [draft_control["id"]],
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
            "control_enabled": True,
        },
    )
    assert draft_guidance.status_code == 200
    draft_response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )
    assert draft_response.status_code == 400
    assert "先接受" in draft_response.json()["detail"]

    accepted_control = client.post(f"/projects/{project['id']}/control-assets/{draft_control['id']}/accept").json()
    disabled_guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": [accepted_control["id"]],
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
            "control_enabled": False,
        },
    )
    assert disabled_guidance.status_code == 200
    disabled_response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )
    assert disabled_response.status_code == 200
    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()
    assert candidates[-1]["guidance_snapshot"]["control_enabled"] is False
    assert candidates[-1]["guidance_snapshot"]["control_assets"] == []


def test_guided_generation_rejects_missing_reference_asset(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "reference_asset_ids": ["missing_reference"],
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
        },
    )
    assert guidance.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )

    assert response.status_code == 400
    assert "参考图不存在：missing_reference" in response.json()["detail"]


def test_guided_generation_rejects_missing_control_asset(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": ["missing_control"],
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
            "control_enabled": True,
        },
    )
    assert guidance.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )

    assert response.status_code == 400
    assert "控制图不存在：missing_control" in response.json()["detail"]


def test_guided_generation_rejects_multiple_reference_assets_for_mvp(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    reference_ids = []
    for index in range(2):
        reference_path = tmp_path / project["id"] / "references" / f"character_{index}.png"
        reference_path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (96, 96), "#f0b6c6").save(reference_path)
        reference_response = client.post(
            f"/projects/{project['id']}/reference-assets",
            json={
                "scope": "character",
                "character_id": project["characters"][0]["id"],
                "source": "uploaded",
                "image_path": str(reference_path.relative_to(tmp_path / project["id"])),
                "label": f"角色参考 {index}",
            },
        )
        assert reference_response.status_code == 200
        reference_ids.append(reference_response.json()["id"])
    guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "reference_asset_ids": reference_ids,
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
        },
    )
    assert guidance.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )

    assert response.status_code == 400
    assert "最多支持 1 张参考图" in response.json()["detail"]


def test_guided_generation_rejects_multiple_control_assets_for_mvp(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    control_ids = []
    for index in range(2):
        control_path = tmp_path / project["id"] / "controls" / f"layout_{index}.png"
        control_path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (96, 96), "#ffffff").save(control_path)
        control_response = client.post(
            f"/projects/{project['id']}/control-assets",
            json={
                "panel_id": panel["id"],
                "kind": "layout",
                "source": "uploaded",
                "image_path": str(control_path.relative_to(tmp_path / project["id"])),
            },
        )
        assert control_response.status_code == 200
        accepted_control = client.post(f"/projects/{project['id']}/control-assets/{control_response.json()['id']}/accept")
        assert accepted_control.status_code == 200
        control_ids.append(accepted_control.json()["id"])
    guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": control_ids,
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
            "control_enabled": True,
        },
    )
    assert guidance.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )

    assert response.status_code == 400
    assert "最多支持 1 张控制图" in response.json()["detail"]


def test_guided_generation_rejects_control_asset_from_another_panel(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    other_panel = project["pages"][1]["panels"][0]
    control_path = tmp_path / project["id"] / "controls" / "other_panel_layout.png"
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (96, 96), "#ffffff").save(control_path)
    control_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": other_panel["id"],
            "kind": "layout",
            "source": "uploaded",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
        },
    )
    assert control_response.status_code == 200
    accepted_control = client.post(f"/projects/{project['id']}/control-assets/{control_response.json()['id']}/accept").json()
    guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": [accepted_control["id"]],
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
            "control_enabled": True,
        },
    )
    assert guidance.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )

    assert response.status_code == 400
    assert "控制图不属于当前分镜格" in response.json()["detail"]


def test_guided_generation_rejects_control_kind_not_supported_by_workflow(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client, capabilities=["ip_adapter", "controlnet_canny"])
    page = project["pages"][0]
    panel = page["panels"][0]
    control_path = tmp_path / project["id"] / "controls" / "lineart.png"
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (96, 96), "#ffffff").save(control_path)
    control_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": panel["id"],
            "kind": "lineart",
            "source": "uploaded",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
        },
    )
    assert control_response.status_code == 200
    accepted_control = client.post(f"/projects/{project['id']}/control-assets/{control_response.json()['id']}/accept").json()
    guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": [accepted_control["id"]],
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
            "control_enabled": True,
        },
    )
    assert guidance.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )

    assert response.status_code == 400
    assert "不支持 lineart 控制图" in response.json()["detail"]


def test_guided_generation_rejects_mask_control_in_panel_generation(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_guided_workflow(client, capabilities=["ip_adapter", "mask"])
    page = project["pages"][0]
    panel = page["panels"][0]
    control_path = tmp_path / project["id"] / "controls" / "mask.png"
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (96, 96), "#ffffff").save(control_path)
    control_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": panel["id"],
            "kind": "mask",
            "source": "uploaded",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
        },
    )
    assert control_response.status_code == 200
    accepted_control = client.post(f"/projects/{project['id']}/control-assets/{control_response.json()['id']}/accept").json()
    guidance = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": [accepted_control["id"]],
            "workflow_template_id": workflow["id"],
            "generation_mode": "txt2img",
            "control_enabled": True,
        },
    )
    assert guidance.status_code == 200

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )

    assert response.status_code == 400
    assert "暂不支持 mask 控制图" in response.json()["detail"]


def test_guidance_extra_values_uploads_reference_and_control_for_real_comfyui(tmp_path, monkeypatch) -> None:
    project_id = "project_guidance_upload"
    reference_path = tmp_path / project_id / "references" / "character.png"
    control_path = tmp_path / project_id / "controls" / "layout.png"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 64), "#f0b6c6").save(reference_path)
    Image.new("RGB", (64, 64), "#ffffff").save(control_path)
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    uploaded_paths = []

    def fake_upload_image(base_url, image_path):
        uploaded_paths.append((base_url, image_path.name))
        return f"uploaded_{image_path.name}"

    monkeypatch.setattr("app.generation.upload_image", fake_upload_image)
    snapshot = GuidanceSnapshot(
        workflow_template_id="workflow_guided",
        reference_assets=[
            ReferenceAsset(
                project_id=project_id,
                scope="character",
                source="uploaded",
                image_path="references/character.png",
            )
        ],
        control_assets=[
            ControlAsset(
                project_id=project_id,
                panel_id="panel_1",
                kind="layout",
                source="uploaded",
                image_path="controls/layout.png",
                status="accepted",
            )
        ],
        weights={"ip_adapter": 0.72, "controlnet": 0.6, "denoise": 0.4},
    )

    values = guidance_extra_values(project_id, snapshot, ComfyUIConfig(base_url="http://127.0.0.1:8188"))

    assert values["reference_image"] == "uploaded_character.png"
    assert values["control_image"] == "uploaded_layout.png"
    assert values["ip_adapter_weight"] == 0.72
    assert values["controlnet_strength"] == 0.6
    assert uploaded_paths == [("http://127.0.0.1:8188", "character.png"), ("http://127.0.0.1:8188", "layout.png")]


def test_guidance_extra_values_wraps_upload_failures_for_real_comfyui(tmp_path, monkeypatch) -> None:
    project_id = "project_guidance_upload_failure"
    reference_path = tmp_path / project_id / "references" / "character.png"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 64), "#f0b6c6").save(reference_path)
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))

    def fail_upload_image(_base_url, _image_path):
        raise RuntimeError("upload boom")

    monkeypatch.setattr("app.generation.upload_image", fail_upload_image)
    snapshot = GuidanceSnapshot(
        workflow_template_id="workflow_guided",
        reference_assets=[
            ReferenceAsset(
                project_id=project_id,
                scope="character",
                source="uploaded",
                image_path="references/character.png",
            )
        ],
    )

    with pytest.raises(PanelGenerationError, match="引导图片上传失败：upload boom"):
        guidance_extra_values(project_id, snapshot, ComfyUIConfig(base_url="http://127.0.0.1:8188"))


def project_from_api(payload: dict):
    from app.schemas import Project

    return Project.model_validate(payload)


def project_model_panel(payload: dict):
    return project_from_api(payload).pages[0].panels[0]


def sample_project_payload() -> dict:
    return {
        "id": "project_sample",
        "title": "样例",
        "summary": "样例",
        "source_input_type": "idea",
        "source_text": "样例",
        "characters": [{"id": "char_1", "name": "林夏", "aliases": [], "role": "主角", "description": ""}],
        "pages": [
            {
                "id": f"page_{index}",
                "index": index,
                "summary": "样例",
                "panels": [
                    {
                        "id": f"panel_{index}",
                        "index": 1,
                        "beat": "样例",
                        "characters": ["char_1"],
                        "visual_brief": "中景，训练场，雨天",
                        "dialogue_draft": "",
                    }
                ],
            }
            for index in range(1, 16)
        ],
    }
