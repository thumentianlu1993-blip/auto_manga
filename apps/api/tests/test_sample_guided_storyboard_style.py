import importlib

from fastapi.testclient import TestClient

from app.main import app
from app.planner import build_outline_prompt, build_pages_prompt, normalize_project
from app.prompt_compiler import compile_panel_prompt
from app.schemas import LLMConfig, PlanningRequest, Project, WorkflowTemplate
from app.storyboard_refinement import build_refinement

from tests.fixtures.sample_guided_storyboard import (
    COMPLEX_DIALOGUE_PANEL,
    DOORBELL_CLOSEUP_PANEL,
    HALLWAY_BACK_VIEW_PANEL,
    SAMPLE_NOVEL_FRAGMENT,
)


def make_client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("UMA_MANGA_DATA_DIR", str(tmp_path))
    return TestClient(app)


def configure_model(client: TestClient, base_url: str = "mock://local") -> None:
    response = client.put("/llm/config", json={"base_url": base_url, "model": "qwen3:8b", "api_key": ""})
    assert response.status_code == 200


def configure_comfyui(client: TestClient) -> None:
    assert client.put("/comfyui/config", json={"base_url": "mock://comfyui"}).status_code == 200
    assert client.post("/comfyui/check").status_code == 200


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
    return response.json()


def create_project(client: TestClient) -> dict:
    configure_model(client)
    response = client.post(
        "/planning/projects",
        json={"input_type": "novel", "source_text": SAMPLE_NOVEL_FRAGMENT, "target_pages": 15},
    )
    assert response.status_code == 200
    return response.json()


def test_sample_guidance_pack_exposes_rules_without_requiring_sample_images() -> None:
    module = importlib.import_module("app.sample_guidance")

    guidance = module.load_sample_guidance_pack()

    assert guidance["source"] == "extracted_text"
    assert guidance["requires_sample_images"] is False
    assert set(guidance["page_roles"]) >= {"setup", "escalation", "payoff", "transition"}
    assert set(guidance["panel_roles"]) >= {
        "establish_location",
        "advance_action",
        "reaction",
        "object_focus",
        "silent_pause",
    }
    assert set(guidance["camera_types"]) >= {"wide", "medium", "close_up", "back_view", "object_close_up", "empty_shot"}
    assert set(guidance["complexity_levels"]) == {"simple", "standard", "detail"}
    assert any(example["name"] == "dialogue_split" for example in guidance["few_shots"])
    assert any(example["name"] == "doorbell_closeup" for example in guidance["few_shots"])


def test_story_planning_prompts_request_sample_guided_narrative_metadata() -> None:
    request = PlanningRequest(input_type="novel", source_text=SAMPLE_NOVEL_FRAGMENT, target_pages=15)
    outline_prompt = build_outline_prompt(request)
    pages_prompt = build_pages_prompt(
        request,
        {
            "title": "乔迁派对",
            "summary": "训练员拜访奇宝。",
            "characters": [{"name": "训练员"}, {"name": "菱钻奇宝"}],
            "pages": [{"index": 1, "summary": "来到门口"}],
        },
    )

    assert "角色口吻" in outline_prompt
    assert "关键台词" in outline_prompt
    assert "情绪因果" in outline_prompt
    assert "视觉母题" in outline_prompt
    assert "page_role" in pages_prompt
    assert "emotional_state" in pages_prompt
    assert "page_turn_hook" in pages_prompt
    assert "panel_role" in pages_prompt
    assert "must_show" in pages_prompt
    assert "avoid_show" in pages_prompt
    assert "complexity" in pages_prompt


def test_mock_planning_project_contains_editable_narrative_metadata(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)

    assert project["manga_style_strategy"] == "color_illustration"
    first_page = project["pages"][0]
    assert first_page["page_role"]
    assert first_page["emotional_state"]
    assert first_page["key_event"]
    assert "page_turn_hook" in first_page
    first_panel = first_page["panels"][0]
    assert first_panel["panel_role"]
    assert first_panel["visual_focus"]
    assert first_panel["must_show"]
    assert "avoid_show" in first_panel
    assert first_panel["camera"]
    assert first_panel["complexity"] in {"simple", "standard", "detail"}


def test_old_project_payload_gets_default_style_and_metadata_when_loaded(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    payload = sample_project_payload()

    response = client.put(f"/projects/{payload['id']}", json=payload)
    loaded = client.get(f"/projects/{payload['id']}")

    assert response.status_code == 200
    assert loaded.status_code == 200
    project = loaded.json()
    assert project["manga_style_strategy"] == "color_illustration"
    assert project["pages"][0]["page_role"] == "unspecified"
    assert project["pages"][0]["panels"][0]["panel_role"] == "unspecified"
    assert project["pages"][0]["panels"][0]["complexity"] == "standard"


def test_project_metadata_round_trips_through_save_snapshot_refinement_and_generation(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    project["manga_style_strategy"] = "monochrome_manga"
    project["pages"][0]["page_role"] = "setup"
    project["pages"][0]["emotional_state"] = "轻松期待"
    project["pages"][0]["key_event"] = "训练员来到门前"
    project["pages"][0]["page_turn_hook"] = "门缝里传来暖光"
    project["pages"][0]["style_notes"] = "黑白漫画，网点轻"
    project["pages"][0]["panels"][0].update(
        {
            "panel_role": "object_focus",
            "visual_focus": "门铃按钮",
            "must_show": ["手指按下门铃按钮", "门牌"],
            "avoid_show": ["完整客厅", "奇宝正脸"],
            "camera": "object_close_up",
            "complexity": "simple",
            "pacing": "silent_pause",
            "style_notes": "压缩背景",
            "manga_style_strategy": "monochrome_manga",
        }
    )

    saved = client.put(f"/projects/{project['id']}", json=project)
    loaded = client.get(f"/projects/{project['id']}").json()

    assert saved.status_code == 200
    assert loaded["manga_style_strategy"] == "monochrome_manga"
    assert loaded["pages"][0]["page_role"] == "setup"
    assert loaded["pages"][0]["panels"][0]["must_show"] == ["手指按下门铃按钮", "门牌"]

    refinement = client.post(f"/projects/{project['id']}/pages/{project['pages'][0]['id']}/storyboard-refinements").json()
    refinement["candidate_panels"][0]["panel_role"] = "advance_action"
    refinement["candidate_panels"][0]["visual_focus"] = "训练员背影"
    refinement["candidate_panels"][0]["must_show"] = ["训练员背影", "公寓门"]
    refinement["candidate_panels"][0]["avoid_show"] = ["奇宝出场"]
    refinement["candidate_panels"][0]["camera"] = "back_view"
    refinement["candidate_panels"][0]["complexity"] = "simple"
    updated = client.put(
        f"/projects/{project['id']}/storyboard-refinements/{refinement['id']}",
        json={"candidate_panels": refinement["candidate_panels"]},
    ).json()
    accepted = client.post(f"/projects/{project['id']}/storyboard-refinements/{updated['id']}/accept").json()

    assert accepted["project"]["pages"][0]["panels"][0]["panel_role"] == "advance_action"
    assert accepted["project"]["pages"][0]["panels"][0]["must_show"] == ["训练员背影", "公寓门"]


def test_planner_normalizes_missing_and_unknown_metadata_to_safe_defaults() -> None:
    request = PlanningRequest(input_type="novel", source_text=SAMPLE_NOVEL_FRAGMENT, target_pages=15)
    project = normalize_project(
        request,
        {
            "title": "乔迁派对",
            "summary": "训练员去奇宝家。",
            "characters": [{"name": "训练员"}, {"name": "菱钻奇宝"}],
        },
        {
            "pages": [
                {
                    "index": 1,
                    "summary": "门口相遇。",
                    "page_role": "unknown_page_role",
                    "panels": [
                        {
                            **COMPLEX_DIALOGUE_PANEL,
                            "index": 1,
                            "panel_role": "unknown_panel_role",
                            "camera": "impossible_camera",
                            "complexity": "too_many_details",
                        }
                    ],
                }
            ]
        },
    )

    page = project.model_dump()["pages"][0]
    panel = page["panels"][0]
    assert page["page_role"] == "unspecified"
    assert panel["panel_role"] == "unspecified"
    assert panel["camera"] == "medium"
    assert panel["complexity"] == "standard"
    assert panel["avoid_show"] == []


def test_refinement_mock_splits_dialogue_into_metadata_rich_visual_tasks(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    page = project["pages"][0]
    page["panels"][0].update(COMPLEX_DIALOGUE_PANEL)
    project = client.put(f"/projects/{project['id']}", json=project).json()

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{page['panels'][0]['id']}/storyboard-refinements"
    )

    assert response.status_code == 200
    refinement = response.json()
    assert len(refinement["candidate_panels"]) >= 3
    roles = [panel["panel_role"] for panel in refinement["candidate_panels"]]
    assert "advance_action" in roles
    assert "reaction" in roles
    assert all(panel["complexity"] in {"simple", "standard"} for panel in refinement["candidate_panels"])
    assert any(panel["dialogue_draft"].startswith("训练员：") for panel in refinement["candidate_panels"])
    assert any(not panel["dialogue_draft"] for panel in refinement["candidate_panels"])
    assert any(suggestion["kind"] == "pacing" for suggestion in refinement["suggestions"])


def test_refinement_defaults_missing_or_unknown_metadata_without_overwriting_source_project() -> None:
    project = Project.model_validate(sample_project_payload())
    page = project.pages[0]
    source_panel_dump = page.panels[0].model_dump()
    raw = {
        "panels": [
            {
                **HALLWAY_BACK_VIEW_PANEL,
                "index": 1,
                "panel_role": "bad_role",
                "camera": "bad_camera",
                "complexity": "bad_complexity",
            }
        ],
        "suggestions": [{"kind": "bad_kind", "message": "坏枚举应被忽略"}],
    }

    refinement = build_refinement(project, page, page.panels[0], raw)
    candidate = refinement.candidate_panels[0].model_dump()

    assert page.panels[0].model_dump() == source_panel_dump
    assert candidate["panel_role"] == "unspecified"
    assert candidate["camera"] == "medium"
    assert candidate["complexity"] == "standard"
    assert candidate["must_show"] == HALLWAY_BACK_VIEW_PANEL["must_show"]
    assert all(suggestion.kind != "bad_kind" for suggestion in refinement.suggestions)


def test_prompt_compiler_uses_must_avoid_complexity_and_style_strategy() -> None:
    project = Project.model_validate(sample_project_payload())
    panel = project.pages[0].panels[0].model_copy(
        update={
            "visual_brief": "训练员来到朋友家。墙上有装饰画和花瓶。",
            "panel_role": "object_focus",
            "visual_focus": "门铃按钮",
            "must_show": ["手指按下门铃按钮", "门牌"],
            "avoid_show": ["装饰画", "花瓶", "完整客厅"],
            "camera": "object_close_up",
            "complexity": "simple",
            "manga_style_strategy": "monochrome_manga",
        }
    )
    project = project.model_copy(update={"manga_style_strategy": "color_illustration"})

    prompt = compile_panel_prompt(project, panel, seed=1, width=832, height=1216)
    dump = prompt.model_dump()

    assert "doorbell button" in prompt.positive_prompt
    assert "object close-up" in prompt.positive_prompt
    assert "monochrome manga" in prompt.positive_prompt
    assert "screen tone" in prompt.positive_prompt
    assert "framed wall art" not in prompt.positive_prompt
    assert "vase" not in prompt.positive_prompt
    assert "full body" not in prompt.positive_prompt
    assert dump["panel_role"] == "object_focus"
    assert dump["visual_focus"] == "门铃按钮"
    assert dump["must_show"] == ["手指按下门铃按钮", "门牌"]
    assert dump["avoid_show"] == ["装饰画", "花瓶", "完整客厅"]
    assert dump["camera"] == "object_close_up"
    assert dump["complexity"] == "simple"
    assert dump["manga_style_strategy"] == "monochrome_manga"


def test_prompt_compiler_uses_must_show_and_focus_to_choose_visible_character() -> None:
    project = Project.model_validate(sample_project_payload())
    panel = project.pages[0].panels[0].model_copy(
        update={
            "characters": ["char_trainer", "char_hishi"],
            "beat": "训练员称赞房间整洁。",
            "visual_brief": "角色半身表情，背景简单。",
            "dialogue_draft": "奇宝：嘿嘿。",
            "visual_focus": "奇宝微笑反应",
            "must_show": ["奇宝微笑"],
            "avoid_show": ["训练员正脸"],
            "camera": "close_up",
            "complexity": "simple",
        }
    )

    prompt = compile_panel_prompt(project, panel, seed=1, width=832, height=1216)

    assert "hishi miracle (umamusume)" in prompt.positive_prompt
    assert "adult man" not in prompt.positive_prompt
    assert "trainer" not in prompt.positive_prompt


def test_candidate_prompt_snapshot_preserves_sample_guided_metadata(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    project = create_project(client)
    configure_comfyui(client)
    workflow = create_txt2img_workflow(client)
    page = project["pages"][0]
    panel = page["panels"][0]
    panel.update(DOORBELL_CLOSEUP_PANEL)
    panel.update(
        {
            "panel_role": "object_focus",
            "visual_focus": "门铃按钮",
            "camera": "object_close_up",
            "complexity": "simple",
            "manga_style_strategy": "monochrome_manga",
        }
    )
    project = client.put(f"/projects/{project['id']}", json=project).json()

    response = client.post(
        f"/projects/{project['id']}/pages/{page['id']}/panels/{panel['id']}/generation-tasks",
        json={"count": 1, "workflow_id": workflow["id"], "width": 832, "height": 1216},
    )
    candidates = client.get(f"/projects/{project['id']}/panels/{panel['id']}/candidates").json()

    assert response.status_code == 200
    snapshot = candidates[0]["prompt_snapshot"]
    assert snapshot["panel_role"] == "object_focus"
    assert snapshot["visual_focus"] == "门铃按钮"
    assert snapshot["must_show"] == ["手指按下门铃按钮", "门铃按钮"]
    assert snapshot["avoid_show"] == ["完整室内", "两人同框", "复杂装饰"]
    assert snapshot["camera"] == "object_close_up"
    assert snapshot["complexity"] == "simple"
    assert snapshot["manga_style_strategy"] == "monochrome_manga"


def sample_project_payload() -> dict:
    return {
        "id": "project_sample_guided",
        "title": "样例",
        "summary": "样例",
        "source_input_type": "idea",
        "source_text": "样例",
        "characters": [
            {"id": "char_trainer", "name": "训练员", "aliases": [], "role": "主角", "description": ""},
            {"id": "char_hishi", "name": "菱钻奇宝", "aliases": ["奇宝"], "role": "主角", "description": ""},
        ],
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
                        "characters": ["char_trainer"],
                        "visual_brief": "中景，公寓门口。",
                        "dialogue_draft": "",
                    }
                ],
            }
            for index in range(1, 16)
        ],
        "asset_bindings": {"model_preset_id": None, "character_loras": [], "style_loras": []},
    }
