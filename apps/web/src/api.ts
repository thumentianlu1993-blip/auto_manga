export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export type InputType = "idea" | "novel";
export type MangaStyleStrategy = "color_illustration" | "monochrome_manga";
export type PageRole = "unspecified" | "setup" | "escalation" | "payoff" | "transition";
export type PanelRole =
  | "unspecified"
  | "establish_location"
  | "advance_action"
  | "reaction"
  | "object_focus"
  | "silent_pause"
  | "transition"
  | "suspense"
  | "emotion"
  | "dialogue"
  | "relationship"
  | "payoff";
export type CameraType = "wide" | "medium" | "close_up" | "back_view" | "object_close_up" | "empty_shot" | "low_angle" | "high_angle";
export type PanelComplexity = "simple" | "standard" | "detail";

export type LLMConfig = {
  base_url: string;
  model: string;
  api_key?: string;
};

export type ComfyUIConfig = {
  base_url: string;
  reachable: boolean;
  last_checked_at?: string | null;
  device_summary?: string | null;
  error_message?: string | null;
  node_capabilities?: {
    load_image: boolean;
    ip_adapter: boolean;
    controlnet: boolean;
    available_node_types: string[];
  } | null;
};

export type ModelPreset = {
  id: string;
  name: string;
  base_model: string;
  prompt_style: "tags" | "natural_language";
  positive_prefix: string;
  negative_prompt: string;
  sampler_candidates: string[];
  steps_range: number[];
  cfg_range: number[];
  size_presets: string[];
};

export type LoraScope = "character" | "style";

export type LoraAsset = {
  id: string;
  display_name: string;
  file_path: string;
  scope: LoraScope;
  trigger_words: string[];
  weight_model: number;
  weight_clip: number;
  notes: string;
  status: "ready" | "missing";
  created_at: string;
  updated_at: string;
};

export type LoraBinding = {
  asset_id: string;
  trigger_words: string[];
  weight_model: number;
  weight_clip: number;
};

export type ProjectLoraBindings = {
  model_preset_id?: string | null;
  character_loras: Array<{ character_id: string; lora: LoraBinding }>;
  style_loras: LoraBinding[];
};

export type WorkflowMapping = {
  field: string;
  node_id: string;
  input_name: string;
  required: boolean;
};

export type WorkflowTemplate = {
  id: string;
  name: string;
  kind: "txt2img" | "img2img" | "inpaint";
  workflow_json: Record<string, unknown>;
  mappings: WorkflowMapping[];
  capabilities: string[];
  is_usable: boolean;
  missing_fields: string[];
  created_at: string;
  updated_at: string;
};

export type ReferenceAsset = {
  id: string;
  project_id: string;
  scope: "character" | "costume" | "scene" | "style";
  source: "uploaded" | "generated" | "candidate" | "extracted";
  image_path: string;
  thumbnail_path?: string | null;
  label: string;
  tags: string[];
  notes: string;
  character_id?: string | null;
  scene_key?: string | null;
  source_candidate_id?: string | null;
  locked: boolean;
  created_at: string;
  updated_at: string;
};

export type ControlAsset = {
  id: string;
  project_id: string;
  panel_id?: string | null;
  kind: "layout" | "scribble" | "canny" | "lineart" | "depth" | "openpose" | "mask";
  source: "auto_layout" | "uploaded" | "scene_master" | "candidate_extract" | "manual_edit";
  image_path: string;
  source_image_path?: string | null;
  source_candidate_id?: string | null;
  default_strength: number;
  processor_settings: Record<string, unknown>;
  status: "draft" | "accepted" | "rejected";
  created_at: string;
  updated_at: string;
};

export type PanelGuidance = {
  panel_id: string;
  reference_asset_ids: string[];
  control_asset_ids: string[];
  workflow_template_id?: string | null;
  generation_mode: "txt2img" | "img2img" | "inpaint";
  weights: Record<string, number>;
  control_enabled: boolean;
  prompt_override?: string | null;
  negative_prompt_override?: string | null;
  notes: string;
  updated_at: string;
};

export type GuidanceSnapshot = {
  workflow_template_id?: string | null;
  generation_mode: "txt2img" | "img2img" | "inpaint";
  reference_assets: ReferenceAsset[];
  control_assets: ControlAsset[];
  weights: Record<string, number>;
  control_enabled: boolean;
  prompt_override?: string | null;
  negative_prompt_override?: string | null;
  created_at: string;
};

export type PromptSnapshot = {
  visual_brief: string;
  positive_prompt: string;
  negative_prompt: string;
  model_preset_id: string;
  character_triggers: string[];
  style_triggers: string[];
  lora_bindings: LoraBinding[];
  width: number;
  height: number;
  seed: number;
  panel_role: PanelRole;
  visual_focus: string;
  must_show: string[];
  avoid_show: string[];
  camera: CameraType;
  complexity: PanelComplexity;
  manga_style_strategy: MangaStyleStrategy;
};

export type PanelCandidate = {
  id: string;
  project_id: string;
  page_id: string;
  panel_id: string;
  image_path: string;
  thumbnail_path?: string | null;
  seed: number;
  prompt_snapshot: PromptSnapshot;
  workflow_id: string;
  comfy_prompt_id: string;
  generation_type: "txt2img" | "inpaint";
  parent_candidate_id?: string | null;
  mask_path?: string | null;
  mask_metadata?: {
    mask_path: string;
    source_width: number;
    source_height: number;
    mask_width: number;
    mask_height: number;
    brush_size: number;
  } | null;
  inpaint_instruction?: string | null;
  guidance_snapshot?: GuidanceSnapshot | null;
  created_at: string;
};

export type PageTemplateId = "single" | "two-vertical" | "three-top-wide" | "four-grid" | "five-mixed" | "six-grid";

export type PanelSlot = {
  slot_id: string;
  panel_id?: string | null;
  x: number;
  y: number;
  width: number;
  height: number;
  crop_mode: "cover" | "contain";
  order: number;
};

export type TextObject = {
  id: string;
  kind: "dialogue" | "thought" | "narration" | "sfx";
  text: string;
  writing_mode: "horizontal" | "vertical";
  x: number;
  y: number;
  width: number;
  height: number;
  font_size: number;
  z_index: number;
  style_preset: string;
  tail_target?: { slot_id: string; x: number; y: number } | null;
};

export type PageCompositionState = {
  project_id: string;
  page_id: string;
  page_width: number;
  page_height: number;
  template_id: PageTemplateId;
  reading_direction: "rtl";
  slots: PanelSlot[];
  text_objects: TextObject[];
  updated_at: string;
};

export type GenerationTask = {
  id: string;
  project_id: string;
  page_id: string;
  panel_id: string;
  workflow_id: string;
  status: "pending" | "queued" | "running" | "succeeded" | "failed";
  requested_count: number;
  succeeded_count: number;
  failed_count: number;
  candidate_ids: string[];
  comfy_prompt_ids: string[];
  error_message?: string | null;
  guidance_snapshot?: GuidanceSnapshot | null;
  created_at: string;
  updated_at: string;
};

export type Character = {
  id: string;
  name: string;
  aliases: string[];
  role: string;
  description: string;
};

export type Panel = {
  id: string;
  index: number;
  beat: string;
  characters: string[];
  visual_brief: string;
  dialogue_draft: string;
  selected_candidate_id?: string | null;
  guidance?: PanelGuidance | null;
  panel_role: PanelRole;
  visual_focus: string;
  must_show: string[];
  avoid_show: string[];
  camera: CameraType;
  complexity: PanelComplexity;
  pacing: string;
  style_notes: string;
  manga_style_strategy?: MangaStyleStrategy | null;
};

export type Page = {
  id: string;
  index: number;
  summary: string;
  page_role: PageRole;
  emotional_state: string;
  key_event: string;
  page_turn_hook: string;
  style_notes: string;
  panels: Panel[];
};

export type Project = {
  id: string;
  title: string;
  summary: string;
  source_input_type: InputType;
  source_text: string;
  manga_style_strategy: MangaStyleStrategy;
  characters: Character[];
  pages: Page[];
  asset_bindings: ProjectLoraBindings;
  active_snapshot_id?: string | null;
  created_at: string;
  updated_at: string;
};

export type StoryboardSuggestionKind =
  | "can_keep"
  | "can_split"
  | "visual_risk"
  | "dialogue_density"
  | "pacing"
  | "simplification";

export type StoryboardSuggestion = {
  id: string;
  kind: StoryboardSuggestionKind;
  message: string;
  panel_index?: number | null;
  alternative_summary: string;
};

export type StoryboardRefinement = {
  id: string;
  project_id: string;
  page_id: string;
  source_panel_id?: string | null;
  scope: "page" | "panel";
  status: "draft" | "accepted" | "abandoned";
  source_summary: string;
  candidate_panels: Panel[];
  suggestions: StoryboardSuggestion[];
  created_at: string;
  updated_at: string;
};

export type StoryboardRefinementActionResponse = {
  refinement: StoryboardRefinement;
  project?: Project | null;
};

export type ProjectSummary = {
  id: string;
  title: string;
  summary: string;
  page_count: number;
  character_count: number;
  updated_at: string;
};

export async function requestJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers
    }
  });
  if (!response.ok) {
    let message = `请求失败：${response.status}`;
    try {
      const data = await response.json();
      message = formatApiError(data, message);
    } catch {
      // Keep the status message when the backend does not return JSON.
    }
    throw new Error(message);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export async function requestBlob(path: string): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}${path}`);
  if (!response.ok) {
    let message = `请求失败：${response.status}`;
    try {
      const data = await response.json();
      message = formatApiError(data, message);
    } catch {
      // Keep the status message when the backend does not return JSON.
    }
    throw new Error(message);
  }
  return response.blob();
}

export function formatApiError(data: unknown, fallback: string) {
  if (!data || typeof data !== "object" || !("detail" in data)) {
    return fallback;
  }
  const detail = (data as { detail?: unknown }).detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (!item || typeof item !== "object") {
          return "";
        }
        const record = item as { loc?: unknown; msg?: unknown };
        const field = Array.isArray(record.loc) ? record.loc.map(String).join(".") : "";
        const msg = typeof record.msg === "string" ? record.msg : "";
        if (field && msg) {
          return `${field}: ${msg}`;
        }
        return msg;
      })
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join("；");
    }
  }
  return fallback;
}

export const api = {
  getConfig: () => requestJson<LLMConfig | null>("/llm/config"),
  saveConfig: (config: LLMConfig) =>
    requestJson<LLMConfig>("/llm/config", { method: "PUT", body: JSON.stringify(config) }),
  testConfig: () => requestJson<{ ok: boolean; message: string; model: string }>("/llm/test", { method: "POST" }),
  getComfyConfig: () => requestJson<ComfyUIConfig | null>("/comfyui/config"),
  saveComfyConfig: (config: Pick<ComfyUIConfig, "base_url">) =>
    requestJson<ComfyUIConfig>("/comfyui/config", { method: "PUT", body: JSON.stringify(config) }),
  checkComfyConfig: () => requestJson<ComfyUIConfig>("/comfyui/check", { method: "POST" }),
  listModelPresets: () => requestJson<ModelPreset[]>("/model-presets"),
  listLoraAssets: () => requestJson<LoraAsset[]>("/lora-assets"),
  createLoraAsset: (payload: {
    display_name: string;
    file_path: string;
    scope: LoraScope;
    trigger_words: string[];
    weight_model: number;
    weight_clip: number;
    notes: string;
  }) => requestJson<LoraAsset>("/lora-assets", { method: "POST", body: JSON.stringify(payload) }),
  listWorkflows: () => requestJson<WorkflowTemplate[]>("/workflows"),
  createWorkflow: (payload: {
    name: string;
    kind: "txt2img" | "img2img" | "inpaint";
    workflow_json: Record<string, unknown>;
    mappings: WorkflowMapping[];
    capabilities?: string[];
  }) => requestJson<WorkflowTemplate>("/workflows", { method: "POST", body: JSON.stringify(payload) }),
  listProjects: () => requestJson<ProjectSummary[]>("/projects"),
  getProject: (projectId: string) => requestJson<Project>(`/projects/${projectId}`),
  createProject: (payload: { input_type: InputType; source_text: string; target_pages: number }) =>
    requestJson<Project>("/planning/projects", { method: "POST", body: JSON.stringify(payload) }),
  saveProject: (project: Project) =>
    requestJson<Project>(`/projects/${project.id}`, { method: "PUT", body: JSON.stringify(project) }),
  saveProjectBindings: (projectId: string, bindings: ProjectLoraBindings) =>
    requestJson<Project>(`/projects/${projectId}/asset-bindings`, {
      method: "PUT",
      body: JSON.stringify(bindings)
    }),
  getPageComposition: (projectId: string, pageId: string) =>
    requestJson<PageCompositionState>(`/projects/${projectId}/pages/${pageId}/composition`),
  savePageComposition: (projectId: string, pageId: string, state: PageCompositionState) =>
    requestJson<PageCompositionState>(`/projects/${projectId}/pages/${pageId}/composition`, {
      method: "PUT",
      body: JSON.stringify(state)
    }),
  exportPagePng: (projectId: string, pageId: string, includeText = false) =>
    requestBlob(`/projects/${projectId}/pages/${pageId}/export.png?include_text=${includeText}`),
  exportProjectPagesZip: (projectId: string, includeText = false) =>
    requestBlob(`/projects/${projectId}/exports/pages.zip?include_text=${includeText}`),
  listReferenceAssets: (projectId: string) => requestJson<ReferenceAsset[]>(`/projects/${projectId}/reference-assets`),
  createReferenceAsset: (
    projectId: string,
    payload: {
      scope: ReferenceAsset["scope"];
      source: ReferenceAsset["source"];
      image_path: string;
      label?: string;
      tags?: string[];
      notes?: string;
      character_id?: string | null;
      scene_key?: string | null;
      locked?: boolean;
    }
  ) =>
    requestJson<ReferenceAsset>(`/projects/${projectId}/reference-assets`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  createReferenceAssetFromCandidate: (
    projectId: string,
    payload: {
      candidate_id: string;
      scope: ReferenceAsset["scope"];
      label?: string;
      tags?: string[];
      notes?: string;
      character_id?: string | null;
      scene_key?: string | null;
      locked?: boolean;
    }
  ) =>
    requestJson<ReferenceAsset>(`/projects/${projectId}/reference-assets/from-candidate`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  listControlAssets: (projectId: string, panelId?: string) =>
    requestJson<ControlAsset[]>(`/projects/${projectId}/control-assets${panelId ? `?panel_id=${panelId}` : ""}`),
  createControlAsset: (
    projectId: string,
    payload: {
      panel_id?: string | null;
      kind: ControlAsset["kind"];
      source: ControlAsset["source"];
      image_path: string;
      default_strength?: number;
      processor_settings?: Record<string, unknown>;
    }
  ) =>
    requestJson<ControlAsset>(`/projects/${projectId}/control-assets`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  acceptControlAsset: (projectId: string, assetId: string) =>
    requestJson<ControlAsset>(`/projects/${projectId}/control-assets/${assetId}/accept`, { method: "POST" }),
  rejectControlAsset: (projectId: string, assetId: string) =>
    requestJson<ControlAsset>(`/projects/${projectId}/control-assets/${assetId}/reject`, { method: "POST" }),
  generateControlAssetDraft: (
    projectId: string,
    pageId: string,
    panelId: string,
    payload: {
      kind: ControlAsset["kind"];
      width?: number;
      height?: number;
      source_candidate_id?: string | null;
      processor_settings?: Record<string, unknown>;
    }
  ) =>
    requestJson<ControlAsset>(`/projects/${projectId}/pages/${pageId}/panels/${panelId}/control-assets/generate`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  getPanelGuidance: (projectId: string, panelId: string) =>
    requestJson<PanelGuidance>(`/projects/${projectId}/panels/${panelId}/guidance`),
  savePanelGuidance: (projectId: string, panelId: string, guidance: PanelGuidance) =>
    requestJson<PanelGuidance>(`/projects/${projectId}/panels/${panelId}/guidance`, {
      method: "PUT",
      body: JSON.stringify(guidance)
    }),
  generatePanelCandidates: (
    projectId: string,
    pageId: string,
    panelId: string,
    payload: { count: number; workflow_id?: string | null; width?: number; height?: number }
  ) =>
    requestJson<GenerationTask>(`/projects/${projectId}/pages/${pageId}/panels/${panelId}/generation-tasks`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  listPanelCandidates: (projectId: string, panelId: string) =>
    requestJson<PanelCandidate[]>(`/projects/${projectId}/panels/${panelId}/candidates`),
  selectPanelCandidate: (projectId: string, panelId: string, candidateId: string) =>
    requestJson<Project>(`/projects/${projectId}/panels/${panelId}/selected-candidate`, {
      method: "PUT",
      body: JSON.stringify({ candidate_id: candidateId })
    }),
  inpaintPanelCandidate: (
    projectId: string,
    pageId: string,
    panelId: string,
    payload: {
      mask_data_url: string;
      inpaint_instruction: string;
      workflow_id?: string | null;
      brush_size: number;
      source_width: number;
      source_height: number;
      width?: number;
      height?: number;
    }
  ) =>
    requestJson<GenerationTask>(`/projects/${projectId}/pages/${pageId}/panels/${panelId}/inpaint-tasks`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  listStoryboardRefinements: (projectId: string) =>
    requestJson<StoryboardRefinement[]>(`/projects/${projectId}/storyboard-refinements`),
  createPageStoryboardRefinement: (projectId: string, pageId: string) =>
    requestJson<StoryboardRefinement>(`/projects/${projectId}/pages/${pageId}/storyboard-refinements`, {
      method: "POST"
    }),
  createPanelStoryboardRefinement: (projectId: string, pageId: string, panelId: string) =>
    requestJson<StoryboardRefinement>(`/projects/${projectId}/pages/${pageId}/panels/${panelId}/storyboard-refinements`, {
      method: "POST"
    }),
  updateStoryboardRefinement: (projectId: string, refinementId: string, candidatePanels: Panel[]) =>
    requestJson<StoryboardRefinement>(`/projects/${projectId}/storyboard-refinements/${refinementId}`, {
      method: "PUT",
      body: JSON.stringify({ candidate_panels: candidatePanels })
    }),
  acceptStoryboardRefinement: (projectId: string, refinementId: string) =>
    requestJson<StoryboardRefinementActionResponse>(`/projects/${projectId}/storyboard-refinements/${refinementId}/accept`, {
      method: "POST"
    }),
  abandonStoryboardRefinement: (projectId: string, refinementId: string) =>
    requestJson<StoryboardRefinementActionResponse>(`/projects/${projectId}/storyboard-refinements/${refinementId}/abandon`, {
      method: "POST"
    }),
  regenerateProject: (projectId: string, targetPages: number) =>
    requestJson<Project>(`/projects/${projectId}/regenerate`, {
      method: "POST",
      body: JSON.stringify({ target_pages: targetPages })
    })
};

export function projectAssetUrl(projectId: string, imagePath: string) {
  return `${API_BASE_URL}/projects/${projectId}/assets/${imagePath}`;
}
