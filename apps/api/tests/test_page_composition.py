from fastapi.testclient import TestClient

from app.composition import default_template_id
from app.main import app


def make_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    return TestClient(app)


def create_project(client: TestClient) -> dict:
    assert client.put("/llm/config", json={"base_url": "mock://local", "model": "qwen3:8b"}).status_code == 200
    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "页面合成测试", "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def test_default_template_mapping() -> None:
    assert default_template_id(1) == "single"
    assert default_template_id(2) == "two-vertical"
    assert default_template_id(3) == "three-top-wide"
    assert default_template_id(4) == "four-grid"
    assert default_template_id(5) == "five-mixed"
    assert default_template_id(6) == "six-grid"
    assert default_template_id(9) == "six-grid"


def test_reads_default_composition_state(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition")

    assert response.status_code == 200
    state = response.json()
    assert state["project_id"] == project["id"]
    assert state["page_id"] == page["id"]
    assert state["template_id"] == "two-vertical"
    assert state["page_width"] == 1200
    assert state["page_height"] == 1800
    assert [slot["panel_id"] for slot in state["slots"]] == [panel["id"] for panel in page["panels"]]


def test_saves_and_reads_composition_state(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    state = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition").json()
    state["template_id"] = "four-grid"
    state["slots"] = [
        {**state["slots"][0], "slot_id": "slot_1", "order": 1, "x": 0.515, "y": 0.03, "width": 0.455, "height": 0.455},
        {**state["slots"][1], "slot_id": "slot_2", "order": 2, "x": 0.03, "y": 0.03, "width": 0.455, "height": 0.455},
        {"slot_id": "slot_3", "panel_id": None, "x": 0.515, "y": 0.515, "width": 0.455, "height": 0.455, "crop_mode": "contain", "order": 3},
        {"slot_id": "slot_4", "panel_id": None, "x": 0.03, "y": 0.515, "width": 0.455, "height": 0.455, "crop_mode": "cover", "order": 4},
    ]
    state["text_objects"] = [
        {
            "kind": "dialogue",
            "text": "我们开始吧。",
            "writing_mode": "vertical",
            "x": 0.72,
            "y": 0.1,
            "width": 0.14,
            "height": 0.24,
            "font_size": 32,
            "z_index": 20,
            "style_preset": "dialogue",
        }
    ]

    save_response = client.put(f"/projects/{project['id']}/pages/{page['id']}/composition", json=state)
    read_response = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition")

    assert save_response.status_code == 200
    assert read_response.status_code == 200
    loaded = read_response.json()
    assert loaded["template_id"] == "four-grid"
    assert loaded["slots"][2]["crop_mode"] == "contain"
    assert loaded["text_objects"][0]["text"] == "我们开始吧。"
    assert loaded["text_objects"][0]["writing_mode"] == "vertical"


def test_rejects_invalid_panel_reference(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    state = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition").json()
    state["slots"][0]["panel_id"] = "panel_missing"

    response = client.put(f"/projects/{project['id']}/pages/{page['id']}/composition", json=state)

    assert response.status_code == 400
    assert "不存在的分镜格" in response.json()["detail"]


def test_rejects_out_of_bounds_text_object(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    state = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition").json()
    state["text_objects"] = [
        {
            "kind": "dialogue",
            "text": "越界",
            "writing_mode": "horizontal",
            "x": 0.9,
            "y": 0.1,
            "width": 0.3,
            "height": 0.1,
            "font_size": 32,
            "z_index": 20,
            "style_preset": "dialogue",
        }
    ]

    response = client.put(f"/projects/{project['id']}/pages/{page['id']}/composition", json=state)

    assert response.status_code == 422
    assert "页面范围" in response.text
