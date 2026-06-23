from typing import Any, Optional

from app.composition import get_page
from app.llm import ModelOutputError, OpenAICompatibleClient
from app.schemas import (
    LLMConfig,
    Page,
    Panel,
    Project,
    StoryboardRefinement,
    StoryboardSuggestion,
    new_id,
)
from app.storage import delete_page_composition, save_project, save_storyboard_refinement


class StoryboardRefinementError(RuntimeError):
    pass


SYSTEM_PROMPT = (
    "你是漫画分镜导演助手。只输出 JSON，不要输出 Markdown。"
    "所有可读文字使用简体中文。分镜规则是软偏好，不是强制限制；"
    "可以建议拆分、简化或保留，但不要把建议写成命令。"
)


PATTERN_LIBRARY = {
    "dialogue": "对白来回：A 发言 -> B 沉默反应 -> B 回答，可插入无对白表情格。",
    "suspense": "悬疑升级：日常物件 -> 不协调细节 -> 角色未察觉 -> 轻微压迫。",
    "emotion": "情绪变化：正常表情 -> 小动作异常 -> 眼神特写 -> 对方反应。",
    "scene": "场景进入：建立场景 -> 手部动作或门/物件特写 -> 角色反应。",
}


def refine_page(project: Project, page_id: str, config: LLMConfig) -> StoryboardRefinement:
    page = require_page(project, page_id)
    raw = run_refinement_llm(project, page, None, config)
    refinement = build_refinement(project, page, None, raw)
    return save_storyboard_refinement(refinement)


def refine_panel(project: Project, page_id: str, panel_id: str, config: LLMConfig) -> StoryboardRefinement:
    page = require_page(project, page_id)
    panel = require_panel(page, panel_id)
    raw = run_refinement_llm(project, page, panel, config)
    refinement = build_refinement(project, page, panel, raw)
    return save_storyboard_refinement(refinement)


def update_refinement_candidates(refinement: StoryboardRefinement, candidate_panels: list[Panel]) -> StoryboardRefinement:
    if refinement.status != "draft":
        raise StoryboardRefinementError("只能编辑草稿状态的分镜细化。")
    refinement.candidate_panels = normalize_candidate_panel_models(candidate_panels, panel_limit=12)
    return save_storyboard_refinement(refinement)


def accept_refinement(project: Project, refinement: StoryboardRefinement) -> tuple[Project, StoryboardRefinement]:
    if refinement.status != "draft":
        raise StoryboardRefinementError("只能接受草稿状态的分镜细化。")
    page = require_page(project, refinement.page_id)
    candidate_panels = normalize_candidate_panel_models(refinement.candidate_panels, panel_limit=12)
    if refinement.scope == "page":
        page.panels = reindex_panels(candidate_panels)
    else:
        if not refinement.source_panel_id:
            raise StoryboardRefinementError("单格细化缺少来源分镜格。")
        page.panels = replace_panel(page.panels, refinement.source_panel_id, candidate_panels)
    refinement.status = "accepted"
    saved_project = save_project(project)
    delete_page_composition(project.id, page.id)
    save_storyboard_refinement(refinement)
    return saved_project, refinement


def abandon_refinement(refinement: StoryboardRefinement) -> StoryboardRefinement:
    if refinement.status != "draft":
        raise StoryboardRefinementError("只能放弃草稿状态的分镜细化。")
    refinement.status = "abandoned"
    return save_storyboard_refinement(refinement)


def run_refinement_llm(project: Project, page: Page, panel: Optional[Panel], config: LLMConfig) -> dict[str, Any]:
    if config.base_url == "mock://local":
        return build_mock_refinement(project, page, panel)
    if config.base_url == "mock://malformed":
        raise ModelOutputError("测试用模型输出格式错误。")
    client = OpenAICompatibleClient(config)
    return client.complete_json(SYSTEM_PROMPT, build_refinement_prompt(project, page, panel))


def build_refinement_prompt(project: Project, page: Page, panel: Optional[Panel]) -> str:
    pattern = choose_pattern(page, panel)
    target = "单个分镜格" if panel else "整页"
    source_payload = {
        "project_title": project.title,
        "characters": [{"id": character.id, "name": character.name, "aliases": character.aliases} for character in project.characters],
        "page": page.model_dump(),
        "panel": panel.model_dump() if panel else None,
    }
    return f"""
请细化以下{target}漫画分镜。

使用范式：
{pattern}

软偏好：
- 优先把一个动作拆成多个更小动作或反应格。
- 优先一格一个主要动作，或一个主要说话人。
- 可以增加无对白动作、物件、眼神、沉默反应格。
- 画面描述优先简单，突出主体和必要背景。
- 这些都是偏好，不是硬规则；如果一个复杂格更有漫画表现力，可以保留并给出 can_keep 建议。

必须返回 JSON object：
- panels: array，每项包含 index, beat, characters(array，使用角色姓名), visual_brief, dialogue_draft
- suggestions: array，每项包含 kind, message, panel_index(optional), alternative_summary(optional)
- kind 只能是 can_keep, can_split, visual_risk, dialogue_density, pacing, simplification

来源 JSON：
{source_payload}
""".strip()


def choose_pattern(page: Page, panel: Optional[Panel]) -> str:
    text = f"{page.summary}\n{panel.beat if panel else ''}\n{panel.visual_brief if panel else ''}\n{panel.dialogue_draft if panel else ''}"
    if "？" in text or "?" in text or "：" in text or ":" in text:
        return PATTERN_LIBRARY["dialogue"]
    if any(keyword in text for keyword in ["不安", "恐惧", "阴影", "沉默", "门", "药", "锁"]):
        return PATTERN_LIBRARY["suspense"]
    if any(keyword in text for keyword in ["哭", "笑", "眼神", "表情", "情绪"]):
        return PATTERN_LIBRARY["emotion"]
    return PATTERN_LIBRARY["scene"]


def build_refinement(project: Project, page: Page, panel: Optional[Panel], raw: dict[str, Any]) -> StoryboardRefinement:
    candidate_panels = normalize_raw_panels(raw.get("panels"), project, page, panel)
    suggestions = normalize_suggestions(raw.get("suggestions"), candidate_panels)
    suggestions = merge_suggestions(suggestions, heuristic_suggestions(candidate_panels, panel))
    source_summary = panel.beat if panel else page.summary
    return StoryboardRefinement(
        project_id=project.id,
        page_id=page.id,
        source_panel_id=panel.id if panel else None,
        scope="panel" if panel else "page",
        source_summary=source_summary,
        candidate_panels=candidate_panels,
        suggestions=suggestions,
    )


def build_mock_refinement(project: Project, page: Page, panel: Optional[Panel]) -> dict[str, Any]:
    panels = [panel] if panel else page.panels
    raw_panels: list[dict[str, Any]] = []
    for source_panel in panels:
        character_names = character_names_for_panel(project, source_panel)
        raw_panels.append(
            {
                "index": len(raw_panels) + 1,
                "beat": f"{source_panel.beat}（动作起点）",
                "characters": character_names[:1],
                "visual_brief": simplify_visual(source_panel.visual_brief, "主体动作"),
                "dialogue_draft": "",
            }
        )
        if source_panel.dialogue_draft.strip():
            raw_panels.append(
                {
                    "index": len(raw_panels) + 1,
                    "beat": "角色说出这一句对白，画面聚焦表情。",
                    "characters": character_names[:1],
                    "visual_brief": simplify_visual(source_panel.visual_brief, "角色半身表情"),
                    "dialogue_draft": first_dialogue_line(source_panel.dialogue_draft),
                }
            )
        raw_panels.append(
            {
                "index": len(raw_panels) + 1,
                "beat": "对方或环境给出安静反应。",
                "characters": character_names[-1:] if len(character_names) > 1 else character_names[:1],
                "visual_brief": "简单背景中的无对白反应格，突出眼神、小动作或安静物件。",
                "dialogue_draft": "",
            }
        )
    return {
        "panels": raw_panels[:12],
        "suggestions": [
            {"kind": "can_split", "message": "可以拆成动作、对白和反应格，节奏更像漫画。", "panel_index": 1},
            {"kind": "simplification", "message": "画面描述已尽量减少非必要装饰，便于后续出图。"},
        ],
    }


def normalize_raw_panels(raw_panels: Any, project: Project, page: Page, panel: Optional[Panel]) -> list[Panel]:
    if not isinstance(raw_panels, list) or not raw_panels:
        fallback = [panel] if panel else page.panels[:1]
        return normalize_candidate_panel_models(
            [
                Panel(
                    index=1,
                    beat=fallback[0].beat if fallback else page.summary,
                    characters=fallback[0].characters if fallback else [],
                    visual_brief=fallback[0].visual_brief if fallback else "简单漫画分镜画面。",
                    dialogue_draft=fallback[0].dialogue_draft if fallback else "",
                )
            ],
            panel_limit=12,
        )
    name_to_id = {character.name: character.id for character in project.characters}
    for character in project.characters:
        for alias in character.aliases:
            name_to_id[alias] = character.id
    candidate_panels: list[Panel] = []
    for index, raw in enumerate(raw_panels[:12], start=1):
        if not isinstance(raw, dict):
            continue
        raw_characters = raw.get("characters", [])
        if not isinstance(raw_characters, list):
            raw_characters = []
        character_ids = [name_to_id[item] for item in raw_characters if item in name_to_id]
        candidate_panels.append(
            Panel(
                index=int(raw.get("index") or index),
                beat=str(raw.get("beat") or "细化后的分镜节拍。"),
                characters=character_ids,
                visual_brief=str(raw.get("visual_brief") or "简单漫画分镜画面，主体明确。"),
                dialogue_draft=str(raw.get("dialogue_draft") or ""),
            )
        )
    return normalize_candidate_panel_models(candidate_panels, panel_limit=12)


def normalize_candidate_panel_models(candidate_panels: list[Panel], panel_limit: int) -> list[Panel]:
    normalized: list[Panel] = []
    for index, panel in enumerate(candidate_panels[:panel_limit], start=1):
        normalized.append(
            Panel(
                id=panel.id or new_id("panel"),
                index=index,
                beat=panel.beat,
                characters=panel.characters,
                visual_brief=panel.visual_brief,
                dialogue_draft=panel.dialogue_draft,
                selected_candidate_id=None,
            )
        )
    if not normalized:
        raise StoryboardRefinementError("分镜细化结果没有可用候选分镜。")
    return normalized


def normalize_suggestions(raw_suggestions: Any, panels: list[Panel]) -> list[StoryboardSuggestion]:
    if not isinstance(raw_suggestions, list):
        return []
    suggestions: list[StoryboardSuggestion] = []
    allowed = {"can_keep", "can_split", "visual_risk", "dialogue_density", "pacing", "simplification"}
    for raw in raw_suggestions[:20]:
        if not isinstance(raw, dict):
            continue
        kind = str(raw.get("kind") or "")
        if kind not in allowed:
            continue
        panel_index = raw.get("panel_index")
        if not isinstance(panel_index, int) or panel_index < 1 or panel_index > len(panels):
            panel_index = None
        suggestions.append(
            StoryboardSuggestion(
                kind=kind,
                message=str(raw.get("message") or "这是一个可选分镜建议。"),
                panel_index=panel_index,
                alternative_summary=str(raw.get("alternative_summary") or ""),
            )
        )
    return suggestions


def heuristic_suggestions(panels: list[Panel], source_panel: Optional[Panel]) -> list[StoryboardSuggestion]:
    suggestions: list[StoryboardSuggestion] = []
    for panel in panels:
        if count_dialogue_speakers(panel.dialogue_draft) > 1 or len(panel.dialogue_draft) > 80:
            suggestions.append(
                StoryboardSuggestion(
                    kind="dialogue_density",
                    panel_index=panel.index,
                    message="这一格对白较密，可以继续拆成说话格和反应格；也可以保留为对话节奏较快的格子。",
                )
            )
        if visual_complexity_score(panel.visual_brief) >= 4:
            suggestions.append(
                StoryboardSuggestion(
                    kind="visual_risk",
                    panel_index=panel.index,
                    message="这一格画面元素较多，出图可能不稳定；可考虑减少背景装饰或主体数量。",
                )
            )
    if source_panel and len(panels) > 1:
        suggestions.append(
            StoryboardSuggestion(
                kind="can_split",
                message="原分镜已拆成多个候选格；如果需要更强停顿，可以保留无对白格。",
            )
        )
    if not suggestions:
        suggestions.append(StoryboardSuggestion(kind="can_keep", message="当前候选分镜可以保留，不需要强制继续拆分。"))
    return suggestions


def merge_suggestions(base: list[StoryboardSuggestion], extra: list[StoryboardSuggestion]) -> list[StoryboardSuggestion]:
    merged = [*base]
    seen = {(item.kind, item.panel_index, item.message) for item in merged}
    for item in extra:
        key = (item.kind, item.panel_index, item.message)
        if key not in seen:
            merged.append(item)
            seen.add(key)
    return merged[:24]


def replace_panel(existing_panels: list[Panel], source_panel_id: str, replacements: list[Panel]) -> list[Panel]:
    next_panels: list[Panel] = []
    found = False
    for panel in sorted(existing_panels, key=lambda item: item.index):
        if panel.id == source_panel_id:
            next_panels.extend(replacements)
            found = True
        else:
            next_panels.append(panel)
    if not found:
        raise StoryboardRefinementError("来源分镜格不存在。")
    return reindex_panels(next_panels)


def reindex_panels(panels: list[Panel]) -> list[Panel]:
    return [
        Panel(
            id=panel.id,
            index=index,
            beat=panel.beat,
            characters=panel.characters,
            visual_brief=panel.visual_brief,
            dialogue_draft=panel.dialogue_draft,
            selected_candidate_id=panel.selected_candidate_id,
        )
        for index, panel in enumerate(panels, start=1)
    ]


def require_page(project: Project, page_id: str) -> Page:
    page = get_page(project, page_id)
    if page is None:
        raise StoryboardRefinementError("页面不存在。")
    return page


def require_panel(page: Page, panel_id: str) -> Panel:
    panel = next((item for item in page.panels if item.id == panel_id), None)
    if panel is None:
        raise StoryboardRefinementError("分镜格不存在。")
    return panel


def character_names_for_panel(project: Project, panel: Panel) -> list[str]:
    by_id = {character.id: character.name for character in project.characters}
    return [by_id[character_id] for character_id in panel.characters if character_id in by_id] or [project.characters[0].name]


def simplify_visual(visual_brief: str, focus: str) -> str:
    first_sentence = visual_brief.replace("。", "，").split("，")[0].strip()
    return f"{focus}，简单背景，{first_sentence or '主体明确'}。"


def first_dialogue_line(dialogue: str) -> str:
    return next((line.strip() for line in dialogue.splitlines() if line.strip()), dialogue.strip())


def count_dialogue_speakers(dialogue: str) -> int:
    speakers = set()
    for marker in ["：", ":"]:
        parts = dialogue.split(marker)
        if len(parts) > 1:
            speakers.add(parts[0].splitlines()[-1].strip())
    return len([speaker for speaker in speakers if speaker])


def visual_complexity_score(visual_brief: str) -> int:
    separators = ["，", ",", "、", "和", "以及"]
    return sum(visual_brief.count(separator) for separator in separators)
