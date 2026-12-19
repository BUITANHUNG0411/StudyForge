import type { LessonLanguage, SceneKey } from "./types";

export interface UiStrings {
  appTitle: string;
  appSubtitle: string;
  scenesLabel: string;
  sceneTitles: Record<SceneKey, string>;
  sceneCaptionLabel: string;
  stepsLabel: string;
  stepLabel: (current: number, total: number) => string;
  previous: string;
  next: string;
  aiMarker: string;
  relationsNote: string;
  keyboardHint: string;
  sceneAriaLabel: (title: string, stepCount: number) => string;
}

export const strings: Record<LessonLanguage, UiStrings> = {
  en: {
    appTitle: "StudyForge WebKitGTK scene spike",
    appSubtitle: "Throwaway 2.5D SVG renderer · no product UI",
    scenesLabel: "Scenes",
    sceneTitles: {
      gpio: "GPIO sequence",
      maths: "Quadratic formula",
      lab: "Lab procedure",
    },
    sceneCaptionLabel: "Scene",
    stepsLabel: "Steps",
    stepLabel: (current, total) => `Step ${current} of ${total}`,
    previous: "Previous",
    next: "Next",
    aiMarker: "AI-generated, unverified",
    relationsNote: "Relations and steps are AI-inferred",
    keyboardHint: "Arrow keys step through the scene",
    sceneAriaLabel: (title, stepCount) => `${title}, ${stepCount} steps`,
  },
  vi: {
    appTitle: "StudyForge WebKitGTK scene spike",
    appSubtitle: "Bản thử renderer 2.5D SVG · không phải giao diện sản phẩm",
    scenesLabel: "Cảnh",
    sceneTitles: {
      gpio: "Chuỗi GPIO",
      maths: "Giải phương trình bậc hai",
      lab: "Quy trình thí nghiệm",
    },
    sceneCaptionLabel: "Cảnh",
    stepsLabel: "Các bước",
    stepLabel: (current, total) => `Bước ${current}/${total}`,
    previous: "Trước",
    next: "Tiếp",
    aiMarker: "Do AI tạo, chưa kiểm chứng",
    relationsNote: "Quan hệ và các bước được suy luận bởi AI",
    keyboardHint: "Dùng phím mũi tên để chuyển bước",
    sceneAriaLabel: (title, stepCount) => `${title}, ${stepCount} bước`,
  },
};
