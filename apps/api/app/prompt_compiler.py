import re
from typing import Optional

from app.assets import NOOBAI_XL_PRESET, get_model_preset
from app.schemas import LoraBinding, Panel, Project, PromptSnapshot
from app.storage import get_lora_asset


def compile_panel_prompt(project: Project, panel: Panel, seed: int, width: int, height: int) -> PromptSnapshot:
    preset_id = project.asset_bindings.model_preset_id or NOOBAI_XL_PRESET.id
    preset = get_model_preset(preset_id) or NOOBAI_XL_PRESET
    panel_characters = visible_panel_characters(project, panel)
    manga_style_strategy = panel.manga_style_strategy or project.manga_style_strategy

    character_triggers: list[str] = []
    character_loras: list[LoraBinding] = []
    for character in panel_characters:
        binding = find_character_lora(project, character.id)
        if binding is not None:
            character_loras.append(binding)
            character_triggers.extend(binding.trigger_words)
        else:
            character_triggers.extend(character_prompt_tags(character.name, character.aliases))

    style_triggers: list[str] = []
    for binding in project.asset_bindings.style_loras:
        style_triggers.extend(binding.trigger_words)

    positive_parts = [
        preset.positive_prefix,
        compile_style_prompt(manga_style_strategy),
        *character_triggers,
        *style_triggers,
        compile_visibility_prompt(panel_characters),
        compile_metadata_prompt(panel, {character.name for character in panel_characters}),
        compile_visual_prompt(panel.visual_brief, {character.name for character in panel_characters}, panel.avoid_show),
    ]
    positive_prompt = join_prompt_parts(positive_parts)
    lora_bindings = [*character_loras, *project.asset_bindings.style_loras]

    negative_prompt = compile_negative_prompt(preset.negative_prompt, panel_characters, panel, manga_style_strategy)

    return PromptSnapshot(
        visual_brief=panel.visual_brief,
        positive_prompt=positive_prompt,
        negative_prompt=negative_prompt,
        model_preset_id=preset.id,
        character_triggers=character_triggers,
        style_triggers=style_triggers,
        lora_bindings=lora_bindings,
        width=width,
        height=height,
        seed=seed,
        panel_role=panel.panel_role,
        visual_focus=panel.visual_focus,
        must_show=panel.must_show,
        avoid_show=panel.avoid_show,
        camera=panel.camera,
        complexity=panel.complexity,
        manga_style_strategy=manga_style_strategy,
    )


def find_character_lora(project: Project, character_id: str) -> Optional[LoraBinding]:
    for binding in project.asset_bindings.character_loras:
        if binding.character_id == character_id:
            asset = get_lora_asset(binding.lora.asset_id)
            if asset is not None:
                trigger_words = binding.lora.trigger_words or asset.trigger_words
                return LoraBinding(
                    asset_id=asset.id,
                    trigger_words=trigger_words,
                    weight_model=binding.lora.weight_model,
                    weight_clip=binding.lora.weight_clip,
                )
    return None


def visible_panel_characters(project: Project, panel: Panel):
    characters_by_id = {character.id: character for character in project.characters}
    panel_characters = [characters_by_id[character_id] for character_id in panel.characters if character_id in characters_by_id]
    if len(panel_characters) <= 1:
        return panel_characters

    focus_text = "\n".join([panel.visual_focus, *panel.must_show]).lower()
    focused = matching_characters(panel_characters, focus_text)
    if focused:
        return focused

    prompt_text = f"{panel.beat}\n{panel.visual_brief}\n{panel.dialogue_draft}".lower()
    matched = matching_characters(panel_characters, prompt_text)

    emphasized = []
    for character in panel_characters:
        names = [character.name, *character.aliases]
        if any(name and f"突出{name}".lower() in prompt_text for name in names):
            emphasized.append(character)
    if emphasized:
        return emphasized

    group_cues = ["两人", "二人", "一起", "all characters", "both characters", "two characters"]
    if matched or not any(cue in prompt_text for cue in group_cues):
        return matched or panel_characters
    return panel_characters


def matching_characters(panel_characters, text: str):
    matched = []
    for character in panel_characters:
        names = [character.name, *character.aliases]
        if any(name and name.lower() in text for name in names):
            matched.append(character)
    return matched


def character_prompt_tags(name: str, aliases: list[str]) -> list[str]:
    known_tags = {
        "训练员": ["1boy", "solo male", "adult man", "short black hair", "trainer", "neat casual clothes", "no horse ears", "no horse tail"],
        "菱钻奇宝": [
            "hishi miracle \\(umamusume\\)",
            "hishi miracle (umamusume)",
            "1girl",
            "horse ears",
            "horse tail",
            "blue striped white ear covers",
            "yellow ear ornament",
            "yellow hair ribbon",
            "yellow hairclip",
            "short twintails",
        ],
    }
    if name in known_tags:
        return known_tags[name]
    return aliases or [name]


def compile_visibility_prompt(panel_characters) -> str:
    if panel_characters:
        return ""
    return "object focus, scenery, no face, no portrait, no horse ears, no horse tail"


def compile_style_prompt(strategy: str) -> str:
    if strategy == "monochrome_manga":
        return (
            "single manga panel, monochrome manga, clean lineart, screen tone, white margin, "
            "Japanese manga style, no panel borders, no speech bubble text"
        )
    return "single scene, one image, Japanese anime style, visual novel cg, finished illustration, no panel borders"


def compile_metadata_prompt(panel: Panel, visible_character_names: Optional[set[str]] = None) -> str:
    parts: list[str] = []
    if panel.must_show:
        parts.append("must show: " + ", ".join(panel.must_show))
    if panel.visual_focus:
        parts.append(f"visual focus: {panel.visual_focus}")
    parts.append(camera_prompt(panel.camera))
    if panel.complexity == "simple":
        parts.append("simple background, focused composition, minimal props, one clear subject")
    elif panel.complexity == "detail":
        parts.append("detailed environment, clear background context")
    if panel.panel_role == "object_focus":
        parts.append("object focus")
    if panel.panel_role == "silent_pause":
        parts.append("quiet pause, no dialogue text")
    translated = compile_visual_prompt("，".join([*panel.must_show, panel.visual_focus]), visible_character_names or set(), panel.avoid_show)
    return join_prompt_parts([translated, *parts])


def camera_prompt(camera: str) -> str:
    camera_tags = {
        "wide": "wide shot",
        "medium": "medium shot",
        "close_up": "close-up",
        "back_view": "from behind, back view",
        "object_close_up": "object close-up, close-up",
        "empty_shot": "empty shot, scenery",
        "low_angle": "low angle",
        "high_angle": "high angle",
    }
    return camera_tags.get(camera, "medium shot")


def compile_visual_prompt(visual_brief: str, visible_character_names: set[str], avoid_show: Optional[list[str]] = None) -> str:
    translated_tags: list[str] = []
    avoid_text = " ".join(avoid_show or [])
    phrase_tags = [
        ("全景走廊", ["wide shot", "apartment hallway", "empty corridor", "one point perspective"]),
        ("走廊", ["apartment hallway", "indoor corridor"]),
        ("训练员背影", ["1boy", "adult man", "trainer", "from behind", "back view"]),
        ("背影", ["from behind", "back view"]),
        ("阳光", ["sunlight", "soft light", "bright highlights"]),
        ("窗户", ["window light"]),
        ("明亮光斑", ["dappled sunlight", "light spots on floor"]),
        ("干净整洁", ["clean interior", "tidy background"]),
        ("墙壁浅色", ["light colored wall"]),
        ("低角度", ["low angle"]),
        ("纵深感", ["strong perspective", "depth of field"]),
        ("特写", ["close-up"]),
        ("鞋", ["shoes", "feet focus"]),
        ("枯叶", ["withered leaf", "fallen leaf"]),
        ("高光", ["highlight"]),
        ("中景", ["medium shot"]),
        ("门牌", ["door plate", "apartment number plate"]),
        ("欢迎", ["welcome sticker"]),
        ("贴纸", ["sticker"]),
        ("背景虚化", ["blurred background", "depth of field"]),
        ("门底部缝隙", ["bottom of door", "door gap", "low angle close-up"]),
        ("门缝", ["door gap"]),
        ("暗红色光线", ["dim red light", "ominous red glow"]),
        ("红色光线", ["red light"]),
        ("门框", ["door frame"]),
        ("灰尘", ["dust"]),
        ("门铃", ["doorbell button"]),
        ("按钮", ["button"]),
        ("手指按下", ["finger pressing button", "hand close-up"]),
        ("手指", ["hand close-up"]),
        ("表情期待", ["expectant expression"]),
        ("门外视角", ["outside apartment door", "exterior doorway view", "back view"]),
        ("门内暖光透出", ["warm light from inside", "soft warm lighting"]),
        ("门内视角", ["view from inside doorway", "interior point of view"]),
        ("门把手", ["door handle"]),
        ("门缝逐渐扩大", ["opening door", "door gap widening"]),
        ("玄关", ["apartment entrance", "genkan"]),
        ("鞋柜", ["shoe cabinet"]),
        ("装饰画", ["framed wall art"]),
        ("花瓶", ["vase"]),
        ("镜头平视", ["eye level shot"]),
        ("构图居中", ["centered composition"]),
        ("训练员站在门前", ["solo", "1boy", "adult man", "trainer", "back view", "standing in front of closed apartment door"]),
        ("手刚离开门铃", ["right hand pressing doorbell button", "doorbell button", "close-up hand near doorbell"]),
        ("门打开", ["open front door", "doorway", "greeting at doorway"]),
        ("门完全打开", ["open front door", "doorway", "standing in doorway"]),
        (
            "奇宝站在门内",
            [
                "solo",
                "1girl",
                "hishi miracle \\(umamusume\\)",
                "blue striped white ear covers",
                "yellow ear ornament",
                "standing inside doorway",
                "looking at viewer",
            ],
        ),
        (
            "奇宝",
            [
                "hishi miracle \\(umamusume\\)",
                "1girl",
                "horse ears",
                "horse tail",
                "blue striped white ear covers",
                "yellow ear ornament",
                "yellow hair ribbon",
                "short twintails",
            ],
        ),
        ("围裙", ["apron"]),
        ("锅铲", ["spatula"]),
        ("月牙", ["closed eyes", "happy smile"]),
        ("笑容灿烂", ["bright smile", "happy expression"]),
        ("笑容", ["smile"]),
        ("客厅", ["living room"]),
        ("厨房", ["kitchen"]),
        ("暖色调", ["warm lighting", "cozy interior"]),
        ("沙发", ["sofa"]),
        ("居家连衣裙", ["casual home dress"]),
        ("双手交握", ["hands clasped"]),
        ("笑容温暖", ["warm smile", "gentle expression"]),
        ("训练员微微弯腰", ["adult man", "trainer", "slightly bowing"]),
        ("微微弯腰", ["slightly bowing"]),
        ("公文包", ["briefcase"]),
        ("打招呼", ["waving hand"]),
        ("温和微笑", ["gentle smile"]),
        ("表情惊喜", ["surprised expression"]),
        ("暖色灯光", ["warm interior lighting"]),
        ("挂钟", ["wall clock"]),
        ("从训练员背后", ["over the shoulder shot", "from behind male"]),
        ("略高角度", ["slightly high angle"]),
        ("欢迎姿态", ["welcoming pose"]),
    ]
    for phrase, tags in phrase_tags:
        if phrase in {"奇宝站在门内", "奇宝"} and "菱钻奇宝" not in visible_character_names:
            continue
        if "突出奇宝" in visual_brief and ("训练员" in phrase or "从训练员" in phrase):
            continue
        if phrase in avoid_text:
            continue
        if phrase in visual_brief:
            translated_tags.extend(tags)

    normalized_brief = normalize_visual_brief(visual_brief)
    if not translated_tags:
        return normalized_brief
    if is_cjk_heavy(normalized_brief):
        return ", ".join(dedupe(translated_tags))
    return ", ".join([*dedupe(translated_tags), normalized_brief])


def compile_negative_prompt(base_negative_prompt: str, panel_characters, panel: Optional[Panel] = None, strategy: str = "color_illustration") -> str:
    negative_tags = [base_negative_prompt]
    character_names = {character.name for character in panel_characters}
    if not character_names:
        negative_tags.append("1girl, girl, woman, female, 1boy, boy, man, male, face, portrait, horse ears, horse tail")
    if character_names == {"训练员"}:
        negative_tags.append("1girl, girl, woman, female, horse ears, horse tail")
    if character_names == {"菱钻奇宝"}:
        negative_tags.append("1boy, boy, man, male")
    if panel is not None:
        negative_tags.extend(panel.avoid_show)
        if panel.complexity == "simple":
            negative_tags.append("full body, complex background, crowd, extra objects, clutter")
        if panel.camera in {"close_up", "object_close_up"}:
            negative_tags.append("full body, wide shot, multiple people")
    if strategy == "monochrome_manga":
        negative_tags.append("colorful, full color, painterly, thick paint, photorealistic, 3d")
    return join_prompt_parts(negative_tags)


def dedupe(values: list[str]) -> list[str]:
    seen = set()
    result = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def join_prompt_parts(parts: list[str]) -> str:
    tags = []
    for part in parts:
        if not part:
            continue
        tags.extend(tag.strip() for tag in part.split(",") if tag.strip())
    return ", ".join(dedupe(tags))


def normalize_visual_brief(visual_brief: str) -> str:
    return visual_brief.replace("，", ", ").replace("。", "").strip()


def is_cjk_heavy(text: str) -> bool:
    if not text:
        return False
    cjk_count = len(re.findall(r"[\u3400-\u9fff]", text))
    return cjk_count >= 6
