from fastapi.testclient import TestClient

from app.main import app


def make_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    return TestClient(app)


def configure_model(client: TestClient, base_url: str = "mock://local") -> None:
    response = client.put("/llm/config", json={"base_url": base_url, "model": "qwen3:8b", "api_key": ""})
    assert response.status_code == 200


def create_project(client: TestClient) -> dict:
    configure_model(client)
    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "分镜细化测试", "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def test_page_refinement_can_be_created_edited_and_accepted(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]

    response = client.post(f"/projects/{project['id']}/pages/{page['id']}/storyboard-refinements")

    assert response.status_code == 200
    refinement = response.json()
    assert refinement["scope"] == "page"
    assert refinement["status"] == "draft"
    assert len(refinement["candidate_panels"]) >= 2
    assert any(suggestion["kind"] in {"can_split", "simplification", "can_keep"} for suggestion in refinement["suggestions"])

    edited_panels = refinement["candidate_panels"]
    edited_panels[0]["beat"] = "人工修改后的第一格。"
    update_response = client.put(
        f"/projects/{project['id']}/storyboard-refinements/{refinement['id']}",
        json={"candidate_panels": edited_panels},
    )
    assert update_response.status_code == 200
    assert update_response.json()["candidate_panels"][0]["beat"] == "人工修改后的第一格。"

    accept_response = client.post(f"/projects/{project['id']}/storyboard-refinements/{refinement['id']}/accept")

    assert accept_response.status_code == 200
    payload = accept_response.json()
    assert payload["refinement"]["status"] == "accepted"
    updated_project = payload["project"]
    assert updated_project["pages"][0]["panels"][0]["beat"] == "人工修改后的第一格。"
    assert [panel["index"] for panel in updated_project["pages"][0]["panels"]] == list(
        range(1, len(updated_project["pages"][0]["panels"]) + 1)
    )


def test_panel_refinement_replaces_only_source_panel_and_clears_selection(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    source_panel = page["panels"][0]
    project["pages"][0]["panels"][0]["selected_candidate_id"] = "candidate_old"
    saved = client.put(f"/projects/{project['id']}", json=project)
    assert saved.status_code == 200

    refinement = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{source_panel['id']}/storyboard-refinements"
    ).json()
    accept_response = client.post(f"/projects/{project['id']}/storyboard-refinements/{refinement['id']}/accept")

    assert accept_response.status_code == 200
    updated_page = accept_response.json()["project"]["pages"][0]
    assert len(updated_page["panels"]) > len(page["panels"])
    assert all(panel.get("selected_candidate_id") is None for panel in updated_page["panels"][: len(refinement["candidate_panels"])])
    assert updated_page["panels"][-1]["beat"] == page["panels"][1]["beat"]


def test_accepting_refinement_resets_affected_page_composition(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    original_panel_id = page["panels"][0]["id"]
    composition = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition").json()
    assert composition["slots"][0]["panel_id"] == original_panel_id
    composition["text_objects"] = [
        {
            "kind": "dialogue",
            "text": "旧文字",
            "writing_mode": "vertical",
            "x": 0.1,
            "y": 0.1,
            "width": 0.2,
            "height": 0.2,
            "font_size": 24,
            "z_index": 10,
            "style_preset": "dialogue",
        }
    ]
    assert client.put(f"/projects/{project['id']}/pages/{page['id']}/composition", json=composition).status_code == 200

    refinement = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{original_panel_id}/storyboard-refinements"
    ).json()
    assert client.post(f"/projects/{project['id']}/storyboard-refinements/{refinement['id']}/accept").status_code == 200
    updated_project = client.get(f"/projects/{project['id']}").json()
    new_panel_ids = {panel["id"] for panel in updated_project["pages"][0]["panels"]}
    new_composition = client.get(f"/projects/{project['id']}/pages/{page['id']}/composition").json()

    assert new_composition["text_objects"] == []
    assert new_composition["slots"][0]["panel_id"] in new_panel_ids
    assert original_panel_id not in {slot["panel_id"] for slot in new_composition["slots"] if slot["panel_id"]}


def test_abandon_refinement_does_not_modify_project(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    original_panels = page["panels"]

    refinement = client.post(f"/projects/{project['id']}/pages/{page['id']}/storyboard-refinements").json()
    response = client.post(f"/projects/{project['id']}/storyboard-refinements/{refinement['id']}/abandon")
    loaded = client.get(f"/projects/{project['id']}").json()

    assert response.status_code == 200
    assert response.json()["refinement"]["status"] == "abandoned"
    assert loaded["pages"][0]["panels"] == original_panels


def test_refinement_reports_malformed_model_without_saving(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_model(client, "mock://malformed")
    page = project["pages"][0]

    response = client.post(f"/projects/{project['id']}/pages/{page['id']}/storyboard-refinements")
    refinements = client.get(f"/projects/{project['id']}/storyboard-refinements").json()

    assert response.status_code == 422
    assert "未保存分镜细化" in response.json()["detail"]
    assert refinements == []


def test_refinement_reports_unavailable_model_without_overwriting_project(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_model(client, "mock://offline")
    page = project["pages"][0]

    response = client.post(f"/projects/{project['id']}/pages/{page['id']}/storyboard-refinements")
    loaded = client.get(f"/projects/{project['id']}").json()

    assert response.status_code == 503
    assert loaded["pages"][0]["panels"] == page["panels"]
