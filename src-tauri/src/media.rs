//! Cover, background and video of a finished song, and the version check of
//! the AI tools (mod. PL). The work is done by song_media.py and
//! check_updates.py; here are only the calls.

use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;

use tauri::{Emitter, Window};
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::Command;

#[cfg(windows)]
use crate::platform::CREATE_NO_WINDOW;
use crate::{platform, resolve_ffmpeg, resolve_sidecar, tr, tr_err, CANCELLED_MSG};

/// Same name in song_media.py.
const VIDEO_WORK_DIR: &str = "_video_work";

/// The conversion that is running, so it can be cancelled.
#[derive(Default)]
pub struct ConversionState {
    pid: Mutex<Option<u32>>,
    cancelled: AtomicBool,
}

fn script(app: &tauri::AppHandle, lang: &str, name: &str) -> Result<Command, String> {
    let (code_dir, python_exe) = resolve_sidecar(app, lang)?;
    let mut cmd = Command::new(&python_exe);
    cmd.arg(code_dir.join(name)).current_dir(&code_dir);
    cmd.env("USKMAKER_LANG", lang).env("PYTHONUTF8", "1");
    if let Some(ff) = resolve_ffmpeg() {
        cmd.env("USKMAKER_FFMPEG", &ff);
    }
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
    Ok(cmd)
}

/// The JSON a script printed; its {"error"} becomes the error.
fn result_of(value: Option<serde_json::Value>, stderr: &str, lang: &str) -> Result<serde_json::Value, String> {
    match value {
        Some(v) => match v.get("error").and_then(|e| e.as_str()) {
            Some(err) => Err(err.to_string()),
            None => Ok(v),
        },
        None => {
            let last = stderr.trim().lines().last().unwrap_or("");
            Err(tr(lang, "media").replace("{err}", last))
        }
    }
}

async fn run(mut cmd: Command, lang: &str) -> Result<serde_json::Value, String> {
    let out = cmd.output().await.map_err(|e| tr_err(lang, "media", &e))?;
    let value = String::from_utf8_lossy(&out.stdout)
        .lines()
        .rev()
        .find_map(|l| serde_json::from_str(l.trim()).ok());
    result_of(value, &String::from_utf8_lossy(&out.stderr), lang)
}

/// Puts a picture or a video of the user in the song. `kind`: "cover",
/// "background" or "video".
#[tauri::command]
pub async fn set_song_media(
    app: tauri::AppHandle,
    dir: String,
    kind: String,
    source: String,
    lang: String,
) -> Result<serde_json::Value, String> {
    let mut cmd = script(&app, &lang, "song_media.py")?;
    // "--source=..." keeps a value that starts with "-" from becoming an option
    cmd.args(["set", "--dir", &dir, "--kind", &kind, &format!("--source={source}")]);
    run(cmd, &lang).await
}

/// Takes a cover, background or video out of the song. The file goes to the
/// recycle bin; where there is none (a network drive) nothing happens and
/// {"needsPermanent": true} comes back, so the window can ask again.
#[tauri::command]
pub async fn delete_song_media(
    app: tauri::AppHandle,
    dir: String,
    kind: String,
    file: String,
    permanent: bool,
    lang: String,
) -> Result<serde_json::Value, String> {
    let failed = |e: String| tr(&lang, "delete_file").replace("{path}", &file).replace("{err}", &e);
    if let Some(path) = file_in(&dir, &file) {
        if permanent {
            std::fs::remove_file(&path).map_err(|e| failed(e.to_string()))?;
        } else {
            let target = path.clone();
            // its own thread: on Windows the recycle bin needs COM set up its way
            let done = tokio::task::spawn_blocking(move || trash::delete(&target)).await;
            if !matches!(done, Ok(Ok(()))) && path.is_file() {
                // in use (a player has it open) is not "no recycle bin"
                std::fs::OpenOptions::new().write(true).open(&path).map_err(|e| failed(e.to_string()))?;
                return Ok(serde_json::json!({ "needsPermanent": true }));
            }
        }
    }
    let mut cmd = script(&app, &lang, "song_media.py")?;
    cmd.args(["unset", "--dir", &dir, "--kind", &kind]);
    run(cmd, &lang).await
}

/// A still of the song's video for the preview. `step`: frames from `time`.
#[tauri::command]
pub async fn grab_video_frame(
    app: tauri::AppHandle,
    dir: String,
    time: f64,
    step: i32,
    bars: bool,
    lang: String,
) -> Result<serde_json::Value, String> {
    let mut cmd = script(&app, &lang, "song_media.py")?;
    cmd.args(["frame", "--dir", &dir, &format!("--time={time}"), &format!("--step={step}")]);
    if bars {
        cmd.arg("--bars");
    }
    run(cmd, &lang).await
}

/// Saves a still as the cover or the background. `crop`: x, y, width, height.
#[tauri::command]
pub async fn save_video_frame(
    app: tauri::AppHandle,
    dir: String,
    kind: String,
    time: f64,
    crop: [u32; 4],
    lang: String,
) -> Result<serde_json::Value, String> {
    let [x, y, w, h] = crop;
    let mut cmd = script(&app, &lang, "song_media.py")?;
    cmd.args(["save-frame", "--dir", &dir, "--kind", &kind, &format!("--time={time}")]);
    cmd.arg(format!("--crop={x},{y},{w},{h}"));
    run(cmd, &lang).await
}

/// The measured line of the voice for the editor (voice_curve.py).
#[tauri::command]
pub async fn voice_curve(
    app: tauri::AppHandle,
    dir: String,
    second: bool,
    separate: bool,
    lang: String,
) -> Result<serde_json::Value, String> {
    let mut cmd = script(&app, &lang, "voice_curve.py")?;
    cmd.args(["--dir", &dir]).kill_on_drop(true);
    if second {
        cmd.arg("--second");
    }
    if separate {
        cmd.arg("--separate");
    }
    run(cmd, &lang).await
}

/// What is in a MusicXML file; `text`: a songbook file with the words.
#[tauri::command]
pub async fn score_info(
    app: tauri::AppHandle,
    file: String,
    text: Option<String>,
    language: String,
    lang: String,
) -> Result<serde_json::Value, String> {
    let mut cmd = script(&app, &lang, "song_score.py")?;
    cmd.args(["info", &format!("--file={file}"), &format!("--language={language}")]);
    if let Some(text) = text {
        cmd.arg(format!("--text={text}"));
    }
    run(cmd, &lang).await
}

/// Finds the notes of a score in the recording of a finished song. Without
/// `file` the score kept in the folder is used again.
#[tauri::command]
#[allow(clippy::too_many_arguments)]
pub async fn fit_score(
    app: tauri::AppHandle,
    dir: String,
    file: Option<String>,
    text: Option<String>,
    options: serde_json::Value,
    separate: bool,
    lang: String,
) -> Result<serde_json::Value, String> {
    let mut cmd = script(&app, &lang, "song_score.py")?;
    cmd.args(["fit", "--dir", &dir, &format!("--options={options}")]);
    if let Some(file) = file {
        cmd.arg(format!("--file={file}"));
    }
    if let Some(text) = text {
        cmd.arg(format!("--text={text}"));
    }
    if separate {
        cmd.arg("--separate");
    }
    run(cmd, &lang).await
}

/// The result saved in the song folder; {} when there is none.
#[tauri::command]
pub fn load_score(dir: String) -> serde_json::Value {
    std::fs::read_to_string(Path::new(&dir).join("_score.json"))
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or_else(|| serde_json::json!({}))
}

/// Removes the score from the song; its notes stay as they are.
#[tauri::command]
pub async fn forget_score(app: tauri::AppHandle, dir: String, lang: String) -> Result<serde_json::Value, String> {
    let mut cmd = script(&app, &lang, "song_score.py")?;
    cmd.args(["forget", "--dir", &dir]);
    run(cmd, &lang).await
}

/// "Text encoding": checks, corrects and restores song files. `plan` is the
/// input of song_encoding.py; progress in the "encoding-progress" event.
#[tauri::command]
pub async fn song_encoding(
    app: tauri::AppHandle,
    window: Window,
    action: String,
    mut plan: serde_json::Value,
    lang: String,
) -> Result<serde_json::Value, String> {
    let failed = |e: std::io::Error| tr_err(&lang, "media", &e);
    let base = platform::data_dir().ok_or_else(|| tr(&lang, "localappdata").to_string())?;
    plan["logDir"] = serde_json::json!(base.join("logs"));
    let dir = base.join("work");
    std::fs::create_dir_all(&dir).map_err(failed)?;
    // a file: thousands of songs do not fit in a command line
    let file = dir.join("encoding_plan.json");
    std::fs::write(&file, plan.to_string()).map_err(failed)?;

    let mut cmd = script(&app, &lang, "song_encoding.py")?;
    cmd.arg(&action).arg("--plan").arg(&file);
    let mut child = cmd.stdout(Stdio::piped()).stderr(Stdio::null()).spawn().map_err(failed)?;
    let mut last = None;
    if let Some(out) = child.stdout.take() {
        let mut lines = BufReader::new(out).lines();
        while let Ok(Some(line)) = lines.next_line().await {
            let Ok(v) = serde_json::from_str::<serde_json::Value>(line.trim()) else { continue };
            match v.get("progress") {
                Some(n) => {
                    let _ = window.emit("encoding-progress", n.clone());
                }
                None => last = Some(v),
            }
        }
    }
    let _ = child.wait().await;
    let _ = std::fs::remove_file(&file);
    result_of(last, "", &lang)
}

/// Converts the video of the song to MP4 (H.264); progress in the
/// "convert-progress" event.
#[tauri::command]
pub async fn convert_song_video(
    app: tauri::AppHandle,
    window: Window,
    state: tauri::State<'_, ConversionState>,
    dir: String,
    allow_loss: bool,
    lang: String,
) -> Result<serde_json::Value, String> {
    let mut cmd = script(&app, &lang, "song_media.py")?;
    cmd.args(["convert", "--dir", &dir]);
    if allow_loss {
        cmd.arg("--allow-loss");
    }
    cmd.stdout(Stdio::piped()).stderr(Stdio::null()).kill_on_drop(true);
    platform::detach_process_group(&mut cmd);
    state.cancelled.store(false, Ordering::SeqCst);
    let mut child = cmd.spawn().map_err(|e| tr_err(&lang, "media", &e))?;
    *state.pid.lock().unwrap() = child.id();
    let mut value = None;
    if let Some(stdout) = child.stdout.take() {
        let mut lines = BufReader::new(stdout).lines();
        while let Ok(Some(line)) = lines.next_line().await {
            let Ok(json) = serde_json::from_str::<serde_json::Value>(line.trim()) else { continue };
            match json.get("progress") {
                Some(p) => {
                    let _ = window.emit("convert-progress", p.clone());
                }
                None => value = Some(json),
            }
        }
    }
    let _ = child.wait().await;
    *state.pid.lock().unwrap() = None;
    if state.cancelled.swap(false, Ordering::SeqCst) && value.is_none() {
        // killed in the middle: the script could not clean up after itself
        let _ = std::fs::remove_dir_all(Path::new(&dir).join(VIDEO_WORK_DIR));
        return Err(CANCELLED_MSG.to_string());
    }
    result_of(value, "", &lang)
}

#[tauri::command]
pub async fn cancel_video_conversion(state: tauri::State<'_, ConversionState>, lang: String) -> Result<(), String> {
    let pid = *state.pid.lock().unwrap();
    let Some(pid) = pid else { return Ok(()) };
    state.cancelled.store(true, Ordering::SeqCst);
    Command::from(platform::kill_tree_command(pid))
        .output()
        .await
        .map_err(|e| tr_err(&lang, "cancel_fail", &e))?;
    Ok(())
}

/// A file directly in the song folder.
fn file_in(dir: &str, file: &str) -> Option<PathBuf> {
    let path = Path::new(dir).join(Path::new(file).file_name()?);
    path.is_file().then_some(path)
}

/// A media file directly in the song folder; nothing else may be opened.
fn media_in(dir: &str, file: &str) -> Option<PathBuf> {
    const EXTS: &[&str] = &[
        "mp4", "m4v", "mkv", "webm", "avi", "mov", "mpg", "mpeg", "wmv", "flv", "divx", "mp3", "ogg", "m4a", "opus",
        "wav", "flac", "aac", "wma",
    ];
    let name = Path::new(file).file_name()?;
    let ext = Path::new(name).extension()?.to_str()?.to_ascii_lowercase();
    let path = Path::new(dir).join(name);
    (EXTS.contains(&ext.as_str()) && path.is_file()).then_some(path)
}

/// Opens a file of the song in the player the system uses for it.
#[tauri::command]
pub fn open_song_file(dir: String, file: String, lang: String) -> Result<(), String> {
    let path = media_in(&dir, &file)
        .ok_or_else(|| tr(&lang, "read_file").replace("{path}", &file).replace("{err}", "?"))?;
    tauri_plugin_opener::open_path(&path, None::<&str>).map_err(|e| {
        tr(&lang, "read_file").replace("{path}", &path.display().to_string()).replace("{err}", &e.to_string())
    })
}

/// What "Update AI tools" would change, without installing anything.
#[tauri::command]
pub async fn check_ai_updates(app: tauri::AppHandle, lang: String) -> Result<serde_json::Value, String> {
    run(script(&app, &lang, "check_updates.py")?, &lang).await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_media_of_the_song_folder_opens() {
        let dir = std::env::temp_dir().join(format!("uskmaker_media_{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(dir.join("song")).unwrap();
        for f in ["song/a b.AVI", "song/x.exe", "out.avi"] {
            std::fs::write(dir.join(f), "x").unwrap();
        }
        let song = dir.join("song").to_string_lossy().to_string();
        assert_eq!(media_in(&song, "a b.AVI"), Some(dir.join("song").join("a b.AVI")));
        assert_eq!(media_in(&song, "x.exe"), None);
        assert_eq!(media_in(&song, "missing.avi"), None);
        assert_eq!(media_in(&song, "../out.avi"), None);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn files_to_delete_stay_inside_the_song_folder() {
        let dir = std::env::temp_dir().join(format!("uskmaker_delete_{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(dir.join("song")).unwrap();
        std::fs::write(dir.join("out.jpg"), "x").unwrap();
        let cover = dir.join("song").join("a [CO].jpg");
        std::fs::write(&cover, "x").unwrap();
        let song = dir.join("song").to_string_lossy().to_string();
        assert_eq!(file_in(&song, "../out.jpg"), None);
        assert_eq!(file_in(&song, "a [CO].jpg"), Some(cover.clone()));
        #[cfg(windows)]
        {
            trash::delete(&cover).unwrap();
            assert!(!cover.exists());
        }
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn script_errors_reach_the_screen() {
        assert_eq!(result_of(Some(serde_json::json!({"error": "zajęty"})), "", "pl"), Err("zajęty".into()));
        assert!(result_of(None, "a\nlast line\n", "pl").unwrap_err().contains("last line"));
        assert!(result_of(Some(serde_json::json!({"file": "a"})), "", "pl").is_ok());
    }
}
