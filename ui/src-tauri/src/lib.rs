use serde::Serialize;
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

fn start_sidecar(root: &Path) -> Result<(Sidecar, ApiContext, String), String> {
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
    let shell_token = random_token()?;
    let mut command = Command::new(&python);
    command
        .arg("-m")
        .arg("api")
        .arg("--port")
        .arg("0")
        .arg("--allowed-origin")
        .arg(viewer_origin(tauri::is_dev()))
        .current_dir(root)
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
        .map_err(|error| format!("could not start Python API sidecar: {error}"))?;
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
            open_external_url
        ])
        .setup(|app| {
            let state = app.state::<ShellState>();
            if let Some(path) = initial_test_lesson(&state) {
                if let Ok(mut guard) = state.initial_lesson.lock() {
                    *guard = Some(path);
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
