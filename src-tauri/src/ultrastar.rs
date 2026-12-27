//! UltraStar Deluxe (mod. PL): finding the game, and running it so that it
//! shows only the songs of one folder.
//!
//! `-SongPath` ADDS a folder to the ones the game knows: `songs` next to its
//! program and `SongDirN` of its config.ini. So it is started from a folder of
//! its own (`%LOCALAPPDATA%\USKMaker\ultrastar`): a copy of the program and its
//! libraries, links to the themes, sounds and so on of the installation, and
//! the user's config.ini without the song folders. The installation is only
//! read; scores of the tests stay in this folder.

use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::SystemTime;

use serde_json::json;

use crate::{platform, tr};

const EXE: &str = "ultrastardx.exe";
/// The game writes here, so these are never links into the installation.
const OWN_DIRS: &[&str] = &["songs", "playlists", "screenshots", "recordings", "songs_encoding_backup"];
/// Not needed to run the game (or replaced by our own).
const SKIPPED: &[&str] = &["exe", "db", "db-journal", "log", "txt", "pdf", "pdb", "dbg", "bak", "zip", "7z", "msi", "lnk", "url"];
const MARKER: &str = "uskmaker.json";

fn ext(p: &Path) -> String {
    p.extension().map(|e| e.to_string_lossy().to_lowercase()).unwrap_or_default()
}

fn low_name(p: &Path) -> String {
    p.file_name().map(|e| e.to_string_lossy().to_lowercase()).unwrap_or_default()
}

/// Themes and languages next to the program: this is the game.
fn is_game(exe: &Path) -> bool {
    let Some(dir) = exe.parent() else { return false };
    exe.is_file() && dir.join("themes").is_dir() && dir.join("languages").is_dir()
}

fn stamp(p: &Path) -> Option<(u64, u64)> {
    let m = std::fs::metadata(p).ok()?;
    let t = m.modified().ok()?.duration_since(SystemTime::UNIX_EPOCH).ok()?.as_secs();
    Some((m.len(), t))
}

// ------------------------------------------------------------ places of the game

/// Where the game keeps config.ini, scores and playlists: next to the program
/// when it may write there (portable), otherwise in %APPDATA%.
fn user_dir(exe: &Path, appdata: Option<PathBuf>) -> PathBuf {
    let dir = exe.parent().unwrap_or(Path::new("")).to_path_buf();
    let writable = std::fs::OpenOptions::new().read(true).write(true).open(dir.join("config.ini")).is_ok();
    match appdata.map(|a| a.join("ultrastardx")) {
        Some(a) if !writable && a.join("config.ini").is_file() => a,
        _ => dir,
    }
}

fn appdata() -> Option<PathBuf> {
    std::env::var("APPDATA").ok().filter(|v| !v.is_empty()).map(PathBuf::from)
}

/// (section, key, value) of every line of an INI file.
fn ini_line(line: &str) -> Option<(&str, &str)> {
    line.split_once('=').map(|(k, v)| (k.trim(), v.trim()))
}

fn section(line: &str) -> Option<String> {
    let l = line.trim();
    l.strip_prefix('[')?.strip_suffix(']').map(|s| s.trim().to_lowercase())
}

fn song_dirs_of(config: &str) -> Vec<PathBuf> {
    let mut now = String::new();
    let mut out = Vec::new();
    for line in config.lines() {
        if let Some(s) = section(line) {
            now = s;
        } else if let (true, Some((k, v))) = (now == "directories", ini_line(line)) {
            if k.to_lowercase().starts_with("songdir") && !v.is_empty() {
                out.push(PathBuf::from(v));
            }
        }
    }
    out
}

fn read_text(p: &Path) -> String {
    std::fs::read(p).map(|b| String::from_utf8_lossy(&b).trim_start_matches('\u{feff}').to_string()).unwrap_or_default()
}

/// The user's settings for our copy: without his song folders and without the
/// tabs (by folder every song would get a tab of its own).
fn test_config(config: &str) -> String {
    let mut out: Vec<String> = Vec::new();
    let mut now = String::new();
    let mut tabs = false;
    for line in config.lines() {
        if let Some(s) = section(line) {
            if now == "game" && !tabs {
                out.push("Tabs=Off".into());
                tabs = true;
            }
            now = s;
        } else if let Some((k, _)) = ini_line(line) {
            let k = k.to_lowercase();
            if now == "directories" && k.starts_with("songdir") {
                continue;
            }
            if now == "game" && k == "tabs" {
                out.push("Tabs=Off".into());
                tabs = true;
                continue;
            }
        }
        out.push(line.to_string());
    }
    if !tabs {
        if now != "game" {
            out.push("[Game]".into());
        }
        out.push("Tabs=Off".into());
    }
    out.join("\r\n") + "\r\n"
}

// ------------------------------------------------------------- the folder for tests

#[cfg(windows)]
fn link_dir(target: &Path, link: &Path) -> std::io::Result<()> {
    junction::create(target, link)
}

#[cfg(not(windows))]
fn link_dir(target: &Path, link: &Path) -> std::io::Result<()> {
    std::os::unix::fs::symlink(target, link)
}

#[cfg(windows)]
fn linked_to(p: &Path) -> Option<PathBuf> {
    // the library does not know a link whose folder is gone (game removed)
    let broken = std::fs::symlink_metadata(p).is_ok() && std::fs::metadata(p).is_err();
    junction::get_target(p).ok().or_else(|| broken.then(PathBuf::new))
}

#[cfg(not(windows))]
fn linked_to(p: &Path) -> Option<PathBuf> {
    std::fs::read_link(p).ok()
}

/// Removes the link itself, never what is behind it.
fn unlink_dir(p: &Path) -> std::io::Result<()> {
    if cfg!(windows) {
        std::fs::remove_dir(p)
    } else {
        std::fs::remove_file(p)
    }
}

/// Makes `home` ready to run `exe`. Returns the program to start.
fn prepare(exe: &Path, home: &Path, user: &Path) -> std::io::Result<PathBuf> {
    let game = exe.parent().ok_or_else(|| std::io::Error::other("no folder"))?;
    std::fs::create_dir_all(home)?;
    let marker = home.join(MARKER);
    let old: serde_json::Value = serde_json::from_str(&read_text(&marker)).unwrap_or_default();
    let exe_text = exe.to_string_lossy().to_string();
    let same_game = old["exe"] == exe_text.as_str();

    let mut files: Vec<PathBuf> = Vec::new();
    let mut dirs: Vec<PathBuf> = Vec::new();
    for e in std::fs::read_dir(game)? {
        let p = e?.path();
        let name = low_name(&p);
        if p.is_dir() {
            if !OWN_DIRS.contains(&name.as_str()) && !name.starts_with('.') {
                dirs.push(p);
            }
        } else if p == exe || (!SKIPPED.contains(&ext(&p).as_str()) && name != "config.ini" && name != MARKER) {
            files.push(p);
        }
    }

    // what does not belong to this game any more; own folders stay
    for e in std::fs::read_dir(home)? {
        let p = e?.path();
        let name = low_name(&p);
        if let Some(target) = linked_to(&p) {
            if !dirs.iter().any(|d| *d == target) {
                unlink_dir(&p)?;
            }
        } else if p.is_file() && ["dll", "exe"].contains(&ext(&p).as_str()) && !files.iter().any(|f| low_name(f) == name) {
            std::fs::remove_file(&p)?;
        }
    }

    for d in &dirs {
        let link = home.join(d.file_name().unwrap_or_default());
        if linked_to(&link).is_some() {
            continue;
        }
        if link.is_dir() {
            continue; // made by the game itself (e.g. covers): its own then
        }
        link_dir(d, &link)?;
    }
    let mut copies = serde_json::Map::new();
    for f in &files {
        let name = f.file_name().unwrap_or_default();
        let to = home.join(name);
        let key = name.to_string_lossy().to_string();
        let now = json!(stamp(f));
        if !same_game || old["files"][&key] != now || !to.is_file() {
            std::fs::copy(f, &to)?;
        }
        copies.insert(key, now);
    }

    // settings changed in the tests stay until the user changes his own
    let source = user.join("config.ini");
    let config = home.join("config.ini");
    let config_stamp = json!([source.to_string_lossy(), stamp(&source)]);
    let text = if same_game && old["config"] == config_stamp && config.is_file() { read_text(&config) } else { read_text(&source) };
    std::fs::write(&config, test_config(&text))?;
    std::fs::create_dir_all(home.join("songs"))?;
    std::fs::write(&marker, json!({ "exe": exe_text, "files": copies, "config": config_stamp }).to_string())?;
    Ok(home.join(exe.file_name().unwrap_or_default()))
}

fn is_running(exe: &Path) -> bool {
    if !cfg!(windows) {
        return false;
    }
    let name = exe.file_name().unwrap_or_default().to_string_lossy().to_string();
    let mut cmd = Command::new("tasklist");
    cmd.args(["/FO", "CSV", "/NH", "/FI", &format!("IMAGENAME eq {name}")]);
    platform::hide_console(&mut cmd);
    cmd.output().is_ok_and(|o| String::from_utf8_lossy(&o.stdout).to_lowercase().contains(&name.to_lowercase()))
}

/// Starts the game with the songs of `folder` only. The answer:
/// {"started"}, {"running"} (close it first, songs are read at the start) or
/// {"notReady": reason}: the folder for tests could not be made; with `plain`
/// the installed game is started instead, with all its songs.
#[tauri::command]
pub async fn run_ultrastar(exe: String, folder: String, plain: bool, lang: String) -> Result<serde_json::Value, String> {
    let exe = PathBuf::from(exe);
    if !is_game(&exe) {
        return Err(tr(&lang, "us_not_game").replace("{path}", &exe.to_string_lossy()));
    }
    if !Path::new(&folder).is_dir() {
        return Err(tr(&lang, "us_no_folder").replace("{path}", &folder));
    }
    let failed = |e: std::io::Error| tr(&lang, "us_start").replace("{err}", &e.to_string());
    let work = tokio::task::spawn_blocking(move || {
        if is_running(&exe) {
            return Ok(json!({ "running": true }));
        }
        let start = if plain {
            exe.clone()
        } else {
            let home = platform::data_dir().map(|d| d.join("ultrastar"));
            let made = match home {
                Some(home) => prepare(&exe, &home, &user_dir(&exe, appdata())),
                None => Err(std::io::Error::other("LOCALAPPDATA")),
            };
            match made {
                Ok(p) => p,
                Err(e) => return Ok(json!({ "notReady": e.to_string() })),
            }
        };
        let mut cmd = Command::new(&start);
        // no "\" at the end: with quotes it would hide the closing one
        cmd.arg("-SongPath").arg(folder.trim_end_matches(['\\', '/']));
        cmd.current_dir(start.parent().unwrap_or(Path::new(".")));
        cmd.spawn()?;
        Ok(json!({ "started": true }))
    });
    match work.await {
        Ok(r) => r.map_err(failed),
        Err(e) => Err(failed(std::io::Error::other(e))),
    }
}

/// Folders of the chosen game for "Text encoding".
#[tauri::command]
pub fn ultrastar_places(exe: String) -> serde_json::Value {
    let exe = PathBuf::from(exe);
    if !is_game(&exe) {
        return json!({ "ok": false, "userDir": "", "songDirs": [], "running": false });
    }
    let user = user_dir(&exe, appdata());
    let mut dirs = vec![exe.parent().unwrap_or(Path::new("")).join("songs"), user.join("songs")];
    dirs.extend(song_dirs_of(&read_text(&user.join("config.ini"))));
    let mut out: Vec<String> = Vec::new();
    for d in dirs.into_iter().filter(|d| d.is_dir()) {
        let s = d.to_string_lossy().trim_end_matches(['\\', '/']).to_string();
        if !out.iter().any(|o| o.eq_ignore_ascii_case(&s)) {
            out.push(s);
        }
    }
    json!({ "ok": true, "userDir": user, "songDirs": out, "running": is_running(&exe) })
}

// ------------------------------------------------------------------- finding it

/// Paths of the game written in a shortcut (.lnk), as ANSI or UTF-16 text.
fn paths_in_shortcut(data: &[u8]) -> Vec<PathBuf> {
    let ansi: String = data.iter().map(|&b| if (32..127).contains(&b) { b as char } else { '\n' }).collect();
    let mut texts = vec![ansi];
    for from in 0..2 {
        let units: Vec<u16> = data[from.min(data.len())..].chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect();
        texts.push(String::from_utf16_lossy(&units));
    }
    let mut out = Vec::new();
    for t in texts {
        let low = t.to_ascii_lowercase();
        for (end, _) in low.match_indices(EXE) {
            // back to the last "X:\"
            if let Some(colon) = t[..end].rfind(":\\") {
                if let Some(start) = t[..colon].char_indices().next_back().map(|(i, _)| i) {
                    let p = &t[start..end + EXE.len()];
                    if !p.chars().any(|c| c.is_control()) {
                        out.push(PathBuf::from(p));
                    }
                }
            }
        }
    }
    out
}

/// The program in `dir`, or in folders inside whose name speaks of UltraStar
/// (or of games: "Games\UltraStar Deluxe").
fn look_in(dir: &Path, depth: u32, out: &mut Vec<PathBuf>) {
    let Ok(entries) = std::fs::read_dir(dir) else { return };
    for p in entries.flatten().map(|e| e.path()) {
        let name = low_name(&p);
        if name == EXE {
            out.push(p);
        } else if depth > 0 && p.is_dir() && ["ultrastar", "usdx", "karaoke", "games", "gry"].iter().any(|w| name.contains(w)) {
            look_in(&p, depth - 1, out);
        } else if ext(&p) == "lnk" && name.contains("ultrastar") {
            out.extend(paths_in_shortcut(&std::fs::read(&p).unwrap_or_default()));
        }
    }
}

#[cfg(windows)]
fn from_registry(out: &mut Vec<PathBuf>) {
    use winreg::enums::{HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE, KEY_READ, KEY_WOW64_32KEY, KEY_WOW64_64KEY};
    use winreg::RegKey;
    for root in [HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER] {
        for view in [KEY_WOW64_64KEY, KEY_WOW64_32KEY] {
            let Ok(list) = RegKey::predef(root).open_subkey_with_flags(r"Software\Microsoft\Windows\CurrentVersion\Uninstall", KEY_READ | view) else {
                continue;
            };
            for name in list.enum_keys().flatten().filter(|n| n.to_lowercase().contains("ultrastar")) {
                let Ok(key) = list.open_subkey_with_flags(&name, KEY_READ | view) else { continue };
                for value in ["InstallDir", "InstallLocation"] {
                    if let Ok(dir) = key.get_value::<String, _>(value) {
                        out.push(Path::new(dir.trim_matches('"')).join(EXE));
                    }
                }
                if let Ok(icon) = key.get_value::<String, _>("DisplayIcon") {
                    out.push(PathBuf::from(icon.trim_matches('"')));
                }
            }
        }
    }
}

#[cfg(not(windows))]
fn from_registry(_: &mut Vec<PathBuf>) {}

/// Every UltraStar Deluxe on this computer that can be found quickly.
#[tauri::command]
pub async fn find_ultrastar() -> Vec<String> {
    let work = || {
        let mut found = Vec::new();
        from_registry(&mut found);
        let env = |k: &str| std::env::var(k).ok().filter(|v| !v.is_empty()).map(PathBuf::from);
        for k in ["ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "LOCALAPPDATA", "APPDATA"] {
            if let Some(d) = env(k) {
                look_in(&d, 2, &mut found);
                look_in(&d.join("Programs"), 2, &mut found);
                look_in(&d.join("Microsoft").join("Windows").join("Start Menu").join("Programs"), 2, &mut found);
            }
        }
        if let Some(d) = env("ProgramData") {
            look_in(&d.join("Microsoft").join("Windows").join("Start Menu").join("Programs"), 2, &mut found);
        }
        for home in [env("USERPROFILE"), env("PUBLIC"), env("OneDrive")].into_iter().flatten() {
            for d in ["", "Desktop", "Pulpit", "Documents", "Dokumenty", "Downloads", "Games"] {
                look_in(&home.join(d), 2, &mut found);
            }
        }
        if cfg!(windows) {
            for drive in 'C'..='Z' {
                look_in(Path::new(&format!("{drive}:\\")), 2, &mut found);
            }
        }
        let own = platform::data_dir();
        let mut out: Vec<String> = Vec::new();
        for p in found {
            let s = p.to_string_lossy().to_string();
            // our own copy is not an installation
            if own.as_ref().is_some_and(|o| p.starts_with(o)) || !is_game(&p) || out.iter().any(|o| o.eq_ignore_ascii_case(&s)) {
                continue;
            }
            out.push(s);
        }
        out
    };
    tokio::task::spawn_blocking(work).await.unwrap_or_default()
}

/// Is the program picked by hand the game?
#[tauri::command]
pub fn check_ultrastar(exe: String, lang: String) -> Result<(), String> {
    if is_game(Path::new(&exe)) {
        Ok(())
    } else {
        Err(tr(&lang, "us_not_game").replace("{path}", &exe))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("uskmaker_us_{name}_{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    fn write(p: PathBuf, text: &str) {
        std::fs::create_dir_all(p.parent().unwrap()).unwrap();
        std::fs::write(p, text).unwrap();
    }

    fn game(dir: &Path) -> PathBuf {
        for d in ["themes/Modern.ini", "languages/English.ini", "sounds/a.mp3", "covers/x.jpg", "songs/A/a.txt", "playlists/p.upl"] {
            write(dir.join(d), "x");
        }
        write(dir.join(EXE), "program 1");
        write(dir.join("Uninstall.exe"), "no");
        write(dir.join("SDL2.dll"), "library");
        write(dir.join("Ultrastar.db"), "scores");
        write(dir.join("config.ini"), "[Game]\r\nLanguage=Polish\r\nTabs=On\r\n[Directories]\r\nSongDir1=D:\\Songs\r\nSongDir2= \r\n[Sound]\r\nX=1\r\n");
        dir.join(EXE)
    }

    #[test]
    fn config_for_the_tests() {
        let made = test_config("[Game]\nLanguage=Polish\nTabs=On\n[Directories]\nSongDir1=D:\\Songs\n[Sound]\nX=1\n");
        assert_eq!(made, "[Game]\r\nLanguage=Polish\r\nTabs=Off\r\n[Directories]\r\n[Sound]\r\nX=1\r\n");
        assert_eq!(test_config(""), "[Game]\r\nTabs=Off\r\n");
        assert_eq!(test_config("[Game]\nA=1\n[Sound]\nX=1"), "[Game]\r\nA=1\r\nTabs=Off\r\n[Sound]\r\nX=1\r\n");
        assert_eq!(test_config(&made), made);
    }

    #[test]
    fn song_folders_of_the_config() {
        let dirs = song_dirs_of("[Sound]\nSongDir1=no\n[Directories]\nSongDir1=D:\\Songs\nSongDir2= \nSongDir3=E:\\Inne = b\n");
        assert_eq!(dirs, [PathBuf::from("D:\\Songs"), PathBuf::from("E:\\Inne = b")]);
    }

    #[test]
    fn the_folder_for_tests_leaves_the_game_alone() {
        let base = temp("home");
        let (g, home) = (base.join("game"), base.join("home"));
        let exe = game(&g);
        assert!(is_game(&exe));
        let start = prepare(&exe, &home, &g).unwrap();
        assert_eq!(std::fs::read_to_string(&start).unwrap(), "program 1");
        assert!(home.join("themes/Modern.ini").is_file() && home.join("SDL2.dll").is_file());
        // nothing of the user's songs, scores and playlists
        assert_eq!(std::fs::read_dir(home.join("songs")).unwrap().count(), 0);
        assert!(!home.join("playlists").exists() && !home.join("Ultrastar.db").exists() && !home.join("Uninstall.exe").exists());
        assert!(!read_text(&home.join("config.ini")).contains("SongDir"));

        // settings of the tests stay, an updated game is copied again
        write(home.join("config.ini"), "[Game]\r\nLanguage=English\r\nTabs=On\r\n[Directories]\r\nSongDir1= \r\n");
        write(home.join("Ultrastar.db"), "test scores");
        write(g.join(EXE), "program 22");
        std::fs::remove_dir_all(g.join("covers")).unwrap();
        prepare(&exe, &home, &g).unwrap();
        assert_eq!(std::fs::read_to_string(&start).unwrap(), "program 22");
        assert_eq!(read_text(&home.join("config.ini")), "[Game]\r\nLanguage=English\r\nTabs=Off\r\n[Directories]\r\n");
        assert_eq!(std::fs::read_to_string(home.join("Ultrastar.db")).unwrap(), "test scores");
        assert!(std::fs::symlink_metadata(home.join("covers")).is_err());

        // another game
        let other = game(&base.join("other"));
        write(base.join("other/new.dll"), "x");
        std::fs::remove_file(base.join("other/SDL2.dll")).unwrap();
        prepare(&other, &home, &base.join("other")).unwrap();
        assert_eq!(linked_to(&home.join("themes")).unwrap(), base.join("other/themes"));
        assert!(home.join("new.dll").is_file() && !home.join("SDL2.dll").exists());
        assert!(read_text(&home.join("config.ini")).contains("Polish"));

        // the first one is still complete
        for f in ["themes/Modern.ini", "languages/English.ini", "sounds/a.mp3", "songs/A/a.txt", "playlists/p.upl", "SDL2.dll", "Ultrastar.db"] {
            assert!(g.join(f).is_file(), "{f}");
        }
        assert!(read_text(&g.join("config.ini")).contains("SongDir1=D:\\Songs"));

        // the game used last was uninstalled
        std::fs::remove_dir_all(base.join("other")).unwrap();
        prepare(&exe, &home, &g).unwrap();
        assert!(home.join("themes/Modern.ini").is_file() && home.join("covers").symlink_metadata().is_err());
        std::fs::remove_dir_all(&base).unwrap();
        assert!(!base.exists());
    }

    #[test]
    fn where_the_game_keeps_its_things() {
        let base = temp("user");
        let exe = game(&base.join("game"));
        let roaming = base.join("roaming");
        assert_eq!(user_dir(&exe, Some(roaming.clone())), base.join("game"));
        std::fs::remove_file(base.join("game/config.ini")).unwrap();
        assert_eq!(user_dir(&exe, Some(roaming.clone())), base.join("game"));
        write(roaming.join("ultrastardx/config.ini"), "");
        assert_eq!(user_dir(&exe, Some(roaming.clone())), roaming.join("ultrastardx"));
        std::fs::remove_dir_all(&base).unwrap();
    }

    #[test]
    fn found_in_folders_and_shortcuts() {
        let base = temp("find");
        let exe = game(&base.join("Gry").join("UltraStar Deluxe 2026"));
        game(&base.join("Something else"));
        let mut found = Vec::new();
        look_in(&base, 2, &mut found);
        assert_eq!(found, [exe]);
        std::fs::remove_dir_all(&base).unwrap();

        let path = r"D:\Gry śpiewane\ultrastardx.exe";
        let mut data = b"L\0\0\0junk C:\\Windows\0 D:\\Games\\UltraStarDX.exe\0".to_vec();
        for u in path.encode_utf16() {
            data.extend(u.to_le_bytes());
        }
        data.extend([0, 0]);
        let mut paths = paths_in_shortcut(&data);
        paths.dedup();
        assert!(paths.contains(&PathBuf::from(path)) && paths.contains(&PathBuf::from(r"D:\Games\UltraStarDX.exe")), "{paths:?}");
        assert!(paths_in_shortcut(b"").is_empty());
    }
}
