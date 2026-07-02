import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import {
  requestJson,
  type ControlAsset,
  type LoraAsset,
  type PageCompositionState,
  type PanelCandidate,
  type PanelGuidance,
  type Project,
  type StoryboardRefinement,
  type WorkflowTemplate
} from "./api";

const project: Project = {
  id: "project_1",
  title: "雨天训练 漫画草案",
  summary: "两个角色在雨天准备重要比赛。",
  source_input_type: "idea",
  source_text: "少女们在雨天准备一场重要比赛",
  manga_style_strategy: "color_illustration",
  characters: [
    {
      id: "char_1",
      name: "林夏",
      aliases: [],
      role: "主角",
      description: "行动力强。"
    }
  ],
  pages: Array.from({ length: 15 }, (_, index) => ({
    id: `page_${index + 1}`,
    index: index + 1,
    summary: `第 ${index + 1} 页剧情`,
    page_role: index === 0 ? "setup" : "transition",
    emotional_state: index === 0 ? "轻松期待" : "",
    key_event: index === 0 ? "林夏来到训练场门口" : "",
    page_turn_hook: index === 0 ? "雨声里传来脚步" : "",
    style_notes: index === 0 ? "彩色插画，背景简洁" : "",
    panels: [
      {
        id: `panel_${index + 1}_1`,
        index: 1,
        beat: "开场节拍",
        characters: ["char_1"],
        visual_brief: "日漫风格中景，角色站在雨中的训练场。",
        dialogue_draft: "林夏：开始吧。",
        panel_role: "establish_location",
        visual_focus: "雨中的训练场门口",
        must_show: ["林夏", "训练场门口", "雨"],
        avoid_show: ["复杂人群", "夸张装饰"],
        camera: "medium",
        complexity: "standard",
        pacing: "dialogue",
        style_notes: "主体清晰",
        manga_style_strategy: null
      }
    ]
  })),
  asset_bindings: {
    model_preset_id: null,
    character_loras: [],
    style_loras: []
  },
  active_snapshot_id: "snapshot_1",
  created_at: "2026-06-09T00:00:00Z",
  updated_at: "2026-06-09T00:00:00Z"
};

const baseLoras: LoraAsset[] = [
  {
    id: "lora_char",
    display_name: "林夏 LoRA",
    file_path: "/models/linxia.safetensors",
    scope: "character",
    trigger_words: ["linxia"],
    weight_model: 0.8,
    weight_clip: 0.8,
    notes: "",
    status: "missing",
    created_at: "2026-06-09T00:00:00Z",
    updated_at: "2026-06-09T00:00:00Z"
  },
  {
    id: "lora_style",
    display_name: "柔和画风",
    file_path: "/models/style.safetensors",
    scope: "style",
    trigger_words: ["soft style"],
    weight_model: 0.6,
    weight_clip: 0.6,
    notes: "",
    status: "missing",
    created_at: "2026-06-09T00:00:00Z",
    updated_at: "2026-06-09T00:00:00Z"
  }
];

describe("Story planning workspace", () => {
  let loras: LoraAsset[];
  let workflows: WorkflowTemplate[];
  let candidates: PanelCandidate[];
  let compositions: Record<string, PageCompositionState>;
  let guidanceMap: Record<string, PanelGuidance>;
  let controlAssets: ControlAsset[];
  let refinements: StoryboardRefinement[];
  let currentProject: Project;
  let lastInpaintPayload: Record<string, unknown> | null;
  let lastControlAssetPayload: Record<string, unknown> | null;
  let exportZipShouldFail: boolean;

  beforeEach(() => {
    loras = [...baseLoras];
    workflows = [];
    candidates = [];
    compositions = {};
    guidanceMap = {};
    controlAssets = [];
    refinements = [];
    currentProject = structuredClone(project);
    lastInpaintPayload = null;
    lastControlAssetPayload = null;
    exportZipShouldFail = false;
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: vi.fn(() => "blob:uma-export")
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      value: vi.fn()
    });
    HTMLAnchorElement.prototype.click = vi.fn();
    HTMLCanvasElement.prototype.getContext = vi.fn(
      () =>
        ({
          fillStyle: "",
          beginPath: vi.fn(),
          arc: vi.fn(),
          fill: vi.fn(),
          clearRect: vi.fn()
        }) as unknown as CanvasRenderingContext2D
    ) as unknown as HTMLCanvasElement["getContext"];
    HTMLCanvasElement.prototype.toDataURL = vi.fn(() => "data:image/png;base64,mask") as unknown as HTMLCanvasElement["toDataURL"];
    HTMLCanvasElement.prototype.getBoundingClientRect = vi.fn(
      () =>
        ({
          left: 0,
          top: 0,
          width: 512,
          height: 512,
          right: 512,
          bottom: 512,
          x: 0,
          y: 0,
          toJSON: () => ({})
        }) as DOMRect
    ) as unknown as HTMLCanvasElement["getBoundingClientRect"];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = input.toString();
      const method = init?.method ?? "GET";

      if (url.endsWith("/llm/config") && method === "GET") {
        return jsonResponse({ base_url: "mock://local", model: "qwen3:8b", api_key: "" });
      }
      if (url.endsWith("/llm/config") && method === "PUT") {
        return jsonResponse(JSON.parse(init?.body as string));
      }
      if (url.endsWith("/llm/test")) {
        return jsonResponse({ ok: true, message: "模型接口连通。", model: "qwen3:8b" });
      }
      if (url.endsWith("/comfyui/config") && method === "GET") {
        return jsonResponse(null);
      }
      if (url.endsWith("/comfyui/config") && method === "PUT") {
        return jsonResponse({ ...JSON.parse(init?.body as string), reachable: false });
      }
      if (url.endsWith("/comfyui/check")) {
        return jsonResponse({
          base_url: "mock://comfyui",
          reachable: true,
          last_checked_at: "2026-06-09T00:00:00Z",
          device_summary: "mock comfyui / cuda device",
          error_message: null
        });
      }
      if (url.endsWith("/model-presets")) {
        return jsonResponse([
          {
            id: "noobai-xl",
            name: "NoobAI-XL",
            base_model: "NoobAI-XL / SDXL",
            prompt_style: "tags",
            positive_prefix: "masterpiece",
            negative_prompt: "lowres",
            sampler_candidates: ["Euler"],
            steps_range: [28, 40],
            cfg_range: [3.5, 5.5],
            size_presets: ["1024x1024"]
          }
        ]);
      }
      if (url.endsWith("/lora-assets") && method === "GET") {
        return jsonResponse(loras);
      }
      if (url.endsWith("/lora-assets") && method === "POST") {
        const body = JSON.parse(init?.body as string);
        const created = {
          id: "lora_created",
          ...body,
          status: "missing",
          created_at: "2026-06-09T00:00:00Z",
          updated_at: "2026-06-09T00:00:00Z"
        };
        loras = [created, ...loras];
        return jsonResponse(created);
      }
      if (url.endsWith("/workflows") && method === "GET") {
        return jsonResponse(workflows);
      }
      if (url.endsWith("/workflows") && method === "POST") {
        const body = JSON.parse(init?.body as string);
        const created = {
          id: "workflow_1",
          ...body,
          is_usable: false,
          missing_fields: ["negative_prompt", "seed", "width", "height"],
          created_at: "2026-06-09T00:00:00Z",
          updated_at: "2026-06-09T00:00:00Z"
        };
        workflows = [created];
        return jsonResponse(created);
      }
      if (url.endsWith("/projects") && method === "GET") {
        return jsonResponse([]);
      }
      if (url.endsWith("/planning/projects")) {
        return jsonResponse(currentProject);
      }
      if (url.endsWith(`/projects/${project.id}/asset-bindings`) && method === "PUT") {
        currentProject = { ...currentProject, asset_bindings: JSON.parse(init?.body as string) };
        return jsonResponse(currentProject);
      }
      const guidanceMatch = url.match(/\/projects\/project_1\/panels\/([^/]+)\/guidance$/);
      if (guidanceMatch && method === "GET") {
        const panelId = guidanceMatch[1];
        guidanceMap[panelId] = guidanceMap[panelId] ?? defaultGuidance(panelId);
        return jsonResponse(guidanceMap[panelId]);
      }
      if (guidanceMatch && method === "PUT") {
        const panelId = guidanceMatch[1];
        guidanceMap[panelId] = JSON.parse(init?.body as string);
        return jsonResponse({ ...guidanceMap[panelId], panel_id: panelId, updated_at: "2026-06-09T00:01:00Z" });
      }
      if (url.match(/\/projects\/project_1\/control-assets(\?.*)?$/) && method === "GET") {
        const parsed = new URL(url);
        const panelId = parsed.searchParams.get("panel_id");
        return jsonResponse(panelId ? controlAssets.filter((control) => control.panel_id === panelId) : controlAssets);
      }
      const controlGenerateMatch = url.match(/\/projects\/project_1\/pages\/([^/]+)\/panels\/([^/]+)\/control-assets\/generate$/);
      if (controlGenerateMatch && method === "POST") {
        const panelId = controlGenerateMatch[2];
        const body = JSON.parse(init?.body as string);
        lastControlAssetPayload = body;
        const control: ControlAsset = {
          id: "control_generated_1",
          project_id: project.id,
          panel_id: panelId,
          kind: body.kind,
          source: body.source_candidate_id ? "candidate_extract" : "auto_layout",
          image_path: `controls/${panelId}/control_generated_1.png`,
          source_image_path: null,
          source_candidate_id: body.source_candidate_id ?? null,
          default_strength: 0.65,
          processor_settings: body.processor_settings ?? {},
          status: "draft",
          created_at: "2026-06-09T00:00:00Z",
          updated_at: "2026-06-09T00:00:00Z"
        };
        controlAssets = [control, ...controlAssets];
        return jsonResponse(control);
      }
      const controlAcceptMatch = url.match(/\/projects\/project_1\/control-assets\/([^/]+)\/accept$/);
      if (controlAcceptMatch && method === "POST") {
        const controlId = controlAcceptMatch[1];
        const accepted = controlAssets.find((control) => control.id === controlId);
        if (!accepted) {
          return jsonResponse({ detail: "控制图不存在。" }, 404);
        }
        const nextControl = { ...accepted, status: "accepted" as const, updated_at: "2026-06-09T00:02:00Z" };
        controlAssets = controlAssets.map((control) => (control.id === controlId ? nextControl : control));
        return jsonResponse(nextControl);
      }
      const controlRejectMatch = url.match(/\/projects\/project_1\/control-assets\/([^/]+)\/reject$/);
      if (controlRejectMatch && method === "POST") {
        const controlId = controlRejectMatch[1];
        const rejected = controlAssets.find((control) => control.id === controlId);
        if (!rejected) {
          return jsonResponse({ detail: "控制图不存在。" }, 404);
        }
        const nextControl = { ...rejected, status: "rejected" as const, updated_at: "2026-06-09T00:02:00Z" };
        controlAssets = controlAssets.map((control) => (control.id === controlId ? nextControl : control));
        return jsonResponse(nextControl);
      }
      if (url.endsWith(`/projects/${project.id}/storyboard-refinements`) && method === "GET") {
        return jsonResponse(refinements);
      }
      const pageRefinementMatch = url.match(/\/projects\/project_1\/pages\/([^/]+)\/storyboard-refinements$/);
      if (pageRefinementMatch && method === "POST") {
        const pageId = pageRefinementMatch[1];
        const created = makeRefinement(pageId, null);
        refinements = [created, ...refinements];
        return jsonResponse(created);
      }
      const panelRefinementMatch = url.match(/\/projects\/project_1\/pages\/([^/]+)\/panels\/([^/]+)\/storyboard-refinements$/);
      if (panelRefinementMatch && method === "POST") {
        const pageId = panelRefinementMatch[1];
        const panelId = panelRefinementMatch[2];
        const created = makeRefinement(pageId, panelId);
        refinements = [created, ...refinements];
        return jsonResponse(created);
      }
      const refinementMatch = url.match(/\/projects\/project_1\/storyboard-refinements\/([^/]+)$/);
      if (refinementMatch && method === "PUT") {
        const refinementId = refinementMatch[1];
        const body = JSON.parse(init?.body as string) as { candidate_panels: StoryboardRefinement["candidate_panels"] };
        refinements = refinements.map((refinement) =>
          refinement.id === refinementId ? { ...refinement, candidate_panels: body.candidate_panels } : refinement
        );
        return jsonResponse(refinements.find((refinement) => refinement.id === refinementId));
      }
      const acceptMatch = url.match(/\/projects\/project_1\/storyboard-refinements\/([^/]+)\/accept$/);
      if (acceptMatch && method === "POST") {
        const refinementId = acceptMatch[1];
        const refinement = refinements.find((item) => item.id === refinementId);
        if (!refinement) {
          return jsonResponse({ detail: "分镜细化不存在。" }, 404);
        }
        currentProject = {
          ...currentProject,
          pages: currentProject.pages.map((page) =>
            page.id === refinement.page_id ? { ...page, panels: refinement.candidate_panels } : page
          )
        };
        const accepted = { ...refinement, status: "accepted" as const };
        refinements = refinements.map((item) => (item.id === refinementId ? accepted : item));
        return jsonResponse({ refinement: accepted, project: currentProject });
      }
      const abandonMatch = url.match(/\/projects\/project_1\/storyboard-refinements\/([^/]+)\/abandon$/);
      if (abandonMatch && method === "POST") {
        const refinementId = abandonMatch[1];
        const refinement = refinements.find((item) => item.id === refinementId);
        if (!refinement) {
          return jsonResponse({ detail: "分镜细化不存在。" }, 404);
        }
        const abandoned = { ...refinement, status: "abandoned" as const };
        refinements = refinements.map((item) => (item.id === refinementId ? abandoned : item));
        return jsonResponse({ refinement: abandoned, project: null });
      }
      const compositionMatch = url.match(/\/projects\/project_1\/pages\/([^/]+)\/composition$/);
      if (compositionMatch && method === "GET") {
        const pageId = compositionMatch[1];
        compositions[pageId] = compositions[pageId] ?? defaultComposition(currentProject, pageId);
        return jsonResponse(compositions[pageId]);
      }
      if (compositionMatch && method === "PUT") {
        const pageId = compositionMatch[1];
        compositions[pageId] = JSON.parse(init?.body as string);
        return jsonResponse({ ...compositions[pageId], updated_at: "2026-06-09T00:01:00Z" });
      }
      if (url.match(/\/projects\/project_1\/pages\/[^/]+\/export\.png(\?.*)?$/) && method === "GET") {
        return blobResponse("png", "image/png");
      }
      if (url.match(/\/projects\/project_1\/exports\/pages\.zip(\?.*)?$/) && method === "GET") {
        if (exportZipShouldFail) {
          return jsonResponse({ detail: "第 2 页第 1 格没有选中候选图。" }, 400);
        }
        return blobResponse("zip", "application/zip");
      }
      if (url.includes(`/projects/${project.id}/pages/`) && url.includes("/generation-tasks")) {
        candidates = [
          {
            id: "candidate_1",
            project_id: project.id,
            page_id: "page_1",
            panel_id: "panel_1_1",
            image_path: "panels/panel_1_1/candidates/candidate_1.svg",
            thumbnail_path: null,
            seed: 123,
            prompt_snapshot: {
              visual_brief: "日漫风格中景",
              positive_prompt: "masterpiece, 林夏, 日漫风格中景",
              negative_prompt: "lowres",
              model_preset_id: "noobai-xl",
              character_triggers: ["林夏"],
              style_triggers: [],
              lora_bindings: [],
              width: 832,
              height: 1216,
              seed: 123,
              panel_role: "establish_location",
              visual_focus: "雨中的训练场门口",
              must_show: ["林夏", "训练场门口", "雨"],
              avoid_show: ["复杂人群", "夸张装饰"],
              camera: "medium",
              complexity: "standard",
              manga_style_strategy: "color_illustration"
            },
            workflow_id: "workflow_1",
            comfy_prompt_id: "mock_prompt",
            generation_type: "txt2img",
            created_at: "2026-06-09T00:00:00Z"
          }
        ];
        currentProject = {
          ...currentProject,
          pages: currentProject.pages.map((page) => ({
            ...page,
            panels: page.panels.map((panel) =>
              panel.id === "panel_1_1" ? { ...panel, selected_candidate_id: "candidate_1" } : panel
            )
          }))
        };
        return jsonResponse({
          id: "generation_1",
          project_id: project.id,
          page_id: "page_1",
          panel_id: "panel_1_1",
          workflow_id: "workflow_1",
          status: "succeeded",
          requested_count: 1,
          succeeded_count: 1,
          failed_count: 0,
          candidate_ids: ["candidate_1"],
          comfy_prompt_ids: ["mock_prompt"],
          error_message: null,
          created_at: "2026-06-09T00:00:00Z",
          updated_at: "2026-06-09T00:00:00Z"
        });
      }
      if (url.endsWith(`/projects/${project.id}/panels/panel_1_1/candidates`)) {
        return jsonResponse(candidates);
      }
      if (url.endsWith(`/projects/${project.id}/panels/panel_1_1/selected-candidate`) && method === "PUT") {
        const body = JSON.parse(init?.body as string);
        currentProject = {
          ...currentProject,
          pages: currentProject.pages.map((page) => ({
            ...page,
            panels: page.panels.map((panel) =>
              panel.id === "panel_1_1" ? { ...panel, selected_candidate_id: body.candidate_id } : panel
            )
          }))
        };
        return jsonResponse(currentProject);
      }
      if (url.includes(`/projects/${project.id}/pages/`) && url.includes("/inpaint-tasks")) {
        const inpaintPayload = JSON.parse(init?.body as string) as Record<string, unknown>;
        lastInpaintPayload = inpaintPayload;
        const child: PanelCandidate = {
          ...candidates[0],
          id: "candidate_2",
          seed: 456,
          generation_type: "inpaint" as const,
          parent_candidate_id: "candidate_1",
          mask_path: "panels/panel_1_1/masks/mask_1.png",
          mask_metadata: {
            mask_path: "panels/panel_1_1/masks/mask_1.png",
            source_width: Number(inpaintPayload.source_width),
            source_height: Number(inpaintPayload.source_height),
            mask_width: Number(inpaintPayload.width),
            mask_height: Number(inpaintPayload.height),
            brush_size: 28
          },
          inpaint_instruction: String(inpaintPayload.inpaint_instruction)
        };
        candidates = [...candidates, child];
        currentProject = {
          ...currentProject,
          pages: currentProject.pages.map((page) => ({
            ...page,
            panels: page.panels.map((panel) =>
              panel.id === "panel_1_1" ? { ...panel, selected_candidate_id: "candidate_2" } : panel
            )
          }))
        };
        return jsonResponse({
          id: "generation_2",
          project_id: project.id,
          page_id: "page_1",
          panel_id: "panel_1_1",
          workflow_id: "workflow_inpaint",
          status: "succeeded",
          requested_count: 1,
          succeeded_count: 1,
          failed_count: 0,
          candidate_ids: ["candidate_2"],
          comfy_prompt_ids: ["mock_inpaint"],
          error_message: null,
          created_at: "2026-06-09T00:00:00Z",
          updated_at: "2026-06-09T00:00:00Z"
        });
      }
      if (url.endsWith(`/projects/${project.id}`) && method === "GET") {
        return jsonResponse(currentProject);
      }
      if (url.endsWith(`/projects/${project.id}`) && method === "PUT") {
        currentProject = JSON.parse(init?.body as string);
        return jsonResponse(currentProject);
      }
      return jsonResponse({ detail: "not found" }, 404);
    });
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("creates a project and saves character edits", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));

    await screen.findByDisplayValue("雨天训练 漫画草案");
    expect(screen.getByText("15 页 / 1 个角色")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("角色 1 名称"), { target: { value: "林夏改" } });
    fireEvent.click(screen.getByRole("button", { name: "保存编辑" }));

    await waitFor(() => expect(screen.getByText("编辑已保存")).toBeInTheDocument());
    expect(screen.getByDisplayValue("林夏改")).toBeInTheDocument();
  });

  it("shows model test status", async () => {
    render(<App />);

    await screen.findByDisplayValue("mock://local");
    fireEvent.click(screen.getByRole("button", { name: "测试" }));

    await waitFor(() => expect(screen.getByText("模型接口连通。")).toBeInTheDocument());
  });

  it("registers lora assets and imports workflows", async () => {
    render(<App />);

    await screen.findByText("林夏 LoRA");
    fireEvent.change(screen.getAllByLabelText("名称")[0], { target: { value: "新角色 LoRA" } });
    fireEvent.change(screen.getByLabelText("文件路径"), { target: { value: "/models/new.safetensors" } });
    fireEvent.change(screen.getByLabelText("触发词"), { target: { value: "new character" } });
    fireEvent.click(screen.getByRole("button", { name: "登记 LoRA" }));

    await screen.findByText("新角色 LoRA");

    fireEvent.change(screen.getAllByLabelText("名称")[1], { target: { value: "txt2img 默认" } });
    fireEvent.click(screen.getByRole("button", { name: "导入 workflow" }));

    await screen.findByText("txt2img 默认");
    expect(screen.getByText(/workflow 缺少/)).toBeInTheDocument();
  });

  it("checks comfyui and saves project asset bindings", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.click(screen.getByRole("button", { name: "检查" }));
    await waitFor(() => expect(screen.getByText("ComfyUI 可用")).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    fireEvent.change(screen.getByLabelText("模型预设"), { target: { value: "noobai-xl" } });
    fireEvent.change(screen.getByLabelText("林夏 的角色 LoRA"), { target: { value: "lora_char" } });
    fireEvent.click(screen.getByLabelText("柔和画风"));
    fireEvent.click(screen.getByRole("button", { name: "保存绑定" }));

    await waitFor(() => expect(screen.getByText("资产绑定已保存")).toBeInTheDocument());
  });

  it("generates panel candidates and selects the first result", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    fireEvent.change(screen.getAllByLabelText("候选数量")[0], { target: { value: "1" } });
    fireEvent.click(screen.getAllByRole("button", { name: "生成候选图" })[0]);

    await screen.findByText("任务 succeeded · 1 成功 · 0 失败");
    expect(screen.getByText("seed 123")).toBeInTheDocument();
    expect(screen.getByText("格级作用 establish_location · 复杂度 standard")).toBeInTheDocument();
    expect(screen.getByText("视觉焦点：雨中的训练场门口")).toBeInTheDocument();
    expect(screen.getByText("必须出现：林夏、训练场门口、雨")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "已选择" })).toBeDisabled();
  });

  it("edits sample-guided project, page, and panel metadata", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    expect(screen.getByLabelText("漫画风格策略")).toHaveDisplayValue("彩色插画");
    expect(screen.getAllByLabelText("页面功能")[0]).toHaveDisplayValue("setup");
    expect(screen.getAllByLabelText("情绪状态")[0]).toHaveDisplayValue("轻松期待");
    expect(screen.getAllByLabelText("关键事件")[0]).toHaveDisplayValue("林夏来到训练场门口");
    expect(screen.getAllByLabelText("页尾钩子")[0]).toHaveDisplayValue("雨声里传来脚步");
    expect(screen.getAllByLabelText("页面风格备注")[0]).toHaveDisplayValue("彩色插画，背景简洁");
    expect(screen.getAllByLabelText("格级作用")[0]).toHaveDisplayValue("establish_location");
    expect(screen.getAllByLabelText("视觉焦点")[0]).toHaveDisplayValue("雨中的训练场门口");
    expect(screen.getAllByLabelText("必须出现")[0]).toHaveDisplayValue("林夏\n训练场门口\n雨");
    expect(screen.getAllByLabelText("避免出现")[0]).toHaveDisplayValue("复杂人群\n夸张装饰");
    expect(screen.getAllByLabelText("镜头")[0]).toHaveDisplayValue("medium");
    expect(screen.getAllByLabelText("复杂度")[0]).toHaveDisplayValue("standard");
    expect(screen.getAllByLabelText("分镜格风格覆盖")[0]).toHaveDisplayValue("跟随项目");

    fireEvent.change(screen.getAllByLabelText("必须出现")[0], { target: { value: "林夏\n门口雨伞" } });
    fireEvent.change(screen.getAllByLabelText("复杂度")[0], { target: { value: "simple" } });
    fireEvent.click(screen.getByRole("button", { name: "保存编辑" }));

    await waitFor(() => expect(screen.getByText("编辑已保存")).toBeInTheDocument());
    expect(currentProject.pages[0].panels[0].must_show).toEqual(["林夏", "门口雨伞"]);
    expect(currentProject.pages[0].panels[0].complexity).toBe("simple");
  });

  it("reviews reference and control guidance before generating a panel", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    expect(screen.getAllByText("参考图与控制图")).toHaveLength(15);
    expect(screen.getAllByRole("button", { name: "生成 layout 控制图" })).toHaveLength(15);
    expect(screen.getAllByRole("button", { name: "从候选图提取 edge" })[0]).toBeDisabled();
    const controlToggles = screen.getAllByLabelText("使用控制图");
    expect(controlToggles[0]).toBeChecked();
    await waitFor(() => expect(controlToggles[0]).toBeEnabled());

    fireEvent.click(screen.getAllByRole("button", { name: "生成 layout 控制图" })[0]);

    await screen.findByText("控制图 draft");
    await waitFor(() => expect(guidanceMap.panel_1_1.control_enabled).toBe(false));
    expect(screen.getAllByLabelText("使用控制图")[0]).not.toBeChecked();
    expect(screen.getByRole("button", { name: "接受控制图" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "拒绝控制图" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "接受控制图" }));

    await waitFor(() => expect(controlAssets[0].status).toBe("accepted"));
    expect(guidanceMap.panel_1_1.control_asset_ids).toEqual(["control_generated_1"]);
    expect(guidanceMap.panel_1_1.control_enabled).toBe(true);
    expect(screen.getAllByLabelText("使用控制图")[0]).toBeChecked();
  });

  it("reviews, edits, saves, and accepts storyboard refinement candidates", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    fireEvent.click(screen.getAllByRole("button", { name: "细化分镜" })[0]);

    await screen.findByText("单格分镜细化");
    expect(screen.getByText(/可细拆/)).toBeInTheDocument();
    expect(screen.getByText(/画面简化/)).toBeInTheDocument();
    expect(screen.getAllByLabelText("格级作用")[0]).toHaveDisplayValue("advance_action");
    expect(screen.getAllByLabelText("视觉焦点")[0]).toHaveDisplayValue("训练场入口");
    expect(screen.getAllByLabelText("必须出现")[0]).toHaveDisplayValue("林夏\n训练场入口");
    expect(screen.getAllByLabelText("避免出现")[0]).toHaveDisplayValue("复杂背景");
    expect(screen.getAllByLabelText("镜头")[0]).toHaveDisplayValue("medium");
    expect(screen.getAllByLabelText("复杂度")[0]).toHaveDisplayValue("simple");

    fireEvent.change(screen.getAllByLabelText("节拍")[0], { target: { value: "人工调整后的动作起点" } });
    fireEvent.change(screen.getAllByLabelText("视觉焦点")[0], { target: { value: "门口水洼" } });
    fireEvent.click(screen.getByRole("button", { name: "保存候选" }));

    await waitFor(() => expect(screen.getByText("细化候选已保存")).toBeInTheDocument());
    expect(refinements[0].candidate_panels[0].beat).toBe("人工调整后的动作起点");
    expect(refinements[0].candidate_panels[0].visual_focus).toBe("门口水洼");

    fireEvent.click(screen.getByRole("button", { name: "接受细化" }));

    await waitFor(() => expect(screen.getByText("分镜细化已接受")).toBeInTheDocument());
    expect(currentProject.pages[0].panels[0].beat).toBe("人工调整后的动作起点");
    expect(currentProject.pages[0].panels[0].visual_focus).toBe("门口水洼");
    expect(screen.getByDisplayValue("人工调整后的动作起点")).toBeInTheDocument();
  });

  it("abandons storyboard refinement without changing the project", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    fireEvent.click(screen.getAllByRole("button", { name: "细化页面" })[0]);
    await screen.findByText("页面分镜细化");
    fireEvent.click(screen.getByRole("button", { name: "放弃" }));

    await waitFor(() => expect(screen.getByText("分镜细化已放弃")).toBeInTheDocument());
    expect(currentProject.pages[0].panels[0].beat).toBe("开场节拍");
  });

  it("guards blank masks and submits inpaint after drawing", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");
    fireEvent.change(screen.getAllByLabelText("候选数量")[0], { target: { value: "1" } });
    fireEvent.click(screen.getAllByRole("button", { name: "生成候选图" })[0]);
    await screen.findByText("seed 123");

    fireEvent.change(screen.getAllByLabelText("修改指令")[0], { target: { value: "把表情改得更坚定" } });
    fireEvent.click(screen.getAllByRole("button", { name: "提交局部重绘" })[0]);
    expect(await screen.findByText("请先绘制遮罩。")).toBeInTheDocument();

    fireEvent.pointerDown(screen.getAllByLabelText("遮罩画布")[0], { clientX: 128, clientY: 128 });
    fireEvent.pointerUp(screen.getAllByLabelText("遮罩画布")[0]);
    fireEvent.click(screen.getAllByRole("button", { name: "提交局部重绘" })[0]);

    await screen.findByText("局部重绘完成");
    expect(screen.getByText("seed 456")).toBeInTheDocument();
    expect(lastInpaintPayload).toMatchObject({
      source_width: 832,
      source_height: 1216,
      width: 832,
      height: 1216
    });

    await waitFor(() => expect(screen.getAllByRole("button", { name: "从候选图提取 edge" })[0]).toBeEnabled());
    fireEvent.click(screen.getAllByRole("button", { name: "从候选图提取 edge" })[0]);

    await waitFor(() =>
      expect(lastControlAssetPayload).toMatchObject({
        kind: "lineart",
        source_candidate_id: "candidate_2"
      })
    );
  });

  it("edits and saves page composition with a vertical dialogue object", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    fireEvent.change(screen.getAllByLabelText("候选数量")[0], { target: { value: "1" } });
    fireEvent.click(screen.getAllByRole("button", { name: "生成候选图" })[0]);
    await screen.findByText("seed 123");

    fireEvent.click(screen.getByRole("button", { name: "打开页面" }));
    await screen.findByLabelText("页面合成预览");
    expect(screen.getByAltText("第 1 格候选图")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("页面模板"), { target: { value: "four-grid" } });
    expect(screen.getAllByText("空槽位").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: "对白气泡" }));
    fireEvent.change(screen.getByLabelText("文本"), { target: { value: "竖排对白" } });
    expect(screen.getAllByText("竖排对白").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: "保存合成" }));
    await waitFor(() => expect(screen.getByText("页面合成已保存")).toBeInTheDocument());
    expect(compositions.page_1.template_id).toBe("four-grid");
    expect(compositions.page_1.text_objects[0]).toMatchObject({
      text: "竖排对白",
      writing_mode: "vertical"
    });
  });

  it("downloads the current composed page as PNG", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    fireEvent.click(screen.getByRole("button", { name: "导出当前页 PNG" }));

    await waitFor(() => expect(screen.getByText("当前页 PNG 已导出")).toBeInTheDocument());
    expect(URL.createObjectURL).toHaveBeenCalled();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:uma-export");
    expect(HTMLAnchorElement.prototype.click).toHaveBeenCalled();
  });

  it("keeps text layer disabled by default when exporting page images", async () => {
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    const textLayerToggle = screen.getByLabelText("导出文字层");
    expect(textLayerToggle).not.toBeChecked();
    fireEvent.click(screen.getByRole("button", { name: "导出当前页 PNG" }));

    await waitFor(() => expect(screen.getByText("当前页 PNG 已导出")).toBeInTheDocument());
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining("/projects/project_1/pages/page_1/export.png?include_text=false")
    );
  });

  it("shows export failures from the backend", async () => {
    exportZipShouldFail = true;
    render(<App />);

    await screen.findByRole("heading", { name: "漫画脚本工作台" });
    fireEvent.change(screen.getByLabelText("原始输入"), {
      target: { value: "少女们在雨天准备一场重要比赛" }
    });
    fireEvent.click(screen.getByRole("button", { name: "生成漫画脚本" }));
    await screen.findByDisplayValue("雨天训练 漫画草案");

    fireEvent.click(screen.getByRole("button", { name: "导出全本 PNG" }));

    await waitFor(() => expect(screen.getByText("第 2 页第 1 格没有选中候选图。")).toBeInTheDocument());
  });
});

describe("API errors", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("formats FastAPI validation detail arrays", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse(
          {
            detail: [
              {
                loc: ["body", "target_pages"],
                msg: "Input should be greater than or equal to 15"
              }
            ]
          },
          422
        )
      )
    );

    await expect(requestJson("/planning/projects")).rejects.toThrow(
      "body.target_pages: Input should be greater than or equal to 15"
    );
  });
});

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" }
  });
}

function blobResponse(body: string, contentType: string) {
  return new Response(new Blob([body], { type: contentType }), {
    status: 200,
    headers: { "Content-Type": contentType }
  });
}

function defaultComposition(sourceProject: Project, pageId: string): PageCompositionState {
  const page = sourceProject.pages.find((item) => item.id === pageId) ?? sourceProject.pages[0];
  return {
    project_id: sourceProject.id,
    page_id: page.id,
    page_width: 1200,
    page_height: 1800,
    template_id: "single",
    reading_direction: "rtl",
    slots: [
      {
        slot_id: "slot_1",
        panel_id: page.panels[0]?.id ?? null,
        x: 0.03,
        y: 0.03,
        width: 0.94,
        height: 0.94,
        crop_mode: "cover",
        order: 1
      }
    ],
    text_objects: [],
    updated_at: "2026-06-09T00:00:00Z"
  };
}

function defaultGuidance(panelId: string): PanelGuidance {
  return {
    panel_id: panelId,
    reference_asset_ids: [],
    control_asset_ids: [],
    workflow_template_id: null,
    generation_mode: "txt2img",
    weights: {},
    control_enabled: true,
    prompt_override: null,
    negative_prompt_override: null,
    notes: "",
    updated_at: "2026-06-09T00:00:00Z"
  };
}

function makeRefinement(pageId: string, panelId: string | null): StoryboardRefinement {
  return {
    id: panelId ? "refinement_panel_1" : "refinement_page_1",
    project_id: project.id,
    page_id: pageId,
    source_panel_id: panelId,
    scope: panelId ? "panel" : "page",
    status: "draft",
    source_summary: panelId ? "开场节拍" : "第 1 页剧情",
    candidate_panels: [
      {
        id: "refined_panel_1",
        index: 1,
        beat: "拆细后的动作起点",
        characters: ["char_1"],
        visual_brief: "训练场门口，角色抬头看向雨。",
        dialogue_draft: "",
        panel_role: "advance_action",
        visual_focus: "训练场入口",
        must_show: ["林夏", "训练场入口"],
        avoid_show: ["复杂背景"],
        camera: "medium",
        complexity: "simple",
        pacing: "silent_pause",
        style_notes: "压缩背景",
        manga_style_strategy: null
      },
      {
        id: "refined_panel_2",
        index: 2,
        beat: "角色说出对白。",
        characters: ["char_1"],
        visual_brief: "角色半身，表情坚定。",
        dialogue_draft: "林夏：开始吧。",
        panel_role: "reaction",
        visual_focus: "林夏的表情",
        must_show: ["林夏表情"],
        avoid_show: ["多人同框"],
        camera: "close_up",
        complexity: "simple",
        pacing: "dialogue",
        style_notes: "",
        manga_style_strategy: null
      }
    ],
    suggestions: [
      {
        id: "suggestion_1",
        kind: "can_split",
        message: "可以拆成动作和对白格。",
        panel_index: 1,
        alternative_summary: ""
      },
      {
        id: "suggestion_2",
        kind: "simplification",
        message: "画面已经减少非必要装饰。",
        panel_index: null,
        alternative_summary: ""
      }
    ],
    created_at: "2026-06-09T00:00:00Z",
    updated_at: "2026-06-09T00:00:00Z"
  };
}
