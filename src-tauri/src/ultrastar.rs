//! UltraStar Deluxe (mod. PL): finding the game, and testing one song in it.
//!
//! The installed program is started where it is (graphics drivers keep their
//! settings by its path) with `-song <file>`: it sings this song and ends.

use std::path::{Path, PathBuf};
use std::process::Command;

use serde_json::json;

use crate::{package, platform, tr};

const EXE: &str = "ultrastardx.exe";
/// From its help text; the option exists since 2026.12.1.
const SONG_OPTION: &[u8] = b"Sing only the given song file";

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

// ------------------------------------------------------------------ testing a song

fn knows_song_option(exe: &Path) -> bool {
    std::fs::read(exe).is_ok_and(|b| b.windows(SONG_OPTION.len()).any(|w| w == SONG_OPTION))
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

/// Sings the song of the folder `dir` in the game. The answer: {"started"},
/// {"running"} (close it first) or {"old"}: the game does not know `-song`;
/// with `plain` it is then started with its library and this song added.
#[tauri::command]
pub async fn test_song(exe: String, dir: String, plain: bool, lang: String) -> Result<serde_json::Value, String> {
    let exe = PathBuf::from(exe);
    if !is_game(&exe) {
        return Err(tr(&lang, "us_not_game").replace("{path}", &exe.to_string_lossy()));
    }
    let song = package::chart_of(Path::new(&dir)).ok_or_else(|| tr(&lang, "us_no_song").replace("{path}", &dir))?;
    let failed = |e: std::io::Error| tr(&lang, "us_start").replace("{err}", &e.to_string());
    let work = tokio::task::spawn_blocking(move || {
        if is_running(&exe) {
            return Ok(json!({ "running": true }));
        }
        let mut cmd = Command::new(&exe);
        if plain {
            // no "\" at the end: with quotes it would hide the closing one
            cmd.arg("-SongPath").arg(dir.trim_end_matches(['\\', '/']));
        } else if knows_song_option(&exe) {
            cmd.arg("-song").arg(&song);
        } else {
            return Ok(json!({ "old": true }));
        }
        cmd.current_dir(exe.parent().unwrap_or(Path::new(".")));
        cmd.spawn()?;
        Ok(json!({ "started": true }))
    });
    match work.await {
        Ok(r) => r.map_err(failed),
        Err(e) => Err(failed(std::io::Error::other(e))),
    }
}

/// 0.4.0 made a copy of the game with links to the installation; it is not
/// used any more. The links go first, so nothing behind them is touched.
pub fn remove_old_copy(home: &Path) -> std::io::Result<()> {
    if !home.join("uskmaker.json").is_file() {
        return Ok(()); // not made by us, or already gone
    }
    for e in std::fs::read_dir(home)? {
        let p = e?.path();
        let Ok(m) = std::fs::symlink_metadata(&p) else { continue };
        if m.file_type().is_symlink() || is_junction(&m) {
            if cfg!(windows) {
                std::fs::remove_dir(&p)?;
            } else {
                std::fs::remove_file(&p)?;
            }
        }
    }
    let songs = home.join("songs");
    if std::fs::read_dir(&songs).is_ok_and(|mut d| d.next().is_some()) {
        return Ok(()); // the user has put something there
    }
    std::fs::remove_dir_all(home)
}

#[cfg(windows)]
fn is_junction(m: &std::fs::Metadata) -> bool {
    use std::os::windows::fs::MetadataExt;
    m.file_attributes() & 0x400 != 0 // FILE_ATTRIBUTE_REPARSE_POINT
}

#[cfg(not(windows))]
fn is_junction(_: &std::fs::Metadata) -> bool {
    false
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
    fn song_folders_of_the_config() {
        let dirs = song_dirs_of("[Sound]\nSongDir1=no\n[Directories]\nSongDir1=D:\\Songs\nSongDir2= \nSongDir3=E:\\Inne = b\n");
        assert_eq!(dirs, [PathBuf::from("D:\\Songs"), PathBuf::from("E:\\Inne = b")]);
    }

    #[cfg(windows)]
    fn link_dir(target: &Path, link: &Path) {
        // the same kind of link as version 0.4.0 made
        let ok = Command::new("cmd").args(["/C", "mklink", "/J"]).arg(link).arg(target).status().unwrap().success();
        assert!(ok);
    }

    #[cfg(not(windows))]
    fn link_dir(target: &Path, link: &Path) {
        std::os::unix::fs::symlink(target, link).unwrap();
    }

    #[test]
    fn the_old_copy_goes_and_the_game_stays() {
        let base = temp("copy");
        let (g, home) = (base.join("game"), base.join("home"));
        game(&g);
        for d in ["themes", "languages", "sounds", "covers"] {
            std::fs::create_dir_all(&home).unwrap();
            link_dir(&g.join(d), &home.join(d));
        }
        // a link to a folder that is gone
        std::fs::create_dir_all(base.join("gone")).unwrap();
        link_dir(&base.join("gone"), &home.join("webs"));
        std::fs::remove_dir(base.join("gone")).unwrap();
        write(home.join(EXE), "copy");
        write(home.join("Ultrastar.db"), "test scores");
        std::fs::create_dir_all(home.join("songs")).unwrap();
        remove_old_copy(&home).unwrap();
        assert!(home.join(EXE).is_file(), "without the marker it is not ours");
        write(home.join("uskmaker.json"), "{}");
        remove_old_copy(&home).unwrap();
        assert!(!home.exists());
        remove_old_copy(&home).unwrap();
        for f in ["themes/Modern.ini", "languages/English.ini", "sounds/a.mp3", "covers/x.jpg", "songs/A/a.txt", "SDL2.dll", "Ultrastar.db"] {
            assert!(g.join(f).is_file(), "{f}");
        }
        std::fs::remove_dir_all(&base).unwrap();
    }

    #[test]
    fn the_song_option_is_recognised() {
        let base = temp("option");
        write(base.join("old.exe"), "abc check-songs : Fully validate");
        write(base.join("new.exe"), "abc \0\u{1} : Sing only the given song file, then exit\0xyz");
        assert!(knows_song_option(&base.join("new.exe")) && !knows_song_option(&base.join("old.exe")));
        assert!(!knows_song_option(&base.join("none.exe")));
        std::fs::remove_dir_all(&base).unwrap();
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
