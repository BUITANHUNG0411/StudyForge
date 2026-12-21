use serde::Serialize;
use std::fs;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};
use tauri::{Emitter, Manager, RunEvent, State};
use tauri_plugin_dialog::DialogExt;
use tauri_plugin_opener::OpenerExt;

#[derive(Clone, Serialize)]
struct ApiContext {
    url: String,
    token: String,
}

struct Sidecar {
    child: Child,
    pgid: i32,
}

impl Sidecar {
    fn stop(&mut self) {
        if self.child.try_wait().ok().flatten().is_some() {
            return;
        }
        unsafe {
            libc::kill(-self.pgid, libc::SIGTERM);
        }
        let deadline = Instant::now() + Duration::from_millis(1200);
        while Instant::now() < deadline {
            if self.child.try_wait().ok().flatten().is_some() {
                return;
            }
            std::thread::sleep(Duration::from_millis(25));
        }
        unsafe {
            libc::kill(-self.pgid, libc::SIGKILL);
        }
        let _ = self.child.wait();
    }
}

impl Drop for Sidecar {
    fn drop(&mut self) {
        self.stop();
    }
}

struct ShellState {
    api: Mutex<Option<ApiContext>>,
    sidecar: Mutex<Option<Sidecar>>,
    shell_token: Mutex<String>,
    initial_lesson: Mutex<Option<String>>,
    repo_root: PathBuf,
}

fn repo_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .and_then(Path::parent)
        .expect("ui/src-tauri lives inside the repository")
        .to_path_buf()
}

const DEV_VIEWER_ORIGIN: &str = "http://127.0.0.1:5173";
const BUILT_VIEWER_ORIGIN: &str = "tauri://localhost";

fn viewer_origin(development: bool) -> &'static str {
    if development {
        DEV_VIEWER_ORIGIN
    } else {
        BUILT_VIEWER_ORIGIN
    }
}

fn random_token() -> Result<String, String> {
    let mut bytes = [0u8; 32];
    std::fs::File::open("/dev/urandom")
        .and_then(|mut file| file.read_exact(&mut bytes))
        .map_err(|error| format!("could not generate launch token: {error}"))?;
    Ok(bytes.iter().map(|byte| format!("{byte:02x}")).collect())
}

const SIDECAR_NAME: &str = "studyforge-api";

fn app_data_dir() -> Result<PathBuf, String> {
    if let Ok(xdg) = std::env::var("XDG_DATA_HOME") {
        if !xdg.is_empty() {
            return Ok(PathBuf::from(xdg).join("local.studyforge.app"));
        }
    }
    if let Ok(home) = std::env::var("HOME") {
        if !home.is_empty() {
            return Ok(PathBuf::from(home)
                .join(".local")
                .join("share")
                .join("local.studyforge.app"));
        }
    }
    Err("could not resolve the user data directory".to_string())
}

fn recent_lesson_file() -> Result<PathBuf, String> {
    Ok(app_data_dir()?.join("recent-lesson.json"))
}

fn recent_lesson_payload(path: &Path) -> String {
    serde_json::json!({"path": path.to_string_lossy()}).to_string()
}

fn parse_recent_lesson(raw: &str) -> Option<PathBuf> {
    let value: serde_json::Value = serde_json::from_str(raw).ok()?;
    let path = value.get("path")?.as_str()?;
    if path.trim().is_empty() {
        return None;
    }
    Some(PathBuf::from(path))
}

fn remember_recent_lesson(path: &Path) -> Result<(), String> {
    let data_dir = app_data_dir()?;
    fs::create_dir_all(&data_dir)
        .map_err(|error| format!("could not create user data directory: {error}"))?;
    let file = recent_lesson_file()?;
    let temporary = file.with_extension("json.tmp");
    fs::write(&temporary, recent_lesson_payload(path))
        .map_err(|error| format!("could not save recent lesson: {error}"))?;
    fs::rename(&temporary, &file).map_err(|error| format!("could not save recent lesson: {error}"))?;
    Ok(())
}

fn stored_recent_lesson() -> Option<PathBuf> {
    parse_recent_lesson(&fs::read_to_string(recent_lesson_file().ok()?).ok()?)
}

fn bundled_sidecar_path() -> Result<PathBuf, String> {
    let exe = std::env::current_exe()
        .map_err(|error| format!("could not locate the application executable: {error}"))?;
    let dir = exe
        .parent()
        .ok_or_else(|| "application executable has no parent directory".to_string())?;
    Ok(dir.join(SIDECAR_NAME))
}

fn start_sidecar(root: &Path) -> Result<(Sidecar, ApiContext, String), String> {
    let packaged = !cfg!(debug_assertions);
    let shell_token = random_token()?;
    let mut command;
    if packaged {
        let sidecar = bundled_sidecar_path()?;
        if !sidecar.is_file() {
            return Err(format!(
                "bundled API sidecar not found: {}",
                sidecar.display()
            ));
        }
        let data_dir = app_data_dir()?;
        fs::create_dir_all(&data_dir)
            .map_err(|error| format!("could not create user data directory: {error}"))?;
        let output_root = std::env::var("STUDYFORGE_OUTPUT_ROOT")
            .ok()
            .filter(|value| !value.is_empty())
            .map(PathBuf::from)
            .unwrap_or_else(|| data_dir.join("out"));
        command = Command::new(&sidecar);
        command
            .arg("--output-root")
            .arg(&output_root)
            .current_dir(&data_dir)
            .env("STUDYFORGE_PACKAGED", "1");
    } else {
        let python = std::env::var("STUDYFORGE_PYTHON")
            .ok()
            .filter(|value| !value.is_empty())
            .map(PathBuf::from)
            .unwrap_or_else(|| root.join(".venv").join("bin").join("python"));
        if !python.is_file() {
            return Err(format!(
                "Python sidecar interpreter not found: {}",
                python.display()
            ));
        }
        command = Command::new(&python);
        command.arg("-m").arg("api").current_dir(root);
    }
    command
        .arg("--port")
        .arg("0")
        .arg("--allowed-origin")
        .arg(viewer_origin(tauri::is_dev()))
        .env("STUDYFORGE_SHELL_TOKEN", &shell_token)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    #[cfg(unix)]
    {
        use std::os::unix::process::CommandExt;
        command.process_group(0);
        #[cfg(target_os = "linux")]
        unsafe {
            command.pre_exec(|| {
                if libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGTERM) != 0 {
                    return Err(std::io::Error::last_os_error());
                }
                Ok(())
            });
        }
    }
    let mut child = command
        .spawn()
        .map_err(|error| format!("could not start API sidecar: {error}"))?;
    let pgid = child.id() as i32;
    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "sidecar stdout unavailable".to_string())?;
    let stderr = child
        .stderr
        .take()
        .ok_or_else(|| "sidecar stderr unavailable".to_string())?;
    let mut reader = BufReader::new(stdout);
    let mut line = String::new();
    let read = reader
        .read_line(&mut line)
        .map_err(|error| format!("could not read API startup line: {error}"))?;
    if read == 0 {
        let _ = child.wait();
        return Err("Python API sidecar exited before printing its port".to_string());
    }
    let info: serde_json::Value = serde_json::from_str(line.trim())
        .map_err(|error| format!("invalid API startup line: {error}"))?;
    let url = info
        .get("url")
        .and_then(|value| value.as_str())
        .ok_or_else(|| "API startup line has no url".to_string())?
        .to_string();
    let token = info
        .get("token")
        .and_then(|value| value.as_str())
        .ok_or_else(|| "API startup line has no token".to_string())?
        .to_string();
    std::thread::spawn(move || {
        let mut sink = String::new();
        let _ = reader.read_to_string(&mut sink);
    });
    std::thread::spawn(move || {
        let mut reader = BufReader::new(stderr);
        let mut line = String::new();
        while reader.read_line(&mut line).unwrap_or(0) > 0 {
            eprint!("{}", line);
            line.clear();
        }
    });
    Ok((
        Sidecar { child, pgid },
        ApiContext { url, token },
        shell_token,
    ))
}

fn post_shell_path(api: &ApiContext, shell_token: &str, path: &Path) -> Result<String, String> {
    let host_port = api
        .url
        .strip_prefix("http://")
        .and_then(|rest| rest.split('/').next())
        .ok_or_else(|| "API URL must be a local http:// address".to_string())?;
    let body = serde_json::json!({
        "schema_version": 1,
        "path": path.to_string_lossy(),
    })
    .to_string();
    let request = format!(
        "POST /shell/lesson-path HTTP/1.1\r\nHost: {host_port}\r\nAuthorization: Bearer {shell_token}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        body.len(),
        body
    );
    let mut stream = TcpStream::connect(host_port)
        .map_err(|error| format!("could not reach local API: {error}"))?;
    stream
        .set_read_timeout(Some(Duration::from_secs(20)))
        .ok();
    stream
        .set_write_timeout(Some(Duration::from_secs(20)))
        .ok();
    stream
        .write_all(request.as_bytes())
        .map_err(|error| format!("could not send shell path: {error}"))?;
    let mut response = String::new();
    stream
        .read_to_string(&mut response)
        .map_err(|error| format!("could not read shell path response: {error}"))?;
    let (head, raw_body) = response
        .split_once("\r\n\r\n")
        .ok_or_else(|| "invalid API response".to_string())?;
    let status = head
        .lines()
        .next()
        .and_then(|line| line.split_whitespace().nth(1))
        .and_then(|value| value.parse::<u16>().ok())
        .unwrap_or(0);
    let parsed: serde_json::Value =
        serde_json::from_str(raw_body).unwrap_or(serde_json::Value::Null);
    if status != 200 {
        let message = parsed
            .pointer("/error/message")
            .and_then(|value| value.as_str())
            .unwrap_or("lesson path was rejected by the local API");
        return Err(message.to_string());
    }
    parsed
        .get("path")
        .and_then(|value| value.as_str())
        .map(str::to_string)
        .ok_or_else(|| "API response did not return the registered path".to_string())
}

fn register_shell_path(state: &ShellState, path: &Path) -> Result<String, String> {
    let api = state
        .api
        .lock()
        .map_err(|_| "API state unavailable".to_string())?
        .clone()
        .ok_or_else(|| "API sidecar is not ready".to_string())?;
    let shell_token = state
        .shell_token
        .lock()
        .map_err(|_| "shell token unavailable".to_string())?
        .clone();
    post_shell_path(&api, &shell_token, path)
}

fn initial_test_lesson(state: &ShellState) -> Option<String> {
    if !cfg!(debug_assertions) {
        return None;
    }
    let raw = std::env::var("STUDYFORGE_TEST_LESSON").ok()?;
    if raw.trim().is_empty() {
        return None;
    }
    let candidate = PathBuf::from(raw);
    let path = if candidate.is_absolute() {
        candidate
    } else {
        state.repo_root.join(candidate)
    };
    register_shell_path(state, &path).ok()
}

fn stop_sidecar(state: &ShellState) {
    if let Ok(mut guard) = state.sidecar.lock() {
        if let Some(sidecar) = guard.take() {
            drop(sidecar);
        }
    }
}

#[tauri::command]
fn api_context(state: State<'_, ShellState>) -> Result<ApiContext, String> {
    state
        .api
        .lock()
        .map_err(|_| "API state unavailable".to_string())?
        .clone()
        .ok_or_else(|| "API sidecar is not ready".to_string())
}

#[tauri::command]
fn initial_lesson(state: State<'_, ShellState>) -> Option<String> {
    state.initial_lesson.lock().ok().and_then(|guard| guard.clone())
}

#[tauri::command]
async fn pick_lesson(
    app: tauri::AppHandle,
    state: State<'_, ShellState>,
) -> Result<Option<String>, String> {
    let selected = tauri::async_runtime::spawn_blocking(move || {
        app.dialog()
            .file()
            .add_filter("Markdown lesson", &["md"])
            .blocking_pick_file()
    })
    .await
    .map_err(|error| format!("file picker failed: {error}"))?;
    let Some(file_path) = selected else {
        return Ok(None);
    };
    let path = file_path
        .into_path()
        .map_err(|error| format!("selected path is not a local file: {error}"))?;
    let registered = register_shell_path(&state, &path)?;
    let _ = remember_recent_lesson(Path::new(&registered));
    Ok(Some(registered))
}

#[tauri::command]
fn recent_lesson(state: State<'_, ShellState>) -> Result<Option<String>, String> {
    let Some(path) = stored_recent_lesson() else {
        return Ok(None);
    };
    let registered = register_shell_path(&state, &path)?;
    Ok(Some(registered))
}

fn external_url_target(url: &str) -> Result<&str, String> {
    let target = url.trim();
    let lower = target.to_ascii_lowercase();
    if !(lower.starts_with("http://") || lower.starts_with("https://"))
        || target.chars().any(|c| c.is_control() || c.is_whitespace())
    {
        return Err("only http(s) URLs can be opened".to_string());
    }
    Ok(target)
}

#[tauri::command]
fn open_external_url(app: tauri::AppHandle, url: String) -> Result<(), String> {
    let target = external_url_target(&url)?;
    app.opener()
        .open_url(target, None::<&str>)
        .map_err(|error| format!("could not open system browser: {error}"))
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let root = repo_root();
    let (sidecar, api, shell_token) =
        start_sidecar(&root).expect("could not start the StudyForge API sidecar");
    let state = ShellState {
        api: Mutex::new(Some(api)),
        sidecar: Mutex::new(Some(sidecar)),
        shell_token: Mutex::new(shell_token),
        initial_lesson: Mutex::new(None),
        repo_root: root,
    };
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .manage(state)
        .invoke_handler(tauri::generate_handler![
            api_context,
            pick_lesson,
            initial_lesson,
            recent_lesson,
            open_external_url
        ])
        .setup(|app| {
            let state = app.state::<ShellState>();
            if let Some(path) = initial_test_lesson(&state) {
                if let Ok(mut guard) = state.initial_lesson.lock() {
                    *guard = Some(path);
                }
            }
            #[cfg(target_os = "linux")]
            {
                use webkit2gtk::{CacheModel, SettingsExt, WebContextExt, WebViewExt};
                if let Some(window) = app.get_webview_window("main") {
                    let _ = window.with_webview(|webview| {
                        let view = webview.inner();
                        if let Some(context) = view.context() {
                            context.set_cache_model(CacheModel::DocumentViewer);
                        }
                        if let Some(settings) = view.settings() {
                            settings.set_enable_page_cache(false);
                            settings.set_enable_back_forward_navigation_gestures(false);
                        }
                    });
                }
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::DragDrop(tauri::DragDropEvent::Drop { paths, .. }) = event {
                let state = window.app_handle().state::<ShellState>();
                let markdown: Vec<&PathBuf> = paths
                    .iter()
                    .filter(|path| {
                        path.extension()
                            .and_then(|value| value.to_str())
                            .is_some_and(|value| value.eq_ignore_ascii_case("md"))
                    })
                    .collect();
                if markdown.len() == 1 {
                    if let Ok(registered) = register_shell_path(&state, markdown[0]) {
                        let _ = remember_recent_lesson(Path::new(&registered));
                        if let Ok(mut guard) = state.initial_lesson.lock() {
                            *guard = Some(registered.clone());
                        }
                        let _ = window.emit("lesson-selected", registered);
                    }
                }
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building StudyForge");

    app.run(|app_handle, event| match event {
        RunEvent::ExitRequested { .. } | RunEvent::Exit => {
            stop_sidecar(&app_handle.state::<ShellState>());
        }
        _ => {}
    });
}

#[cfg(test)]
mod tests {
    #[test]
    fn selects_exact_origin_for_dev_and_built_modes() {
        assert_eq!(super::viewer_origin(true), "http://127.0.0.1:5173");
        assert_eq!(super::viewer_origin(false), "tauri://localhost");
    }

    #[test]
    fn recent_lesson_payload_round_trips_and_rejects_empty_paths() {
        let path = std::path::Path::new("/lessons/example.md");
        let payload = super::recent_lesson_payload(path);
        assert_eq!(super::parse_recent_lesson(&payload), Some(path.to_path_buf()));
        assert_eq!(super::parse_recent_lesson("{}"), None);
        assert_eq!(super::parse_recent_lesson("{\"path\":\"\"}"), None);
        assert_eq!(super::parse_recent_lesson("not json"), None);
    }

    #[test]
    fn accepts_only_plain_http_and_https_urls() {
        assert_eq!(
            super::external_url_target(" https://example.org/a?b=1 "),
            Ok("https://example.org/a?b=1")
        );
        assert_eq!(
            super::external_url_target("http://example.org"),
            Ok("http://example.org")
        );
        assert_eq!(
            super::external_url_target("HTTPS://example.org/a"),
            Ok("HTTPS://example.org/a")
        );
        for bad in [
            "",
            "javascript:alert(1)",
            "file:///etc/passwd",
            "https://example.org/a b",
            "https://example.org/a\nb",
        ] {
            assert!(super::external_url_target(bad).is_err(), "accepted {bad:?}");
        }
    }
}
