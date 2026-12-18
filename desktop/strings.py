"""Centralized UI/status strings for the StudyForge desktop shell.

All user-visible text lives in this table so a later locale switch only needs a
new table plus a Controller locale property. Model ids, paths, code and pipeline
artifacts are data and are never translated here.
"""
import re

STRINGS = {
    "vi": {
        # Common actions / top bar
        "chooseLesson": "Chọn bài…",
        "chooseFolder": "Chọn thư mục…",
        "openPdf": "Mở PDF…",
        "openPdfShort": "Mở PDF",
        "chooseLessonTitle": "Chọn bài học Markdown",
        "chooseFolderTitle": "Chọn thư mục bài học",
        "choosePdfTitle": "Mở PDF cục bộ",
        "chooseOutputFolderTitle": "Chọn thư mục đầu ra",
        "run": "Rèn",
        "running": "Đang rèn…",
        "retryShort": "Thử lại",
        "cancel": "Huỷ",
        "close": "Đóng",
        "copy": "Sao chép",
        "details": "Chi tiết",
        "settings": "Cài đặt",
        "sidePanelHide": "Ẩn thanh bên",
        "sidePanelShow": "Hiện thanh bên",
        "themeToDark": "Chuyển sang giao diện tối",
        "themeToLight": "Chuyển sang giao diện sáng",
        "lessonPathPlaceholder": "Thả hoặc chọn tệp .md / thư mục bài học",
        "lessonPathAccessible": "Đường dẫn bài học",
        # Run chip / lifecycle labels
        "stateFailed": "Thất bại",
        "stateCancelled": "Đã huỷ",
        "stateStage1": "Giai đoạn 1",
        "stateStage2": "Giai đoạn 2",
        "stateRender": "Đang dàn trang",
        "stateDoctor": "Đang kiểm tra",
        "stateDone": "Sẵn sàng",
        "stateIdle": "Chờ",
        # Run view
        "runHeading": "Đang rèn tài liệu",
        "runHeadingFailed": "Rèn chưa thành công",
        "runHeadingCancelled": "Đã huỷ",
        "runHeadingDone": "Đã xong",
        "runHint": "Một yêu cầu AI duy nhất, không tự động thử lại.",
        "runTimelineAccessible": "Tiến trình các bước",
        "stepRead": "Đọc bài",
        "stepPrompt": "Lắp master prompt",
        "stepGenerate": "AI viết",
        "stepValidate": "Kiểm tra",
        "stepRender": "Dàn trang",
        "stepStatusDone": "Xong",
        "stepStatusRunning": "Đang chạy",
        "stepStatusPending": "Chưa chạy",
        "stepStatusFailed": "Thất bại",
        "stepStatusCancelled": "Đã huỷ",
        "stepRunningRead": "Đang đọc bài học…",
        "stepRunningPrompt": "Đang lắp prompt gốc…",
        "stepRunningGenerateSending": "Đang gửi yêu cầu AI…",
        "stepRunningGenerateReceiving": "Đang nhận phản hồi…",
        "stepRunningValidate": "Đang kiểm tra nội dung…",
        "stepRunningDiagrams": "Đang xử lý sơ đồ…",
        "stepRunningRender": "Đang dàn trang PDF…",
        "runStepReadDetail": "{title} · {headings} tiêu đề · {images} ảnh · {code} tệp mã",
        "stepWarningsSuffix": " · {n} cảnh báo",
        "stepPromptDetail": "Prompt v{version} · {chars} ký tự · {layers} lớp",
        "stepGenerateDetail": "Đã nhận phản hồi",
        "stepGenerateDetailTokens": "Đã nhận phản hồi · {tokens}",
        "stepValidateDetail": "{blocks} khối · tóm tắt giữ {kept}, bỏ {dropped} · đầu ra rỗng {known}, chưa rõ {unknown}",
        "stepDiagramsDetail": "Sơ đồ: {embedded} nhúng · {tikz} TikZ · {degraded} thay thế",
        "stepRenderDetail": "{pages} trang · {errors} lỗi LaTeX · {path}",
        "stepFailedDetail": "Lỗi: {message}",
        "stepFailedPlain": "Bước thất bại",
        "stepCancelledDetail": "Đã huỷ",
        "stepDuration": "{seconds} s",
        "eventLogTitle": "NHẬT KÝ SỰ KIỆN",
        "eventLogShow": "Mở nhật ký sự kiện",
        "eventLogHide": "Thu gọn nhật ký sự kiện",
        "eventLogEmpty": "Chưa có sự kiện.",
        # Read header / overlay / bottom bar
        "hideOutline": "Ẩn mục lục",
        "showOutline": "Mục lục",
        "hideOutlineAccessible": "Ẩn mục lục PDF",
        "showOutlineAccessible": "Hiện mục lục PDF",
        "openOutputFolder": "Mở thư mục đầu ra",
        "loadingPdf": "Đang tải PDF",
        "pdfErrorChip": "Lỗi PDF",
        "pdfLoadError": "Không thể tải PDF: {error}",
        "previousPage": "Trang trước",
        "nextPage": "Trang sau",
        "zoomOut": "Thu nhỏ",
        "zoomIn": "Phóng to",
        "fitWidth": "Vừa chiều rộng",
        "readingProgress": "Tiến độ đọc",
        "pageOf": "{current} / {total}",
        "readingPageStatus": "Đang đọc trang {current}/{total}",
        # Prompt bar (Run / failure)
        "promptHeader": "PROMPT GỐC",
        "promptCollapse": "Thu gọn prompt gốc",
        "promptExpand": "Mở prompt gốc",
        "promptChars": "{n} ký tự",
        "promptWaitingStage1": "Đang chờ giai đoạn 1…",
        "notAvailable": "Chưa có",
        "promptAppearsAfterStage1": "Prompt gốc đã kiểm tra sẽ hiện sau giai đoạn 1.",
        "noPromptYet": "Chưa có prompt gốc.",
        # Settings sheet
        "settingsTitle": "Cài đặt",
        "versionLabel": "StudyForge 0.1.0",
        "themeLabel": "Giao diện",
        "themeLight": "Sáng",
        "themeDark": "Tối",
        "showMascotLabel": "Hiện linh vật",
        "mascotHideAccessible": "Ẩn linh vật",
        "mascotShowAccessible": "Hiện linh vật",
        "on": "Bật",
        "off": "Tắt",
        "reduceMotionLabel": "Giảm chuyển động",
        "reduceMotionDisable": "Tắt giảm chuyển động",
        "reduceMotionEnable": "Bật giảm chuyển động",
        "modelLabel": "Model",
        "outputFolderLabel": "Thư mục đầu ra",
        "change": "Đổi…",
        "runWarnings": "{n} cảnh báo trong lần chạy này; xem Chi tiết.",
        "resetLayout": "Đặt lại bố cục",
        # Details sheet
        "detailsTitle": "Chi tiết lần chạy",
        "logPrefix": "Nhật ký: {path}",
        # Home
        "homeHeading": "Rèn bài học thành giáo trình",
        "homeExplanation": "Chọn một bài Markdown hoặc thư mục bài học, StudyForge rèn thành PDF có mục lục để bạn đọc và kiểm tra.",
        "homeShortcuts": "Ctrl+O mở bài · Ctrl+Enter rèn",
        "dropAccessible": "Thả hoặc chọn bài học",
        "dropActiveTitle": "Thả để chọn bài học",
        "dropTitle": "Thả bài học vào đây",
        "dropHint": "Tệp .md hoặc thư mục bài học, hoặc bấm để chọn",
        "stepChooseTitle": "Chọn bài",
        "stepChooseDetail": "Tệp .md hoặc thư mục",
        "stepForgeTitle": "Rèn",
        "stepForgeDetail": "Một yêu cầu AI duy nhất",
        "stepReadTitle": "Đọc & kiểm tra",
        "stepReadDetail": "PDF có mục lục để kiểm tra",
        "failedChip": "Thất bại",
        "cancelledChip": "Đã huỷ",
        "retryNewRequest": "Thử lại (yêu cầu mới)",
        "cancelledMessage": "Đã huỷ lần chạy. Bắt đầu lại sẽ dùng một yêu cầu AI mới.",
        "failureFormat": "AI trả lời không đúng định dạng. Thử lại sẽ dùng một yêu cầu AI mới.",
        "failureValidation": "Nội dung AI viết chưa vượt qua kiểm tra. Thử lại sẽ dùng một yêu cầu AI mới.",
        "failureRender": "Không thể dàn trang PDF. Thử lại sẽ dùng một yêu cầu AI mới.",
        "failureAuth": "OpenCode chưa đăng nhập. Thử lại sau khi đăng nhập sẽ dùng một yêu cầu AI mới.",
        "failureDoctor": "Môi trường chưa đủ điều kiện để rèn. Xem Chi tiết rồi thử lại; thử lại sẽ dùng một yêu cầu AI mới.",
        "failureGeneration": "Không thể tạo nội dung bằng AI. Thử lại sẽ dùng một yêu cầu AI mới.",
        "failureCancelled": "Đã huỷ lần chạy. Bắt đầu lại sẽ dùng một yêu cầu AI mới.",
        "failureUnknown": "Lần rèn chưa thành công. Thử lại sẽ dùng một yêu cầu AI mới.",
        "errorKindDoctor": "Kiểm tra môi trường thất bại (doctor)",
        "errorKindInput": "Lỗi đầu vào",
        "errorKindValidation": "Nội dung sinh ra không vượt qua kiểm tra",
        "errorKindRender": "Dàn trang PDF thất bại",
        "errorKindGeneration": "Tạo nội dung thất bại",
        "validationErrorsHeader": "Lỗi kiểm tra:",
        "recentTitle": "Gần đây",
        "docCount": "{n} tài liệu",
        "recentEmpty": "Các tài liệu đã tạo sẽ xuất hiện ở đây.",
        "pageCount": "{n} trang",
        "unread": "Chưa đọc",
        "readingProgressCard": "Đã đọc {percent}% · Trang {current}/{total}",
        "chipWarnings": "{n} cảnh báo",
        "chipValidationErrors": "{n} lỗi kiểm tra",
        "chipLatexErrors": "{n} lỗi LaTeX",
        # Library tab
        "libraryTitle": "Thư viện",
        "librarySubtitle": "Tài liệu đã tạo trong thư mục đầu ra.",
        "libraryEmpty": "Chưa có tài liệu nào trong thư mục đầu ra.",
        "libraryOpenAccessible": "Mở {title}",
        # Navigation / outline / usage
        "navHome": "Trang chủ",
        "navLibrary": "Thư viện",
        "navRead": "Đang đọc",
        "outlineTitle": "MỤC LỤC",
        "closeOutline": "Đóng mục lục",
        "noBookmarks": "PDF này không có mục lục.",
        "outlineRowAccessible": "{title}, trang {page}",
        "usageTitle": "Model & sử dụng",
        "environmentLabel": "Môi trường",
        # Workshop
        "workshopTitle": "XƯỞNG",
        "workshopCollapse": "Thu gọn xưởng",
        "workshopExpand": "Mở xưởng",
        "workInProgress": "Đang xử lý",
        "mascotReading": "Đang kiểm tra",
        "mascotValidating": "Đang kiểm chứng",
        "mascotDiagram": "Đang xử lý sơ đồ",
        "mascotPrompt": "Lắp prompt",
        "mascotGenerating": "Đang viết",
        "mascotRender": "Đang dàn trang",
        "mascotDone": "Xong",
        "mascotFailed": "Lỗi",
        "mascotCancelled": "Đã huỷ",
        "mascotResting": "Đang nghỉ",
        "mascotIdle": "Chờ",
        # Read context pane
        "runSectionTitle": "LẦN CHẠY",
        "runSectionCollapse": "Thu gọn Lần chạy",
        "runSectionExpand": "Mở Lần chạy",
        "promptSectionTitle": "PROMPT GỐC",
        "promptSectionCollapse": "Thu gọn Prompt gốc",
        "promptSectionExpand": "Mở Prompt gốc",
        "runEmpty": "Chưa có dữ liệu lần chạy cho tài liệu này.",
        "promptEmptyForDoc": "Chưa có prompt gốc cho tài liệu này.",
        "modelActual": "Model thực tế",
        "requestsLabel": "Số request AI",
        "auxRequestsLabel": "Yêu cầu phụ",
        "tokensInLabel": "Token vào",
        "tokensOutLabel": "Token ra",
        "tokensReasoningLabel": "Token suy luận",
        "cacheReadLabel": "Cache đọc",
        "cacheWriteLabel": "Cache ghi",
        "contextWindowLabel": "Giới hạn ngữ cảnh",
        "elapsedLabel": "Thời gian",
        "fixRoundsLabel": "Vòng sửa",
        "costLabel": "Chi phí",
        "tipModel": "Model đã cấu hình",
        "tipActualModel": "Model nhà cung cấp báo về",
        "tipRequests": "Số request AI của pipeline",
        "tipAuxRequests": "Yêu cầu phụ do nhà cung cấp báo về",
        "tipTokensIn": "Token đầu vào",
        "tipTokensOut": "Token đầu ra",
        "tipTokensReasoning": "Token suy luận",
        "tipCacheRead": "Token đọc từ cache",
        "tipCacheWrite": "Token ghi vào cache",
        "tipContextWindow": "Giới hạn ngữ cảnh của model",
        "tipElapsed": "Thời gian chạy",
        "tipFixRounds": "Số vòng sửa lỗi",
        "tipCost": "Chi phí nhà cung cấp báo về",
        "clickToCopy": "Bấm để sao chép",
        # Read quality panel
        "qualitySectionTitle": "CHẤT LƯỢNG",
        "qualitySectionCollapse": "Thu gọn Chất lượng",
        "qualitySectionExpand": "Mở Chất lượng",
        "qualityChecking": "Đang kiểm tra…",
        "qualityError": "Không kiểm tra được chất lượng PDF.",
        "qualityPagesLabel": "Số trang",
        "qualityTocLabel": "Mục lục",
        "qualityTocValue": "{n} mục",
        "qualityTocNoData": "không có dữ liệu",
        "qualityTocMatch": "Khớp với tiêu đề bài học",
        "qualityTocMismatch": "Không khớp với tiêu đề bài học",
        "qualityTocUnknown": "Chưa có tiêu đề bài học để đối chiếu",
        "qualityLatexLabel": "Lỗi LaTeX",
        "qualityAiPartsLabel": "Phần AI viết",
        "qualityWarningsLabel": "Cảnh báo",
        "qualityWarningsExpand": "Xem chi tiết cảnh báo",
        "qualityWarningsCollapse": "Thu gọn cảnh báo",
        "qualityProseLine": "Tỉ lệ văn bản (chỉ tham khảo): {ratio}",
        "qualityProseUnknown": "không có dữ liệu",
        "qualityAiJump": "Nhảy tới phần AI viết tiếp theo",
        "qualityAiJumpCount": "{current}/{total}",
        "qualityAiJumpNone": "PDF này không có phần nào do AI viết.",
        "qualityWarningAsset": "Không tìm thấy hoặc không dùng được tệp đi kèm: {path}.",
        "qualityWarningSummaryShort": "Bỏ tóm tắt chương “{chapter}” vì chương quá ngắn.",
        "qualityWarningSummaryBullets": "Bỏ một tóm tắt chương vì không đủ 3–5 ý.",
        "qualityWarningSummaryDropped": "Bỏ một tóm tắt chương vì không đạt điều kiện nội dung.",
        "qualityWarningSummaryTrimmed": "Đã lọc bớt ý trùng lặp hoặc ngoài bài trong tóm tắt chương.",
        "qualityWarningDiagram": "Sơ đồ {id} được thay bằng khung chú thích.",
        "qualityWarningLeadIn": "Có câu dẫn kết thúc bằng “:” hoặc “ví dụ” nhưng không đứng ngay trước nội dung được giới thiệu.",
        "qualityWarningLeadInMultiple": "Có câu dẫn chứa nhiều ý kết thúc bằng “:”/“ví dụ”; nên tách thành câu riêng.",
        "qualityWarningUrls": "Thiếu một số liên kết nguồn; đã thêm bảng Tài liệu tra cứu.",
        "qualityWarningConverted": "Tệp {file} đã được chuyển sang UTF-8.",
        "qualityWarningContext": "Không xác định được giới hạn ngữ cảnh; dùng giá trị an toàn tối thiểu.",
        "qualityWarningOther": "Có cảnh báo khác trong lần rèn này.",
        # Controller status/error text
        "initialStatus": "Chọn một bài Markdown hoặc thư mục.",
        "selectLocalOutputFolder": "Chọn một thư mục đầu ra cục bộ.",
        "outputMustBeFolder": "Vị trí đầu ra phải là một thư mục.",
        "selectLocalFileOrFolder": "Chọn một tệp hoặc thư mục cục bộ.",
        "selectMarkdownLessonOrFolder": "Chọn một bài Markdown hoặc thư mục.",
        "selectedPathMissing": "Đường dẫn đã chọn không tồn tại.",
        "selectMarkdownOrFolder": "Chọn một bài Markdown (.md) hoặc một thư mục.",
        "selectNoParentParts": "Chọn bài học không chứa thành phần thư mục cha.",
        "checkingPrerequisites": "Đang kiểm tra điều kiện tiên quyết…",
        "doctorMarkOk": "Đạt",
        "doctorMarkMissing": "Thiếu",
        "doctorMarkWarn": "Cảnh báo",
        "doctorStatusLine": "[{mark}] {label}: {detail}",
        "stageLoadingLesson": "Đang tải bài học…",
        "stageAssemblingPrompt": "Đang lắp prompt gốc đã kiểm tra…",
        "stageGenerating": "Đang viết các khối nội dung…",
        "stageRendering": "Đang dàn trang PDF bằng XeLaTeX…",
        "masterPromptReady": "Prompt gốc đã kiểm tra sẵn sàng.",
        "aiRequest": "Lượt AI {n}",
        "warningPrefix": "Cảnh báo: {message}",
        "pdfReady": "PDF sẵn sàng: {path}",
        "errorPrefix": "Lỗi: {message}",
        "runFailed": "Lần chạy thất bại",
        "preflightFailed": "Kiểm tra điều kiện tiên quyết thất bại: {label}: {detail}",
        "finishedReady": "Đã xong. PDF sẵn sàng để đọc.",
        "cancelledError": "Đã huỷ lần chạy.",
        "cancelledStatus": "Đã huỷ lần chạy. Bạn có thể bắt đầu lại.",
        "cancelling": "Đang huỷ…",
        "selectLocalPdf": "Chọn một tệp PDF cục bộ.",
        "selectedNotLocalPdf": "Tệp đã chọn không phải PDF cục bộ.",
        "openedLocalPdf": "Đã mở PDF cục bộ: {name}",
        "pdfNoLongerAvailable": "PDF đó không còn khả dụng.",
        "openedHistory": "Đã mở: {title}",
        "environmentError": "Lỗi: {detail}",
    }
}

_locale = "vi"


def set_locale(locale):
    global _locale
    _locale = locale if locale in STRINGS else "vi"


def t(key, **values):
    table = STRINGS.get(_locale) or STRINGS["vi"]
    template = table.get(key, key)
    if not values:
        return template
    try:
        return template.format(**values)
    except (KeyError, ValueError, IndexError):
        return template


def warning_text(message):
    """Plain Vietnamese one-line description for a pipeline warning."""
    raw = str(message or "").strip()
    if raw.startswith("WARNING: "):
        raw = raw.removeprefix("WARNING: ")
    if raw.startswith("missing or unusable asset:"):
        path = raw.split(":", 1)[1].strip()
        return t("qualityWarningAsset", path=path)
    if raw.startswith("summary block "):
        if " trimmed:" in raw:
            return t("qualityWarningSummaryTrimmed")
        if " dropped:" in raw:
            if "source words" in raw:
                match = re.search(r"chapter ['\"](.+?)['\"] has only", raw)
                if match:
                    return t("qualityWarningSummaryShort", chapter=match.group(1))
            if "expected 3-5 bullets" in raw:
                return t("qualityWarningSummaryBullets")
            return t("qualityWarningSummaryDropped")
    if "diagram degraded to placeholder" in raw:
        block_id = raw.split(":", 1)[0].strip() or "?"
        return t("qualityWarningDiagram", id=block_id)
    if "multiple lead-in clauses" in raw:
        return t("qualityWarningLeadInMultiple")
    if "lead-in ends with" in raw:
        return t("qualityWarningLeadIn")
    if raw.startswith("missing source URLs"):
        return t("qualityWarningUrls")
    if "converted" in raw and "to UTF-8" in raw:
        file_name = raw.split(":", 1)[0].strip()
        return t("qualityWarningConverted", file=file_name)
    if "could not determine context window" in raw:
        return t("qualityWarningContext")
    return t("qualityWarningOther")
