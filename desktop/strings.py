"""Centralized UI/status strings for the StudyForge desktop shell.

All user-visible text lives in this table so a later locale switch only needs a
new table plus a Controller locale property. Model ids, paths, code and pipeline
artifacts are data and are never translated here.
"""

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
        "selectLessonsTitle": "Chọn nhiều bài học Markdown",
        "checklistTitle": "Chọn bài để rèn",
        "checklistHint": "Bỏ dấu chọn những bài bạn không muốn rèn. Mỗi bài dùng đúng một yêu cầu AI.",
        "checklistCheckedCount": "Đã chọn {selected}/{total} bài",
        "checklistStart": "Rèn các bài đã chọn",
        "checklistSelectAll": "Chọn tất cả",
        "checklistClearAll": "Bỏ chọn tất cả",
        "checklistAccessible": "Chọn bài {title}",
        "checklistNoSelection": "Hãy chọn ít nhất một bài.",
        "cancelAll": "Huỷ tất cả",
        "cancelJobAccessible": "Huỷ bài {title}",
        "jobsCountDone": "{n} xong",
        "jobsCountFailed": "{n} lỗi",
        "jobsCountCancelled": "{n} đã huỷ",
        "jobsCountActive": "{n} đang chạy",
        "jobsCountQueued": "{n} đang chờ",
        "jobQueued": "Đang chờ",
        "queueDuplicate": "Bài này đã có trong hàng đợi hoặc đang được rèn.",
        "jobStatus": "Trạng thái",
        "jobSelectAccessible": "Xem chi tiết bài {title}",
        "batchSummaryTitle": "Đã rèn xong {total} bài",
        "batchSummaryCounts": "{done} bài xong · {failed} lỗi · {cancelled} đã huỷ",
        "batchOpenPdf": "Mở PDF",
        "batchOpenPdfAccessible": "Mở PDF của {title}",
        "batchRevalidate": "Kiểm tra lại",
        "batchRetry": "Viết lại bằng AI",
        "batchSummaryHint": "Bấm Mở PDF để đọc từng bài; bài lỗi có thể kiểm tra lại hoặc viết lại bằng AI.",
        "jobPDFMissing": "Chưa có PDF",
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
        "runHeadingBatchRunning": "Đang rèn {n} bài",
        "runHeadingBatchDone": "Đã rèn xong {n} bài",
        "runHeadingBatchPartial": "Xong {done}/{total} bài",
        "runHint": "Một yêu cầu AI duy nhất, không tự động thử lại.",
        "runHintBatch": "Mỗi bài một yêu cầu AI, không tự động thử lại.",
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
        "dropHint": "Tệp .md hoặc thư mục bài học (có thể chọn nhiều tệp), hoặc bấm để chọn",
        "stepChooseTitle": "Chọn bài",
        "stepChooseDetail": "Tệp .md hoặc thư mục",
        "stepForgeTitle": "Rèn",
        "stepForgeDetail": "Một yêu cầu AI duy nhất",
        "stepReadTitle": "Đọc & kiểm tra",
        "stepReadDetail": "PDF có mục lục để kiểm tra",
        "failedChip": "Thất bại",
        "cancelledChip": "Đã huỷ",
        "retryNewRequest": "Viết lại bằng AI (1 lượt)",
        "revalidateAction": "Kiểm tra lại (không tốn lượt AI)",
        "revalidateHint": "Dùng lại phản hồi AI đã lưu, không gửi yêu cầu AI mới.",
        "revalidateUnverifiedSource": "Không thể xác minh bài học nguồn chưa thay đổi; đang dùng tệp nguồn hiện có.",
        "revalidateMissingRun": "Không tìm thấy thư mục lần chạy để kiểm tra lại.",
        "stepGenerateReused": "Dùng lại phản hồi AI đã lưu (không tốn lượt AI)",
        "failedActionsHint": "“Kiểm tra lại” hữu ích sau khi ứng dụng được cập nhật và không tốn yêu cầu AI; “Viết lại bằng AI” gửi một yêu cầu AI mới.",
        "cancelledMessage": "Đã huỷ lần chạy.",
        "failureFormat": "AI trả lời không đúng định dạng.",
        "failureValidation": "Nội dung AI viết chưa vượt qua kiểm tra.",
        "failureRender": "Không thể dàn trang PDF.",
        "failureAuth": "OpenCode chưa đăng nhập.",
        "failureDoctor": "Môi trường chưa đủ điều kiện để rèn. Xem Chi tiết.",
        "failureGeneration": "Không thể tạo nội dung bằng AI.",
        "failureCancelled": "Đã huỷ lần chạy.",
        "failureUnknown": "Lần rèn chưa thành công.",
        "plainValidationLanguage": "Nội dung bị dịch sang ngôn ngữ khác thay vì giữ nguyên ngôn ngữ bài học.",
        "plainValidationCode": "Khối mã không chép đúng nguyên văn từ bài học.",
        "plainValidationTerminal": "Khối lệnh không khớp nguyên văn với bài học.",
        "plainValidationFormat": "Phản hồi AI không đúng định dạng quy định.",
        "plainValidationTable": "Bảng có số cột không khớp với hàng tiêu đề.",
        "plainValidationMissing": "Một khối nội dung thiếu trường bắt buộc.",
        "plainValidationId": "Một khối có mã định danh bị thiếu hoặc bị trùng.",
        "plainValidationDiagram": "Sơ đồ hoặc hình ảnh trong bài chưa hợp lệ.",
        "plainValidationHeading": "Tiêu đề khối không khớp hoặc sai thứ tự so với bài học.",
        "plainValidationGeneric": "Một khối nội dung chưa vượt qua bước kiểm tra; xem Chi tiết để biết thêm.",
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
        "chipQualityAttention": "{n} mục cần chú ý",
        "chipValidationErrors": "{n} lỗi kiểm tra",
        "chipLatexErrors": "{n} lỗi LaTeX",
        "failedRunDetail": "Không tạo được PDF",
        "deleteAction": "Xóa",
        "deleteLessonAccessible": "Xóa {title}",
        "trashDialogTitle": "Xóa dữ liệu đã tạo?",
        "trashDialogRunBody": "Bài học “{title}”: sẽ xóa 1 lần chạy ({when}) và toàn bộ tệp của lần chạy đó.\nMục này sẽ được chuyển vào Thùng rác và có thể khôi phục lại từ đó.",
        "trashDialogLessonBody": "Bài học “{title}”: sẽ xóa toàn bộ {count} lần chạy và tất cả tệp của bài học này.\nMục này sẽ được chuyển vào Thùng rác và có thể khôi phục lại từ đó.",
        "trashScopeRun": "Lần chạy này",
        "trashScopeLesson": "Cả bài ({n} lần chạy)",
        "trashConfirmAction": "Chuyển vào Thùng rác",
        "movedToTrash": "Đã chuyển vào Thùng rác",
        "trashMoveFailed": "Không thể chuyển vào Thùng rác. Không có tệp nào bị xóa.",
        "trashUnsafePath": "Không thể xóa: đường dẫn không an toàn hoặc nằm ngoài thư mục đầu ra. Không có tệp nào bị xóa.",
        "trashBusy": "Không thể xóa khi bài học đang được rèn. Hãy chờ hoặc huỷ lần rèn hiện tại.",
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
        "qualityAttentionLabel": "Cần chú ý",
        "qualityAttentionExpand": "Xem chi tiết cần chú ý",
        "qualityAttentionCollapse": "Thu gọn cần chú ý",
        "qualityInfoTitle": "Thông tin",
        "qualityInfoExpand": "Xem thông tin",
        "qualityInfoCollapse": "Thu gọn thông tin",
        "qualityProseLine": "Tỉ lệ văn bản (chỉ tham khảo): {ratio}",
        "qualityProseUnknown": "không có dữ liệu",
        "qualityAiJump": "Nhảy tới phần AI viết tiếp theo",
        "qualityAiJumpCount": "{current}/{total}",
        "qualityAiJumpNone": "PDF này không có phần nào do AI viết.",
        "qualityWarningAsset": "Không tìm thấy hoặc không dùng được tệp đi kèm: {path}.",
        "qualityWarningDiagramBoth": "Hình '{caption}' trong chương '{chapter}' chưa có ảnh, đang hiện khung chú thích",
        "qualityWarningDiagramCaption": "Hình '{caption}' chưa có ảnh, đang hiện khung chú thích",
        "qualityWarningDiagramChapter": "Một hình trong chương '{chapter}' chưa có ảnh, đang hiện khung chú thích",
        "qualityWarningDiagramGeneric": "Một hình trong tài liệu chưa có ảnh, đang hiện khung chú thích",
        "qualityWarningLeadIn": "Có câu dẫn kết thúc bằng “:” hoặc “ví dụ” nhưng không đứng ngay trước nội dung được giới thiệu.",
        "qualityWarningLeadInMultiple": "Có câu dẫn chứa nhiều ý kết thúc bằng “:”/“ví dụ”; nên tách thành câu riêng.",
        "qualityWarningUrls": "Thiếu một số liên kết nguồn; đã thêm bảng Tài liệu tra cứu.",
        "qualityWarningConverted": "Tệp {file} đã được chuyển sang UTF-8.",
        "qualityWarningContext": "Không xác định được giới hạn ngữ cảnh; dùng giá trị an toàn tối thiểu.",
        "qualityWarningOutlineMismatch": "Mục lục không khớp với tiêu đề bài học.",
        "qualityWarningLatexErrors": "Có {n} lỗi LaTeX khi dàn trang.",
        "qualityWarningOther": "Có cảnh báo khác trong lần rèn này.",
        "qualityInfoSummariesSkipped": "Không tạo tóm tắt cho {n} chương ngắn",
        "qualityInfoSummariesTrimmed": "Đã lọc bớt tóm tắt cho {n} chương",
        "qualityInfoLanguageSkipped": "Đã bỏ qua kiểm tra ngôn ngữ cho đoạn chỉ có mã hoặc tên kỹ thuật.",
        "qualityInfoCodeRestored": "Đã khôi phục khoảng trắng mã nguồn từ bài học.",
        "qualityInfoSourceUnverified": "Không thể xác minh bài học nguồn chưa thay đổi; đã dùng tệp nguồn hiện có.",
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


def plain_validation_error(errors):
    """Short plain-Vietnamese explanation for the first validation error."""
    if not errors:
        return ""
    first = str(errors[0] or "").lower()
    if not first.strip():
        return ""
    if "language" in first or "translate" in first:
        return t("plainValidationLanguage")
    if "code is not verbatim" in first or "code block" in first and "verbatim" in first:
        return t("plainValidationCode")
    if "terminal" in first and ("verbatim" in first or "source" in first):
        return t("plainValidationTerminal")
    if any(token in first for token in ("parse error", "expecting", "json", "decode", "<<<blocks", "top level must")):
        return t("plainValidationFormat")
    if "row length differs" in first or "table cells" in first:
        return t("plainValidationTable")
    if "missing or empty field" in first:
        return t("plainValidationMissing")
    if "duplicate" in first or "id missing" in first:
        return t("plainValidationId")
    if "diagram" in first or "asset_path" in first or "tikz" in first:
        return t("plainValidationDiagram")
    if "heading" in first or "title" in first or "out of source" in first:
        return t("plainValidationHeading")
    return t("plainValidationGeneric")


def quality_item_text(item):
    """Plain Vietnamese one-line text for a classified quality report item."""
    if not isinstance(item, dict):
        return t("qualityWarningOther")
    code = item.get("code")
    if code == "asset_missing":
        return t("qualityWarningAsset", path=item.get("path") or "")
    if code == "diagram_placeholder":
        caption = str(item.get("caption") or "").strip()
        chapter = str(item.get("chapter") or "").strip()
        if caption and chapter:
            return t("qualityWarningDiagramBoth", caption=caption, chapter=chapter)
        if caption:
            return t("qualityWarningDiagramCaption", caption=caption)
        if chapter:
            return t("qualityWarningDiagramChapter", chapter=chapter)
        return t("qualityWarningDiagramGeneric")
    if code == "lead_in_multiple":
        return t("qualityWarningLeadInMultiple")
    if code == "lead_in":
        return t("qualityWarningLeadIn")
    if code == "missing_urls":
        return t("qualityWarningUrls")
    if code == "outline_mismatch":
        return t("qualityWarningOutlineMismatch")
    if code == "latex_errors":
        return t("qualityWarningLatexErrors", n=int(item.get("count") or 0))
    if code == "summaries_skipped":
        return t("qualityInfoSummariesSkipped", n=int(item.get("count") or 0))
    if code == "summaries_trimmed":
        return t("qualityInfoSummariesTrimmed", n=int(item.get("count") or 0))
    if code == "encoding_converted":
        return t("qualityWarningConverted", file=item.get("file") or "")
    if code == "context_window":
        return t("qualityWarningContext")
    if code == "prose_ratio":
        ratio = item.get("ratio")
        if isinstance(ratio, (int, float)) and not isinstance(ratio, bool):
            return t("qualityProseLine", ratio=f"{float(ratio):.2f}")
        return t("qualityProseLine", ratio=t("qualityProseUnknown"))
    if code == "language_check_skipped":
        return t("qualityInfoLanguageSkipped")
    if code == "code_restored":
        return t("qualityInfoCodeRestored")
    if code == "source_unverified":
        return t("qualityInfoSourceUnverified")
    return t("qualityWarningOther")
