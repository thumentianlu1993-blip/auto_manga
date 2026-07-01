import json
import sqlite3
import zipfile
from io import BytesIO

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
        json={"input_type": "idea", "source_text": "页面导出测试", "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def attach_png_candidate(project_payload: dict, page_index: int = 0, panel_index: int = 0, size: tuple[int, int] = (320, 180)) -> PanelCandidate:
    project = get_project(project_payload["id"]) or Project.model_validate(project_payload)
    page = project.pages[page_index]
    panel = page.panels[panel_index]
    output_dir = panel_candidates_dir(project.id, panel.id)
    image_path = output_dir / f"{panel.id}.png"
    image = Image.new("RGB", size, "#6fb1c9")
    image.save(image_path)
    candidate = PanelCandidate(
        project_id=project.id,
        page_id=page.id,
        panel_id=panel.id,
        image_path=str(image_path.relative_to(output_dir.parents[2])),
        seed=1000 + page.index + panel.index,
        prompt_snapshot={
            "visual_brief": panel.visual_brief,
            "positive_prompt": "masterpiece",
            "negative_prompt": "lowres",
            "model_preset_id": "noobai-xl",
            "width": size[0],
            "height": size[1],
            "seed": 1000 + page.index + panel.index,
        },
        workflow_id="workflow_export",
        comfy_prompt_id="prompt_export",
    )
    save_panel_candidate(candidate)
    panel.selected_candidate_id = candidate.id
    save_project(project)
    return candidate


def attach_svg_candidate(project_payload: dict, page_index: int = 0, panel_index: int = 0, size: tuple[int, int] = (320, 180)) -> PanelCandidate:
    project = get_project(project_payload["id"]) or Project.model_validate(project_payload)
    page = project.pages[page_index]
    panel = page.panels[panel_index]
    output_dir = panel_candidates_dir(project.id, panel.id)
    image_path = output_dir / f"{panel.id}.svg"
    image_path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size[0]}" height="{size[1]}"><rect width="100%" height="100%" fill="#f2f5f0"/></svg>',
        encoding="utf-8",
    )
    candidate = PanelCandidate(
        project_id=project.id,
        page_id=page.id,
        panel_id=panel.id,
        image_path=str(image_path.relative_to(output_dir.parents[2])),
        seed=2000 + page.index + panel.index,
        prompt_snapshot={
            "visual_brief": panel.visual_brief,
            "positive_prompt": "masterpiece",
            "negative_prompt": "lowres",
            "model_preset_id": "noobai-xl",
            "width": size[0],
            "height": size[1],
            "seed": 2000 + page.index + panel.index,
        },
        workflow_id="workflow_export_svg",
        comfy_prompt_id="prompt_export_svg",
    )
    save_panel_candidate(candidate)
    panel.selected_candidate_id = candidate.id
    save_project(project)
    return candidate


def attach_all_page_candidates(project_payload: dict) -> Project:
    project = Project.model_validate(project_payload)
    for page in project.pages:
        for panel in page.panels:
            output_dir = panel_candidates_dir(project.id, panel.id)
            image_path = output_dir / f"{panel.id}.png"
            image = Image.new("RGB", (128 + panel.index * 16, 96), "#9bc6a5")
            image.save(image_path)
            candidate = PanelCandidate(
                project_id=project.id,
                page_id=page.id,
                panel_id=panel.id,
                image_path=str(image_path.relative_to(output_dir.parents[2])),
                seed=page.index * 100 + panel.index,
                prompt_snapshot={
                    "visual_brief": panel.visual_brief,
                    "positive_prompt": "masterpiece",
                    "negative_prompt": "lowres",
                    "model_preset_id": "noobai-xl",
                    "width": 128 + panel.index * 16,
                    "height": 96,
                    "seed": page.index * 100 + panel.index,
                },
                workflow_id="workflow_export",
                comfy_prompt_id="prompt_export",
            )
            save_panel_candidate(candidate)
            panel.selected_candidate_id = candidate.id
    return save_project(project)


def test_exports_single_page_png_with_text_and_headers(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    attach_png_candidate(project, panel_index=0, size=(320, 180))
    attach_png_candidate(project, panel_index=1, size=(160, 320))
    project = client.get(f"/projects/{project['id']}").json()
    page = project["pages"][0]
    state = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition").json()
    state["slots"][0]["crop_mode"] = "cover"
    state["slots"][1]["crop_mode"] = "contain"
    state["text_objects"] = [
        {
            "kind": "dialogue",
            "text": "开始",
            "writing_mode": "vertical",
            "x": 0.7,
            "y": 0.08,
            "width": 0.16,
            "height": 0.25,
            "font_size": 32,
            "z_index": 20,
            "style_preset": "dialogue",
        },
        {
            "kind": "narration",
            "text": "雨天训练",
            "writing_mode": "horizontal",
            "x": 0.08,
            "y": 0.06,
            "width": 0.25,
            "height": 0.08,
            "font_size": 24,
            "z_index": 21,
            "style_preset": "narration",
        },
    ]
    assert client.put(f"/projects/{project['id']}/pages/{page['id']}/composition", json=state).status_code == 200

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/export.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert "page-001.png" in response.headers["content-disposition"]
    exported = Image.open(BytesIO(response.content))
    assert exported.size == (1200, 1800)


def test_exports_default_composition_when_not_saved(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    attach_png_candidate(project, panel_index=0)
    attach_png_candidate(project, panel_index=1)
    project = client.get(f"/projects/{project['id']}").json()
    page = project["pages"][0]

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/export.png")

    assert response.status_code == 200
    assert Image.open(BytesIO(response.content)).size == (1200, 1800)


def test_export_handles_mock_svg_candidates(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    attach_svg_candidate(project, panel_index=0)
    attach_svg_candidate(project, panel_index=1)
    project = client.get(f"/projects/{project['id']}").json()
    page = project["pages"][0]

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/export.png")

    assert response.status_code == 200
    assert Image.open(BytesIO(response.content)).size == (1200, 1800)


def test_export_defaults_to_without_text_layer(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    attach_png_candidate(project, panel_index=0, size=(320, 180))
    attach_png_candidate(project, panel_index=1, size=(160, 320))
    project = client.get(f"/projects/{project['id']}").json()
    page = project["pages"][0]
    state = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition").json()
    state["text_objects"] = [
        {
            "kind": "dialogue",
            "text": "默认不嵌字",
            "writing_mode": "vertical",
            "x": 0.45,
            "y": 0.10,
            "width": 0.12,
            "height": 0.14,
            "font_size": 32,
            "z_index": 20,
            "style_preset": "dialogue",
        }
    ]
    assert client.put(f"/projects/{project['id']}/pages/{page['id']}/composition", json=state).status_code == 200

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/export.png")

    assert response.status_code == 200
    exported = Image.open(BytesIO(response.content)).convert("RGB")
    assert exported.getpixel((612, 306)) == (111, 177, 201)


def test_export_draws_text_layer_when_explicitly_enabled(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    attach_png_candidate(project, panel_index=0, size=(320, 180))
    attach_png_candidate(project, panel_index=1, size=(160, 320))
    project = client.get(f"/projects/{project['id']}").json()
    page = project["pages"][0]
    state = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition").json()
    state["text_objects"] = [
        {
            "kind": "dialogue",
            "text": "显式嵌字",
            "writing_mode": "vertical",
            "x": 0.45,
            "y": 0.10,
            "width": 0.12,
            "height": 0.14,
            "font_size": 32,
            "z_index": 20,
            "style_preset": "dialogue",
        }
    ]
    assert client.put(f"/projects/{project['id']}/pages/{page['id']}/composition", json=state).status_code == 200

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/export.png?include_text=true")

    assert response.status_code == 200
    exported = Image.open(BytesIO(response.content)).convert("RGB")
    assert exported.getpixel((612, 306)) == (255, 255, 255)


def test_export_rejects_missing_selected_candidate(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/export.png")

    assert response.status_code == 400
    assert "没有选中候选图" in response.json()["detail"]


def test_export_rejects_missing_image_file(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    candidate = attach_png_candidate(project, panel_index=0)
    attach_png_candidate(project, panel_index=1)
    project = client.get(f"/projects/{project['id']}").json()
    page = project["pages"][0]
    (tmp_path / project["id"] / candidate.image_path).unlink()

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/export.png")

    assert response.status_code == 400
    assert candidate.image_path in response.json()["detail"]


def test_export_rejects_image_path_outside_project(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    candidate = attach_png_candidate(project, panel_index=0)
    attach_png_candidate(project, panel_index=1)
    tampered = candidate.model_copy(update={"image_path": "../outside.png"})
    with sqlite3.connect(tmp_path / "uma_manga.db") as connection:
        connection.execute(
            "UPDATE panel_candidates SET payload = ? WHERE id = ?",
            (json.dumps(tampered.model_dump()), tampered.id),
        )
    project = client.get(f"/projects/{project['id']}").json()
    page = project["pages"][0]

    response = client.get(f"/projects/{project['id']}/pages/{page['id']}/export.png")

    assert response.status_code == 400
    assert "不在当前项目目录" in response.json()["detail"]


def test_exports_project_pages_zip_in_page_order(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    attach_all_page_candidates(project)

    response = client.get(f"/projects/{project['id']}/exports/pages.zip")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert "pages.zip" in response.headers["content-disposition"]
    with zipfile.ZipFile(BytesIO(response.content)) as archive:
        names = archive.namelist()
        assert names[:3] == ["page-001.png", "page-002.png", "page-003.png"]
        assert names[-1] == "page-015.png"
        assert len(names) == 15


def test_zip_export_rejects_missing_assets_without_partial_zip(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    attach_png_candidate(project, page_index=0, panel_index=0)
    attach_png_candidate(project, page_index=0, panel_index=1)

    response = client.get(f"/projects/{project['id']}/exports/pages.zip")

    assert response.status_code == 400
    assert "没有选中候选图" in response.json()["detail"]
    assert not (tmp_path / project["id"] / "exports" / "pages.zip").exists()
