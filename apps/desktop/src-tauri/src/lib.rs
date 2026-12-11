use std::net::TcpStream;
use std::path::PathBuf;
use std::process::{Child, Command};
use std::sync::Mutex;
use std::time::Duration;
use tauri::Manager;

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

#[cfg(target_os = "windows")]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

struct BackendProcess(Mutex<Option<Child>>);

#[tauri::command]
fn backend_url() -> String {
    "http://127.0.0.1:8742".to_string()
}

fn find_workspace_python() -> (String, Option<PathBuf>) {
    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Ok(cwd) = std::env::current_dir() {
        candidates.push(cwd.clone());
        if let Some(p) = cwd.parent() {
            candidates.push(p.to_path_buf());
        }
        if let Some(p) = cwd.parent().and_then(|p| p.parent()) {
            candidates.push(p.to_path_buf());
        }
    }
    if let Ok(profile) = std::env::var("USERPROFILE") {
        candidates.push(PathBuf::from(profile).join("documentary-studio-ai"));
    }

    for root in candidates {
        let venv_py = root.join(".venv").join("Scripts").join("python.exe");
        if venv_py.is_file() {
            return (venv_py.to_string_lossy().to_string(), Some(root));
        }
        let unix_py = root.join(".venv").join("bin").join("python");
        if unix_py.is_file() {
            return (unix_py.to_string_lossy().to_string(), Some(root));
        }
    }
    ("python".to_string(), None)
}

fn ensure_ollama_running_if_installed() {
    if TcpStream::connect_timeout(
        &"127.0.0.1:11434".parse().unwrap(),
        Duration::from_millis(250),
    )
    .is_ok()
    {
        return;
    }

    let mut ollama_bin = "ollama".to_string();
    if let Ok(local_app_data) = std::env::var("LOCALAPPDATA") {
        let win_ollama = PathBuf::from(local_app_data)
            .join("Programs")
            .join("Ollama")
            .join("ollama.exe");
        if win_ollama.is_file() {
            ollama_bin = win_ollama.to_string_lossy().to_string();
        }
    }

    let mut cmd = Command::new(ollama_bin);
    cmd.arg("serve");
    #[cfg(target_os = "windows")]
    cmd.creation_flags(CREATE_NO_WINDOW);
    let _ = cmd.spawn();
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(BackendProcess(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![backend_url])
        .setup(|app| {
            // Auto-start local Ollama daemon if installed and not already running
            ensure_ollama_running_if_installed();

            // Spawn local FastAPI backend bound strictly to 127.0.0.1 if not already listening
            let already_running = TcpStream::connect_timeout(
                &"127.0.0.1:8742".parse().unwrap(),
                Duration::from_millis(250),
            )
            .is_ok();

            if !already_running {
                let (python_bin, workdir) = find_workspace_python();
                let mut cmd = Command::new(python_bin);
                cmd.args([
                    "-m",
                    "uvicorn",
                    "backend.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8742",
                ]);
                if let Some(dir) = workdir {
                    cmd.current_dir(dir);
                }
                #[cfg(target_os = "windows")]
                cmd.creation_flags(CREATE_NO_WINDOW);

                let child = cmd.spawn().ok();
                if let Some(state) = app.try_state::<BackendProcess>() {
                    if let Ok(mut guard) = state.0.lock() {
                        *guard = child;
                    }
                }
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { .. } = event {
                if let Some(state) = window.try_state::<BackendProcess>() {
                    if let Ok(mut guard) = state.0.lock() {
                        if let Some(mut child) = guard.take() {
                            let _ = child.kill();
                        }
                    }
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Documentary Studio AI");
}
