from typing import Optional

from app.assets import NOOBAI_XL_PRESET, get_model_preset
from app.schemas import LoraBinding, Panel, Project, PromptSnapshot
from app.storage import get_lora_asset


def compile_panel_prompt(project: Project, panel: Panel, seed: int, width: int, height: int) -> PromptSnapshot:
    preset_id = project.asset_bindings.model_preset_id or NOOBAI_XL_PRESET.id
    preset = get_model_preset(preset_id) or NOOBAI_XL_PRESET
    panel_characters = visible_panel_characters(project, panel)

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
        "manga panel, anime illustration, clean lineart, cinematic composition",
        *character_triggers,
        *style_triggers,
        compile_visual_prompt(panel.visual_brief),
    ]
    positive_prompt = join_prompt_parts(positive_parts)
    lora_bindings = [*character_loras, *project.asset_bindings.style_loras]

    negative_prompt = compile_negative_prompt(preset.negative_prompt, panel_characters)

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

    prompt_text = f"{panel.beat}\n{panel.visual_brief}".lower()
    matched = []
    for character in panel_characters:
        names = [character.name, *character.aliases]
        if any(name and name.lower() in prompt_text for name in names):
            matched.append(character)

    focused = []
    for character in matched:
        names = [character.name, *character.aliases]
        if any(name and f"突出{name}".lower() in prompt_text for name in names):
            focused.append(character)
    if focused:
        return focused

    group_cues = ["两人", "二人", "一起", "all characters", "both characters", "two characters"]
    if matched or not any(cue in prompt_text for cue in group_cues):
        return matched or panel_characters
    return panel_characters


def character_prompt_tags(name: str, aliases: list[str]) -> list[str]:
    known_tags = {
        "训练员": ["1boy", "adult man", "trainer", "neat casual clothes"],
        "菱钻奇宝": ["hishi miracle (umamusume)", "hishi miracle", "horse ears", "horse tail"],
    }
    if name in known_tags:
        return known_tags[name]
    return aliases or [name]


def compile_visual_prompt(visual_brief: str) -> str:
    translated_tags: list[str] = []
    phrase_tags = [
        ("门外视角", ["outside apartment door", "exterior doorway view", "back view"]),
        ("门内暖光透出", ["warm light from inside", "soft warm lighting"]),
        ("玄关", ["apartment entrance", "genkan"]),
        ("鞋柜", ["shoe cabinet"]),
        ("装饰画", ["framed wall art"]),
        ("镜头平视", ["eye level shot"]),
        ("构图居中", ["centered composition"]),
        ("训练员站在门前", ["solo", "1boy", "adult man", "trainer", "back view", "standing in front of closed apartment door"]),
        ("手刚离开门铃", ["right hand pressing doorbell button", "doorbell button", "close-up hand near doorbell"]),
        ("门打开", ["open front door", "doorway", "greeting at doorway"]),
        ("奇宝站在门内", ["solo", "1girl", "hishi miracle (umamusume)", "standing inside doorway", "looking at viewer"]),
        ("居家连衣裙", ["casual home dress"]),
        ("双手交握", ["hands clasped"]),
        ("笑容温暖", ["warm smile", "gentle expression"]),
        ("训练员微微弯腰", ["adult man", "trainer", "slightly bowing"]),
        ("表情惊喜", ["surprised expression"]),
        ("暖色灯光", ["warm interior lighting"]),
        ("挂钟", ["wall clock"]),
        ("从训练员背后", ["over the shoulder shot", "from behind male"]),
        ("略高角度", ["slightly high angle"]),
        ("欢迎姿态", ["welcoming pose"]),
    ]
    for phrase, tags in phrase_tags:
        if "突出奇宝" in visual_brief and ("训练员" in phrase or "从训练员" in phrase):
            continue
        if phrase in visual_brief:
            translated_tags.extend(tags)

    normalized_brief = normalize_visual_brief(visual_brief)
    if not translated_tags:
        return normalized_brief
    return ", ".join([*dedupe(translated_tags), normalized_brief])


def compile_negative_prompt(base_negative_prompt: str, panel_characters) -> str:
    negative_tags = [base_negative_prompt]
    character_names = {character.name for character in panel_characters}
    if character_names == {"训练员"}:
        negative_tags.append("1girl, girl, woman, female, horse ears, horse tail")
    if character_names == {"菱钻奇宝"}:
        negative_tags.append("1boy, boy, man, male")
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
