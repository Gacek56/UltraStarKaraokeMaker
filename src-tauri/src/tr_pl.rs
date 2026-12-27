//! Polish texts of `tr()` in main.rs, in a file of their own so that updates of
//! the original texts merge cleanly. Same keys and {fields}.

pub fn text(key: &str) -> &'static str {
    match key {
        "res_dir" => "Nie udało się znaleźć folderu zasobów programu.",
        "code_missing" => "Brak kodu modułu AI w zasobach programu (zainstaluj USKMaker ponownie).",
        "localappdata" => "Nie udało się znaleźć folderu danych użytkownika (brak LOCALAPPDATA w Windows lub HOME w Linuksie).",
        "env_not_setup" => "Środowisko AI nie jest jeszcze skonfigurowane. Kliknij przycisk poniżej, żeby pobrać potrzebne składniki.",
        "song_audio" => "Nie udało się przetworzyć dźwięku piosenki: {err}",
        "save_backup_failed" => "Nie udało się zrobić kopii zapasowej '{path}': {err}\nNic nie zostało zmienione na dysku.",
        "restore_failed" => "Nie udało się przywrócić kopii ('{path}'): {err}",
        "server_start" => "Błąd uruchamiania modułu AI: {err}",
        "server_stdin" => "Nie udało się połączyć z modułem AI (stdin).",
        "server_send" => "Błąd wysyłania zadania do modułu AI: {err}",
        "backup_failed" => "Ta piosenka ma już gotową paczkę, a nie udało się zrobić kopii zapasowej '{path}': {err}\nNic nie zostało nadpisane. Zamknij plik, jeśli jest otwarty w innym programie, i spróbuj ponownie.",
        "outdir_create" => "Błąd tworzenia folderu wyjściowego '{path}': {err}",
        "write_lyrics" => "Błąd zapisu pliku z tekstem: {err}",
        "write_synced" => "Błąd zapisu zsynchronizowanego tekstu: {err}",
        "need_source" => "Podaj link YouTube albo plik audio z dysku.",
        "job_serialize" => "Błąd przygotowania zadania: {err}",
        "server_died" => "Moduł AI niespodziewanie zakończył pracę. Sprawdź dziennik: '{log}'.",
        "pipeline_fail" => "Nie udało się wygenerować paczki: {err}\n(pełny dziennik: '{log}' oraz 'pipeline_debug.log').",
        "read_json" => "Błąd odczytu pośredniego pliku JSON '{path}': {err}",
        "write_txt_final" => "Błąd zapisu końcowego pliku .txt: {err}",
        "cancel_fail" => "Błąd anulowania procesu: {err}",
        "no_song_json" => "W '{path}' nie ma pliku 'song_data.json'. Wybierz folder paczki utworzonej przez USKMaker (ten sam, który był folderem wyjściowym).",
        "read_file" => "Błąd odczytu '{path}': {err}",
        "json_serialize" => "Błąd przygotowania song_data.json: {err}",
        "overlap_warning" => "Nuta {a} (koniec={aend}) nakłada się na nutę {b} (początek={bstart})",
        "write_file" => "Błąd zapisu '{path}': {err}",
        "write_txt_path" => "Błąd zapisu '{path}': {err}",
        "open_folder" => "Błąd otwierania folderu: {err}",
        "setup_spawn" => "Błąd uruchamiania konfiguracji: {err}",
        "setup_failed" => "Konfiguracja nie powiodła się. Sprawdź dziennik: '{log}'.",
        "read_tags" => "Błąd odczytu tagów pliku: {err}",
        "fetch_assets" => "Błąd pobierania dodatków: {err}",
        "fetch_assets_failed" => "Pobieranie dodatków nie powiodło się (czy środowisko AI jest skonfigurowane?): {err}",
        "deps_missing" => "Środowisko AI jest niekompletne: brakuje bibliotek {mods} (konfiguracja się nie dokończyła). Uruchom ponownie 'Skonfiguruj środowisko AI'.",
        "media" => "Nie udało się przetworzyć pliku piosenki: {err}",
        "delete_file" => "Nie udało się usunąć '{path}': {err}",
        "us_not_game" => "To nie wygląda na UltraStar Deluxe (obok programu nie ma folderów themes i languages): {path}",
        "us_no_song" => "W tym folderze nie ma piosenki UltraStar (.txt): {path}",
        "not_a_song" => "To nie jest piosenka z folderu wyjściowego, niczego nie usunięto: {path}",
        "us_start" => "Nie udało się uruchomić UltraStar Deluxe: {err}",
        "unknown_error" => "nieznany błąd modułu AI",
        _ => "",
    }
}

#[cfg(test)]
mod tests {
    use crate::tr;

    /// Every key of `tr()` has a text in the three languages, with the same {fields}.
    #[test]
    fn every_message_exists_in_the_three_languages() {
        let source = include_str!("main.rs");
        let table = &source[source.find("fn tr(").unwrap()..];
        let table = &table[..table.find("\n}\n").or_else(|| table.find("\n}\r\n")).unwrap()];
        let fields = |s: &str| {
            let mut found: Vec<String> =
                s.split('{').skip(1).filter_map(|p| p.split('}').next()).map(String::from).collect();
            found.sort();
            found
        };
        let mut checked = 0;
        for line in table.lines().filter(|l| l.contains("\" => if en")) {
            let key = line.trim().trim_start_matches('"').split('"').next().unwrap();
            let en = tr("en", key);
            for lang in ["pt", "pl"] {
                let text = tr(lang, key);
                assert!(!text.is_empty() && text != en, "{lang}/{key}");
                assert_eq!(fields(text), fields(en), "{lang}/{key}");
            }
            checked += 1;
        }
        assert!(checked > 30, "{checked}");
    }
}
