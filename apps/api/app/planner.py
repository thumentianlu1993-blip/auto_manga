from typing import Any, Optional

from app.llm import ModelOutputError, OpenAICompatibleClient
from app.sample_guidance import load_sample_guidance_pack
from app.schemas import Character, LLMConfig, Page, Panel, PlanningRequest, Project, new_id


SYSTEM_PROMPT = (
    "你是漫画脚本规划助手。只输出 JSON，不要输出 Markdown。"
    "所有文字使用简体中文，分镜描述要服务于后续二次元文生图。"
)


def plan_project(request: PlanningRequest, config: LLMConfig) -> Project:
    if config.base_url == "mock://local":
        return build_mock_project(request, config.model)
    if config.base_url == "mock://malformed":
        raise ModelOutputError("测试用模型输出格式错误。")

    client = OpenAICompatibleClient(config)
    outline = client.complete_json(SYSTEM_PROMPT, build_outline_prompt(request))
    page_plan = client.complete_json(SYSTEM_PROMPT, build_pages_prompt(request, outline))
    return normalize_project(request, outline, page_plan)


def build_outline_prompt(request: PlanningRequest) -> str:
    source_label = "点子" if request.input_type == "idea" else "小说正文"
    guidance = load_sample_guidance_pack()
    return f"""
请把以下{source_label}规划成一部 {request.target_pages} 页漫画的项目级大纲。
如果输入是点子，请先扩展剧情；如果输入是小说，请提炼适合漫画的主线。
请先抽取角色口吻、关键台词、关键事件、情绪因果、视觉母题和关键道具，再规划页面。
本地漫画 guidance pack：
- 页级规则：{guidance["page_rules"]}
- 格级规则：{guidance["panel_rules"]}

必须返回 JSON object，字段：
- title: 漫画标题
- summary: 全篇概要，80-160 字
- characters: array，每项包含 name, aliases(array), role, description
- pages: array，长度必须为 {request.target_pages}，每项包含 index, summary, page_role, emotional_state, key_event, page_turn_hook, style_notes

原始输入：
{request.source_text}
""".strip()


def build_pages_prompt(request: PlanningRequest, outline: dict[str, Any]) -> str:
    guidance = load_sample_guidance_pack()
    return f"""
请根据项目级大纲补全每一页的漫画分镜格。
优先使用样例驱动漫画节奏：每格一个主要功能，可以使用心理转视觉链、物件特写、背影、空景、停顿格和复杂度预算。
必须返回 JSON object，字段：
- pages: array，长度必须为 {request.target_pages}
- 每页包含 index, summary, page_role, emotional_state, key_event, page_turn_hook, style_notes, panels
- page_role 可用值：setup, escalation, payoff, transition, unspecified
- panels 每页 1-6 个，每个 panel 包含 index, beat, characters(array，使用角色姓名), visual_brief, dialogue_draft, panel_role, visual_focus, must_show, avoid_show, camera, complexity, pacing, style_notes, manga_style_strategy
- panel_role 可用值：{guidance["panel_roles"]}
- camera 可用值：{guidance["camera_types"]}
- complexity 可用值：simple, standard, detail
- visual_brief 应描述构图、人物动作、表情、背景和镜头语言
- visual_brief 应简洁，优先主体、动作、镜头和必要道具；非必要装饰放入 avoid_show 或省略
- dialogue_draft 使用中文，可包含对白、旁白或空字符串
- 中文正文、门牌、拟声词等文字交给页面合成层处理，不要求扩散模型直接写字

项目级大纲 JSON：
{outline}
""".strip()


def normalize_project(request: PlanningRequest, outline: dict[str, Any], page_plan: dict[str, Any]) -> Project:
    title = str(outline.get("title") or "未命名漫画")
    summary = str(outline.get("summary") or "根据输入生成的漫画规划。")
    characters = normalize_characters(outline.get("characters", []))
    pages = normalize_pages(page_plan.get("pages", []), request.target_pages, characters)
    return Project(
        title=title,
        summary=summary,
        source_input_type=request.input_type,
        source_text=request.source_text,
        manga_style_strategy=str(outline.get("manga_style_strategy") or page_plan.get("manga_style_strategy") or "color_illustration"),
        characters=characters,
        pages=pages,
    )


def normalize_characters(raw_characters: Any) -> list[Character]:
    if not isinstance(raw_characters, list):
        raw_characters = []
    characters: list[Character] = []
    for index, raw in enumerate(raw_characters[:12], start=1):
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or f"角色{index}")
        characters.append(
            Character(
                name=name,
                aliases=[str(alias) for alias in raw.get("aliases", []) if str(alias).strip()],
                role=str(raw.get("role") or ""),
                description=str(raw.get("description") or ""),
            )
        )
    if not characters:
        characters.append(Character(name="主角", role="主角", description="故事的核心人物。"))
    return characters


def normalize_pages(raw_pages: Any, target_pages: int, characters: list[Character]) -> list[Page]:
    if not isinstance(raw_pages, list):
        raw_pages = []
    character_names = {character.name: character.id for character in characters}
    pages: list[Page] = []
    for page_index in range(1, target_pages + 1):
        raw_page = find_indexed_item(raw_pages, page_index)
        if raw_page is None:
            raw_page = {}
        summary = str(raw_page.get("summary") or f"第 {page_index} 页剧情推进。")
        panels = normalize_panels(raw_page.get("panels", []), character_names, page_index)
        pages.append(
            Page(
                index=page_index,
                summary=summary,
                panels=panels,
                page_role=str(raw_page.get("page_role") or "unspecified"),
                emotional_state=str(raw_page.get("emotional_state") or ""),
                key_event=str(raw_page.get("key_event") or ""),
                page_turn_hook=str(raw_page.get("page_turn_hook") or ""),
                style_notes=str(raw_page.get("style_notes") or ""),
            )
        )
    return pages


def normalize_panels(raw_panels: Any, character_names: dict[str, str], page_index: int) -> list[Panel]:
    if not isinstance(raw_panels, list) or not raw_panels:
        raw_panels = [
            {
                "index": 1,
                "beat": "承接本页剧情重点。",
                "characters": list(character_names.keys())[:1],
                "visual_brief": "中景，角色位于画面中心，背景清晰交代场景。",
                "dialogue_draft": "",
            }
        ]
    panels: list[Panel] = []
    for panel_index, raw in enumerate(raw_panels[:6], start=1):
        if not isinstance(raw, dict):
            continue
        names = raw.get("characters", [])
        if not isinstance(names, list):
            names = []
        character_ids = [character_names[name] for name in names if name in character_names]
        panels.append(
            Panel(
                index=int(raw.get("index") or panel_index),
                beat=str(raw.get("beat") or f"第 {page_index} 页第 {panel_index} 格剧情。"),
                characters=character_ids,
                visual_brief=str(raw.get("visual_brief") or "漫画分镜画面，人物动作和场景明确。"),
                dialogue_draft=str(raw.get("dialogue_draft") or ""),
                panel_role=str(raw.get("panel_role") or "unspecified"),
                visual_focus=str(raw.get("visual_focus") or ""),
                must_show=raw.get("must_show", []),
                avoid_show=raw.get("avoid_show", []),
                camera=str(raw.get("camera") or "medium"),
                complexity=str(raw.get("complexity") or "standard"),
                pacing=str(raw.get("pacing") or ""),
                style_notes=str(raw.get("style_notes") or ""),
                manga_style_strategy=raw.get("manga_style_strategy") or None,
            )
        )
    if not panels:
        panels.append(
            Panel(
                index=1,
                beat=f"第 {page_index} 页剧情。",
                visual_brief="漫画分镜画面，人物动作和场景明确。",
                panel_role="unspecified",
            )
        )
    return panels


def find_indexed_item(items: list[Any], index: int) -> Optional[dict[str, Any]]:
    for item in items:
        if isinstance(item, dict) and int(item.get("index") or -1) == index:
            return item
    if 0 <= index - 1 < len(items) and isinstance(items[index - 1], dict):
        return items[index - 1]
    return None


def build_mock_project(request: PlanningRequest, model_name: str) -> Project:
    seed = request.source_text.strip().splitlines()[0][:28] or "未命名点子"
    characters = [
        Character(name="林夏", role="主角", description="行动力强，容易把灵感变成计划。"),
        Character(name="白澄", role="搭档", description="冷静细致，负责发现剧情里的矛盾。"),
    ]
    pages: list[Page] = []
    for page_index in range(1, request.target_pages + 1):
        panels = [
            Panel(
                index=1,
                beat=f"第 {page_index} 页开场，角色面对新的剧情节点。",
                characters=[characters[0].id],
                visual_brief="日漫风格中景，角色站在场景前景，表情明确，背景交代时间和地点。",
                dialogue_draft="林夏：我们从这里开始吧。",
                panel_role="establish_location" if page_index == 1 else "advance_action",
                visual_focus="角色面对新的剧情节点",
                must_show=["林夏", "场景前景"],
                avoid_show=["复杂装饰", "无关路人"],
                camera="medium",
                complexity="standard",
                pacing="dialogue",
            ),
            Panel(
                index=2,
                beat="搭档指出冲突或下一步行动。",
                characters=[characters[0].id, characters[1].id],
                visual_brief="双人对话分镜，轻微仰角，画面留出对白气泡位置。",
                dialogue_draft="白澄：先把问题拆开，别急。",
                panel_role="reaction",
                visual_focus="搭档指出下一步行动",
                must_show=["白澄", "林夏反应"],
                avoid_show=["复杂背景"],
                camera="medium",
                complexity="standard",
                pacing="dialogue",
            ),
        ]
        pages.append(
            Page(
                index=page_index,
                summary=f"围绕“{seed}”推进第 {page_index} 个节拍。",
                panels=panels,
                page_role="setup" if page_index == 1 else "transition",
                emotional_state="轻松期待" if page_index == 1 else "持续推进",
                key_event=f"第 {page_index} 个关键事件",
                page_turn_hook="下一格出现新的反应。" if page_index == 1 else "",
                style_notes="彩色插画，背景简洁",
            )
        )
    return Project(
        title=f"{seed} 漫画草案",
        summary=f"由 {model_name} 规划的本地漫画脚本草案，围绕输入内容拆成可编辑页面和分镜。",
        source_input_type=request.input_type,
        source_text=request.source_text,
        characters=characters,
        pages=pages,
    )
