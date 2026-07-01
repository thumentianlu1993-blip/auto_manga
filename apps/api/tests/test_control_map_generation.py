from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.schemas import PanelCandidate, Project
from app.storage import get_project, panel_candidates_dir, save_panel_candidate, save_project


def make_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    return TestClient(app)


def create_project(client: TestClient) -> dict:
    assert client.put("/llm/config", json={"base_url": "mock://local", "model": "qwen3:8b"}).status_code == 200
    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "控制图生成测试", "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def attach_candidate(project_payload: dict, tmp_path) -> PanelCandidate:
    project = get_project(project_payload["id"]) or Project.model_validate(project_payload)
    page = project.pages[0]
    panel = page.panels[0]
    output_dir = panel_candidates_dir(project.id, panel.id)
    image_path = output_dir / "edge_source.png"
    image = Image.new("RGB", (128, 128), "#f7f7f7")
    image.putpixel((32, 32), (0, 0, 0))
    image.putpixel((96, 96), (0, 0, 0))
    image.save(image_path)
    candidate = PanelCandidate(
        project_id=project.id,
        page_id=page.id,
        panel_id=panel.id,
        image_path=str(image_path.relative_to(tmp_path / project.id)),
        seed=808,
        prompt_snapshot={
            "visual_brief": panel.visual_brief,
            "positive_prompt": "masterpiece",
            "negative_prompt": "lowres",
            "model_preset_id": "noobai-xl",
            "width": 128,
            "height": 128,
            "seed": 808,
        },
        workflow_id="workflow_edge_source",
        comfy_prompt_id="prompt_edge_source",
    )
    save_panel_candidate(candidate)
    panel.selected_candidate_id = candidate.id
    save_project(project)
    return candidate


def attach_svg_candidate(project_payload: dict, tmp_path) -> PanelCandidate:
    project = get_project(project_payload["id"]) or Project.model_validate(project_payload)
    page = project.pages[0]
    panel = page.panels[0]
    output_dir = panel_candidates_dir(project.id, panel.id)
    image_path = output_dir / "mock_source.svg"
    image_path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128"><rect width="128" height="128" fill="#ffffff"/></svg>',
        encoding="utf-8",
    )
    candidate = PanelCandidate(
        project_id=project.id,
        page_id=page.id,
        panel_id=panel.id,
        image_path=str(image_path.relative_to(tmp_path / project.id)),
        seed=909,
        prompt_snapshot={
            "visual_brief": panel.visual_brief,
            "positive_prompt": "masterpiece",
            "negative_prompt": "lowres",
            "model_preset_id": "noobai-xl",
            "width": 128,
            "height": 128,
            "seed": 909,
        },
        workflow_id="workflow_svg_source",
        comfy_prompt_id="prompt_svg_source",
    )
    save_panel_candidate(candidate)
    panel.selected_candidate_id = candidate.id
    save_project(project)
    return candidate


def test_generates_layout_control_draft_from_panel_description(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    panel = page["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/control-assets/generate",
        json={"kind": "layout", "width": 832, "height": 1216, "processor_settings": {"subject": "center"}},
    )

    assert response.status_code == 200
    control = response.json()
    assert control["kind"] == "layout"
    assert control["source"] == "auto_layout"
    assert control["status"] == "draft"
    assert control["panel_id"] == panel["id"]
    assert control["image_path"].endswith(".png")
    assert client.get(f"/projects/{project['id']}/assets/{control['image_path']}").status_code == 200


def test_generates_edge_control_draft_from_candidate(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    candidate = attach_candidate(project, tmp_path)

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/control-assets/generate",
        json={"kind": "lineart", "source_candidate_id": candidate.id, "processor_settings": {"threshold": 96}},
    )

    assert response.status_code == 200
    control = response.json()
    assert control["kind"] == "lineart"
    assert control["source"] == "candidate_extract"
    assert control["source_image_path"] == candidate.image_path
    assert control["status"] == "draft"
    assert client.get(f"/projects/{project['id']}/assets/{control['image_path']}").status_code == 200


def test_generates_edge_control_from_mock_svg_candidate(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    candidate = attach_svg_candidate(project, tmp_path)

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/control-assets/generate",
        json={"kind": "lineart", "source_candidate_id": candidate.id},
    )

    assert response.status_code == 200
    control = response.json()
    assert control["kind"] == "lineart"
    assert control["source_image_path"] == candidate.image_path
    assert client.get(f"/projects/{project['id']}/assets/{control['image_path']}").status_code == 200


def test_control_generation_rejects_unsupported_processor(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    panel = page["panels"][0]

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/control-assets/generate",
        json={"kind": "openpose", "width": 832, "height": 1216},
    )

    assert response.status_code == 400
    assert "暂未支持" in response.json()["detail"]
