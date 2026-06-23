from fastapi.testclient import TestClient

from app.comfyui import inject_workflow
from app.main import app
from app.prompt_compiler import compile_panel_prompt
from app.schemas import WorkflowTemplate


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
