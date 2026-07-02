import { PointerEvent, useEffect, useMemo, useRef, useState } from "react";
import "./App.css";
import {
  api,
  projectAssetUrl,
  type Character,
  type ComfyUIConfig,
  type ControlAsset,
  type GenerationTask,
  type InputType,
  type LLMConfig,
  type LoraAsset,
  type LoraScope,
  type MangaStyleStrategy,
  type ModelPreset,
  type Panel,
  type PanelCandidate,
  type PanelGuidance,
  type PageRole,
  type PanelComplexity,
  type PanelRole,
  type CameraType,
  type Page,
  type PageCompositionState,
  type PageTemplateId,
  type PanelSlot,
  type Project,
  type ProjectLoraBindings,
  type ProjectSummary,
  type StoryboardRefinement,
  type TextObject,
  type WorkflowTemplate
} from "./api";

const emptyConfig: LLMConfig = {
  base_url: "http://127.0.0.1:11434/v1",
  model: "qwen3:8b",
  api_key: ""
};

const emptyComfyConfig: ComfyUIConfig = {
  base_url: "http://127.0.0.1:8188",
  reachable: false
};

const emptyBindings: ProjectLoraBindings = {
  model_preset_id: null,
  character_loras: [],
  style_loras: []
};

type InpaintPayload = {
  maskDataUrl: string;
  instruction: string;
  brushSize: number;
  sourceWidth: number;
  sourceHeight: number;
  width: number;
  height: number;
};

const compositionTemplates: Record<PageTemplateId, Omit<PanelSlot, "panel_id" | "crop_mode">[]> = {
  single: [{ slot_id: "slot_1", x: 0.03, y: 0.03, width: 0.94, height: 0.94, order: 1 }],
  "two-vertical": [
    { slot_id: "slot_1", x: 0.03, y: 0.03, width: 0.94, height: 0.455, order: 1 },
    { slot_id: "slot_2", x: 0.03, y: 0.515, width: 0.94, height: 0.455, order: 2 }
  ],
  "three-top-wide": [
    { slot_id: "slot_1", x: 0.03, y: 0.03, width: 0.94, height: 0.46, order: 1 },
    { slot_id: "slot_2", x: 0.515, y: 0.52, width: 0.455, height: 0.45, order: 2 },
    { slot_id: "slot_3", x: 0.03, y: 0.52, width: 0.455, height: 0.45, order: 3 }
  ],
  "four-grid": [
    { slot_id: "slot_1", x: 0.515, y: 0.03, width: 0.455, height: 0.455, order: 1 },
    { slot_id: "slot_2", x: 0.03, y: 0.03, width: 0.455, height: 0.455, order: 2 },
    { slot_id: "slot_3", x: 0.515, y: 0.515, width: 0.455, height: 0.455, order: 3 },
    { slot_id: "slot_4", x: 0.03, y: 0.515, width: 0.455, height: 0.455, order: 4 }
  ],
  "five-mixed": [
    { slot_id: "slot_1", x: 0.515, y: 0.03, width: 0.455, height: 0.28, order: 1 },
    { slot_id: "slot_2", x: 0.03, y: 0.03, width: 0.455, height: 0.28, order: 2 },
    { slot_id: "slot_3", x: 0.03, y: 0.34, width: 0.94, height: 0.32, order: 3 },
    { slot_id: "slot_4", x: 0.515, y: 0.69, width: 0.455, height: 0.28, order: 4 },
    { slot_id: "slot_5", x: 0.03, y: 0.69, width: 0.455, height: 0.28, order: 5 }
  ],
  "six-grid": [
    { slot_id: "slot_1", x: 0.515, y: 0.03, width: 0.455, height: 0.293, order: 1 },
    { slot_id: "slot_2", x: 0.03, y: 0.03, width: 0.455, height: 0.293, order: 2 },
    { slot_id: "slot_3", x: 0.515, y: 0.353, width: 0.455, height: 0.293, order: 3 },
    { slot_id: "slot_4", x: 0.03, y: 0.353, width: 0.455, height: 0.293, order: 4 },
    { slot_id: "slot_5", x: 0.515, y: 0.677, width: 0.455, height: 0.293, order: 5 },
    { slot_id: "slot_6", x: 0.03, y: 0.677, width: 0.455, height: 0.293, order: 6 }
  ]
};

const templateLabels: Record<PageTemplateId, string> = {
  single: "1 格整页",
  "two-vertical": "2 格上下",
  "three-top-wide": "3 格上宽",
  "four-grid": "4 格网格",
  "five-mixed": "5 格混排",
  "six-grid": "6 格网格"
};

const mangaStyleLabels: Record<MangaStyleStrategy, string> = {
  color_illustration: "彩色插画",
  monochrome_manga: "黑白漫画"
};

const pageRoleOptions: Array<{ value: PageRole; label: string }> = [
  { value: "unspecified", label: "unspecified" },
  { value: "setup", label: "setup" },
  { value: "escalation", label: "escalation" },
  { value: "payoff", label: "payoff" },
  { value: "transition", label: "transition" }
];

const panelRoleOptions: Array<{ value: PanelRole; label: string }> = [
  { value: "unspecified", label: "unspecified" },
  { value: "establish_location", label: "establish_location" },
  { value: "advance_action", label: "advance_action" },
  { value: "reaction", label: "reaction" },
  { value: "object_focus", label: "object_focus" },
  { value: "silent_pause", label: "silent_pause" },
  { value: "transition", label: "transition" },
  { value: "suspense", label: "suspense" },
  { value: "emotion", label: "emotion" },
  { value: "dialogue", label: "dialogue" },
  { value: "relationship", label: "relationship" },
  { value: "payoff", label: "payoff" }
];

const cameraOptions: Array<{ value: CameraType; label: string }> = [
  { value: "wide", label: "wide" },
  { value: "medium", label: "medium" },
  { value: "close_up", label: "close_up" },
  { value: "back_view", label: "back_view" },
  { value: "object_close_up", label: "object_close_up" },
  { value: "empty_shot", label: "empty_shot" },
  { value: "low_angle", label: "low_angle" },
  { value: "high_angle", label: "high_angle" }
];

const complexityOptions: Array<{ value: PanelComplexity; label: string }> = [
  { value: "simple", label: "simple" },
  { value: "standard", label: "standard" },
  { value: "detail", label: "detail" }
];

export function App() {
  const [config, setConfig] = useState<LLMConfig>(emptyConfig);
  const [comfyConfig, setComfyConfig] = useState<ComfyUIConfig>(emptyComfyConfig);
  const [modelPresets, setModelPresets] = useState<ModelPreset[]>([]);
  const [loraAssets, setLoraAssets] = useState<LoraAsset[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowTemplate[]>([]);
  const [loraDraft, setLoraDraft] = useState({
    display_name: "",
    file_path: "",
    scope: "character" as LoraScope,
    trigger_words: "",
    weight_model: 0.8,
    weight_clip: 0.8,
    notes: ""
  });
  const [workflowDraft, setWorkflowDraft] = useState({
    name: "",
    kind: "txt2img" as "txt2img" | "inpaint",
    workflow_json: "{\n  \"1\": { \"inputs\": {} }\n}",
    mappings:
      '[\n  { "field": "positive_prompt", "node_id": "1", "input_name": "text", "required": true }\n]'
  });
  const [inputType, setInputType] = useState<InputType>("idea");
  const [sourceText, setSourceText] = useState("");
  const [targetPages, setTargetPages] = useState(15);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [candidateMap, setCandidateMap] = useState<Record<string, PanelCandidate[]>>({});
  const [taskMap, setTaskMap] = useState<Record<string, GenerationTask>>({});
  const [generationCounts, setGenerationCounts] = useState<Record<string, number>>({});
  const [compositionMap, setCompositionMap] = useState<Record<string, PageCompositionState>>({});
  const [includeTextLayer, setIncludeTextLayer] = useState(false);
  const [refinements, setRefinements] = useState<StoryboardRefinement[]>([]);
  const [activeCompositionPageId, setActiveCompositionPageId] = useState("");
  const [status, setStatus] = useState("准备就绪");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void loadInitialData();
  }, []);

  const pageCountLabel = useMemo(() => {
    if (!activeProject) {
      return "尚未生成";
    }
    return `${activeProject.pages.length} 页 / ${activeProject.characters.length} 个角色`;
  }, [activeProject]);

  const characterLoras = loraAssets.filter((asset) => asset.scope === "character");
  const styleLoras = loraAssets.filter((asset) => asset.scope === "style");
  const activeCompositionPage = activeProject?.pages.find((page) => page.id === activeCompositionPageId) ?? activeProject?.pages[0];
  const activeComposition = activeCompositionPage ? compositionMap[activeCompositionPage.id] : undefined;

  async function loadInitialData() {
    try {
      const [savedConfig, savedProjects, savedComfy, presets, loras, savedWorkflows] = await Promise.all([
        api.getConfig(),
        api.listProjects(),
        api.getComfyConfig(),
        api.listModelPresets(),
        api.listLoraAssets(),
        api.listWorkflows()
      ]);
      if (savedConfig) {
        setConfig(savedConfig);
      }
      if (savedComfy) {
        setComfyConfig(savedComfy);
      }
      setProjects(savedProjects);
      setModelPresets(presets);
      setLoraAssets(loras);
      setWorkflows(savedWorkflows);
      setError("");
    } catch (err) {
      setError(messageFromError(err));
    }
  }

  async function runAction(label: string, action: () => Promise<void>) {
    setBusy(true);
    setStatus(label);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(messageFromError(err));
    } finally {
      setBusy(false);
    }
  }

  async function saveConfig() {
    await runAction("正在保存模型配置", async () => {
      const saved = await api.saveConfig(config);
      setConfig(saved);
      setStatus("模型配置已保存");
    });
  }

  async function testConfig() {
    await runAction("正在测试模型连接", async () => {
      const result = await api.testConfig();
      setStatus(result.message);
    });
  }

  async function saveComfyConfig() {
    await runAction("正在保存 ComfyUI 配置", async () => {
      const saved = await api.saveComfyConfig({ base_url: comfyConfig.base_url });
      setComfyConfig(saved);
      setStatus("ComfyUI 配置已保存");
    });
  }

  async function checkComfyConfig() {
    await runAction("正在检查 ComfyUI", async () => {
      const checked = await api.checkComfyConfig();
      setComfyConfig(checked);
      setStatus(checked.reachable ? "ComfyUI 可用" : `ComfyUI 不可用：${checked.error_message ?? "未知错误"}`);
    });
  }

  async function createLoraAsset() {
    await runAction("正在登记 LoRA", async () => {
      const created = await api.createLoraAsset({
        ...loraDraft,
        trigger_words: splitWords(loraDraft.trigger_words),
        weight_model: Number(loraDraft.weight_model),
        weight_clip: Number(loraDraft.weight_clip)
      });
      setLoraAssets(await api.listLoraAssets());
      setLoraDraft({ ...loraDraft, display_name: "", file_path: "", trigger_words: "", notes: "" });
      setStatus(created.status === "missing" ? "LoRA 已登记，文件暂未找到" : "LoRA 已登记");
    });
  }

  async function createWorkflow() {
    await runAction("正在导入 workflow", async () => {
      const workflow_json = JSON.parse(workflowDraft.workflow_json) as Record<string, unknown>;
      const mappings = JSON.parse(workflowDraft.mappings);
      const created = await api.createWorkflow({
        name: workflowDraft.name,
        kind: workflowDraft.kind,
        workflow_json,
        mappings
      });
      setWorkflows(await api.listWorkflows());
      setStatus(created.is_usable ? "workflow 可用" : `workflow 缺少：${created.missing_fields.join(", ")}`);
    });
  }

  async function createProject() {
    await runAction("正在生成漫画脚本", async () => {
      const project = await api.createProject({
        input_type: inputType,
        source_text: sourceText,
        target_pages: targetPages
      });
      setActiveProject(project);
      setActiveCompositionPageId(project.pages[0]?.id ?? "");
      setCompositionMap({});
      setRefinements([]);
      setProjects(await api.listProjects());
      setStatus("漫画脚本已生成");
    });
  }

  async function openProject(projectId: string) {
    await runAction("正在打开项目", async () => {
      const [project, loadedRefinements] = await Promise.all([api.getProject(projectId), api.listStoryboardRefinements(projectId)]);
      setActiveProject(project);
      setActiveCompositionPageId(project.pages[0]?.id ?? "");
      setCompositionMap({});
      setCandidateMap({});
      setTaskMap({});
      setRefinements(loadedRefinements);
      setStatus("项目已打开");
    });
  }

  async function saveProject() {
    if (!activeProject) {
      return;
    }
    await runAction("正在保存编辑", async () => {
      const saved = await api.saveProject(activeProject);
      setActiveProject(saved);
      setProjects(await api.listProjects());
      setStatus("编辑已保存");
    });
  }

  async function saveAssetBindings() {
    if (!activeProject) {
      return;
    }
    await runAction("正在保存资产绑定", async () => {
      const saved = await api.saveProjectBindings(activeProject.id, activeProject.asset_bindings ?? emptyBindings);
      setActiveProject(saved);
      setStatus("资产绑定已保存");
    });
  }

  async function regenerateProject() {
    if (!activeProject) {
      return;
    }
    await runAction("正在重新生成", async () => {
      const regenerated = await api.regenerateProject(activeProject.id, activeProject.pages.length);
      setActiveProject(regenerated);
      setActiveCompositionPageId(regenerated.pages[0]?.id ?? "");
      setCompositionMap({});
      setRefinements(await api.listStoryboardRefinements(regenerated.id));
      setProjects(await api.listProjects());
      setStatus("已重新生成并保留快照");
    });
  }

  async function refinePage(pageId: string) {
    if (!activeProject) {
      return;
    }
    await runAction("正在细化页面分镜", async () => {
      const refinement = await api.createPageStoryboardRefinement(activeProject.id, pageId);
      setRefinements((current) => [refinement, ...current.filter((item) => item.id !== refinement.id)]);
      setStatus("页面分镜细化已生成");
    });
  }

  async function refinePanel(pageId: string, panelId: string) {
    if (!activeProject) {
      return;
    }
    await runAction("正在细化单格分镜", async () => {
      const refinement = await api.createPanelStoryboardRefinement(activeProject.id, pageId, panelId);
      setRefinements((current) => [refinement, ...current.filter((item) => item.id !== refinement.id)]);
      setStatus("单格分镜细化已生成");
    });
  }

  function updateRefinementCandidate(refinementId: string, panelId: string, patch: Partial<Panel>) {
    setRefinements((current) =>
      current.map((refinement) =>
        refinement.id === refinementId
          ? {
              ...refinement,
              candidate_panels: refinement.candidate_panels.map((panel) =>
                panel.id === panelId ? { ...panel, ...patch } : panel
              )
            }
          : refinement
      )
    );
  }

  async function saveRefinementDraft(refinement: StoryboardRefinement) {
    if (!activeProject) {
      return;
    }
    await runAction("正在保存细化候选", async () => {
      const saved = await api.updateStoryboardRefinement(activeProject.id, refinement.id, refinement.candidate_panels);
      setRefinements((current) => current.map((item) => (item.id === saved.id ? saved : item)));
      setStatus("细化候选已保存");
    });
  }

  async function acceptRefinement(refinement: StoryboardRefinement) {
    if (!activeProject) {
      return;
    }
    await runAction("正在接受分镜细化", async () => {
      const saved = await api.updateStoryboardRefinement(activeProject.id, refinement.id, refinement.candidate_panels);
      const result = await api.acceptStoryboardRefinement(activeProject.id, saved.id);
      if (result.project) {
        setActiveProject(result.project);
        setCompositionMap({});
      }
      setRefinements((current) => current.map((item) => (item.id === result.refinement.id ? result.refinement : item)));
      setStatus("分镜细化已接受");
    });
  }

  async function abandonRefinement(refinement: StoryboardRefinement) {
    if (!activeProject) {
      return;
    }
    await runAction("正在放弃分镜细化", async () => {
      const result = await api.abandonStoryboardRefinement(activeProject.id, refinement.id);
      setRefinements((current) => current.map((item) => (item.id === result.refinement.id ? result.refinement : item)));
      setStatus("分镜细化已放弃");
    });
  }

  async function loadPageComposition(pageId: string) {
    if (!activeProject) {
      return;
    }
    const page = activeProject.pages.find((item) => item.id === pageId);
    if (!page) {
      return;
    }
    await runAction("正在打开页面合成", async () => {
      const [composition, panelCandidates] = await Promise.all([
        api.getPageComposition(activeProject.id, pageId),
        Promise.all(page.panels.map((panel) => api.listPanelCandidates(activeProject.id, panel.id)))
      ]);
      setCompositionMap((current) => ({ ...current, [pageId]: composition }));
      setCandidateMap((current) => {
        const next = { ...current };
        page.panels.forEach((panel, index) => {
          next[panel.id] = panelCandidates[index];
        });
        return next;
      });
      setActiveCompositionPageId(pageId);
      setStatus("页面合成已打开");
    });
  }

  async function saveComposition(state: PageCompositionState) {
    if (!activeProject) {
      return;
    }
    await runAction("正在保存页面合成", async () => {
      const saved = await api.savePageComposition(activeProject.id, state.page_id, state);
      setCompositionMap((current) => ({ ...current, [saved.page_id]: saved }));
      setStatus("页面合成已保存");
    });
  }

  async function exportCurrentPagePng() {
    if (!activeProject || !activeCompositionPage) {
      return;
    }
    await runAction("正在导出当前页 PNG", async () => {
      const blob = await api.exportPagePng(activeProject.id, activeCompositionPage.id, includeTextLayer);
      downloadBlob(blob, `page-${String(activeCompositionPage.index).padStart(3, "0")}.png`);
      setStatus("当前页 PNG 已导出");
    });
  }

  async function exportProjectPngZip() {
    if (!activeProject) {
      return;
    }
    await runAction("正在导出全本 PNG", async () => {
      const blob = await api.exportProjectPagesZip(activeProject.id, includeTextLayer);
      downloadBlob(blob, "pages.zip");
      setStatus("全本 PNG 已导出");
    });
  }

  async function generatePanel(pageId: string, panelId: string) {
    if (!activeProject) {
      return;
    }
    await runAction("正在生成候选图", async () => {
      const task = await api.generatePanelCandidates(activeProject.id, pageId, panelId, {
        count: generationCounts[panelId] ?? 4
      });
      setTaskMap((current) => ({ ...current, [panelId]: task }));
      const [project, candidates] = await Promise.all([
        api.getProject(activeProject.id),
        api.listPanelCandidates(activeProject.id, panelId)
      ]);
      setActiveProject(project);
      setCandidateMap((current) => ({ ...current, [panelId]: candidates }));
      setStatus(`候选图生成完成：${task.succeeded_count} 成功 / ${task.failed_count} 失败`);
    });
  }

  async function selectCandidate(panelId: string, candidateId: string) {
    if (!activeProject) {
      return;
    }
    await runAction("正在选择候选图", async () => {
      const project = await api.selectPanelCandidate(activeProject.id, panelId, candidateId);
      setActiveProject(project);
      setStatus("候选图已选择");
    });
  }

  async function inpaintPanel(pageId: string, panelId: string, payload: InpaintPayload) {
    if (!activeProject) {
      return;
    }
    await runAction("正在局部重绘", async () => {
      const task = await api.inpaintPanelCandidate(activeProject.id, pageId, panelId, {
        mask_data_url: payload.maskDataUrl,
        inpaint_instruction: payload.instruction,
        brush_size: payload.brushSize,
        source_width: payload.sourceWidth,
        source_height: payload.sourceHeight,
        width: payload.width,
        height: payload.height
      });
      setTaskMap((current) => ({ ...current, [panelId]: task }));
      const [project, candidates] = await Promise.all([
        api.getProject(activeProject.id),
        api.listPanelCandidates(activeProject.id, panelId)
      ]);
      setActiveProject(project);
      setCandidateMap((current) => ({ ...current, [panelId]: candidates }));
      setStatus(task.status === "succeeded" ? "局部重绘完成" : `局部重绘失败：${task.error_message ?? "未知错误"}`);
    });
  }

  function updateProject(patch: Partial<Project>) {
    if (!activeProject) {
      return;
    }
    setActiveProject({ ...activeProject, ...patch });
  }

  function updateAssetBindings(bindings: ProjectLoraBindings) {
    updateProject({ asset_bindings: bindings });
  }

  function setModelPreset(presetId: string) {
    const bindings = currentBindings(activeProject);
    updateAssetBindings({ ...bindings, model_preset_id: presetId || null });
  }

  function setCharacterLora(characterId: string, assetId: string) {
    const bindings = currentBindings(activeProject);
    const remaining = bindings.character_loras.filter((binding) => binding.character_id !== characterId);
    const asset = loraAssets.find((item) => item.id === assetId);
    if (!asset) {
      updateAssetBindings({ ...bindings, character_loras: remaining });
      return;
    }
    updateAssetBindings({
      ...bindings,
      character_loras: [
        ...remaining,
        {
          character_id: characterId,
          lora: {
            asset_id: asset.id,
            trigger_words: asset.trigger_words,
            weight_model: asset.weight_model,
            weight_clip: asset.weight_clip
          }
        }
      ]
    });
  }

  function toggleStyleLora(asset: LoraAsset, checked: boolean) {
    const bindings = currentBindings(activeProject);
    const remaining = bindings.style_loras.filter((binding) => binding.asset_id !== asset.id);
    updateAssetBindings({
      ...bindings,
      style_loras: checked
        ? [
            ...remaining,
            {
              asset_id: asset.id,
              trigger_words: asset.trigger_words,
              weight_model: asset.weight_model,
              weight_clip: asset.weight_clip
            }
          ]
        : remaining
    });
  }

  function updateCharacter(characterId: string, patch: Partial<Character>) {
    if (!activeProject) {
      return;
    }
    updateProject({
      characters: activeProject.characters.map((character) =>
        character.id === characterId ? { ...character, ...patch } : character
      )
    });
  }

  function updatePage(pageId: string, patch: Partial<Page>) {
    if (!activeProject) {
      return;
    }
    updateProject({
      pages: activeProject.pages.map((page) => (page.id === pageId ? { ...page, ...patch } : page))
    });
  }

  function updatePanel(pageId: string, panelId: string, patch: Partial<Panel>) {
    if (!activeProject) {
      return;
    }
    updateProject({
      pages: activeProject.pages.map((page) =>
        page.id === pageId
          ? {
              ...page,
              panels: page.panels.map((panel) => (panel.id === panelId ? { ...panel, ...patch } : panel))
            }
          : page
      )
    });
  }

  function updateComposition(pageId: string, updater: (state: PageCompositionState) => PageCompositionState) {
    setCompositionMap((current) => {
      const state = current[pageId];
      if (!state) {
        return current;
      }
      return { ...current, [pageId]: updater(state) };
    });
  }

  return (
    <main className="app-shell">
      <aside className="sidebar" aria-label="主导航">
        <div>
          <p className="eyebrow">本地漫画工作流</p>
          <h1>UMA Manga</h1>
        </div>
        <nav>
          <a aria-current="page" href="#planner">
            故事规划
          </a>
          <a href="#assets">图像资产</a>
          <a href="#editor">脚本编辑</a>
          <a href="#settings">模型设置</a>
        </nav>
      </aside>

      <section className="workspace" aria-labelledby="workspace-title">
        <header className="workspace-header">
          <div>
            <p className="eyebrow">Panel Inpaint MVP</p>
            <h2 id="workspace-title">漫画脚本工作台</h2>
          </div>
          <div className="status-stack" aria-live="polite">
            <span className="status-pill">{busy ? "处理中" : pageCountLabel}</span>
            <span className="status-text">{status}</span>
          </div>
        </header>

        {error ? <div className="alert">{error}</div> : null}

        <div className="workspace-grid">
          <section className="work-panel" id="settings" aria-labelledby="settings-title">
            <div className="panel-heading">
              <h3 id="settings-title">本地模型</h3>
              <button type="button" onClick={testConfig} disabled={busy}>
                测试
              </button>
            </div>
            <label>
              接口地址
              <input value={config.base_url} onChange={(event) => setConfig({ ...config, base_url: event.target.value })} />
            </label>
            <label>
              模型名称
              <input value={config.model} onChange={(event) => setConfig({ ...config, model: event.target.value })} />
            </label>
            <label>
              API Key
              <input
                value={config.api_key ?? ""}
                onChange={(event) => setConfig({ ...config, api_key: event.target.value })}
                placeholder="本地服务通常可留空"
              />
            </label>
            <button type="button" className="primary" onClick={saveConfig} disabled={busy}>
              保存配置
            </button>
          </section>

          <section className="work-panel" id="planner" aria-labelledby="planner-title">
            <div className="panel-heading">
              <h3 id="planner-title">新建规划</h3>
              <span className="mini-label">{targetPages} 页</span>
            </div>
            <div className="segmented" role="group" aria-label="输入类型">
              <button type="button" aria-pressed={inputType === "idea"} onClick={() => setInputType("idea")}>
                点子
              </button>
              <button type="button" aria-pressed={inputType === "novel"} onClick={() => setInputType("novel")}>
                小说
              </button>
            </div>
            <label>
              目标页数
              <input
                type="number"
                min={15}
                max={30}
                value={targetPages}
                onChange={(event) => setTargetPages(Number(event.target.value))}
              />
            </label>
            <label>
              原始输入
              <textarea
                value={sourceText}
                onChange={(event) => setSourceText(event.target.value)}
                rows={9}
                placeholder="输入一句点子，或粘贴一段小说正文。"
              />
            </label>
            <button type="button" className="primary" onClick={createProject} disabled={busy || !sourceText.trim()}>
              生成漫画脚本
            </button>
          </section>

          <section className="work-panel" id="assets" aria-labelledby="assets-title">
            <div className="panel-heading">
              <h3 id="assets-title">ComfyUI</h3>
              <button type="button" onClick={checkComfyConfig} disabled={busy}>
                检查
              </button>
            </div>
            <label>
              服务地址
              <input
                value={comfyConfig.base_url}
                onChange={(event) => setComfyConfig({ ...comfyConfig, base_url: event.target.value })}
                placeholder="http://127.0.0.1:8188"
              />
            </label>
            <p className="muted-text">
              {comfyConfig.last_checked_at
                ? comfyConfig.reachable
                  ? `可用：${comfyConfig.device_summary ?? "已连接"}`
                  : `不可用：${comfyConfig.error_message ?? "未知错误"}`
                : "尚未检查 ComfyUI。"}
            </p>
            <button type="button" className="primary" onClick={saveComfyConfig} disabled={busy}>
              保存 ComfyUI
            </button>
          </section>

          <section className="work-panel" aria-labelledby="lora-title">
            <div className="panel-heading">
              <h3 id="lora-title">LoRA 资产</h3>
              <span className="mini-label">{loraAssets.length} 个</span>
            </div>
            <label>
              名称
              <input
                value={loraDraft.display_name}
                onChange={(event) => setLoraDraft({ ...loraDraft, display_name: event.target.value })}
              />
            </label>
            <label>
              文件路径
              <input
                value={loraDraft.file_path}
                onChange={(event) => setLoraDraft({ ...loraDraft, file_path: event.target.value })}
              />
            </label>
            <label>
              类型
              <select
                value={loraDraft.scope}
                onChange={(event) => setLoraDraft({ ...loraDraft, scope: event.target.value as LoraScope })}
              >
                <option value="character">角色 LoRA</option>
                <option value="style">画风 LoRA</option>
              </select>
            </label>
            <label>
              触发词
              <input
                value={loraDraft.trigger_words}
                onChange={(event) => setLoraDraft({ ...loraDraft, trigger_words: event.target.value })}
                placeholder="逗号分隔"
              />
            </label>
            <div className="form-row">
              <label>
                Model 权重
                <input
                  type="number"
                  step="0.05"
                  value={loraDraft.weight_model}
                  onChange={(event) => setLoraDraft({ ...loraDraft, weight_model: Number(event.target.value) })}
                />
              </label>
              <label>
                CLIP 权重
                <input
                  type="number"
                  step="0.05"
                  value={loraDraft.weight_clip}
                  onChange={(event) => setLoraDraft({ ...loraDraft, weight_clip: Number(event.target.value) })}
                />
              </label>
            </div>
            <button
              type="button"
              className="primary"
              onClick={createLoraAsset}
              disabled={busy || !loraDraft.display_name.trim() || !loraDraft.file_path.trim()}
            >
              登记 LoRA
            </button>
            <AssetList assets={loraAssets} />
          </section>

          <section className="work-panel" aria-labelledby="workflow-title">
            <div className="panel-heading">
              <h3 id="workflow-title">Workflow</h3>
              <span className="mini-label">{workflows.length} 个</span>
            </div>
            <label>
              名称
              <input value={workflowDraft.name} onChange={(event) => setWorkflowDraft({ ...workflowDraft, name: event.target.value })} />
            </label>
            <label>
              类型
              <select
                value={workflowDraft.kind}
                onChange={(event) => setWorkflowDraft({ ...workflowDraft, kind: event.target.value as "txt2img" | "inpaint" })}
              >
                <option value="txt2img">txt2img</option>
                <option value="inpaint">inpaint</option>
              </select>
            </label>
            <label>
              API JSON
              <textarea
                rows={5}
                value={workflowDraft.workflow_json}
                onChange={(event) => setWorkflowDraft({ ...workflowDraft, workflow_json: event.target.value })}
              />
            </label>
            <label>
              映射 JSON
              <textarea
                rows={5}
                value={workflowDraft.mappings}
                onChange={(event) => setWorkflowDraft({ ...workflowDraft, mappings: event.target.value })}
              />
            </label>
            <button type="button" className="primary" onClick={createWorkflow} disabled={busy || !workflowDraft.name.trim()}>
              导入 workflow
            </button>
            <WorkflowList workflows={workflows} />
          </section>

          <section className="work-panel project-list" aria-labelledby="projects-title">
            <h3 id="projects-title">本地项目</h3>
            {projects.length === 0 ? (
              <p className="muted-text">还没有保存的故事规划。</p>
            ) : (
              <div className="project-buttons">
                {projects.map((project) => (
                  <button type="button" key={project.id} onClick={() => void openProject(project.id)} disabled={busy}>
                    <strong>{project.title}</strong>
                    <span>
                      {project.page_count} 页 · {project.character_count} 角色
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>

          <section className="work-panel editor-panel" id="editor" aria-labelledby="editor-title">
            <div className="panel-heading">
              <h3 id="editor-title">脚本编辑</h3>
              <div className="button-row">
                <button type="button" onClick={regenerateProject} disabled={busy || !activeProject}>
                  重新生成
                </button>
                <button type="button" className="primary" onClick={saveProject} disabled={busy || !activeProject}>
                  保存编辑
                </button>
              </div>
            </div>

            {activeProject ? (
              <div className="editor-stack">
                <section className="subsection asset-binding-box" aria-labelledby="bindings-title">
                  <div className="panel-heading">
                    <h4 id="bindings-title">项目资产绑定</h4>
                    <button type="button" onClick={saveAssetBindings} disabled={busy}>
                      保存绑定
                    </button>
                  </div>
                  <label>
                    模型预设
                    <select
                      value={currentBindings(activeProject).model_preset_id ?? ""}
                      onChange={(event) => setModelPreset(event.target.value)}
                    >
                      <option value="">未选择</option>
                      {modelPresets.map((preset) => (
                        <option key={preset.id} value={preset.id}>
                          {preset.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <div className="character-grid">
                    {activeProject.characters.map((character) => (
                      <label key={character.id}>
                        {character.name} 的角色 LoRA
                        <select
                          value={boundCharacterLora(activeProject, character.id)}
                          onChange={(event) => setCharacterLora(character.id, event.target.value)}
                        >
                          <option value="">不绑定</option>
                          {characterLoras.map((asset) => (
                            <option key={asset.id} value={asset.id}>
                              {asset.display_name}
                            </option>
                          ))}
                        </select>
                      </label>
                    ))}
                  </div>
                  <div className="checkbox-list">
                    {styleLoras.map((asset) => (
                      <label key={asset.id}>
                        <input
                          type="checkbox"
                          checked={isStyleLoraBound(activeProject, asset.id)}
                          onChange={(event) => toggleStyleLora(asset, event.target.checked)}
                        />
                        {asset.display_name}
                      </label>
                    ))}
                  </div>
                </section>

                <section className="subsection composition-editor" aria-labelledby="composition-title">
                  <div className="panel-heading">
                    <h4 id="composition-title">页面合成</h4>
                    <div className="button-row">
                      <button
                        type="button"
                        onClick={() => activeCompositionPage && void loadPageComposition(activeCompositionPage.id)}
                        disabled={busy || !activeCompositionPage}
                      >
                        打开页面
                      </button>
                      <button
                        type="button"
                        className="primary"
                        onClick={() => activeComposition && void saveComposition(activeComposition)}
                        disabled={busy || !activeComposition}
                      >
                        保存合成
                      </button>
                      <button type="button" onClick={() => void exportCurrentPagePng()} disabled={busy || !activeCompositionPage}>
                        导出当前页 PNG
                      </button>
                      <button type="button" onClick={() => void exportProjectPngZip()} disabled={busy || !activeProject}>
                        导出全本 PNG
                      </button>
                    </div>
                  </div>
                  <label>
                    当前页面
                    <select
                      value={activeCompositionPage?.id ?? ""}
                      onChange={(event) => void loadPageComposition(event.target.value)}
                    >
                      {activeProject.pages.map((page) => (
                        <option key={page.id} value={page.id}>
                          第 {page.index} 页
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="inline-checkbox">
                    <input
                      type="checkbox"
                      checked={includeTextLayer}
                      onChange={(event) => setIncludeTextLayer(event.target.checked)}
                    />
                    导出文字层
                  </label>
                  {activeCompositionPage && activeComposition ? (
                    <PageCompositionEditor
                      project={activeProject}
                      page={activeCompositionPage}
                      state={activeComposition}
                      candidateMap={candidateMap}
                      onChange={(nextState) => updateComposition(activeCompositionPage.id, () => nextState)}
                    />
                  ) : (
                    <p className="muted-text">选择页面后打开页面合成，可编辑模板、槽位、气泡和竖排文字。</p>
                  )}
                </section>

                <label>
                  标题
                  <input value={activeProject.title} onChange={(event) => updateProject({ title: event.target.value })} />
                </label>
                <label>
                  全篇概要
                  <textarea
                    value={activeProject.summary}
                    onChange={(event) => updateProject({ summary: event.target.value })}
                    rows={4}
                  />
                </label>
                <label>
                  漫画风格策略
                  <select
                    value={activeProject.manga_style_strategy}
                    onChange={(event) => updateProject({ manga_style_strategy: event.target.value as MangaStyleStrategy })}
                  >
                    {Object.entries(mangaStyleLabels).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>

                <section className="subsection" aria-labelledby="characters-title">
                  <h4 id="characters-title">角色</h4>
                  <div className="character-grid">
                    {activeProject.characters.map((character, index) => (
                      <div className="mini-card" key={character.id}>
                        <label>
                          角色 {index + 1} 名称
                          <input
                            value={character.name}
                            onChange={(event) => updateCharacter(character.id, { name: event.target.value })}
                          />
                        </label>
                        <label>
                          职能
                          <input value={character.role} onChange={(event) => updateCharacter(character.id, { role: event.target.value })} />
                        </label>
                        <label>
                          描述
                          <textarea
                            value={character.description}
                            onChange={(event) => updateCharacter(character.id, { description: event.target.value })}
                            rows={3}
                          />
                        </label>
                      </div>
                    ))}
                  </div>
                </section>

                <section className="subsection" aria-labelledby="pages-title">
                  <h4 id="pages-title">页面与分镜</h4>
                  <RefinementReview
                    refinements={refinements}
                    busy={busy}
                    onChange={updateRefinementCandidate}
                    onSave={(refinement) => void saveRefinementDraft(refinement)}
                    onAccept={(refinement) => void acceptRefinement(refinement)}
                    onAbandon={(refinement) => void abandonRefinement(refinement)}
                  />
                  <div className="page-stack">
                    {activeProject.pages.map((page) => (
                      <details className="page-editor" key={page.id} open={page.index <= 2}>
                        <summary>
                          第 {page.index} 页
                          <button type="button" onClick={() => void refinePage(page.id)} disabled={busy}>
                            细化页面
                          </button>
                        </summary>
                        <label>
                          页面剧情
                          <textarea value={page.summary} onChange={(event) => updatePage(page.id, { summary: event.target.value })} rows={3} />
                        </label>
                        <label>
                          页面功能
                          <select
                            value={page.page_role}
                            onChange={(event) => updatePage(page.id, { page_role: event.target.value as PageRole })}
                          >
                            {pageRoleOptions.map((option) => (
                              <option key={option.value} value={option.value}>
                                {option.label}
                              </option>
                            ))}
                          </select>
                        </label>
                        <label>
                          情绪状态
                          <input value={page.emotional_state} onChange={(event) => updatePage(page.id, { emotional_state: event.target.value })} />
                        </label>
                        <label>
                          关键事件
                          <input value={page.key_event} onChange={(event) => updatePage(page.id, { key_event: event.target.value })} />
                        </label>
                        <label>
                          页尾钩子
                          <input value={page.page_turn_hook} onChange={(event) => updatePage(page.id, { page_turn_hook: event.target.value })} />
                        </label>
                        <label>
                          页面风格备注
                          <input value={page.style_notes} onChange={(event) => updatePage(page.id, { style_notes: event.target.value })} />
                        </label>
                        {page.panels.map((panel) => (
                          <div className="panel-editor" key={panel.id}>
                            <label>
                              第 {panel.index} 格剧情
                              <textarea
                                value={panel.beat}
                                onChange={(event) => updatePanel(page.id, panel.id, { beat: event.target.value })}
                                rows={2}
                              />
                            </label>
                            <label>
                              画面描述
                              <textarea
                                value={panel.visual_brief}
                                onChange={(event) => updatePanel(page.id, panel.id, { visual_brief: event.target.value })}
                                rows={3}
                              />
                            </label>
                            <label>
                              对白草稿
                              <textarea
                                value={panel.dialogue_draft}
                                onChange={(event) => updatePanel(page.id, panel.id, { dialogue_draft: event.target.value })}
                                rows={2}
                              />
                            </label>
                            <label>
                              格级作用
                              <select
                                value={panel.panel_role}
                                onChange={(event) => updatePanel(page.id, panel.id, { panel_role: event.target.value as PanelRole })}
                              >
                                {panelRoleOptions.map((option) => (
                                  <option key={option.value} value={option.value}>
                                    {option.label}
                                  </option>
                                ))}
                              </select>
                            </label>
                            <label>
                              视觉焦点
                              <input
                                value={panel.visual_focus}
                                onChange={(event) => updatePanel(page.id, panel.id, { visual_focus: event.target.value })}
                              />
                            </label>
                            <label>
                              必须出现
                              <textarea
                                value={listToLines(panel.must_show)}
                                onChange={(event) => updatePanel(page.id, panel.id, { must_show: linesToList(event.target.value) })}
                                rows={3}
                              />
                            </label>
                            <label>
                              避免出现
                              <textarea
                                value={listToLines(panel.avoid_show)}
                                onChange={(event) => updatePanel(page.id, panel.id, { avoid_show: linesToList(event.target.value) })}
                                rows={3}
                              />
                            </label>
                            <label>
                              镜头
                              <select
                                value={panel.camera}
                                onChange={(event) => updatePanel(page.id, panel.id, { camera: event.target.value as CameraType })}
                              >
                                {cameraOptions.map((option) => (
                                  <option key={option.value} value={option.value}>
                                    {option.label}
                                  </option>
                                ))}
                              </select>
                            </label>
                            <label>
                              复杂度
                              <select
                                value={panel.complexity}
                                onChange={(event) => updatePanel(page.id, panel.id, { complexity: event.target.value as PanelComplexity })}
                              >
                                {complexityOptions.map((option) => (
                                  <option key={option.value} value={option.value}>
                                    {option.label}
                                  </option>
                                ))}
                              </select>
                            </label>
                            <label>
                              分镜格风格覆盖
                              <select
                                value={panel.manga_style_strategy ?? ""}
                                onChange={(event) =>
                                  updatePanel(page.id, panel.id, {
                                    manga_style_strategy: event.target.value ? (event.target.value as MangaStyleStrategy) : null
                                  })
                                }
                              >
                                <option value="">跟随项目</option>
                                {Object.entries(mangaStyleLabels).map(([value, label]) => (
                                  <option key={value} value={value}>
                                    {label}
                                  </option>
                                ))}
                              </select>
                            </label>
                            <div className="candidate-tools">
                              <label>
                                候选数量
                                <input
                                  type="number"
                                  min={1}
                                  max={8}
                                  value={generationCounts[panel.id] ?? 4}
                                  onChange={(event) =>
                                    setGenerationCounts({
                                      ...generationCounts,
                                      [panel.id]: Number(event.target.value)
                                    })
                                  }
                                />
                              </label>
                              <button type="button" onClick={() => void generatePanel(page.id, panel.id)} disabled={busy}>
                                生成候选图
                              </button>
                              <button type="button" onClick={() => void refinePanel(page.id, panel.id)} disabled={busy}>
                                细化分镜
                              </button>
                            </div>
                            <CandidateGrid
                              projectId={activeProject.id}
                              pageId={page.id}
                              panelId={panel.id}
                              selectedCandidateId={panel.selected_candidate_id}
                              candidates={candidateMap[panel.id] ?? []}
                              task={taskMap[panel.id]}
                              onSelect={(candidateId) => void selectCandidate(panel.id, candidateId)}
                              onInpaint={(payload) => void inpaintPanel(page.id, panel.id, payload)}
                            />
                            <ReferenceGuidancePanel
                              projectId={activeProject.id}
                              pageId={page.id}
                              panelId={panel.id}
                              selectedCandidateId={panel.selected_candidate_id}
                              candidates={candidateMap[panel.id] ?? []}
                              busy={busy}
                              onStatus={setStatus}
                              onError={setError}
                            />
                          </div>
                        ))}
                      </details>
                    ))}
                  </div>
                </section>
              </div>
            ) : (
              <p className="muted-text">生成或打开项目后，可以在这里修改大纲、角色、页面、画面描述、对白和 LoRA 绑定。</p>
            )}
          </section>
        </div>
      </section>
    </main>
  );
}

function AssetList({ assets }: { assets: LoraAsset[] }) {
  if (assets.length === 0) {
    return <p className="muted-text">还没有登记 LoRA。</p>;
  }
  return (
    <div className="asset-list">
      {assets.map((asset) => (
        <div className="asset-row" key={asset.id}>
          <strong>{asset.display_name}</strong>
          <span>
            {asset.scope === "character" ? "角色" : "画风"} · {asset.status}
          </span>
        </div>
      ))}
    </div>
  );
}

function PageCompositionEditor({
  project,
  page,
  state,
  candidateMap,
  onChange
}: {
  project: Project;
  page: Page;
  state: PageCompositionState;
  candidateMap: Record<string, PanelCandidate[]>;
  onChange: (state: PageCompositionState) => void;
}) {
  function setTemplate(templateId: PageTemplateId) {
    onChange({ ...state, template_id: templateId, slots: slotsForTemplate(templateId, page, state.slots) });
  }

  function updateSlot(slotId: string, patch: Partial<PanelSlot>) {
    onChange({
      ...state,
      slots: state.slots.map((slot) => (slot.slot_id === slotId ? { ...slot, ...patch } : slot))
    });
  }

  function addTextObject(kind: TextObject["kind"]) {
    const preset = kind === "narration" ? "narration" : kind === "sfx" ? "sfx" : kind === "thought" ? "thought" : "dialogue";
    const textObject: TextObject = {
      id: `text_${Date.now()}`,
      kind,
      text: kind === "sfx" ? "ドン" : "对白",
      writing_mode: kind === "sfx" ? "horizontal" : "vertical",
      x: kind === "narration" ? 0.08 : 0.68,
      y: kind === "narration" ? 0.06 : 0.1,
      width: kind === "sfx" ? 0.24 : 0.16,
      height: kind === "sfx" ? 0.12 : 0.26,
      font_size: kind === "sfx" ? 44 : 32,
      z_index: 20 + state.text_objects.length,
      style_preset: preset,
      tail_target: null
    };
    onChange({ ...state, text_objects: [...state.text_objects, textObject] });
  }

  function updateTextObject(textId: string, patch: Partial<TextObject>) {
    onChange({
      ...state,
      text_objects: state.text_objects.map((textObject) => (textObject.id === textId ? { ...textObject, ...patch } : textObject))
    });
  }

  function deleteTextObject(textId: string) {
    onChange({ ...state, text_objects: state.text_objects.filter((textObject) => textObject.id !== textId) });
  }

  return (
    <div className="composition-layout">
      <div className="composition-preview" aria-label="页面合成预览">
        <div className="composition-page" style={{ aspectRatio: `${state.page_width} / ${state.page_height}` }}>
          {state.slots.map((slot) => {
            const panel = page.panels.find((item) => item.id === slot.panel_id);
            const selectedCandidate = panel
              ? candidateMap[panel.id]?.find((candidate) => candidate.id === panel.selected_candidate_id)
              : undefined;
            return (
              <div
                className="composition-slot"
                key={slot.slot_id}
                style={{
                  left: `${slot.x * 100}%`,
                  top: `${slot.y * 100}%`,
                  width: `${slot.width * 100}%`,
                  height: `${slot.height * 100}%`
                }}
              >
                {selectedCandidate ? (
                  <img
                    alt={`第 ${slot.order} 格候选图`}
                    src={projectAssetUrl(project.id, selectedCandidate.image_path)}
                    style={{ objectFit: slot.crop_mode }}
                  />
                ) : (
                  <span>{panel ? "未选择候选图" : "空槽位"}</span>
                )}
              </div>
            );
          })}
          {state.text_objects.map((textObject) => (
            <div
              className={`composition-text ${textObject.kind}`}
              key={textObject.id}
              style={{
                left: `${textObject.x * 100}%`,
                top: `${textObject.y * 100}%`,
                width: `${textObject.width * 100}%`,
                height: `${textObject.height * 100}%`,
                zIndex: textObject.z_index,
                writingMode: textObject.writing_mode === "vertical" ? "vertical-rl" : "horizontal-tb",
                fontSize: `${Math.max(10, textObject.font_size * 0.32)}px`
              }}
            >
              {textObject.text}
            </div>
          ))}
        </div>
      </div>

      <div className="composition-controls">
        <label>
          页面模板
          <select value={state.template_id} onChange={(event) => setTemplate(event.target.value as PageTemplateId)}>
            {(Object.keys(templateLabels) as PageTemplateId[]).map((templateId) => (
              <option key={templateId} value={templateId}>
                {templateLabels[templateId]}
              </option>
            ))}
          </select>
        </label>

        <div className="mini-card">
          <strong>槽位</strong>
          {state.slots.map((slot) => (
            <div className="slot-control" key={slot.slot_id}>
              <label>
                第 {slot.order} 格
                <select value={slot.panel_id ?? ""} onChange={(event) => updateSlot(slot.slot_id, { panel_id: event.target.value || null })}>
                  <option value="">空槽位</option>
                  {page.panels.map((panel) => (
                    <option key={panel.id} value={panel.id}>
                      第 {panel.index} 格
                    </option>
                  ))}
                </select>
              </label>
              <label>
                裁切
                <select value={slot.crop_mode} onChange={(event) => updateSlot(slot.slot_id, { crop_mode: event.target.value as PanelSlot["crop_mode"] })}>
                  <option value="cover">cover</option>
                  <option value="contain">contain</option>
                </select>
              </label>
            </div>
          ))}
        </div>

        <div className="button-row">
          <button type="button" onClick={() => addTextObject("dialogue")}>
            对白气泡
          </button>
          <button type="button" onClick={() => addTextObject("thought")}>
            心理气泡
          </button>
          <button type="button" onClick={() => addTextObject("narration")}>
            旁白框
          </button>
          <button type="button" onClick={() => addTextObject("sfx")}>
            拟声字
          </button>
        </div>

        {state.text_objects.length === 0 ? (
          <p className="muted-text">还没有文字对象。</p>
        ) : (
          <div className="text-object-list">
            {state.text_objects.map((textObject) => (
              <div className="mini-card" key={textObject.id}>
                <div className="panel-heading">
                  <strong>{textKindLabel(textObject.kind)}</strong>
                  <button type="button" onClick={() => deleteTextObject(textObject.id)}>
                    删除
                  </button>
                </div>
                <label>
                  文本
                  <textarea
                    value={textObject.text}
                    onChange={(event) => updateTextObject(textObject.id, { text: event.target.value })}
                    rows={2}
                  />
                </label>
                <label>
                  方向
                  <select
                    value={textObject.writing_mode}
                    onChange={(event) => updateTextObject(textObject.id, { writing_mode: event.target.value as TextObject["writing_mode"] })}
                  >
                    <option value="vertical">竖排</option>
                    <option value="horizontal">横排</option>
                  </select>
                </label>
                <div className="form-row">
                  <NumberField label="X" value={textObject.x} step={0.01} onChange={(value) => updateTextObject(textObject.id, { x: value })} />
                  <NumberField label="Y" value={textObject.y} step={0.01} onChange={(value) => updateTextObject(textObject.id, { y: value })} />
                </div>
                <div className="form-row">
                  <NumberField label="宽" value={textObject.width} step={0.01} onChange={(value) => updateTextObject(textObject.id, { width: value })} />
                  <NumberField label="高" value={textObject.height} step={0.01} onChange={(value) => updateTextObject(textObject.id, { height: value })} />
                </div>
                <div className="form-row">
                  <NumberField
                    label="字号"
                    value={textObject.font_size}
                    step={1}
                    onChange={(value) => updateTextObject(textObject.id, { font_size: Math.round(value) })}
                  />
                  <NumberField
                    label="层级"
                    value={textObject.z_index}
                    step={1}
                    onChange={(value) => updateTextObject(textObject.id, { z_index: Math.round(value) })}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function NumberField({ label, value, step, onChange }: { label: string; value: number; step: number; onChange: (value: number) => void }) {
  return (
    <label>
      {label}
      <input type="number" step={step} value={value} onChange={(event) => onChange(Number(event.target.value))} />
    </label>
  );
}

function slotsForTemplate(templateId: PageTemplateId, page: Page, existingSlots: PanelSlot[] = []): PanelSlot[] {
  const panels = [...page.panels].sort((a, b) => a.index - b.index);
  return compositionTemplates[templateId].map((slotTemplate, index) => {
    const existing = existingSlots.find((slot) => slot.slot_id === slotTemplate.slot_id);
    const panel = panels[index];
    return {
      ...slotTemplate,
      panel_id: existing?.panel_id ?? panel?.id ?? null,
      crop_mode: existing?.crop_mode ?? "cover"
    };
  });
}

function textKindLabel(kind: TextObject["kind"]) {
  if (kind === "thought") {
    return "心理气泡";
  }
  if (kind === "narration") {
    return "旁白框";
  }
  if (kind === "sfx") {
    return "拟声字";
  }
  return "对白气泡";
}

function RefinementReview({
  refinements,
  busy,
  onChange,
  onSave,
  onAccept,
  onAbandon
}: {
  refinements: StoryboardRefinement[];
  busy: boolean;
  onChange: (refinementId: string, panelId: string, patch: Partial<Panel>) => void;
  onSave: (refinement: StoryboardRefinement) => void;
  onAccept: (refinement: StoryboardRefinement) => void;
  onAbandon: (refinement: StoryboardRefinement) => void;
}) {
  const visible = refinements.filter((refinement) => refinement.status === "draft");
  if (visible.length === 0) {
    return <p className="muted-text">还没有待审阅的分镜细化草稿。</p>;
  }
  return (
    <div className="refinement-stack" aria-label="分镜细化审阅">
      {visible.map((refinement) => (
        <section className="refinement-card" key={refinement.id}>
          <div className="panel-heading">
            <div>
              <h5>{refinement.scope === "page" ? "页面分镜细化" : "单格分镜细化"}</h5>
              <p className="muted-text">来源：{refinement.source_summary}</p>
            </div>
            <div className="button-row">
              <button type="button" onClick={() => onSave(refinement)} disabled={busy}>
                保存候选
              </button>
              <button type="button" className="primary" onClick={() => onAccept(refinement)} disabled={busy}>
                接受细化
              </button>
              <button type="button" onClick={() => onAbandon(refinement)} disabled={busy}>
                放弃
              </button>
            </div>
          </div>
          <div className="suggestion-list" aria-label="非阻塞分镜建议">
            {refinement.suggestions.map((suggestion) => (
              <span className="suggestion-chip" key={suggestion.id}>
                {suggestionLabel(suggestion.kind)}
                {suggestion.panel_index ? ` · 第 ${suggestion.panel_index} 格` : ""}：{suggestion.message}
              </span>
            ))}
          </div>
          <div className="refinement-panels">
            {refinement.candidate_panels.map((panel) => (
              <div className="mini-card" key={panel.id}>
                <strong>候选第 {panel.index} 格</strong>
                <label>
                  节拍
                  <textarea
                    value={panel.beat}
                    onChange={(event) => onChange(refinement.id, panel.id, { beat: event.target.value })}
                    rows={2}
                  />
                </label>
                <label>
                  简化画面
                  <textarea
                    value={panel.visual_brief}
                    onChange={(event) => onChange(refinement.id, panel.id, { visual_brief: event.target.value })}
                    rows={3}
                  />
                </label>
                <label>
                  对白草稿
                  <textarea
                    value={panel.dialogue_draft}
                    onChange={(event) => onChange(refinement.id, panel.id, { dialogue_draft: event.target.value })}
                    rows={2}
                  />
                </label>
                <label>
                  格级作用
                  <select
                    value={panel.panel_role}
                    onChange={(event) => onChange(refinement.id, panel.id, { panel_role: event.target.value as PanelRole })}
                  >
                    {panelRoleOptions.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  视觉焦点
                  <input
                    value={panel.visual_focus}
                    onChange={(event) => onChange(refinement.id, panel.id, { visual_focus: event.target.value })}
                  />
                </label>
                <label>
                  必须出现
                  <textarea
                    value={listToLines(panel.must_show)}
                    onChange={(event) => onChange(refinement.id, panel.id, { must_show: linesToList(event.target.value) })}
                    rows={3}
                  />
                </label>
                <label>
                  避免出现
                  <textarea
                    value={listToLines(panel.avoid_show)}
                    onChange={(event) => onChange(refinement.id, panel.id, { avoid_show: linesToList(event.target.value) })}
                    rows={3}
                  />
                </label>
                <label>
                  镜头
                  <select value={panel.camera} onChange={(event) => onChange(refinement.id, panel.id, { camera: event.target.value as CameraType })}>
                    {cameraOptions.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  复杂度
                  <select
                    value={panel.complexity}
                    onChange={(event) => onChange(refinement.id, panel.id, { complexity: event.target.value as PanelComplexity })}
                  >
                    {complexityOptions.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function suggestionLabel(kind: StoryboardRefinement["suggestions"][number]["kind"]) {
  const labels: Record<StoryboardRefinement["suggestions"][number]["kind"], string> = {
    can_keep: "可保留",
    can_split: "可细拆",
    visual_risk: "出图风险",
    dialogue_density: "对白偏密",
    pacing: "节奏提示",
    simplification: "画面简化"
  };
  return labels[kind];
}

function WorkflowList({ workflows }: { workflows: WorkflowTemplate[] }) {
  if (workflows.length === 0) {
    return <p className="muted-text">还没有导入 workflow。</p>;
  }
  return (
    <div className="asset-list">
      {workflows.map((workflow) => (
        <div className="asset-row" key={workflow.id}>
          <strong>{workflow.name}</strong>
          <span>{workflow.is_usable ? "可用" : `缺少 ${workflow.missing_fields.join(", ")}`}</span>
        </div>
      ))}
    </div>
  );
}

function ReferenceGuidancePanel({
  projectId,
  pageId,
  panelId,
  selectedCandidateId,
  candidates,
  busy,
  onStatus,
  onError
}: {
  projectId: string;
  pageId: string;
  panelId: string;
  selectedCandidateId?: string | null;
  candidates: PanelCandidate[];
  busy: boolean;
  onStatus: (message: string) => void;
  onError: (message: string) => void;
}) {
  const [controlEnabled, setControlEnabled] = useState(true);
  const [guidance, setGuidance] = useState<PanelGuidance | null>(null);
  const [activeControl, setActiveControl] = useState<ControlAsset | null>(null);
  const [guidanceLoading, setGuidanceLoading] = useState(true);
  const selectedCandidate = candidates.find((candidate) => candidate.id === selectedCandidateId);

  useEffect(() => {
    let cancelled = false;
    setGuidanceLoading(true);
    Promise.all([api.getPanelGuidance(projectId, panelId), api.listControlAssets(projectId, panelId)])
      .then(([loaded, controls]) => {
        if (cancelled) {
          return;
        }
        setGuidance(loaded);
        setControlEnabled(loaded.control_enabled);
        setActiveControl(controls.find((control) => loaded.control_asset_ids.includes(control.id)) ?? null);
      })
      .catch((err) => {
        if (!cancelled) {
          onError(messageFromError(err));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setGuidanceLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [projectId, panelId, onError]);

  function guidanceBase(): PanelGuidance {
    return (
      guidance ?? {
        panel_id: panelId,
        reference_asset_ids: [],
        control_asset_ids: [],
        workflow_template_id: null,
        generation_mode: "txt2img",
        weights: {},
        control_enabled: controlEnabled,
        prompt_override: null,
        negative_prompt_override: null,
        notes: "",
        updated_at: new Date().toISOString()
      }
    );
  }

  async function saveGuidance(patch: Partial<PanelGuidance>, successMessage?: string) {
    const nextGuidance: PanelGuidance = {
      ...guidanceBase(),
      ...patch,
      panel_id: panelId,
      updated_at: new Date().toISOString()
    };
    const saved = await api.savePanelGuidance(projectId, panelId, nextGuidance);
    setGuidance(saved);
    setControlEnabled(saved.control_enabled);
    if (successMessage) {
      onStatus(successMessage);
    }
    return saved;
  }

  async function updateControlEnabled(checked: boolean) {
    if (guidanceLoading) {
      return;
    }
    setControlEnabled(checked);
    onError("");
    try {
      await saveGuidance({ control_enabled: checked }, checked ? "控制图已启用" : "控制图已关闭");
    } catch (err) {
      setControlEnabled(guidanceBase().control_enabled);
      onError(messageFromError(err));
    }
  }

  async function generateLayoutControl() {
    if (guidanceLoading) {
      return;
    }
    onError("");
    try {
      const control = await api.generateControlAssetDraft(projectId, pageId, panelId, {
        kind: "layout",
        width: 832,
        height: 1216,
        processor_settings: { subject: "center" }
      });
      setActiveControl(control);
      const current = guidanceBase();
      await saveGuidance(
        {
          control_asset_ids: [control.id],
          control_enabled: false,
          weights: { ...current.weights, controlnet: control.default_strength },
          notes: "由界面生成的 layout 控制图"
        },
        "layout 控制图草稿已生成"
      );
    } catch (err) {
      onError(messageFromError(err));
    }
  }

  async function extractEdgeControl() {
    if (guidanceLoading || !selectedCandidate) {
      return;
    }
    onError("");
    try {
      const control = await api.generateControlAssetDraft(projectId, pageId, panelId, {
        kind: "lineart",
        source_candidate_id: selectedCandidate.id,
        processor_settings: { threshold: 96 }
      });
      setActiveControl(control);
      const current = guidanceBase();
      await saveGuidance(
        {
          control_asset_ids: [control.id],
          control_enabled: false,
          weights: { ...current.weights, controlnet: control.default_strength },
          notes: "由候选图提取的 edge 控制图"
        },
        "edge 控制图草稿已生成"
      );
    } catch (err) {
      onError(messageFromError(err));
    }
  }

  async function acceptActiveControl() {
    if (!activeControl || guidanceLoading) {
      return;
    }
    onError("");
    try {
      const accepted = await api.acceptControlAsset(projectId, activeControl.id);
      setActiveControl(accepted);
      await saveGuidance(
        {
          control_asset_ids: [accepted.id],
          control_enabled: true,
          notes: "用户已接受控制图"
        },
        "控制图已接受并启用"
      );
    } catch (err) {
      onError(messageFromError(err));
    }
  }

  async function rejectActiveControl() {
    if (!activeControl || guidanceLoading) {
      return;
    }
    onError("");
    try {
      await api.rejectControlAsset(projectId, activeControl.id);
      setActiveControl(null);
      await saveGuidance(
        {
          control_asset_ids: guidanceBase().control_asset_ids.filter((assetId) => assetId !== activeControl.id),
          control_enabled: false,
          notes: "用户已拒绝控制图"
        },
        "控制图已拒绝"
      );
    } catch (err) {
      onError(messageFromError(err));
    }
  }

  return (
    <section className="reference-guidance" aria-label="参考图与控制图">
      <div className="panel-heading">
        <h4>参考图与控制图</h4>
        <label className="inline-checkbox">
          <input
            type="checkbox"
            checked={controlEnabled}
            disabled={busy || guidanceLoading}
            onChange={(event) => void updateControlEnabled(event.target.checked)}
          />
          使用控制图
        </label>
      </div>
      <div className="button-row">
        <button type="button" onClick={() => void generateLayoutControl()} disabled={busy || guidanceLoading}>
          生成 layout 控制图
        </button>
        <button type="button" onClick={() => void extractEdgeControl()} disabled={busy || guidanceLoading || !selectedCandidate}>
          从候选图提取 edge
        </button>
      </div>
      {activeControl ? (
        <div className="button-row">
          <span className="muted-text">控制图 {activeControl.status}</span>
          {activeControl.status === "draft" ? (
            <>
              <button type="button" onClick={() => void acceptActiveControl()} disabled={busy || guidanceLoading}>
                接受控制图
              </button>
              <button type="button" onClick={() => void rejectActiveControl()} disabled={busy || guidanceLoading}>
                拒绝控制图
              </button>
            </>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

function CandidateGrid({
  projectId,
  pageId,
  panelId,
  selectedCandidateId,
  candidates,
  task,
  onSelect,
  onInpaint
}: {
  projectId: string;
  pageId: string;
  panelId: string;
  selectedCandidateId?: string | null;
  candidates: PanelCandidate[];
  task?: GenerationTask;
  onSelect: (candidateId: string) => void;
  onInpaint: (payload: InpaintPayload) => void;
}) {
  const selectedCandidate = candidates.find((candidate) => candidate.id === selectedCandidateId);
  return (
    <section className="candidate-section" aria-label={`${panelId} 候选图`}>
      {task ? (
        <p className="muted-text">
          任务 {task.status} · {task.succeeded_count} 成功 · {task.failed_count} 失败
          {task.error_message ? ` · ${task.error_message}` : ""}
        </p>
      ) : null}
      {candidates.length === 0 ? (
        <p className="muted-text">还没有候选图。</p>
      ) : (
        <div className="candidate-grid">
          {candidates.map((candidate) => (
            <article className={candidate.id === selectedCandidateId ? "candidate-card selected" : "candidate-card"} key={candidate.id}>
              <img alt="候选图" src={projectAssetUrl(projectId, candidate.thumbnail_path ?? candidate.image_path)} />
              <div className="candidate-meta">
                <strong>seed {candidate.seed}</strong>
                <span>{candidate.prompt_snapshot.positive_prompt.slice(0, 96)}</span>
                <span>
                  格级作用 {candidate.prompt_snapshot.panel_role} · 复杂度 {candidate.prompt_snapshot.complexity}
                </span>
                {candidate.prompt_snapshot.visual_focus ? <span>视觉焦点：{candidate.prompt_snapshot.visual_focus}</span> : null}
                {candidate.prompt_snapshot.must_show.length > 0 ? (
                  <span>必须出现：{candidate.prompt_snapshot.must_show.join("、")}</span>
                ) : null}
                {candidate.guidance_snapshot ? (
                  <span>
                    参考 {candidate.guidance_snapshot.reference_assets.length} · 控制{" "}
                    {candidate.guidance_snapshot.control_assets.length}
                  </span>
                ) : null}
              </div>
              <button type="button" onClick={() => onSelect(candidate.id)} disabled={candidate.id === selectedCandidateId}>
                {candidate.id === selectedCandidateId ? "已选择" : "选择"}
              </button>
            </article>
          ))}
        </div>
      )}
      <InpaintPanel projectId={projectId} selectedCandidate={selectedCandidate} onInpaint={onInpaint} />
    </section>
  );
}

function InpaintPanel({
  projectId,
  selectedCandidate,
  onInpaint
}: {
  projectId: string;
  selectedCandidate?: PanelCandidate;
  onInpaint: (payload: InpaintPayload) => void;
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const drawingRef = useRef(false);
  const [instruction, setInstruction] = useState("");
  const [brushSize, setBrushSize] = useState(28);
  const [hasMask, setHasMask] = useState(false);
  const [message, setMessage] = useState("");
  const maskWidth = selectedCandidate?.prompt_snapshot.width ?? 512;
  const maskHeight = selectedCandidate?.prompt_snapshot.height ?? 512;

  useEffect(() => {
    clearMask();
  }, [selectedCandidate?.id]);

  function startDrawing(event: PointerEvent<HTMLCanvasElement>) {
    drawingRef.current = true;
    draw(event);
  }

  function stopDrawing() {
    drawingRef.current = false;
  }

  function draw(event: PointerEvent<HTMLCanvasElement>) {
    if (!drawingRef.current || !canvasRef.current) {
      return;
    }
    const canvas = canvasRef.current;
    const context = canvas.getContext("2d");
    if (!context) {
      return;
    }
    const rect = canvas.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * canvas.width;
    const y = ((event.clientY - rect.top) / rect.height) * canvas.height;
    context.fillStyle = "rgba(0, 0, 0, 1)";
    context.beginPath();
    context.arc(x, y, brushSize / 2, 0, Math.PI * 2);
    context.fill();
    setHasMask(true);
    setMessage("");
  }

  function clearMask() {
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (canvas && context) {
      context.clearRect(0, 0, canvas.width, canvas.height);
    }
    setHasMask(false);
    setMessage("");
  }

  function submit() {
    if (!selectedCandidate) {
      setMessage("请先选择候选图。");
      return;
    }
    if (!hasMask || !canvasRef.current) {
      setMessage("请先绘制遮罩。");
      return;
    }
    if (!instruction.trim()) {
      setMessage("请输入修改指令。");
      return;
    }
    onInpaint({
      maskDataUrl: canvasRef.current.toDataURL("image/png"),
      instruction: instruction.trim(),
      brushSize,
      sourceWidth: selectedCandidate.prompt_snapshot.width,
      sourceHeight: selectedCandidate.prompt_snapshot.height,
      width: selectedCandidate.prompt_snapshot.width,
      height: selectedCandidate.prompt_snapshot.height
    });
    clearMask();
  }

  return (
    <section className="inpaint-panel" aria-label="局部重绘">
      <div className="panel-heading">
        <h5>局部重绘</h5>
        <button type="button" onClick={clearMask} disabled={!hasMask}>
          清空遮罩
        </button>
      </div>
      {selectedCandidate ? (
        <div className="mask-canvas-wrap" style={{ aspectRatio: `${maskWidth} / ${maskHeight}` }}>
          <img alt="选中候选图" src={projectAssetUrl(projectId, selectedCandidate.image_path)} />
          <canvas
            ref={canvasRef}
            width={maskWidth}
            height={maskHeight}
            aria-label="遮罩画布"
            onPointerDown={startDrawing}
            onPointerMove={draw}
            onPointerUp={stopDrawing}
            onPointerLeave={stopDrawing}
          />
        </div>
      ) : (
        <p className="muted-text">选择候选图后可以绘制遮罩。</p>
      )}
      <div className="candidate-tools">
        <label>
          画笔大小
          <input
            type="number"
            min={1}
            max={256}
            value={brushSize}
            onChange={(event) => setBrushSize(Number(event.target.value))}
          />
        </label>
        <button type="button" onClick={submit}>
          提交局部重绘
        </button>
      </div>
      <label>
        修改指令
        <textarea value={instruction} onChange={(event) => setInstruction(event.target.value)} rows={2} />
      </label>
      {message ? <p className="inline-error">{message}</p> : null}
    </section>
  );
}

function currentBindings(project: Project | null): ProjectLoraBindings {
  return project?.asset_bindings ?? emptyBindings;
}

function boundCharacterLora(project: Project, characterId: string) {
  return currentBindings(project).character_loras.find((binding) => binding.character_id === characterId)?.lora.asset_id ?? "";
}

function isStyleLoraBound(project: Project, assetId: string) {
  return currentBindings(project).style_loras.some((binding) => binding.asset_id === assetId);
}

function splitWords(value: string) {
  return value
    .split(",")
    .map((word) => word.trim())
    .filter(Boolean);
}

function linesToList(value: string) {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function listToLines(value: string[] | undefined) {
  return (value ?? []).join("\n");
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function messageFromError(error: unknown) {
  return error instanceof Error ? error.message : "发生未知错误。";
}
