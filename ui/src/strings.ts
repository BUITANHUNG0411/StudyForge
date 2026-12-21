export type UiLocale = "vi" | "en";

export interface WarningDisplay {
  code: string;
  detail?: string;
}

export interface UiStrings {
  appTitle: string;
  appSubtitle: string;
  languageLabel: string;
  languageSystem: string;
  languageVietnamese: string;
  languageEnglish: string;
  navRun: string;
  navHistory: string;
  themeLight: string;
  themeDark: string;
  toggleTheme: string;
  lessonSection: string;
  lessonDropTitle: string;
  lessonDropHint: string;
  chooseLesson: string;
  changeLesson: string;
  openRecentLesson: string;
  usePath: string;
  lessonPathLabel: string;
  lessonPathPlaceholder: string;
  selectedLesson: string;
  adapterSection: string;
  cliLabel: string;
  modelLabel: string;
  modelSearchPlaceholder: string;
  modelSearchHint: (shown: number, total: number) => string;
  showAllModels: string;
  signedInModelsOnly: string;
  unsignedProviderWarning: (provider: string) => string;
  unsignedProviderConfirm: (provider: string) => string;
  loadingAdapters: string;
  noAdapters: string;
  noModels: string;
  adaptersError: string;
  start: string;
  runAnother: string;
  rerunLesson: string;
  openLesson: string;
  cancel: string;
  cancelling: string;
  profileLabel: string;
  profilePending: string;
  profileName: (profile: string) => string;
  profileReason: (code: string | null) => string;
  modeLabel: string;
  modeSummary: string;
  modeFull: string;
  modeSummaryHint: string;
  modeFullHint: string;
  parallelLabel: string;
  parallelOption: (parts: number) => string;
  parallelHint: string;
  readerModeLabel: string;
  generateFullVersion: string;
  generateSummary: string;
  generatingOther: string;
  progressTitle: string;
  progressIdle: string;
  stageLabel: string;
  elapsedLabel: string;
  stepsLabel: string;
  stepNames: Record<"read" | "prompt" | "generate" | "validate", string>;
  stepStatus: Record<"pending" | "running" | "done" | "failed" | "cancelled", string>;
  receivedChars: (count: number) => string;
  inputTokens: (count: number) => string;
  outputTokens: (count: number) => string;
  reasoningTokens: (count: number) => string;
  stageNames: Record<string, string>;
  runStatus: Record<string, string>;
  queued: string;
  doneTitle: string;
  doneWithErrorsTitle: string;
  doneWithErrorsSummary: (failed: number) => string;
  loadingResult: string;
  doneSummary: (blocks: number, scenes: number) => string;
  doneWarnings: string;
  partsLabel: string;
  partsProgress: (done: number, total: number) => string;
  partLabel: (index: number) => string;
  partAttempt: (attempt: number) => string;
  failedPartsTitle: string;
  failedPartsHint: string;
  retryFailedParts: string;
  retryStarting: string;
  failedPlaceholderLabel: string;
  errorTitle: string;
  errorCause: string;
  cancelledTitle: string;
  cancelledSummary: string;
  dropActive: string;
  footerNote: string;
  aiMarker: string;
  progressAria: string;
  doneAria: string;
  doneWithErrorsAria: string;
  errorAria: string;
  warningText: (entry: WarningDisplay) => string;
  recentRunsTitle: string;
  recentRunsLoading: string;
  recentRunsEmpty: string;
  recentRunsError: string;
  recentRunOpen: string;
  recentRunUnavailable: string;
  recentRunsViewAll: string;
  historyTitle: string;
  historySubtitle: string;
  historyLoading: string;
  historyEmpty: string;
  historyError: string;
  historyOpen: string;
  historyDelete: string;
  historyDeleteDisabled: string;
  historyDeleteConfirm: (lesson: string) => string;
  historyConfirmDelete: string;
  historyCancel: string;
  historyDeleting: string;
  historyDeleteFailed: string;
  historyBack: string;
  historyRefresh: string;
  readerBack: string;
  readerTableOfContents: string;
  readerNoHeadings: string;
  readerSkipToContent: string;
  readerContentAria: string;
  readerLessonLabel: string;
  sceneLabel: string;
  sceneSteps: (count: number) => string;
  sceneStepLabel: (current: number, total: number) => string;
  scenePrevious: string;
  sceneNext: string;
  sceneKeyboardHint: string;
  sceneStepListLabel: string;
  sceneAriaLabel: (caption: string, stepCount: number) => string;
  sceneUnavailable: string;
  sceneLoading: string;
  quickSummary: string;
  needsVerification: string;
  terminalInputLabel: string;
  terminalOutputLabel: string;
  terminalIllustrativePrefix: string;
  noOutput: string;
  runCommandToSeeOutput: string;
  imageUnavailable: string;
}

function warningFormatter(
  templates: Record<string, (detail: string) => string>,
  fallback: (detail: string) => string,
) {
  return (entry: WarningDisplay): string => {
    const detail = entry.detail ?? "";
    const template = templates[entry.code];
    if (template) return template(detail);
    return fallback(detail);
  };
}

const warningTemplatesVi: Record<string, (detail: string) => string> = {
  missing_asset: (detail) => `Thiếu hoặc không dùng được tệp: ${detail}`,
  encoding_converted: (detail) => `Đã chuyển ${detail} sang UTF-8`,
  heading_restored: (detail) => `Đã khôi phục tiêu đề cha ${detail} từ bài gốc`,
  diagram_legacy_tikz: (detail) => `Sơ đồ ${detail} kiểu tikz cũ đã được chuyển thành chú thích`,
  diagram_dropped: (detail) => `Hình minh họa mục ${detail} không hợp lệ đã được thay bằng chú thích`,
  scene_kind_filled: (detail) => `Đã điền trường kind còn thiếu cho cảnh ${detail}`,
  scene_schema_filled: (detail) => `Đã điền schema_version còn thiếu cho cảnh ${detail}`,
  scene_dropped: (detail) => `Cảnh ${detail} không hợp lệ đã được thay bằng chú thích`,
  code_whitespace_restored: (detail) => `Đã khôi phục khoảng trắng cho khối mã ${detail} theo bài gốc`,
  summary_dropped: (detail) => `Đã bỏ tóm tắt chương gắn với khối ${detail}`,
  summary_trimmed: (detail) => `Đã lược bớt các ý trùng lặp trong tóm tắt của khối ${detail}`,
  summary_length: (detail) => `Độ dài bản tóm tắt: ${detail}`,
  source_urls_appended: (detail) => `Đã thêm bảng liên kết cho các URL còn thiếu: ${detail}`,
  lead_in_dangling: (detail) => `Câu dẫn trước khối ${detail} không được theo ngay bởi khối được giới thiệu`,
  lead_in_double: (detail) => `Khối ${detail} có nhiều câu dẫn liên tiếp`,
  language_check_skipped: (detail) => `Bỏ qua kiểm tra ngôn ngữ cho khối ${detail}`,
  legacy_fields_omitted: (detail) => `Đã bỏ các trường mở rộng cũ của khối ${detail}`,
  context_window_fallback: (detail) => `Không xác định được cửa sổ ngữ cảnh cho ${detail}; dùng mức tối thiểu an toàn`,
  source_unverified: () => "Không thể xác minh bài học nguồn chưa thay đổi",
  scene_profile_fallback: () => "Bản chạy cũ không ghi hồ sơ cảnh; đang dùng coding",
  part_failed: (detail) => `Phần lỗi ${detail} đã được thay bằng chú thích`,
};

const warningTemplatesEn: Record<string, (detail: string) => string> = {
  missing_asset: (detail) => `Missing or unusable asset: ${detail}`,
  encoding_converted: (detail) => `Converted ${detail} to UTF-8`,
  heading_restored: (detail) => `Restored parent heading ${detail} from the source`,
  diagram_legacy_tikz: (detail) => `Legacy tikz diagram ${detail} was converted to a captioned placeholder`,
  diagram_dropped: (detail) => `Invalid diagram ${detail} was replaced with a captioned placeholder`,
  scene_kind_filled: (detail) => `Filled missing kind for scene ${detail}`,
  scene_schema_filled: (detail) => `Filled missing schema_version for scene ${detail}`,
  scene_dropped: (detail) => `Invalid scene ${detail} was replaced with a captioned placeholder`,
  code_whitespace_restored: (detail) => `Restored whitespace for code block ${detail} from the source`,
  summary_dropped: (detail) => `Dropped chapter summary for block ${detail}`,
  summary_trimmed: (detail) => `Trimmed duplicate bullets from summary ${detail}`,
  summary_length: (detail) => `Summary length: ${detail}`,
  source_urls_appended: (detail) => `Appended a references table for missing URLs: ${detail}`,
  lead_in_dangling: (detail) => `Lead-in before block ${detail} is not followed by the introduced block`,
  lead_in_double: (detail) => `Block ${detail} has multiple lead-in clauses`,
  language_check_skipped: (detail) => `Language check skipped for block ${detail}`,
  legacy_fields_omitted: (detail) => `Omitted legacy extension fields on block ${detail}`,
  context_window_fallback: (detail) => `Could not determine context window for ${detail}; using the safe floor`,
  source_unverified: () => "Source could not be verified as unchanged",
  scene_profile_fallback: () => "Old run has no recorded scene profile; using coding",
  part_failed: (detail) => `Failed part ${detail} was replaced with a placeholder`,
};

const vi: UiStrings = {
  appTitle: "StudyForge",
  appSubtitle: "Biến bài học thành tài liệu học tập rõ ràng, trung thành với nội dung gốc",
  languageLabel: "Ngôn ngữ giao diện",
  languageSystem: "Theo hệ thống",
  languageVietnamese: "Tiếng Việt",
  languageEnglish: "English",
  navRun: "Chạy bài học",
  navHistory: "Lịch sử",
  themeLight: "Giao diện sáng",
  themeDark: "Giao diện tối",
  toggleTheme: "Đổi giao diện sáng/tối",
  lessonSection: "1. Chọn bài học",
  lessonDropTitle: "Chọn hoặc kéo thả một tệp Markdown",
  lessonDropHint: "Một tệp .md duy nhất; ảnh và mã nguồn đi kèm trong cùng thư mục sẽ được đọc tự động.",
  chooseLesson: "Chọn tệp bài học…",
  changeLesson: "Đổi tệp",
  openRecentLesson: "Mở bài học gần đây",
  usePath: "Dùng đường dẫn",
  lessonPathLabel: "Đường dẫn tệp bài học (chế độ phát triển)",
  lessonPathPlaceholder: "/home/ban/bai-hoc/lesson.md",
  selectedLesson: "Bài học đã chọn",
  adapterSection: "2. Chọn CLI và mô hình",
  cliLabel: "CLI được phát hiện",
  modelLabel: "Mô hình",
  modelSearchPlaceholder: "Lọc mô hình theo tên…",
  modelSearchHint: (shown: number, total: number) => `Hiển thị ${shown}/${total} mô hình; nhập để lọc`,
  showAllModels: "Hiện tất cả mô hình",
  signedInModelsOnly: "Chỉ các mô hình từ nhà cung cấp bạn đã đăng nhập trong CLI này.",
  unsignedProviderWarning: (provider) => `Nhà cung cấp “${provider}” chưa được đăng nhập trong CLI này.`,
  unsignedProviderConfirm: (provider) =>
    `Mô hình thuộc nhà cung cấp “${provider}” chưa được đăng nhập. Bạn vẫn muốn chạy?`,
  loadingAdapters: "Đang kiểm tra CLI trên máy…",
  noAdapters: "Không tìm thấy CLI AI nào đã cài đặt và đăng nhập. Hãy cài đặt và đăng nhập một CLI được hỗ trợ rồi thử lại.",
  noModels: "CLI đã chọn không có danh sách mô hình khả dụng. Hãy kiểm tra cấu hình CLI rồi thử lại.",
  adaptersError: "Không đọc được danh sách CLI từ API cục bộ.",
  start: "Bắt đầu xử lý",
  runAnother: "Chạy bài khác",
  rerunLesson: "Chạy lại bài này",
  openLesson: "Mở bài học",
  cancel: "Hủy",
  cancelling: "Đang hủy…",
  profileLabel: "Hồ sơ môn học",
  profilePending: "Sẽ hiển thị khi bắt đầu",
  profileName: (profile) => ({ coding: "Lập trình", general: "Tổng quát", embedded: "Nhúng" })[profile] ?? profile,
  profileReason: (code) =>
    ({
      code_fences: "có khối mã",
      shell_commands: "có lệnh shell",
      source_files: "có tệp mã nguồn đi kèm",
      no_code_signals: "không có mã, lệnh shell hay tệp nguồn",
      explicit_selection: "được chọn thủ công",
      recorded_profile: "theo bản ghi lời nhắc gốc",
      old_run_fallback: "bản chạy cũ không ghi hồ sơ; dùng coding",
      embedded_toolchain: "có lệnh toolchain nhúng",
      embedded_signals: "tín hiệu vi điều khiển và cấp thấp",
    })[code ?? ""] ?? "không rõ",
  modeLabel: "Chế độ",
  modeSummary: "Tóm tắt",
  modeFull: "Đầy đủ",
  modeSummaryHint: "Bản ôn tập ngắn, có cảnh minh họa và bảng tra nhanh; một yêu cầu cho toàn bài.",
  modeFullHint: "Bản học đầy đủ giữ toàn bộ nội dung và cấu trúc tiêu đề gốc.",
  parallelLabel: "Số phần chạy song song",
  parallelOption: (parts) => `${parts} phần`,
  parallelHint: "Chọn 1 để tiết kiệm bộ nhớ hoặc 2 để chạy nhanh hơn ở chế độ Đầy đủ.",
  readerModeLabel: "Chế độ đã dùng",
  generateFullVersion: "Tạo bản đầy đủ",
  generateSummary: "Tạo bản tóm tắt",
  generatingOther: "Đang bắt đầu…",
  progressTitle: "Tiến trình xử lý",
  progressIdle: "Tiến trình và kết quả sẽ hiển thị ở đây sau khi bạn bắt đầu.",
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
  receivedChars: (count) => `${count.toLocaleString("vi-VN")} ký tự đã nhận`,
  inputTokens: (count) => `${count.toLocaleString("vi-VN")} token vào`,
  outputTokens: (count) => `${count.toLocaleString("vi-VN")} token ra`,
  reasoningTokens: (count) => `${count.toLocaleString("vi-VN")} token suy luận`,
  stageNames: {
    input: "Đang đọc đầu vào",
    stage1: "Đang dựng lời nhắc",
    stage2: "Đang tạo và kiểm tra nội dung",
    done: "Hoàn tất",
  },
  runStatus: {
    queued: "Đang xếp hàng",
    running: "Đang chạy",
    succeeded: "Hoàn tất",
    succeeded_with_errors: "Hoàn tất có lỗi",
    failed: "Lỗi",
    cancelled: "Đã hủy",
  },
  queued: "Đang xếp hàng",
  doneTitle: "Bài học đã sẵn sàng",
  doneWithErrorsTitle: "Hoàn tất nhưng có lỗi",
  doneWithErrorsSummary: (failed) => `${failed} phần chưa được tạo`,
  loadingResult: "Đang tải kết quả…",
  doneSummary: (blocks, scenes) => `${blocks} khối · ${scenes} cảnh`,
  doneWarnings: "Cảnh báo",
  partsLabel: "Các phần",
  partsProgress: (done, total) => `${done}/${total} phần`,
  partLabel: (index) => `Phần ${index}`,
  partAttempt: (attempt) => `lần thử ${attempt}`,
  failedPartsTitle: "Một số phần chưa được tạo",
  failedPartsHint: "Bạn có thể chạy lại chỉ những phần bị lỗi.",
  retryFailedParts: "Chạy lại các phần bị lỗi",
  retryStarting: "Đang bắt đầu chạy lại…",
  failedPlaceholderLabel: "Phần chưa được tạo",
  errorTitle: "Không thể hoàn tất",
  errorCause: "Nguyên nhân đầu tiên",
  cancelledTitle: "Đã hủy lần chạy",
  cancelledSummary: "Không có tệp kết quả nào được ghi.",
  dropActive: "Thả tệp .md để chọn",
  footerNote: "Mọi nội dung do AI tạo đều được đánh dấu chưa kiểm chứng.",
  aiMarker: "Do AI tạo, chưa kiểm chứng",
  progressAria: "Tiến trình xử lý bài học",
  doneAria: "Kết quả xử lý bài học",
  doneWithErrorsAria: "Kết quả xử lý bài học có lỗi",
  errorAria: "Lỗi xử lý bài học",
  warningText: warningFormatter(warningTemplatesVi, (detail) =>
    detail ? `Cảnh báo khác: ${detail}` : "Cảnh báo khác"),
  recentRunsTitle: "Các lần chạy gần đây",
  recentRunsLoading: "Đang tải các lần chạy…",
  recentRunsEmpty: "Chưa có lần chạy nào.",
  recentRunsError: "Không đọc được danh sách lần chạy.",
  recentRunOpen: "Mở bài học",
  recentRunUnavailable: "Chưa có kết quả hợp lệ",
  recentRunsViewAll: "Xem tất cả",
  historyTitle: "Lịch sử chạy",
  historySubtitle: "Các lần chạy đã lưu trong thư mục dữ liệu của ứng dụng.",
  historyLoading: "Đang tải lịch sử…",
  historyEmpty: "Chưa có lần chạy nào.",
  historyError: "Không đọc được lịch sử chạy.",
  historyOpen: "Mở bài học",
  historyDelete: "Xóa",
  historyDeleteDisabled: "Không thể xóa khi lần chạy đang chạy",
  historyDeleteConfirm: (lesson) =>
    `Xóa vĩnh viễn lần chạy ${lesson}? Các tệp kết quả trong thư mục dữ liệu ứng dụng sẽ bị xóa.`,
  historyConfirmDelete: "Xóa vĩnh viễn",
  historyCancel: "Hủy",
  historyDeleting: "Đang xóa…",
  historyDeleteFailed: "Không thể xóa lần chạy.",
  historyBack: "Quay lại",
  historyRefresh: "Làm mới",
  readerBack: "Quay lại",
  readerTableOfContents: "Mục lục",
  readerNoHeadings: "Bài học không có tiêu đề mục.",
  readerSkipToContent: "Bỏ qua tới nội dung bài học",
  readerContentAria: "Nội dung bài học",
  readerLessonLabel: "Bài học",
  sceneLabel: "Cảnh",
  sceneSteps: (count) => `${count} bước`,
  sceneStepLabel: (current, total) => `Bước ${current}/${total}`,
  scenePrevious: "Trước",
  sceneNext: "Tiếp",
  sceneKeyboardHint: "Dùng phím mũi tên để chuyển bước",
  sceneStepListLabel: "Các bước của cảnh",
  sceneAriaLabel: (caption, stepCount) => `${caption} — ${stepCount} bước`,
  sceneUnavailable: "Không thể hiển thị cảnh.",
  sceneLoading: "Cảnh sẽ tải khi bạn cuộn tới.",
  quickSummary: "Tóm tắt nhanh",
  needsVerification: "Cần kiểm chứng",
  terminalInputLabel: "Lệnh",
  terminalOutputLabel: "Kết quả",
  terminalIllustrativePrefix: "Ví dụ minh họa, chưa chạy ·",
  noOutput: "(không có đầu ra)",
  runCommandToSeeOutput: "Chạy lệnh để xem kết quả.",
  imageUnavailable: "Không thể hiển thị hình minh họa.",
};

const en: UiStrings = {
  appTitle: "StudyForge",
  appSubtitle: "Turn lessons into clear study material faithful to the source",
  languageLabel: "Interface language",
  languageSystem: "System default",
  languageVietnamese: "Tiếng Việt",
  languageEnglish: "English",
  navRun: "Run lesson",
  navHistory: "History",
  themeLight: "Light theme",
  themeDark: "Dark theme",
  toggleTheme: "Toggle light/dark theme",
  lessonSection: "1. Choose a lesson",
  lessonDropTitle: "Choose or drop one Markdown file",
  lessonDropHint: "One .md file; sibling images and source files in the same folder are loaded automatically.",
  chooseLesson: "Choose lesson file…",
  changeLesson: "Change file",
  openRecentLesson: "Open recent lesson",
  usePath: "Use path",
  lessonPathLabel: "Lesson file path (development mode)",
  lessonPathPlaceholder: "/home/you/lesson/lesson.md",
  selectedLesson: "Selected lesson",
  adapterSection: "2. Choose CLI and model",
  cliLabel: "Detected CLI",
  modelLabel: "Model",
  modelSearchPlaceholder: "Filter models by name…",
  modelSearchHint: (shown: number, total: number) => `Showing ${shown}/${total} models; type to filter`,
  showAllModels: "Show all models",
  signedInModelsOnly: "Only models from providers you are signed in to in this CLI.",
  unsignedProviderWarning: (provider) => `Provider “${provider}” is not signed in to this CLI.`,
  unsignedProviderConfirm: (provider) =>
    `This model's provider “${provider}” is not signed in. Run anyway?`,
  loadingAdapters: "Checking installed CLIs…",
  noAdapters: "No installed and logged-in AI CLI was found. Install and sign in to a supported CLI, then try again.",
  noModels: "The selected CLI reported no available models. Check the CLI configuration and try again.",
  adaptersError: "Could not read the CLI list from the local API.",
  start: "Start processing",
  runAnother: "Run another lesson",
  rerunLesson: "Re-run this lesson",
  openLesson: "Open lesson",
  cancel: "Cancel",
  cancelling: "Cancelling…",
  profileLabel: "Subject profile",
  profilePending: "Shown once the run starts",
  profileName: (profile) => ({ coding: "Coding", general: "General", embedded: "Embedded" })[profile] ?? profile,
  profileReason: (code) =>
    ({
      code_fences: "code fences",
      shell_commands: "shell commands",
      source_files: "source files beside the lesson",
      no_code_signals: "no code fences, shell commands or source files",
      explicit_selection: "selected explicitly",
      recorded_profile: "recorded in the original prompt",
      old_run_fallback: "old run had no recorded profile; using coding",
      embedded_toolchain: "embedded toolchain commands",
      embedded_signals: "microcontroller and low-level signals",
    })[code ?? ""] ?? "unknown",
  modeLabel: "Mode",
  modeSummary: "Summary",
  modeFull: "Full",
  modeSummaryHint: "A short visual study summary with scenes and quick-reference tables; one request for the whole lesson.",
  modeFullHint: "The full faithful lesson preserving all content and source heading structure.",
  parallelLabel: "Parallel parts",
  parallelOption: (parts) => `${parts} ${parts === 1 ? "part" : "parts"}`,
  parallelHint: "Choose 1 to save memory or 2 for faster Full-mode runs.",
  readerModeLabel: "Run mode",
  generateFullVersion: "Generate full version",
  generateSummary: "Generate summary",
  generatingOther: "Starting…",
  progressTitle: "Processing progress",
  progressIdle: "Progress and results will appear here after you start.",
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
  receivedChars: (count) => `${count.toLocaleString("en-US")} chars received`,
  inputTokens: (count) => `${count.toLocaleString("en-US")} input tokens`,
  outputTokens: (count) => `${count.toLocaleString("en-US")} output tokens`,
  reasoningTokens: (count) => `${count.toLocaleString("en-US")} reasoning tokens`,
  stageNames: {
    input: "Reading input",
    stage1: "Building prompt",
    stage2: "Generating and validating",
    done: "Complete",
  },
  runStatus: {
    queued: "Queued",
    running: "Running",
    succeeded: "Succeeded",
    succeeded_with_errors: "Completed with errors",
    failed: "Failed",
    cancelled: "Cancelled",
  },
  queued: "Queued",
  doneTitle: "Lesson ready",
  doneWithErrorsTitle: "Completed with errors",
  doneWithErrorsSummary: (failed) => `${failed} ${failed === 1 ? "part" : "parts"} not generated`,
  loadingResult: "Loading result…",
  doneSummary: (blocks, scenes) => `${blocks} blocks · ${scenes} ${scenes === 1 ? "scene" : "scenes"}`,
  doneWarnings: "Warnings",
  partsLabel: "Parts",
  partsProgress: (done, total) => `${done} of ${total} parts`,
  partLabel: (index) => `Part ${index}`,
  partAttempt: (attempt) => `attempt ${attempt}`,
  failedPartsTitle: "Some sections were not generated",
  failedPartsHint: "You can re-run only the failed parts.",
  retryFailedParts: "Re-run failed parts",
  retryStarting: "Starting retry…",
  failedPlaceholderLabel: "Section not generated",
  errorTitle: "Could not finish",
  errorCause: "First cause",
  cancelledTitle: "Run cancelled",
  cancelledSummary: "No result file was written.",
  dropActive: "Drop a .md file to select it",
  footerNote: "All AI-generated content is marked as unverified.",
  aiMarker: "AI-generated, unverified",
  progressAria: "Lesson processing progress",
  doneAria: "Lesson processing result",
  doneWithErrorsAria: "Lesson processing result with errors",
  errorAria: "Lesson processing error",
  warningText: warningFormatter(warningTemplatesEn, (detail) =>
    detail ? `Other warning: ${detail}` : "Other warning"),
  recentRunsTitle: "Recent runs",
  recentRunsLoading: "Loading runs…",
  recentRunsEmpty: "No runs yet.",
  recentRunsError: "Could not load runs.",
  recentRunOpen: "Open lesson",
  recentRunUnavailable: "No validated result yet",
  recentRunsViewAll: "View all",
  historyTitle: "Run history",
  historySubtitle: "Saved runs in the app data directory.",
  historyLoading: "Loading history…",
  historyEmpty: "No runs yet.",
  historyError: "Could not load run history.",
  historyOpen: "Open lesson",
  historyDelete: "Delete",
  historyDeleteDisabled: "Cannot delete while running",
  historyDeleteConfirm: (lesson) =>
    `Permanently delete the run for ${lesson}? Result files in the app data directory will be removed.`,
  historyConfirmDelete: "Delete permanently",
  historyCancel: "Cancel",
  historyDeleting: "Deleting…",
  historyDeleteFailed: "Could not delete the run.",
  historyBack: "Back",
  historyRefresh: "Refresh",
  readerBack: "Back",
  readerTableOfContents: "Table of contents",
  readerNoHeadings: "This lesson has no section headings.",
  readerSkipToContent: "Skip to lesson content",
  readerContentAria: "Lesson content",
  readerLessonLabel: "Lesson",
  sceneLabel: "Scene",
  sceneSteps: (count) => `${count} ${count === 1 ? "step" : "steps"}`,
  sceneStepLabel: (current, total) => `Step ${current} of ${total}`,
  scenePrevious: "Previous",
  sceneNext: "Next",
  sceneKeyboardHint: "Arrow keys step through the scene",
  sceneStepListLabel: "Scene steps",
  sceneAriaLabel: (caption, stepCount) => `${caption} — ${stepCount} ${stepCount === 1 ? "step" : "steps"}`,
  sceneUnavailable: "Scene unavailable.",
  sceneLoading: "Scene loads as you scroll there.",
  quickSummary: "Quick summary",
  needsVerification: "Needs verification",
  terminalInputLabel: "Command",
  terminalOutputLabel: "Output",
  terminalIllustrativePrefix: "Illustrative output, not executed ·",
  noOutput: "(no output)",
  runCommandToSeeOutput: "Run the command to see its output.",
  imageUnavailable: "Illustration unavailable.",
};

export const strings: Record<UiLocale, UiStrings> = { vi, en };
