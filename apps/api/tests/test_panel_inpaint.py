import base64
import json
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.main import app
from app.schemas import PanelCandidate
from app.storage import connect, initialize_database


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
        json={"input_type": "idea", "source_text": "inpaint 测试", "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def create_workflow(client: TestClient, kind: str) -> dict:
    fields = ["positive_prompt", "negative_prompt", "seed", "width", "height"]
    if kind == "inpaint":
        fields += ["input_image", "mask_image"]
    response = client.post(
        "/workflows",
        json={
            "name": f"{kind} 测试",
            "kind": kind,
            "workflow_json": {"1": {"inputs": {}}},
            "mappings": [{"field": field, "node_id": "1", "input_name": field} for field in fields],
        },
    )
    assert response.status_code == 200
    assert response.json()["is_usable"] is True
    return response.json()


def generate_selected_candidate(client: TestClient, project: dict) -> tuple[dict, dict, dict]:
    configure_comfyui(client)
    workflow = create_workflow(client, "txt2img")
    page = project["pages"][0]
    panel = page["panels"][0]
    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"]},
    )
    assert response.status_code == 200
    project = client.get(f"/projects/{project['id']}").json()
    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()
    return project, page, candidates[0]


def test_inpaint_requires_selected_candidate(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_workflow(client, "inpaint")
    page = project["pages"][0]
    panel = page["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/inpaint-tasks",
        json={"workflow_id": workflow["id"], "mask_data_url": mask_data_url(), "inpaint_instruction": "修改表情"},
    )

    assert response.status_code == 400
    assert "选择候选图" in response.json()["detail"]


def test_inpaint_rejects_missing_or_blank_mask(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    project, page, _candidate = generate_selected_candidate(client, project)
    workflow = create_workflow(client, "inpaint")
    panel = project["pages"][0]["panels"][0]

    missing_response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/inpaint-tasks",
        json={"workflow_id": workflow["id"], "inpaint_instruction": "修改表情"},
    )
    blank_response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/inpaint-tasks",
        json={"workflow_id": workflow["id"], "mask_data_url": mask_data_url(blank=True), "inpaint_instruction": "修改表情"},
    )

    assert missing_response.status_code == 422
    assert blank_response.status_code == 400
    assert "遮罩为空" in blank_response.json()["detail"]


def test_inpaint_requires_usable_inpaint_workflow(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    project, page, _candidate = generate_selected_candidate(client, project)
    panel = project["pages"][0]["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/inpaint-tasks",
        json={"mask_data_url": mask_data_url(), "inpaint_instruction": "修改表情"},
    )

    assert response.status_code == 400
    assert "inpaint workflow" in response.json()["detail"]


def test_inpaint_creates_child_candidate_and_selects_it(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    project, page, parent_candidate = generate_selected_candidate(client, project)
    workflow = create_workflow(client, "inpaint")
    panel = project["pages"][0]["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/inpaint-tasks",
        json={
            "workflow_id": workflow["id"],
            "mask_data_url": mask_data_url(),
            "inpaint_instruction": "把表情改得更坚定",
            "brush_size": 32,
            "source_width": 1024,
            "source_height": 1024,
        },
    )

    assert response.status_code == 200
    task = response.json()
    assert task["status"] == "succeeded"
    assert task["succeeded_count"] == 1
    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()
    child = candidates[-1]
    loaded = client.get(f"/projects/{project['id']}").json()
    assert child["generation_type"] == "inpaint"
    assert child["parent_candidate_id"] == parent_candidate["id"]
    assert child["mask_path"].endswith(".png")
    assert child["mask_metadata"]["brush_size"] == 32
    assert child["inpaint_instruction"] == "把表情改得更坚定"
    assert loaded["pages"][0]["panels"][0]["selected_candidate_id"] == child["id"]
    assert client.get(f"/projects/{project['id']}/assets/{child['mask_path']}").status_code == 200


def test_inpaint_rejects_source_path_outside_project(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    project, page, parent_candidate = generate_selected_candidate(client, project)
    workflow = create_workflow(client, "inpaint")
    panel = project["pages"][0]["panels"][0]
    tampered_candidate = PanelCandidate.model_validate(parent_candidate).model_copy(update={"image_path": "../outside.png"})
    initialize_database()
    with connect() as connection:
        connection.execute(
            "UPDATE panel_candidates SET payload = ? WHERE id = ?",
            (json.dumps(tampered_candidate.model_dump()), tampered_candidate.id),
        )

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/inpaint-tasks",
        json={"workflow_id": workflow["id"], "mask_data_url": mask_data_url(), "inpaint_instruction": "修改表情"},
    )

    assert response.status_code == 400
    assert "路径非法" in response.json()["detail"]


def test_inpaint_failure_keeps_existing_selection(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    project, page, parent_candidate = generate_selected_candidate(client, project)
    workflow = create_workflow(client, "inpaint")
    panel = project["pages"][0]["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/inpaint-tasks",
        json={"workflow_id": workflow["id"], "mask_data_url": mask_data_url(), "inpaint_instruction": "fail"},
    )

    assert response.status_code == 200
    task = response.json()
    assert task["status"] == "failed"
    loaded = client.get(f"/projects/{project['id']}").json()
    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()
    assert loaded["pages"][0]["panels"][0]["selected_candidate_id"] == parent_candidate["id"]
    assert len(candidates) == 1


def mask_data_url(blank: bool = False) -> str:
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    if not blank:
        draw = ImageDraw.Draw(image)
        draw.rectangle((16, 16, 48, 48), fill=(0, 0, 0, 255))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
