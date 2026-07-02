import { describe, expect, it } from "vitest";
import type { PanelCandidate, Project } from "./api";

describe("sample-guided storyboard API types", () => {
  it("model project, page, panel, and prompt snapshot metadata used by the editor", () => {
    const project = {
      id: "project_sample_guided",
      title: "乔迁派对",
      summary: "训练员拜访奇宝。",
      source_input_type: "novel",
      source_text: "训练员来到公寓门口。",
      manga_style_strategy: "monochrome_manga",
      characters: [{ id: "char_1", name: "训练员", aliases: [], role: "主角", description: "" }],
      pages: [
        {
          id: "page_1",
          index: 1,
          summary: "训练员来到门口。",
          page_role: "setup",
          emotional_state: "轻松期待",
          key_event: "确认门牌并按门铃",
          page_turn_hook: "门缝里透出暖光",
          style_notes: "黑白漫画，轻网点",
          panels: [
            {
              id: "panel_1",
              index: 1,
              beat: "训练员按下门铃。",
              characters: ["char_1"],
              visual_brief: "门铃按钮特写。",
              dialogue_draft: "",
              selected_candidate_id: null,
              guidance: null,
              panel_role: "object_focus",
              visual_focus: "门铃按钮",
              must_show: ["手指按下门铃按钮"],
              avoid_show: ["完整客厅"],
              camera: "object_close_up",
              complexity: "simple",
              pacing: "silent_pause",
              style_notes: "压缩背景",
              manga_style_strategy: "monochrome_manga"
            }
          ]
        }
      ],
      asset_bindings: { model_preset_id: null, character_loras: [], style_loras: [] },
      active_snapshot_id: null,
      created_at: "2026-07-02T00:00:00Z",
      updated_at: "2026-07-02T00:00:00Z"
    } satisfies Project;

    const promptSnapshot = {
      visual_brief: "门铃按钮特写。",
      positive_prompt: "monochrome manga, doorbell button",
      negative_prompt: "lowres",
      model_preset_id: "noobai-xl",
      character_triggers: ["trainer"],
      style_triggers: [],
      lora_bindings: [],
      width: 832,
      height: 1216,
      seed: 123,
      panel_role: "object_focus",
      visual_focus: "门铃按钮",
      must_show: ["手指按下门铃按钮"],
      avoid_show: ["完整客厅"],
      camera: "object_close_up",
      complexity: "simple",
      manga_style_strategy: "monochrome_manga"
    } satisfies PanelCandidate["prompt_snapshot"];

    expect(project.pages[0].panels[0].must_show).toEqual(["手指按下门铃按钮"]);
    expect(promptSnapshot.manga_style_strategy).toBe("monochrome_manga");
  });
});
