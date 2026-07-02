SAMPLE_NOVEL_FRAGMENT = """
训练员站在公寓门口，确认门牌后按下门铃。
他想称赞奇宝一个人生活也能把房间收拾得很好。
门内传来轻快脚步声，门缝里透出暖光。
""".strip()

COMPLEX_DIALOGUE_PANEL = {
    "beat": "训练员称赞房间整洁，奇宝微笑回应。",
    "characters": ["训练员", "菱钻奇宝"],
    "visual_brief": "玄关里能看到鞋柜、装饰画、厨房、客厅、围裙、锅铲和两人的表情。",
    "dialogue_draft": "训练员：真干净啊，你一个人打理得这么好。奇宝：嘿嘿，毕竟要独立生活嘛。",
}

DOORBELL_CLOSEUP_PANEL = {
    "beat": "训练员按下门铃。",
    "characters": ["训练员"],
    "visual_brief": "只需要训练员的手、门铃按钮和门边一小块墙面。",
    "must_show": ["手指按下门铃按钮", "门铃按钮"],
    "avoid_show": ["完整室内", "两人同框", "复杂装饰"],
}

HALLWAY_BACK_VIEW_PANEL = {
    "beat": "训练员来到奇宝家门口。",
    "characters": ["训练员"],
    "visual_brief": "从训练员背后看向公寓门，门牌清晰。",
    "must_show": ["训练员背影", "公寓门", "门牌"],
    "avoid_show": ["正脸特写", "奇宝出场", "夸张装饰"],
}
