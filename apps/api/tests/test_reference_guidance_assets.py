from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.schemas import PanelCandidate, Project
from app.storage import get_project, panel_candidates_dir, save_panel_candidate, save_project


def make_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    return TestClient(app)


def configure_model(client: TestClient) -> None:
    assert client.put("/llm/config", json={"base_url": "mock://local", "model": "qwen3:8b"}).status_code == 200


def create_project(client: TestClient) -> dict:
    configure_model(client)
    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "参考引导测试", "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def create_candidate(project_payload: dict, tmp_path) -> PanelCandidate:
    project = get_project(project_payload["id"]) or Project.model_validate(project_payload)
    page = project.pages[0]
    panel = page.panels[0]
    output_dir = panel_candidates_dir(project.id, panel.id)
    image_path = output_dir / "reference_source.png"
    Image.new("RGB", (96, 96), "#d8a0c5").save(image_path)
    candidate = PanelCandidate(
        project_id=project.id,
        page_id=page.id,
        panel_id=panel.id,
        image_path=str(image_path.relative_to(tmp_path / project.id)),
        seed=42,
        prompt_snapshot={
            "visual_brief": panel.visual_brief,
            "positive_prompt": "masterpiece",
            "negative_prompt": "lowres",
            "model_preset_id": "noobai-xl",
            "width": 96,
            "height": 96,
            "seed": 42,
        },
        workflow_id="workflow_reference_source",
        comfy_prompt_id="prompt_reference_source",
    )
    save_panel_candidate(candidate)
    panel.selected_candidate_id = candidate.id
    save_project(project)
    return candidate


def test_reference_asset_upload_lock_and_candidate_source(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    character = project["characters"][0]
    reference_path = tmp_path / project["id"] / "references" / "char_front.png"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 64), "#f1d4c8").save(reference_path)

    created_response = client.post(
        f"/projects/{project['id']}/reference-assets",
        json={
            "scope": "character",
            "character_id": character["id"],
            "source": "uploaded",
            "image_path": str(reference_path.relative_to(tmp_path / project["id"])),
            "label": "角色正面参考",
            "tags": ["front", "canonical"],
            "notes": "用户确认的人设参考图",
        },
    )

    assert created_response.status_code == 200
    created = created_response.json()
    assert created["scope"] == "character"
    assert created["character_id"] == character["id"]
    assert created["thumbnail_path"]
    assert created["locked"] is False

    locked_response = client.put(
        f"/projects/{project['id']}/reference-assets/{created['id']}",
        json={"locked": True, "label": "锁定角色参考"},
    )
    assert locked_response.status_code == 200
    assert locked_response.json()["locked"] is True

    candidate = create_candidate(project, tmp_path)
    from_candidate_response = client.post(
        f"/projects/{project['id']}/reference-assets/from-candidate",
        json={"candidate_id": candidate.id, "scope": "scene", "scene_key": "doorway", "label": "门口场景母版"},
    )
    assert from_candidate_response.status_code == 200
    assert from_candidate_response.json()["source"] == "candidate"

    list_response = client.get(f"/projects/{project['id']}/reference-assets")
    assert list_response.status_code == 200
    assert {item["id"] for item in list_response.json()} == {created["id"], from_candidate_response.json()["id"]}


def test_reference_asset_rejects_path_outside_project(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)

    response = client.post(
        f"/projects/{project['id']}/reference-assets",
        json={"scope": "style", "source": "uploaded", "image_path": "../outside.png", "label": "非法路径"},
    )

    assert response.status_code == 400
    assert "路径" in response.json()["detail"]


def test_reference_asset_thumbnails_do_not_collide_for_same_filename(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    character_path = tmp_path / project["id"] / "references" / "character" / "front.png"
    style_path = tmp_path / project["id"] / "references" / "style" / "front.png"
    character_path.parent.mkdir(parents=True, exist_ok=True)
    style_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 64), "#f1d4c8").save(character_path)
    Image.new("RGB", (64, 64), "#4455aa").save(style_path)

    character_response = client.post(
        f"/projects/{project['id']}/reference-assets",
        json={
            "scope": "character",
            "source": "uploaded",
            "image_path": str(character_path.relative_to(tmp_path / project["id"])),
            "label": "角色正面",
        },
    )
    style_response = client.post(
        f"/projects/{project['id']}/reference-assets",
        json={
            "scope": "style",
            "source": "uploaded",
            "image_path": str(style_path.relative_to(tmp_path / project["id"])),
            "label": "画风正面",
        },
    )

    assert character_response.status_code == 200
    assert style_response.status_code == 200
    character_thumbnail = character_response.json()["thumbnail_path"]
    style_thumbnail = style_response.json()["thumbnail_path"]
    assert character_thumbnail != style_thumbnail
    assert (tmp_path / project["id"] / character_thumbnail).is_file()
    assert (tmp_path / project["id"] / style_thumbnail).is_file()


def test_control_asset_lifecycle_accept_replace_and_reject_missing_source(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    panel = project["pages"][0]["panels"][0]
    control_path = tmp_path / project["id"] / "controls" / "panel_layout.png"
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (128, 128), "#ffffff").save(control_path)

    created_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": panel["id"],
            "kind": "layout",
            "source": "uploaded",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
            "default_strength": 0.65,
        },
    )
    assert created_response.status_code == 200
    created = created_response.json()
    assert created["status"] == "draft"
    assert created["kind"] == "layout"

    accepted_response = client.post(f"/projects/{project['id']}/control-assets/{created['id']}/accept")
    assert accepted_response.status_code == 200
    assert accepted_response.json()["status"] == "accepted"

    replacement_path = tmp_path / project["id"] / "controls" / "panel_layout_v2.png"
    Image.new("RGB", (128, 128), "#eeeeee").save(replacement_path)
    replace_response = client.post(
        f"/projects/{project['id']}/control-assets/{created['id']}/replace",
        json={"image_path": str(replacement_path.relative_to(tmp_path / project["id"])), "source": "manual_edit"},
    )
    assert replace_response.status_code == 200
    assert replace_response.json()["id"] != created["id"]
    assert replace_response.json()["image_path"].endswith("panel_layout_v2.png")

    missing_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={"panel_id": panel["id"], "kind": "layout", "source": "uploaded", "image_path": "controls/missing.png"},
    )
    assert missing_response.status_code == 400
    assert "不存在" in missing_response.json()["detail"]


def test_control_asset_rejects_unknown_panel(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    control_path = tmp_path / project["id"] / "controls" / "panel_layout.png"
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (128, 128), "#ffffff").save(control_path)

    response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": "missing_panel",
            "kind": "layout",
            "source": "uploaded",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "分镜格不存在。"


def test_control_asset_replace_resets_source_metadata(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    panel = project["pages"][0]["panels"][0]
    source_path = tmp_path / project["id"] / "panels" / panel["id"] / "candidates" / "source.png"
    control_path = tmp_path / project["id"] / "controls" / "lineart.png"
    replacement_path = tmp_path / project["id"] / "controls" / "lineart_manual.png"
    source_path.parent.mkdir(parents=True, exist_ok=True)
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (128, 128), "#f7f7f7").save(source_path)
    Image.new("RGB", (128, 128), "#ffffff").save(control_path)
    Image.new("RGB", (128, 128), "#eeeeee").save(replacement_path)
    created_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": panel["id"],
            "kind": "lineart",
            "source": "candidate_extract",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
            "source_image_path": str(source_path.relative_to(tmp_path / project["id"])),
            "source_candidate_id": "candidate_source_1",
            "processor_settings": {"threshold": 96},
        },
    )
    assert created_response.status_code == 200
    created = created_response.json()

    replace_response = client.post(
        f"/projects/{project['id']}/control-assets/{created['id']}/replace",
        json={"image_path": str(replacement_path.relative_to(tmp_path / project["id"])), "source": "manual_edit"},
    )

    assert replace_response.status_code == 200
    replacement = replace_response.json()
    assert replacement["id"] != created["id"]
    assert replacement["status"] == "draft"
    assert replacement["source"] == "manual_edit"
    assert replacement["source_image_path"] is None
    assert replacement["source_candidate_id"] is None
    assert replacement["processor_settings"] == {}
    assert replacement["created_at"] != created["created_at"]


def test_control_asset_replace_updates_panel_guidance_binding(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    panel = project["pages"][0]["panels"][0]
    control_path = tmp_path / project["id"] / "controls" / "layout.png"
    replacement_path = tmp_path / project["id"] / "controls" / "layout_manual.png"
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (128, 128), "#ffffff").save(control_path)
    Image.new("RGB", (128, 128), "#eeeeee").save(replacement_path)
    created_response = client.post(
        f"/projects/{project['id']}/control-assets",
        json={
            "panel_id": panel["id"],
            "kind": "layout",
            "source": "uploaded",
            "image_path": str(control_path.relative_to(tmp_path / project["id"])),
        },
    )
    assert created_response.status_code == 200
    created = created_response.json()
    guidance_response = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": [created["id"]],
            "generation_mode": "txt2img",
            "control_enabled": True,
        },
    )
    assert guidance_response.status_code == 200

    replace_response = client.post(
        f"/projects/{project['id']}/control-assets/{created['id']}/replace",
        json={"image_path": str(replacement_path.relative_to(tmp_path / project["id"])), "source": "manual_edit"},
    )

    assert replace_response.status_code == 200
    replacement = replace_response.json()
    read_guidance = client.get(f"/projects/{project['id']}/panels/{panel['id']}/guidance")
    assert read_guidance.status_code == 200
    guidance = read_guidance.json()
    assert guidance["control_asset_ids"] == [replacement["id"]]
    assert guidance["control_enabled"] is False


def test_deleting_reference_asset_removes_panel_guidance_binding(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    panel = project["pages"][0]["panels"][0]
    reference_path = tmp_path / project["id"] / "references" / "character.png"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (128, 128), "#f0b6c6").save(reference_path)
    reference_response = client.post(
        f"/projects/{project['id']}/reference-assets",
        json={
            "scope": "character",
            "source": "uploaded",
            "image_path": str(reference_path.relative_to(tmp_path / project["id"])),
        },
    )
    assert reference_response.status_code == 200
    reference = reference_response.json()
    guidance_response = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={"reference_asset_ids": [reference["id"]], "generation_mode": "txt2img"},
    )
    assert guidance_response.status_code == 200

    delete_response = client.delete(f"/projects/{project['id']}/reference-assets/{reference['id']}")

    assert delete_response.status_code == 204
    read_guidance = client.get(f"/projects/{project['id']}/panels/{panel['id']}/guidance")
    assert read_guidance.status_code == 200
    assert read_guidance.json()["reference_asset_ids"] == []


def test_deleting_control_asset_removes_panel_guidance_binding(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    panel = project["pages"][0]["panels"][0]
    control_path = tmp_path / project["id"] / "controls" / "layout.png"
    control_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (128, 128), "#ffffff").save(control_path)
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
    control = control_response.json()
    guidance_response = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "control_asset_ids": [control["id"]],
            "generation_mode": "txt2img",
            "control_enabled": True,
        },
    )
    assert guidance_response.status_code == 200

    delete_response = client.delete(f"/projects/{project['id']}/control-assets/{control['id']}")

    assert delete_response.status_code == 204
    read_guidance = client.get(f"/projects/{project['id']}/panels/{panel['id']}/guidance")
    assert read_guidance.status_code == 200
    guidance = read_guidance.json()
    assert guidance["control_asset_ids"] == []
    assert guidance["control_enabled"] is False


def test_panel_guidance_roundtrip_and_disable_control(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    panel = project["pages"][0]["panels"][0]

    response = client.put(
        f"/projects/{project['id']}/panels/{panel['id']}/guidance",
        json={
            "reference_asset_ids": ["ref_character_1"],
            "control_asset_ids": ["control_layout_1"],
            "workflow_template_id": "workflow_guided",
            "generation_mode": "txt2img",
            "weights": {"ip_adapter": 0.72, "controlnet": 0.55, "denoise": 0.35},
            "control_enabled": False,
            "prompt_override": "只调整构图，不改变角色设定",
            "notes": "用户暂时关闭控制图",
        },
    )

    assert response.status_code == 200
    saved = response.json()
    assert saved["reference_asset_ids"] == ["ref_character_1"]
    assert saved["control_asset_ids"] == ["control_layout_1"]
    assert saved["control_enabled"] is False
    assert saved["weights"]["controlnet"] == 0.55

    read_response = client.get(f"/projects/{project['id']}/panels/{panel['id']}/guidance")
    assert read_response.status_code == 200
    assert read_response.json() == saved


def test_panel_guidance_rejects_unknown_panel(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)

    read_response = client.get(f"/projects/{project['id']}/panels/missing_panel/guidance")
    write_response = client.put(
        f"/projects/{project['id']}/panels/missing_panel/guidance",
        json={"control_enabled": False},
    )

    assert read_response.status_code == 404
    assert write_response.status_code == 404
    assert read_response.json()["detail"] == "分镜格不存在。"
    assert write_response.json()["detail"] == "分镜格不存在。"
