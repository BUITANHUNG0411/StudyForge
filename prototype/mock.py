"""Mock controller for the StudyForge UI prototype. No pipeline, no provider —
it only simulates the generation lifecycle so the QML can be exercised offline.

It mirrors the shape the production controller would expose (lifecycle state,
progress, prompt, usage, history) but fabricates everything locally.
"""
from pathlib import Path
from PySide6.QtCore import QObject, QTimer, Signal, Slot, Property

FIXTURE = Path(__file__).resolve().parent / "assets" / "sample.pdf"

# One AI request per run by default — the prototype never simulates auto-retries.
_STEPS = [("Doctor", 0.12), ("Stage 1", 0.34), ("Stage 2", 0.68), ("Render", 0.92)]
_MOCK_PROMPT = (
    "You turn one study lesson into an ordered list of blocks for a Vietnamese\n"
    "technical learning document. You are a teacher, not a mechanical summarizer.\n"
    "… [deterministic prompt v2 preview — full text assembled by the pipeline] …\n"
    "=== OUTPUT CONTRACT ===\n"
    "Return ONE JSON object between <<<BLOCKS and BLOCKS>>> …"
)


class Mock(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._dark = False
        self._path = ""
        self._stage = "Idle"
        self._progress = 0.0
        self._busy = False
        self._prompt = ""
        self._status = "Kéo thả một bài học (.md) hoặc chọn tệp để bắt đầu."
        self._error = ""
        self._pdf = ""
        self._fail = False
        self._model = "opencode-go/deepseek-v4.1-flash"
        self._requests = 0
        self._tokens_in = 0
        self._tokens_out = 0
        self._cost = "—"
        self._output_dir = str(Path.home() / "StudyForge" / "out")
        self._history = [
            {"title": "Bài 1: Điều khiển LED bằng GPIO", "when": "hôm nay 19:48", "path": FIXTURE.as_uri()},
            {"title": "Con trỏ và cấp phát động trong C", "when": "hôm qua 10:12", "path": FIXTURE.as_uri()},
            {"title": "Giao tiếp I2C trên vi điều khiển", "when": "12 Th12 16:30", "path": FIXTURE.as_uri()},
        ]
        self._i = 0
        self._timer = QTimer(self)
        self._timer.setInterval(450)
        self._timer.timeout.connect(self._tick)

    # --- read-only-ish properties (one coarse notify is fine for a prototype) ---
    def _get(name):
        return lambda self: getattr(self, name)

    dark = Property(bool, _get("_dark"), notify=changed)
    lessonPath = Property(str, _get("_path"), notify=changed)
    stage = Property(str, _get("_stage"), notify=changed)
    progress = Property(float, _get("_progress"), notify=changed)
    busy = Property(bool, _get("_busy"), notify=changed)
    prompt = Property(str, _get("_prompt"), notify=changed)
    statusText = Property(str, _get("_status"), notify=changed)
    errorText = Property(str, _get("_error"), notify=changed)
    pdfSource = Property(str, _get("_pdf"), notify=changed)
    failMode = Property(bool, _get("_fail"), notify=changed)
    model = Property(str, _get("_model"), notify=changed)
    requests = Property(int, _get("_requests"), notify=changed)
    tokensIn = Property(int, _get("_tokens_in"), notify=changed)
    tokensOut = Property(int, _get("_tokens_out"), notify=changed)
    cost = Property(str, _get("_cost"), notify=changed)
    outputDir = Property(str, _get("_output_dir"), notify=changed)
    history = Property("QVariantList", _get("_history"), notify=changed)

    # --- slots: every visible control performs a meaningful action ---
    @Slot()
    def toggleTheme(self):
        self._dark = not self._dark
        self.changed.emit()

    @Slot(str)
    def setPath(self, path):
        self._path = (path or "").replace("file://", "")
        self.changed.emit()

    @Slot(bool)
    def setFailMode(self, on):
        self._fail = bool(on)
        self.changed.emit()

    @Slot(str)
    def setOutputDir(self, path):
        self._output_dir = (path or "").replace("file://", "") or self._output_dir
        self.changed.emit()

    @Slot()
    def run(self):
        if self._busy:
            return
        if not self._path:
            self._path = "samples/vi-gpio/lesson.md"
        self._busy = True
        self._error = ""
        self._pdf = ""
        self._prompt = ""
        self._progress = 0.0
        self._requests = 0
        self._i = 0
        self._stage = "Doctor"
        self._status = "Đang kiểm tra môi trường và sinh tài liệu…"
        self.changed.emit()
        self._timer.start()

    @Slot()
    def retry(self):
        # A user-initiated retry is a brand-new single request, never automatic.
        self._fail = False
        self.run()

    @Slot()
    def cancel(self):
        if not self._busy:
            return
        self._timer.stop()
        self._busy = False
        self._stage = "Cancelled"
        self._status = "Đã huỷ lần chạy. Bạn có thể chạy lại."
        self._progress = 0.0
        self.changed.emit()

    @Slot(int)
    def openHistory(self, index):
        if 0 <= index < len(self._history):
            item = self._history[index]
            self._pdf = item["path"]
            self._stage = "Done"
            self._status = f"Đang mở: {item['title']}"
            self.changed.emit()

    @Slot()
    def openPdf(self):
        self._status = "… (prototype) sẽ mở PDF bằng trình xem hệ thống."
        self.changed.emit()

    @Slot()
    def openFolder(self):
        self._status = "… (prototype) sẽ mở thư mục kết quả."
        self.changed.emit()

    def _tick(self):
        if self._i < len(_STEPS):
            name, prog = _STEPS[self._i]
            self._stage = name
            self._progress = prog
            if name == "Stage 1":
                self._prompt = _MOCK_PROMPT
            if name == "Stage 2" and self._fail:
                self._timer.stop()
                self._busy = False
                self._stage = "Failed"
                self._requests = 1
                self._error = ("Lỗi xác thực: parse error — khối JSON không hợp lệ.\n"
                               "Nguyên nhân đầu tiên: thiếu vùng <<<BLOCKS … BLOCKS>>>.\n"
                               "Nhật ký: out/…/logs/run.log")
                self._status = "Sinh tài liệu thất bại. Nhấn Thử lại để gửi một yêu cầu mới."
                self.changed.emit()
                return
            self._i += 1
            self.changed.emit()
            return
        # done
        self._timer.stop()
        self._busy = False
        self._stage = "Done"
        self._progress = 1.0
        self._pdf = FIXTURE.as_uri()
        self._requests = 1
        self._tokens_in = 12046
        self._tokens_out = 1305
        self._cost = "0"
        self._status = "Hoàn tất. Tài liệu đã sẵn sàng để đọc."
        self._history = [{"title": "Bài 1: Điều khiển LED bằng GPIO (vừa tạo)",
                          "when": "vừa xong", "path": FIXTURE.as_uri()}] + self._history
        self.changed.emit()
