from fastapi.testclient import TestClient

from app.main import app


def make_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    return TestClient(app)


def configure_model(client: TestClient, base_url: str = "mock://local") -> None:
    response = client.put(
        "/llm/config",
        json={"base_url": base_url, "model": "qwen3:8b", "api_key": ""},
    )
    assert response.status_code == 200


def test_model_config_can_be_saved_and_tested(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    configure_model(client)

    response = client.post("/llm/test")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["model"] == "qwen3:8b"


def test_planning_requires_local_model_config(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)

    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "一个关于练习赛前夜的点子", "target_pages": 15},
    )

    assert response.status_code == 400
    assert client.get("/projects").json() == []


def test_planning_generates_persisted_project_with_stable_ids(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    configure_model(client)

    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "少女们在雨天准备一场重要比赛", "target_pages": 15},
    )

    assert response.status_code == 200
    project = response.json()
    assert len(project["pages"]) == 15
    assert len(project["characters"]) >= 1
    assert all(page["panels"] for page in project["pages"])
    character_id = project["characters"][0]["id"]

    loaded = client.get(f"/projects/{project['id']}").json()
    assert loaded["characters"][0]["id"] == character_id
    assert len(client.get(f"/projects/{project['id']}/snapshots").json()) == 1


def test_project_edit_preserves_character_id(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    configure_model(client)
    project = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "两个角色交换秘密训练笔记", "target_pages": 15},
    ).json()
    character_id = project["characters"][0]["id"]
    project["characters"][0]["name"] = "林夏改"

    response = client.put(f"/projects/{project['id']}", json=project)

    assert response.status_code == 200
    assert response.json()["characters"][0]["id"] == character_id
    assert response.json()["characters"][0]["name"] == "林夏改"


def test_regenerate_keeps_project_id_and_adds_snapshot(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    configure_model(client)
    project = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "训练场上的小冲突逐渐变成约定", "target_pages": 15},
    ).json()

    response = client.post(f"/projects/{project['id']}/regenerate", json={"target_pages": 15})

    assert response.status_code == 200
    assert response.json()["id"] == project["id"]
    snapshots = client.get(f"/projects/{project['id']}/snapshots").json()
    assert len(snapshots) == 2


def test_malformed_model_output_does_not_save_project(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    configure_model(client, "mock://malformed")

    response = client.post(
        "/planning/projects",
        json={"input_type": "idea", "source_text": "格式错误保护测试", "target_pages": 15},
    )

    assert response.status_code == 422
    assert client.get("/projects").json() == []


def test_model_test_failure_reports_unavailable(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    configure_model(client, "mock://offline")

    response = client.post("/llm/test")

    assert response.status_code == 503
