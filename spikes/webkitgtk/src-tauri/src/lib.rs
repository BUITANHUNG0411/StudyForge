use std::time::Instant;

struct StartupInstant(Instant);

#[tauri::command]
fn startup_elapsed_ms(state: tauri::State<StartupInstant>) -> f64 {
    state.0.elapsed().as_secs_f64() * 1000.0
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let started = Instant::now();
    tauri::Builder::default()
        .manage(StartupInstant(started))
        .invoke_handler(tauri::generate_handler![startup_elapsed_ms])
        .run(tauri::generate_context!())
        .expect("error while running StudyForge WebKitGTK spike");
}
