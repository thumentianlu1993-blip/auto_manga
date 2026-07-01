import { describe, expect, expectTypeOf, it } from "vitest";
import { api } from "./api";
import type {
  ComfyUIConfig,
  ControlAsset,
  GenerationTask,
  GuidanceSnapshot,
  Panel,
  PanelCandidate,
  PanelGuidance,
  ReferenceAsset,
  WorkflowTemplate
} from "./api";

describe("reference guidance API types", () => {
  it("keeps reference and control asset contracts available to the frontend", () => {
    expectTypeOf<ReferenceAsset>().toMatchTypeOf<{
      id: string;
      project_id: string;
      scope: "character" | "costume" | "scene" | "style";
      source: "uploaded" | "generated" | "candidate" | "extracted";
      image_path: string;
      thumbnail_path?: string | null;
      locked: boolean;
    }>();
    expectTypeOf<ControlAsset>().toMatchTypeOf<{
      id: string;
      project_id: string;
      panel_id?: string | null;
      kind: "layout" | "scribble" | "canny" | "lineart" | "depth" | "openpose" | "mask";
      source: "auto_layout" | "uploaded" | "scene_master" | "candidate_extract" | "manual_edit";
      image_path: string;
      status: "draft" | "accepted" | "rejected";
    }>();
  });

  it("keeps panel guidance and immutable snapshot fields visible in generated records", () => {
    expectTypeOf<Panel>().toMatchTypeOf<{ guidance?: PanelGuidance | null }>();
    expectTypeOf<PanelGuidance>().toMatchTypeOf<{
      panel_id: string;
      reference_asset_ids: string[];
      control_asset_ids: string[];
      generation_mode: "txt2img" | "img2img" | "inpaint";
      control_enabled: boolean;
    }>();
    expectTypeOf<PanelCandidate>().toMatchTypeOf<{ guidance_snapshot?: GuidanceSnapshot | null }>();
    expectTypeOf<GenerationTask>().toMatchTypeOf<{ guidance_snapshot?: GuidanceSnapshot | null }>();
  });

  it("keeps workflow and ComfyUI capability fields synchronized", () => {
    expectTypeOf<WorkflowTemplate>().toMatchTypeOf<{
      capabilities: string[];
      missing_fields: string[];
    }>();
    expectTypeOf<ComfyUIConfig>().toMatchTypeOf<{
      node_capabilities?: {
        load_image: boolean;
        ip_adapter: boolean;
        controlnet: boolean;
        available_node_types: string[];
      } | null;
    }>();
  });

  it("exposes reference and control guidance API client methods", () => {
    expect(api.listReferenceAssets).toEqual(expect.any(Function));
    expect(api.createReferenceAsset).toEqual(expect.any(Function));
    expect(api.createReferenceAssetFromCandidate).toEqual(expect.any(Function));
    expect(api.listControlAssets).toEqual(expect.any(Function));
    expect(api.createControlAsset).toEqual(expect.any(Function));
    expect(api.acceptControlAsset).toEqual(expect.any(Function));
    expect(api.generateControlAssetDraft).toEqual(expect.any(Function));
    expect(api.getPanelGuidance).toEqual(expect.any(Function));
    expect(api.savePanelGuidance).toEqual(expect.any(Function));
  });
});
