PAGE_ROLES = ["unspecified", "setup", "escalation", "payoff", "transition"]
PANEL_ROLES = [
    "unspecified",
    "establish_location",
    "advance_action",
    "reaction",
    "object_focus",
    "silent_pause",
    "transition",
    "suspense",
    "emotion",
    "dialogue",
    "relationship",
    "payoff",
]
CAMERA_TYPES = ["wide", "medium", "close_up", "back_view", "object_close_up", "empty_shot", "low_angle", "high_angle"]
COMPLEXITY_LEVELS = ["simple", "standard", "detail"]


def load_sample_guidance_pack() -> dict[str, object]:
    return {
        "source": "extracted_text",
        "requires_sample_images": False,
        "page_roles": PAGE_ROLES,
        "panel_roles": PANEL_ROLES,
        "camera_types": CAMERA_TYPES,
        "complexity_levels": COMPLEXITY_LEVELS,
        "page_rules": [
            "先定义本页功能、关键事件、情绪状态和页尾钩子，再写分镜格。",
            "一页可以包含空景、停顿格或物件格，服务情绪和翻页节奏。",
            "关键台词和情绪因果优先，背景装饰只在必要时出现。",
        ],
        "panel_rules": [
            "一格优先承担一个主要视觉任务。",
            "复杂动作可以拆成动作起点、发言、反应和沉默格。",
            "心理活动可以转成眼神、手部、脚步、背影、手机或道具特写。",
            "简单格压缩背景和装饰，保留主体、动作、镜头和必要道具。",
        ],
        "few_shots": [
            {
                "name": "dialogue_split",
                "source": "训练员称赞房间整洁，奇宝微笑回应。",
                "panels": [
                    {"panel_role": "advance_action", "visual_focus": "训练员发言", "complexity": "simple"},
                    {"panel_role": "reaction", "visual_focus": "奇宝微笑反应", "complexity": "simple"},
                    {"panel_role": "dialogue", "visual_focus": "奇宝回应", "complexity": "simple"},
                ],
            },
            {
                "name": "doorbell_closeup",
                "source": "训练员按门铃。",
                "panel": {
                    "panel_role": "object_focus",
                    "visual_focus": "门铃按钮",
                    "camera": "object_close_up",
                    "must_show": ["手指按下门铃按钮", "门铃按钮"],
                    "avoid_show": ["完整室内", "两人同框", "复杂装饰"],
                    "complexity": "simple",
                },
            },
            {
                "name": "hallway_back_view",
                "source": "训练员来到公寓门口。",
                "panel": {
                    "panel_role": "establish_location",
                    "visual_focus": "训练员背影和公寓门",
                    "camera": "back_view",
                    "must_show": ["训练员背影", "公寓门", "门牌"],
                    "avoid_show": ["正脸特写", "奇宝出场", "夸张装饰"],
                    "complexity": "simple",
                },
            },
        ],
    }
