export type UiLocale = "vi" | "en";

export interface UiStrings {
  appTitle: string;
  appSubtitle: string;
  themeLight: string;
  themeDark: string;
  toggleTheme: string;
  lessonSection: string;
  lessonDropTitle: string;
  lessonDropHint: string;
  chooseLesson: string;
  changeLesson: string;
  usePath: string;
  lessonPathLabel: string;
  lessonPathPlaceholder: string;
  selectedLesson: string;
  adapterSection: string;
  cliLabel: string;
  modelLabel: string;
  loadingAdapters: string;
  noAdapters: string;
  noModels: string;
  adaptersError: string;
  start: string;
  runAnother: string;
  cancel: string;
  cancelling: string;
  profileLabel: string;
  profilePending: string;
  progressTitle: string;
  stageLabel: string;
  elapsedLabel: string;
  stepsLabel: string;
  stepNames: Record<"read" | "prompt" | "generate" | "validate", string>;
  stepStatus: Record<"pending" | "running" | "done" | "failed" | "cancelled", string>;
  stageNames: Record<string, string>;
  queued: string;
  doneTitle: string;
  loadingResult: string;
  doneSummary: (blocks: number, scenes: number) => string;
  doneWarnings: string;
  errorTitle: string;
  errorCause: string;
  cancelledTitle: string;
  cancelledSummary: string;
  dropActive: string;
  footerNote: string;
  aiMarker: string;
  progressAria: string;
  doneAria: string;
  errorAria: string;
}

const vi: UiStrings = {
  appTitle: "StudyForge",
  appSubtitle: "Biến bài học thành tài liệu học tập rõ ràng, có kiểm chứng",
  themeLight: "Giao diện sáng",
  themeDark: "Giao diện tối",
  toggleTheme: "Đổi giao diện sáng/tối",
  lessonSection: "1. Chọn bài học",
  lessonDropTitle: "Chọn hoặc kéo thả một tệp Markdown",
  lessonDropHint: "Một tệp .md duy nhất; ảnh và mã nguồn đi kèm trong cùng thư mục sẽ được đọc tự động.",
  chooseLesson: "Chọn tệp bài học…",
  changeLesson: "Đổi tệp",
  usePath: "Dùng đường dẫn",
  lessonPathLabel: "Đường dẫn tệp bài học (chế độ phát triển)",
  lessonPathPlaceholder: "/home/ban/bai-hoc/lesson.md",
  selectedLesson: "Bài học đã chọn",
  adapterSection: "2. Chọn CLI và mô hình",
  cliLabel: "CLI được phát hiện",
  modelLabel: "Mô hình",
  loadingAdapters: "Đang kiểm tra CLI trên máy…",
  noAdapters: "Không tìm thấy CLI AI nào đã cài đặt và đăng nhập. Hãy cài đặt và đăng nhập một CLI được hỗ trợ rồi thử lại.",
  noModels: "CLI đã chọn không có danh sách mô hình khả dụng. Hãy kiểm tra cấu hình CLI rồi thử lại.",
  adaptersError: "Không đọc được danh sách CLI từ API cục bộ.",
  start: "Bắt đầu xử lý",
  runAnother: "Chạy bài khác",
  cancel: "Hủy",
  cancelling: "Đang hủy…",
  profileLabel: "Hồ sơ môn học",
  profilePending: "Sẽ hiển thị khi bắt đầu",
  progressTitle: "Tiến trình xử lý",
  stageLabel: "Giai đoạn",
  elapsedLabel: "Thời gian",
  stepsLabel: "Các bước",
  stepNames: {
    read: "Đọc bài học",
    prompt: "Dựng lời nhắc",
    generate: "Gọi mô hình",
    validate: "Kiểm tra kết quả",
  },
  stepStatus: {
    pending: "Chờ",
    running: "Đang chạy",
    done: "Xong",
    failed: "Lỗi",
    cancelled: "Đã hủy",
  },
  stageNames: {
    input: "Đang đọc đầu vào",
    stage1: "Đang dựng lời nhắc",
    stage2: "Đang tạo và kiểm tra nội dung",
    done: "Hoàn tất",
  },
  queued: "Đang xếp hàng",
  doneTitle: "Bài học đã sẵn sàng",
  loadingResult: "Đang tải kết quả…",
  doneSummary: (blocks, scenes) => `${blocks} khối · ${scenes} cảnh`,
  doneWarnings: "Cảnh báo",
  errorTitle: "Không thể hoàn tất",
  errorCause: "Nguyên nhân đầu tiên",
  cancelledTitle: "Đã hủy lần chạy",
  cancelledSummary: "Không có tệp kết quả nào được ghi.",
  dropActive: "Thả tệp .md để chọn",
  footerNote: "Mọi nội dung do AI tạo đều được đánh dấu chưa kiểm chứng.",
  aiMarker: "Do AI tạo, chưa kiểm chứng",
  progressAria: "Tiến trình xử lý bài học",
  doneAria: "Kết quả xử lý bài học",
  errorAria: "Lỗi xử lý bài học",
};

const en: UiStrings = {
  appTitle: "StudyForge",
  appSubtitle: "Turn lessons into clear, verifiable study material",
  themeLight: "Light theme",
  themeDark: "Dark theme",
  toggleTheme: "Toggle light/dark theme",
  lessonSection: "1. Choose a lesson",
  lessonDropTitle: "Choose or drop one Markdown file",
  lessonDropHint: "One .md file; sibling images and source files in the same folder are loaded automatically.",
  chooseLesson: "Choose lesson file…",
  changeLesson: "Change file",
  usePath: "Use path",
  lessonPathLabel: "Lesson file path (development mode)",
  lessonPathPlaceholder: "/home/you/lesson/lesson.md",
  selectedLesson: "Selected lesson",
  adapterSection: "2. Choose CLI and model",
  cliLabel: "Detected CLI",
  modelLabel: "Model",
  loadingAdapters: "Checking installed CLIs…",
  noAdapters: "No installed and logged-in AI CLI was found. Install and sign in to a supported CLI, then try again.",
  noModels: "The selected CLI reported no available models. Check the CLI configuration and try again.",
  adaptersError: "Could not read the CLI list from the local API.",
  start: "Start processing",
  runAnother: "Run another lesson",
  cancel: "Cancel",
  cancelling: "Cancelling…",
  profileLabel: "Subject profile",
  profilePending: "Shown once the run starts",
  progressTitle: "Processing progress",
  stageLabel: "Stage",
  elapsedLabel: "Elapsed",
  stepsLabel: "Steps",
  stepNames: {
    read: "Read lesson",
    prompt: "Build prompt",
    generate: "Call model",
    validate: "Validate output",
  },
  stepStatus: {
    pending: "Waiting",
    running: "Running",
    done: "Done",
    failed: "Failed",
    cancelled: "Cancelled",
  },
  stageNames: {
    input: "Reading input",
    stage1: "Building prompt",
    stage2: "Generating and validating",
    done: "Complete",
  },
  queued: "Queued",
  doneTitle: "Lesson ready",
  loadingResult: "Loading result…",
  doneSummary: (blocks, scenes) => `${blocks} blocks · ${scenes} ${scenes === 1 ? "scene" : "scenes"}`,
  doneWarnings: "Warnings",
  errorTitle: "Could not finish",
  errorCause: "First cause",
  cancelledTitle: "Run cancelled",
  cancelledSummary: "No result file was written.",
  dropActive: "Drop a .md file to select it",
  footerNote: "All AI-generated content is marked as unverified.",
  aiMarker: "AI-generated, unverified",
  progressAria: "Lesson processing progress",
  doneAria: "Lesson processing result",
  errorAria: "Lesson processing error",
};

export const strings: Record<UiLocale, UiStrings> = { vi, en };
