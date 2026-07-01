from fastapi.testclient import TestClient

from app.main import app


def make_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    return TestClient(app)


def configure_model(client: TestClient) -> None:
    response = client.put("/llm/config", json={"base_url": "mock://local", "model": "qwen3:8b", "api_key": ""})
    assert response.status_code == 200


def create_project(client: TestClient) -> dict:
    configure_model(client)
    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "角色 LoRA 绑定测试", "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def test_comfyui_config_can_be_checked_successfully(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)

    saved = client.put("/comfyui/config", json={"base_url": "mock://comfyui"}).json()
    checked = client.post("/comfyui/check").json()

    assert saved["base_url"] == "mock://comfyui"
    assert checked["reachable"] is True
    assert checked["last_checked_at"]
    assert "mock comfyui" in checked["device_summary"]


def test_comfyui_check_records_reference_and_control_node_capabilities(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    client.put("/comfyui/config", json={"base_url": "mock://comfyui"})

    response = client.post("/comfyui/check")

    assert response.status_code == 200
    checked = response.json()
    assert checked["node_capabilities"]["load_image"] is True
    assert checked["node_capabilities"]["ip_adapter"] is True
    assert checked["node_capabilities"]["controlnet"] is True
    assert "IPAdapter" in checked["node_capabilities"]["available_node_types"]


def test_comfyui_check_failure_is_persisted(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    client.put("/comfyui/config", json={"base_url": "mock://offline"})

    response = client.post("/comfyui/check")

    assert response.status_code == 200
    payload = response.json()
    assert payload["reachable"] is False
    assert payload["error_message"]


def test_default_noobai_xl_preset_is_available(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)

    response = client.get("/model-presets/noobai-xl")

    assert response.status_code == 200
    preset = response.json()
    assert preset["prompt_style"] == "tags"
    assert "Euler" in preset["sampler_candidates"]
    assert preset["steps_range"] == [28, 40]


def test_lora_asset_tracks_missing_status_and_duplicate_path(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    missing_path = str(tmp_path / "missing.safetensors")

    response = client.post(
        "/lora-assets",
        json={
            "display_name": "林夏 LoRA",
            "file_path": missing_path,
            "scope": "character",
            "trigger_words": ["linxia"],
            "weight_model": 0.75,
            "weight_clip": 0.65,
        },
    )
    duplicate = client.post(
        "/lora-assets",
        json={"display_name": "重复", "file_path": missing_path, "scope": "character"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "missing"
    assert duplicate.status_code == 409


def test_lora_asset_marks_existing_file_ready(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    lora_file = tmp_path / "style.safetensors"
    lora_file.write_text("placeholder")

    response = client.post(
        "/lora-assets",
        json={"display_name": "画风 LoRA", "file_path": str(lora_file), "scope": "style"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_project_bindings_keep_character_and_style_loras_separate(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    character_lora = client.post(
        "/lora-assets",
        json={"display_name": "角色 LoRA", "file_path": str(tmp_path / "char.safetensors"), "scope": "character"},
    ).json()
    style_lora = client.post(
        "/lora-assets",
        json={"display_name": "画风 LoRA", "file_path": str(tmp_path / "style.safetensors"), "scope": "style"},
    ).json()

    response = client.put(
        f"/projects/{project['id']}/asset-bindings",
        json={
            "model_preset_id": "noobai-xl",
            "character_loras": [
                {
                    "character_id": project["characters"][0]["id"],
                    "lora": {"asset_id": character_lora["id"], "trigger_words": ["char"], "weight_model": 0.8},
                }
            ],
            "style_loras": [{"asset_id": style_lora["id"], "trigger_words": ["style"], "weight_model": 0.6}],
        },
    )

    assert response.status_code == 200
    bindings = response.json()["asset_bindings"]
    assert bindings["character_loras"][0]["lora"]["asset_id"] == character_lora["id"]
    assert bindings["style_loras"][0]["asset_id"] == style_lora["id"]


def test_project_bindings_reject_wrong_lora_scope(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    style_lora = client.post(
        "/lora-assets",
        json={"display_name": "画风 LoRA", "file_path": str(tmp_path / "style.safetensors"), "scope": "style"},
    ).json()

    response = client.put(
        f"/projects/{project['id']}/asset-bindings",
        json={
            "character_loras": [
                {
                    "character_id": project["characters"][0]["id"],
                    "lora": {"asset_id": style_lora["id"], "trigger_words": ["style"]},
                }
            ],
            "style_loras": [],
        },
    )

    assert response.status_code == 400


def test_workflow_mapping_validation_reports_missing_fields(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)

    response = client.post(
        "/workflows",
        json={
            "name": "不完整 txt2img",
            "kind": "txt2img",
            "workflow_json": {"1": {"inputs": {}}},
            "mappings": [{"field": "positive_prompt", "node_id": "1", "input_name": "text"}],
        },
    )

    assert response.status_code == 200
    workflow = response.json()
    assert workflow["is_usable"] is False
    assert workflow["missing_fields"] == ["negative_prompt", "seed", "width", "height"]


def test_inpaint_workflow_is_usable_when_required_mappings_exist(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    fields = ["positive_prompt", "negative_prompt", "seed", "width", "height", "input_image", "mask_image"]

    response = client.post(
        "/workflows",
        json={
            "name": "完整 inpaint",
            "kind": "inpaint",
            "workflow_json": {"1": {"inputs": {}}},
            "mappings": [{"field": field, "node_id": "1", "input_name": field} for field in fields],
        },
    )

    assert response.status_code == 200
    assert response.json()["is_usable"] is True
    assert response.json()["missing_fields"] == []


def test_img2img_workflow_reports_missing_image_and_denoise_mappings(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    fields = ["positive_prompt", "negative_prompt", "seed", "width", "height"]

    response = client.post(
        "/workflows",
        json={
            "name": "缺少 img2img 映射",
            "kind": "img2img",
            "workflow_json": {"1": {"inputs": {}}},
            "mappings": [{"field": field, "node_id": "1", "input_name": field} for field in fields],
        },
    )

    assert response.status_code == 200
    workflow = response.json()
    assert workflow["is_usable"] is False
    assert "input_image" in workflow["missing_fields"]
    assert "denoise" in workflow["missing_fields"]


def test_reference_control_workflow_reports_missing_capability_mappings(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    fields = ["positive_prompt", "negative_prompt", "seed", "width", "height"]

    response = client.post(
        "/workflows",
        json={
            "name": "缺少引导映射",
            "kind": "txt2img",
            "workflow_json": {"1": {"inputs": {}}},
            "capabilities": ["ip_adapter", "controlnet_canny"],
            "mappings": [{"field": field, "node_id": "1", "input_name": field} for field in fields],
        },
    )

    assert response.status_code == 200
    workflow = response.json()
    assert workflow["is_usable"] is False
    assert "reference_image" in workflow["missing_fields"]
    assert "control_image" in workflow["missing_fields"]
    assert "controlnet_strength" in workflow["missing_fields"]


def test_mask_workflow_reports_missing_mask_mapping(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    fields = ["positive_prompt", "negative_prompt", "seed", "width", "height"]

    response = client.post(
        "/workflows",
        json={
            "name": "缺少 mask 映射",
            "kind": "txt2img",
            "workflow_json": {"1": {"inputs": {}}},
            "capabilities": ["mask"],
            "mappings": [{"field": field, "node_id": "1", "input_name": field} for field in fields],
        },
    )

    assert response.status_code == 200
    workflow = response.json()
    assert workflow["is_usable"] is False
    assert "mask_image" in workflow["missing_fields"]


def test_workflow_reports_missing_local_node_capabilities(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    fields = ["positive_prompt", "negative_prompt", "seed", "width", "height"]
    guidance_fields = ["reference_image", "ip_adapter_weight", "control_image", "controlnet_strength"]

    response = client.post(
        "/workflows",
        json={
            "name": "节点缺失 workflow",
            "kind": "txt2img",
            "workflow_json": {"1": {"inputs": {}}},
            "capabilities": ["ip_adapter", "controlnet_canny"],
            "mappings": [
                {"field": field, "node_id": "1", "input_name": field}
                for field in [*fields, *guidance_fields]
            ],
        },
    )

    assert response.status_code == 200
    workflow = response.json()
    assert workflow["is_usable"] is False
    assert "ComfyUI 节点能力未检查" in workflow["missing_fields"]


def test_workflow_accepts_reference_control_mappings_after_node_check(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    client.put("/comfyui/config", json={"base_url": "mock://comfyui"})
    client.post("/comfyui/check")
    fields = ["positive_prompt", "negative_prompt", "seed", "width", "height"]
    guidance_fields = ["reference_image", "ip_adapter_weight", "control_image", "control_type", "controlnet_strength", "denoise"]

    response = client.post(
        "/workflows",
        json={
            "name": "参考控制 workflow",
            "kind": "txt2img",
            "workflow_json": {"1": {"inputs": {}}},
            "capabilities": ["ip_adapter", "controlnet_canny"],
            "mappings": [
                {"field": field, "node_id": "1", "input_name": field}
                for field in [*fields, *guidance_fields]
            ],
        },
    )

    assert response.status_code == 200
    workflow = response.json()
    assert workflow["is_usable"] is True
    assert workflow["capabilities"] == ["ip_adapter", "controlnet_canny"]
    assert workflow["missing_fields"] == []
