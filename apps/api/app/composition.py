from typing import Optional

from app.schemas import Page, PageCompositionState, PageTemplateId, PanelSlot, Project


class PageCompositionError(RuntimeError):
    pass


PAGE_TEMPLATES: dict[PageTemplateId, list[dict[str, object]]] = {
    "single": [
        {"slot_id": "slot_1", "x": 0.03, "y": 0.03, "width": 0.94, "height": 0.94, "order": 1},
    ],
    "two-vertical": [
        {"slot_id": "slot_1", "x": 0.03, "y": 0.03, "width": 0.94, "height": 0.455, "order": 1},
        {"slot_id": "slot_2", "x": 0.03, "y": 0.515, "width": 0.94, "height": 0.455, "order": 2},
    ],
    "three-top-wide": [
        {"slot_id": "slot_1", "x": 0.03, "y": 0.03, "width": 0.94, "height": 0.46, "order": 1},
        {"slot_id": "slot_2", "x": 0.515, "y": 0.52, "width": 0.455, "height": 0.45, "order": 2},
        {"slot_id": "slot_3", "x": 0.03, "y": 0.52, "width": 0.455, "height": 0.45, "order": 3},
    ],
    "four-grid": [
        {"slot_id": "slot_1", "x": 0.515, "y": 0.03, "width": 0.455, "height": 0.455, "order": 1},
        {"slot_id": "slot_2", "x": 0.03, "y": 0.03, "width": 0.455, "height": 0.455, "order": 2},
        {"slot_id": "slot_3", "x": 0.515, "y": 0.515, "width": 0.455, "height": 0.455, "order": 3},
        {"slot_id": "slot_4", "x": 0.03, "y": 0.515, "width": 0.455, "height": 0.455, "order": 4},
    ],
    "five-mixed": [
        {"slot_id": "slot_1", "x": 0.515, "y": 0.03, "width": 0.455, "height": 0.28, "order": 1},
        {"slot_id": "slot_2", "x": 0.03, "y": 0.03, "width": 0.455, "height": 0.28, "order": 2},
        {"slot_id": "slot_3", "x": 0.03, "y": 0.34, "width": 0.94, "height": 0.32, "order": 3},
        {"slot_id": "slot_4", "x": 0.515, "y": 0.69, "width": 0.455, "height": 0.28, "order": 4},
        {"slot_id": "slot_5", "x": 0.03, "y": 0.69, "width": 0.455, "height": 0.28, "order": 5},
    ],
    "six-grid": [
        {"slot_id": "slot_1", "x": 0.515, "y": 0.03, "width": 0.455, "height": 0.293, "order": 1},
        {"slot_id": "slot_2", "x": 0.03, "y": 0.03, "width": 0.455, "height": 0.293, "order": 2},
        {"slot_id": "slot_3", "x": 0.515, "y": 0.353, "width": 0.455, "height": 0.293, "order": 3},
        {"slot_id": "slot_4", "x": 0.03, "y": 0.353, "width": 0.455, "height": 0.293, "order": 4},
        {"slot_id": "slot_5", "x": 0.515, "y": 0.677, "width": 0.455, "height": 0.293, "order": 5},
        {"slot_id": "slot_6", "x": 0.03, "y": 0.677, "width": 0.455, "height": 0.293, "order": 6},
    ],
}


def get_page(project: Project, page_id: str) -> Optional[Page]:
    return next((page for page in project.pages if page.id == page_id), None)


def default_template_id(panel_count: int) -> PageTemplateId:
    if panel_count <= 1:
        return "single"
    if panel_count == 2:
        return "two-vertical"
    if panel_count == 3:
        return "three-top-wide"
    if panel_count == 4:
        return "four-grid"
    if panel_count == 5:
        return "five-mixed"
    return "six-grid"


def build_default_composition(project: Project, page: Page) -> PageCompositionState:
    template_id = default_template_id(len(page.panels))
    panels_by_order = sorted(page.panels, key=lambda panel: panel.index)
    slots: list[PanelSlot] = []
    for index, slot_template in enumerate(PAGE_TEMPLATES[template_id]):
        panel = panels_by_order[index] if index < len(panels_by_order) else None
        slots.append(
            PanelSlot(
                slot_id=str(slot_template["slot_id"]),
                panel_id=panel.id if panel else None,
                x=float(slot_template["x"]),
                y=float(slot_template["y"]),
                width=float(slot_template["width"]),
                height=float(slot_template["height"]),
                order=int(slot_template["order"]),
            )
        )
    return PageCompositionState(project_id=project.id, page_id=page.id, template_id=template_id, slots=slots)


def validate_composition_state(project: Project, page: Page, state: PageCompositionState) -> None:
    if state.project_id != project.id:
        raise PageCompositionError("页面合成状态的项目 ID 不一致。")
    if state.page_id != page.id:
        raise PageCompositionError("页面合成状态的页面 ID 不一致。")
    if state.template_id not in PAGE_TEMPLATES:
        raise PageCompositionError("页面模板不存在。")
    panel_ids = {panel.id for panel in page.panels}
    for slot in state.slots:
        if slot.panel_id and slot.panel_id not in panel_ids:
            raise PageCompositionError("页面合成状态引用了不存在的分镜格。")
