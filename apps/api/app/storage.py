import json
import sqlite3
from pathlib import Path
from typing import Optional

from app.schemas import (
    ComfyUIConfig,
    ControlAsset,
    GenerationTask,
    LoraAsset,
    LoraAssetCreate,
    LoraAssetUpdate,
    LoraStatus,
    PanelCandidate,
    PanelGuidance,
    PlanningSnapshot,
    Project,
    ProjectSummary,
    ReferenceAsset,
    StoryboardRefinement,
    WorkflowTemplate,
    WorkflowTemplateCreate,
    WorkflowTemplateUpdate,
    LLMConfig,
    PageCompositionState,
    now_iso,
)
from app.settings import settings


def database_path() -> Path:
    path = settings.database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def project_dir(project_id: str) -> Path:
    path = settings.data_dir / project_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def panel_candidates_dir(project_id: str, panel_id: str) -> Path:
    path = project_dir(project_id) / "panels" / panel_id / "candidates"
    path.mkdir(parents=True, exist_ok=True)
    return path


def panel_masks_dir(project_id: str, panel_id: str) -> Path:
    path = project_dir(project_id) / "panels" / panel_id / "masks"
    path.mkdir(parents=True, exist_ok=True)
    return path


def reference_assets_dir(project_id: str) -> Path:
    path = project_dir(project_id) / "references"
    path.mkdir(parents=True, exist_ok=True)
    return path


def control_assets_dir(project_id: str, panel_id: Optional[str] = None) -> Path:
    path = project_dir(project_id) / "controls"
    if panel_id:
        path = path / panel_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def thumbnails_dir(project_id: str) -> Path:
    path = project_dir(project_id) / "thumbnails"
    path.mkdir(parents=True, exist_ok=True)
    return path


def project_exports_dir(project_id: str) -> Path:
    path = project_dir(project_id) / "exports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(database_path())
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                base_url TEXT NOT NULL,
                model TEXT NOT NULL,
                api_key TEXT
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS planning_snapshots (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS comfyui_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                payload TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS lora_assets (
                id TEXT PRIMARY KEY,
                file_path TEXT NOT NULL UNIQUE,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS workflow_templates (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS generation_tasks (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                panel_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS panel_candidates (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                panel_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS page_compositions (
                project_id TEXT NOT NULL,
                page_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(project_id, page_id)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS storyboard_refinements (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                page_id TEXT NOT NULL,
                source_panel_id TEXT,
                status TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS reference_assets (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS control_assets (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                panel_id TEXT,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS panel_guidance (
                project_id TEXT NOT NULL,
                panel_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(project_id, panel_id)
            )
            """
        )


def get_llm_config() -> Optional[LLMConfig]:
    initialize_database()
    with connect() as connection:
        row = connection.execute("SELECT base_url, model, api_key FROM llm_config WHERE id = 1").fetchone()
    if row is None:
        return None
    return LLMConfig(base_url=row["base_url"], model=row["model"], api_key=row["api_key"])


def save_llm_config(config: LLMConfig) -> LLMConfig:
    initialize_database()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO llm_config (id, base_url, model, api_key)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                base_url = excluded.base_url,
                model = excluded.model,
                api_key = excluded.api_key
            """,
            (config.base_url, config.model, config.api_key),
        )
    return config


def save_project(project: Project) -> Project:
    initialize_database()
    project.updated_at = now_iso()
    payload = project.model_dump_json()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO projects (id, payload, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (project.id, payload, project.created_at, project.updated_at),
        )
    return project


def get_project(project_id: str) -> Optional[Project]:
    initialize_database()
    with connect() as connection:
        row = connection.execute("SELECT payload FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        return None
    return Project.model_validate(json.loads(row["payload"]))


def list_projects() -> list[ProjectSummary]:
    initialize_database()
    with connect() as connection:
        rows = connection.execute("SELECT payload FROM projects ORDER BY updated_at DESC").fetchall()
    projects = [Project.model_validate(json.loads(row["payload"])) for row in rows]
    return [
        ProjectSummary(
            id=project.id,
            title=project.title,
            summary=project.summary,
            page_count=len(project.pages),
            character_count=len(project.characters),
            updated_at=project.updated_at,
        )
        for project in projects
    ]


def save_snapshot(snapshot: PlanningSnapshot) -> PlanningSnapshot:
    initialize_database()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO planning_snapshots (id, project_id, payload, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (snapshot.id, snapshot.project_id, snapshot.model_dump_json(), snapshot.created_at),
        )
    return snapshot


def list_snapshots(project_id: str) -> list[PlanningSnapshot]:
    initialize_database()
    with connect() as connection:
        rows = connection.execute(
            "SELECT payload FROM planning_snapshots WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
    return [PlanningSnapshot.model_validate(json.loads(row["payload"])) for row in rows]


def get_snapshot(project_id: str, snapshot_id: str) -> Optional[PlanningSnapshot]:
    initialize_database()
    with connect() as connection:
        row = connection.execute(
            "SELECT payload FROM planning_snapshots WHERE project_id = ? AND id = ?",
            (project_id, snapshot_id),
        ).fetchone()
    if row is None:
        return None
    return PlanningSnapshot.model_validate(json.loads(row["payload"]))


def get_comfyui_config() -> Optional[ComfyUIConfig]:
    initialize_database()
    with connect() as connection:
        row = connection.execute("SELECT payload FROM comfyui_config WHERE id = 1").fetchone()
    if row is None:
        return None
    return ComfyUIConfig.model_validate(json.loads(row["payload"]))


def save_comfyui_config(config: ComfyUIConfig) -> ComfyUIConfig:
    initialize_database()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO comfyui_config (id, payload)
            VALUES (1, ?)
            ON CONFLICT(id) DO UPDATE SET payload = excluded.payload
            """,
            (config.model_dump_json(),),
        )
    return config


def lora_status_for_path(file_path: str) -> LoraStatus:
    return "ready" if Path(file_path).expanduser().exists() else "missing"


def create_lora_asset(payload: LoraAssetCreate) -> LoraAsset:
    initialize_database()
    asset = LoraAsset(
        display_name=payload.display_name,
        file_path=payload.file_path,
        scope=payload.scope,
        trigger_words=payload.trigger_words,
        weight_model=payload.weight_model,
        weight_clip=payload.weight_clip,
        notes=payload.notes,
        status=lora_status_for_path(payload.file_path),
    )
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO lora_assets (id, file_path, payload, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (asset.id, asset.file_path, asset.model_dump_json(), asset.created_at, asset.updated_at),
        )
    return asset


def list_lora_assets() -> list[LoraAsset]:
    initialize_database()
    with connect() as connection:
        rows = connection.execute("SELECT payload FROM lora_assets ORDER BY updated_at DESC").fetchall()
    return [LoraAsset.model_validate(json.loads(row["payload"])) for row in rows]


def get_lora_asset(asset_id: str) -> Optional[LoraAsset]:
    initialize_database()
    with connect() as connection:
        row = connection.execute("SELECT payload FROM lora_assets WHERE id = ?", (asset_id,)).fetchone()
    if row is None:
        return None
    return LoraAsset.model_validate(json.loads(row["payload"]))


def update_lora_asset(asset_id: str, payload: LoraAssetUpdate) -> Optional[LoraAsset]:
    asset = get_lora_asset(asset_id)
    if asset is None:
        return None
    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(asset, key, value)
    asset.status = lora_status_for_path(asset.file_path)
    asset.updated_at = now_iso()
    with connect() as connection:
        connection.execute(
            "UPDATE lora_assets SET file_path = ?, payload = ?, updated_at = ? WHERE id = ?",
            (asset.file_path, asset.model_dump_json(), asset.updated_at, asset.id),
        )
    return asset


def delete_lora_asset(asset_id: str) -> bool:
    initialize_database()
    with connect() as connection:
        cursor = connection.execute("DELETE FROM lora_assets WHERE id = ?", (asset_id,))
    return cursor.rowcount > 0


def save_workflow_template(template: WorkflowTemplate) -> WorkflowTemplate:
    initialize_database()
    template.updated_at = now_iso()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO workflow_templates (id, payload, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (template.id, template.model_dump_json(), template.created_at, template.updated_at),
        )
    return template


def create_workflow_template(payload: WorkflowTemplateCreate) -> WorkflowTemplate:
    template = WorkflowTemplate(
        name=payload.name,
        kind=payload.kind,
        workflow_json=payload.workflow_json,
        mappings=payload.mappings,
        capabilities=payload.capabilities,
    )
    return save_workflow_template(template)


def list_workflow_templates() -> list[WorkflowTemplate]:
    initialize_database()
    with connect() as connection:
        rows = connection.execute("SELECT payload FROM workflow_templates ORDER BY updated_at DESC").fetchall()
    return [WorkflowTemplate.model_validate(json.loads(row["payload"])) for row in rows]


def get_workflow_template(template_id: str) -> Optional[WorkflowTemplate]:
    initialize_database()
    with connect() as connection:
        row = connection.execute("SELECT payload FROM workflow_templates WHERE id = ?", (template_id,)).fetchone()
    if row is None:
        return None
    return WorkflowTemplate.model_validate(json.loads(row["payload"]))


def update_workflow_template(template_id: str, payload: WorkflowTemplateUpdate) -> Optional[WorkflowTemplate]:
    template = get_workflow_template(template_id)
    if template is None:
        return None
    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(template, key, value)
    return save_workflow_template(template)


def save_generation_task(task: GenerationTask) -> GenerationTask:
    initialize_database()
    task.updated_at = now_iso()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO generation_tasks (id, project_id, panel_id, payload, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (task.id, task.project_id, task.panel_id, task.model_dump_json(), task.created_at, task.updated_at),
        )
    return task


def get_generation_task(task_id: str) -> Optional[GenerationTask]:
    initialize_database()
    with connect() as connection:
        row = connection.execute("SELECT payload FROM generation_tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        return None
    return GenerationTask.model_validate(json.loads(row["payload"]))


def list_generation_tasks(project_id: str, panel_id: Optional[str] = None) -> list[GenerationTask]:
    initialize_database()
    if panel_id:
        sql = "SELECT payload FROM generation_tasks WHERE project_id = ? AND panel_id = ? ORDER BY created_at DESC"
        params = (project_id, panel_id)
    else:
        sql = "SELECT payload FROM generation_tasks WHERE project_id = ? ORDER BY created_at DESC"
        params = (project_id,)
    with connect() as connection:
        rows = connection.execute(sql, params).fetchall()
    return [GenerationTask.model_validate(json.loads(row["payload"])) for row in rows]


def save_panel_candidate(candidate: PanelCandidate) -> PanelCandidate:
    initialize_database()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO panel_candidates (id, project_id, panel_id, payload, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (candidate.id, candidate.project_id, candidate.panel_id, candidate.model_dump_json(), candidate.created_at),
        )
    return candidate


def get_panel_candidate(candidate_id: str) -> Optional[PanelCandidate]:
    initialize_database()
    with connect() as connection:
        row = connection.execute("SELECT payload FROM panel_candidates WHERE id = ?", (candidate_id,)).fetchone()
    if row is None:
        return None
    return PanelCandidate.model_validate(json.loads(row["payload"]))


def list_panel_candidates(project_id: str, panel_id: str) -> list[PanelCandidate]:
    initialize_database()
    with connect() as connection:
        rows = connection.execute(
            "SELECT payload FROM panel_candidates WHERE project_id = ? AND panel_id = ? ORDER BY created_at ASC",
            (project_id, panel_id),
        ).fetchall()
    return [PanelCandidate.model_validate(json.loads(row["payload"])) for row in rows]


def set_panel_selected_candidate(project: Project, panel_id: str, candidate_id: str) -> Optional[Project]:
    found = False
    for page in project.pages:
        for panel in page.panels:
            if panel.id == panel_id:
                panel.selected_candidate_id = candidate_id
                found = True
                break
    if not found:
        return None
    return save_project(project)


def get_page_composition(project_id: str, page_id: str) -> Optional[PageCompositionState]:
    initialize_database()
    with connect() as connection:
        row = connection.execute(
            "SELECT payload FROM page_compositions WHERE project_id = ? AND page_id = ?",
            (project_id, page_id),
        ).fetchone()
    if row is None:
        return None
    return PageCompositionState.model_validate(json.loads(row["payload"]))


def save_page_composition(state: PageCompositionState) -> PageCompositionState:
    initialize_database()
    state.updated_at = now_iso()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO page_compositions (project_id, page_id, payload, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(project_id, page_id) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (state.project_id, state.page_id, state.model_dump_json(), state.updated_at),
        )
    return state


def delete_page_composition(project_id: str, page_id: str) -> bool:
    initialize_database()
    with connect() as connection:
        cursor = connection.execute(
            "DELETE FROM page_compositions WHERE project_id = ? AND page_id = ?",
            (project_id, page_id),
        )
    return cursor.rowcount > 0


def save_storyboard_refinement(refinement: StoryboardRefinement) -> StoryboardRefinement:
    initialize_database()
    refinement.updated_at = now_iso()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO storyboard_refinements (id, project_id, page_id, source_panel_id, status, payload, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (
                refinement.id,
                refinement.project_id,
                refinement.page_id,
                refinement.source_panel_id,
                refinement.status,
                refinement.model_dump_json(),
                refinement.created_at,
                refinement.updated_at,
            ),
        )
    return refinement


def get_storyboard_refinement(project_id: str, refinement_id: str) -> Optional[StoryboardRefinement]:
    initialize_database()
    with connect() as connection:
        row = connection.execute(
            "SELECT payload FROM storyboard_refinements WHERE project_id = ? AND id = ?",
            (project_id, refinement_id),
        ).fetchone()
    if row is None:
        return None
    return StoryboardRefinement.model_validate(json.loads(row["payload"]))


def list_storyboard_refinements(project_id: str) -> list[StoryboardRefinement]:
    initialize_database()
    with connect() as connection:
        rows = connection.execute(
            "SELECT payload FROM storyboard_refinements WHERE project_id = ? ORDER BY updated_at DESC",
            (project_id,),
        ).fetchall()
    return [StoryboardRefinement.model_validate(json.loads(row["payload"])) for row in rows]


def save_reference_asset(asset: ReferenceAsset) -> ReferenceAsset:
    initialize_database()
    asset.updated_at = now_iso()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO reference_assets (id, project_id, payload, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (asset.id, asset.project_id, asset.model_dump_json(), asset.created_at, asset.updated_at),
        )
    return asset


def get_reference_asset(project_id: str, asset_id: str) -> Optional[ReferenceAsset]:
    initialize_database()
    with connect() as connection:
        row = connection.execute(
            "SELECT payload FROM reference_assets WHERE project_id = ? AND id = ?",
            (project_id, asset_id),
        ).fetchone()
    if row is None:
        return None
    return ReferenceAsset.model_validate(json.loads(row["payload"]))


def list_reference_assets(project_id: str) -> list[ReferenceAsset]:
    initialize_database()
    with connect() as connection:
        rows = connection.execute(
            "SELECT payload FROM reference_assets WHERE project_id = ? ORDER BY updated_at DESC",
            (project_id,),
        ).fetchall()
    return [ReferenceAsset.model_validate(json.loads(row["payload"])) for row in rows]


def delete_reference_asset(project_id: str, asset_id: str) -> bool:
    initialize_database()
    with connect() as connection:
        cursor = connection.execute(
            "DELETE FROM reference_assets WHERE project_id = ? AND id = ?",
            (project_id, asset_id),
        )
    return cursor.rowcount > 0


def save_control_asset(asset: ControlAsset) -> ControlAsset:
    initialize_database()
    asset.updated_at = now_iso()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO control_assets (id, project_id, panel_id, payload, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                panel_id = excluded.panel_id,
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (asset.id, asset.project_id, asset.panel_id, asset.model_dump_json(), asset.created_at, asset.updated_at),
        )
    return asset


def get_control_asset(project_id: str, asset_id: str) -> Optional[ControlAsset]:
    initialize_database()
    with connect() as connection:
        row = connection.execute(
            "SELECT payload FROM control_assets WHERE project_id = ? AND id = ?",
            (project_id, asset_id),
        ).fetchone()
    if row is None:
        return None
    return ControlAsset.model_validate(json.loads(row["payload"]))


def list_control_assets(project_id: str, panel_id: Optional[str] = None) -> list[ControlAsset]:
    initialize_database()
    if panel_id:
        sql = "SELECT payload FROM control_assets WHERE project_id = ? AND panel_id = ? ORDER BY updated_at DESC"
        params = (project_id, panel_id)
    else:
        sql = "SELECT payload FROM control_assets WHERE project_id = ? ORDER BY updated_at DESC"
        params = (project_id,)
    with connect() as connection:
        rows = connection.execute(sql, params).fetchall()
    return [ControlAsset.model_validate(json.loads(row["payload"])) for row in rows]


def delete_control_asset(project_id: str, asset_id: str) -> bool:
    initialize_database()
    with connect() as connection:
        cursor = connection.execute(
            "DELETE FROM control_assets WHERE project_id = ? AND id = ?",
            (project_id, asset_id),
        )
    return cursor.rowcount > 0


def save_panel_guidance(project_id: str, guidance: PanelGuidance) -> PanelGuidance:
    initialize_database()
    guidance.updated_at = now_iso()
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO panel_guidance (project_id, panel_id, payload, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(project_id, panel_id) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (project_id, guidance.panel_id, guidance.model_dump_json(), guidance.updated_at),
        )
    return guidance


def get_panel_guidance(project_id: str, panel_id: str) -> Optional[PanelGuidance]:
    initialize_database()
    with connect() as connection:
        row = connection.execute(
            "SELECT payload FROM panel_guidance WHERE project_id = ? AND panel_id = ?",
            (project_id, panel_id),
        ).fetchone()
    if row is None:
        return None
    return PanelGuidance.model_validate(json.loads(row["payload"]))


def list_panel_guidance(project_id: str) -> list[PanelGuidance]:
    initialize_database()
    with connect() as connection:
        rows = connection.execute(
            "SELECT payload FROM panel_guidance WHERE project_id = ? ORDER BY updated_at DESC",
            (project_id,),
        ).fetchall()
    return [PanelGuidance.model_validate(json.loads(row["payload"])) for row in rows]
