# -*- coding: utf-8 -*-
"""
i18n.py - mensagens do LOG da pipeline no idioma da interface.

FORK (mod. PL): the languages are now Polish ("pl", default) and English;
Polish took the place of Portuguese. The notes below predate that change.

POR QUE ISTO EXISTE (29/09/2026): a interface do app é bilíngue (PT-BR/EN,
o usuário escolhe - ver src/i18n.tsx e o tr() do src-tauri/src/main.rs), mas o
log que o app transmite no painel era todo em português fixo ("Etapa 3/6 -
Detectando BPM", "AVISO ..."). Quem escolheu inglês via a tela em inglês e o
log - justamente onde aparecem os avisos que pedem ação - em português.

COMO FUNCIONA
  - Um idioma CORRENTE por processo (set_ui_lang). O sidecar persistente
    (server.py) define o idioma a CADA job (chave "ui_lang"), porque o usuário
    pode trocar o idioma da interface entre uma música e outra da fila sem o
    servidor reiniciar. O modo avulso (python main.py) usa --ui-lang.
  - Default "pt": sem ninguém pedir nada, o log sai IGUAL ao de antes, byte a
    byte. Isso cobre quem usa pela CLI e - importante - o app já instalado com
    um executável mais antigo, que não manda "ui_lang" no job (os .py do
    sidecar são arquivos soltos e podem ser atualizados sem recompilar o app;
    ver a nota em server.py/_mp4_export_fallback).
  - t(chave, **campos) devolve o texto já formatado. Idioma desconhecido cai
    no pt; chave que falta no idioma cai no pt, e chave que não existe devolve
    a própria chave. Uma mensagem de log NUNCA pode derrubar a pipeline.

REGRAS DA TABELA (conferidas por tests/test_i18n_logic.py)
  - Toda chave tem "pt" e "en", com o MESMO conjunto de {campos}.
  - Marcação do rich ([green]OK[/green], [yellow]AVISO[/yellow]...) idêntica
    nos dois idiomas - só a palavra muda, a cor e a estrutura não.
  - O texto "pt" é exatamente o que a pipeline imprimia antes desta mudança.
  - "Etapa N/6" / "Step N/6": a interface lê esse padrão para acender o
    passo corrente (regex no src/App.tsx, que aceita as duas palavras). Mudar
    o formato dessas linhas exige mudar a regex junto.

O QUE FICA DE FORA DE PROPÓSITO
  - debug_log(...) do main.py: o pipeline_debug.log é para quem mantém o
    projeto (lê português) - traduzir só atrapalharia comparar logs antigos.
  - Saída de terceiros (yt-dlp, Demucs, WhisperX, ffmpeg): não é nossa. Em
    especial, o Rust procura "Extracting URL:" do yt-dlp no log (read_source_url).
  - Saídas em JSON lidas por outro componente (fetch_assets.py, read_tags.py,
    read_video_info.py, update_ytdlp.py) e os blocos __main__ de teste manual
    de cada módulo.
  - pipeline/video_export.py tem a sua própria tabela (_MSG, via
    USKMAKER_LANG), anterior a esta e com outra regra de default (locale da
    máquina) - porque o caminho avulso dele roda no terminal, fora do app.
"""
from __future__ import annotations

SUPPORTED_LANGS = ("pl", "en")
DEFAULT_LANG = "pl"

_current_lang = DEFAULT_LANG


def normalize_lang(lang: str | None) -> str:
    """'pl', 'pl-PL', 'EN', 'en_US'... -> 'pl' or 'en'. Anything else -> 'pl'."""
    code = (lang or "").strip().lower()
    for supported in SUPPORTED_LANGS:
        if code.startswith(supported):
            return supported
    return DEFAULT_LANG


def set_ui_lang(lang: str | None) -> str:
    """Define o idioma do log para o processo inteiro. Devolve o valor efetivo."""
    global _current_lang
    _current_lang = normalize_lang(lang)
    return _current_lang


def get_ui_lang() -> str:
    return _current_lang


def t(key: str, **kw) -> str:
    """
    Texto de `key` no idioma corrente, já formatado com `kw`.

    Tolerante de propósito: é chamado no meio da pipeline, muitas vezes dentro
    de um `except` que já está tratando outro erro - se a mensagem estourasse
    ali, o usuário perderia a geração por causa de um texto de log.
    """
    entry = MESSAGES.get(key)
    if entry is None:
        return key
    template = entry.get(_current_lang) or entry.get(DEFAULT_LANG) or key
    try:
        return template.format(**kw)
    except (KeyError, IndexError, ValueError):
        # campo faltando/formato inválido no idioma corrente: tenta o pt, e
        # em último caso mostra o molde cru (feio, mas não derruba nada)
        try:
            return entry.get(DEFAULT_LANG, template).format(**kw)
        except (KeyError, IndexError, ValueError):
            return template


# ---------------------------------------------------------------------------
# Tabela de mensagens. Prefixo = módulo que imprime ("main." = main.py etc.).
# ---------------------------------------------------------------------------
MESSAGES: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------ main.py
    "main.gpu_too_old": {
        "pl": "[UWAGA] Wykryto kartę graficzną (zgodność sm_{cap}), ale zainstalowany torch obsługuje dopiero sm_{min_arch} i nowsze (dostępne: {archs}) - przełączam na procesor (wolniej, ale działa).",
        "en": ("[WARNING] GPU detected (capability sm_{cap}) but the installed torch only "
               "supports sm_{min_arch} and newer (available kernels: {archs}) - "
               "falling back to CPU (slower, but it works)."),
    },
    "main.duet_no_tags": {
        "pl": "[yellow]UWAGA[/yellow] Tryb duetu jest włączony, ale tekst nie ma znaczników [bold]P1:[/bold]/[bold]P2:[/bold]. Oznacz początek każdej partii (np. \"P1: ...\", \"P2: ...\", \"P1&P2: ...\"). Bez znaczników paczka będzie dla jednej osoby.",
        "en": ("[yellow]WARNING[/yellow] Duet mode is on, but the lyrics have no "
               "[bold]P1:[/bold]/[bold]P2:[/bold] tags. Mark where each part starts (e.g. "
               "\"P1: ...\", \"P2: ...\", \"P1&P2: ...\"). Without tags, the package comes "
               "out with a single singer."),
    },
    "main.tags_no_duet": {
        "pl": "[yellow]UWAGA[/yellow] Tekst ma znaczniki P1:/P2:, ale opcja duetu jest odznaczona. Znaczniki zostaną usunięte, a paczka będzie dla jednej osoby. Zaznacz \"Duet\", żeby wygenerować oba głosy.",
        "en": ("[yellow]WARNING[/yellow] The lyrics have P1:/P2: tags, but the duet box is "
               "unchecked. The tags will be removed and the package comes out as a solo. "
               "Check \"Duet\" to generate both voices."),
    },
    "main.no_cuda": {
        "pl": "[yellow]UWAGA[/yellow] Karta NVIDIA/CUDA jest niedostępna — praca na procesorze (działa, ale dużo wolniej).",
        "en": ("[yellow]WARNING[/yellow] NVIDIA/CUDA GPU not available — processing will "
               "run on the CPU (it works, but it is much slower)."),
    },
    # As 6 réguas de etapa: a interface acende o passo lendo "Etapa N/" ou
    # "Step N/" (src/App.tsx). Manter "<palavra> N/6" no começo.
    "main.step1": {
        "pl": "[bold cyan]Krok 1/6 — Pobieranie dźwięku",
        "en": "[bold cyan]Step 1/6 — Getting the source audio",
    },
    "main.step2": {
        "pl": "[bold cyan]Krok 2/6 — Oddzielanie wokalu od podkładu (Demucs)",
        "en": "[bold cyan]Step 2/6 — Separating vocals/instrumental (Demucs)",
    },
    "main.step3": {
        "pl": "[bold cyan]Krok 3/6 — Wykrywanie BPM",
        "en": "[bold cyan]Step 3/6 — Detecting BPM",
    },
    "main.step4": {
        "pl": "[bold cyan]Krok 4/6 — Dopasowywanie tekstu do nagrania",
        "en": "[bold cyan]Step 4/6 — Aligning lyrics to audio",
    },
    "main.step5": {
        "pl": "[bold cyan]Krok 5/6 — Pobieranie metadanych (okładka, rok, gatunek)",
        "en": "[bold cyan]Step 5/6 — Fetching metadata (cover, year, genre)",
    },
    "main.step6": {
        "pl": "[bold cyan]Krok 6/6 — Wykrywanie wysokości dźwięków i tworzenie pliku .txt",
        "en": "[bold cyan]Step 6/6 — Extracting pitch and building the .txt",
    },
    "main.audio_at": {
        "pl": "[green]OK[/green] Dźwięk: {path}",
        "en": "[green]OK[/green] Audio at: {path}",
    },
    "main.video_downloaded": {
        "pl": "[green]OK[/green] Pobrano wideo: {path}",
        "en": "[green]OK[/green] Video downloaded: {path}",
    },
    "main.video_local": {
        "pl": "[green]OK[/green] Plik jest filmem: będzie tłem #VIDEO w paczce ({path})",
        "en": "[green]OK[/green] The file is a video: it becomes the package #VIDEO ({path})",
    },
    "main.bgvideo_downloading": {
        "pl": "[cyan]—[/cyan] Pobieram teledysk na tło ({query})...",
        "en": "[cyan]—[/cyan] Downloading background music video ({query})...",
    },
    "main.bgvideo_ok": {
        "pl": "[green]OK[/green] Teledysk na tło: {path}",
        "en": "[green]OK[/green] Background music video: {path}",
    },
    "main.bgvideo_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się pobrać teledysku na tło - w paczce będzie tylko okładka.",
        "en": ("[yellow]WARNING[/yellow] Could not download a background music video - the "
               "package will use only the cover image."),
    },
    "main.vocal_ok": {
        "pl": "[green]OK[/green] Wokal: {path}",
        "en": "[green]OK[/green] Vocals: {path}",
    },
    "main.instrumental_ok": {
        "pl": "[green]OK[/green] Podkład: {path}",
        "en": "[green]OK[/green] Instrumental: {path}",
    },
    "main.separation_skipped": {
        "pl": "[yellow]—[/yellow] Pominięto oddzielanie: plik zawiera już sam wokal. Podkład będzie ciszą; BPM i tonacja są mierzone z wokalu.",
        "en": ("[yellow]—[/yellow] Separation skipped: the input is already isolated vocals. "
               "The instrumental is silence; BPM and key are measured on the vocals."),
    },
    "main.vocals_only_ignored": {
        "pl": "[yellow]UWAGA[/yellow] Plik zawiera już sam wokal: opcje samego podkładu, chórków i osobnych ścieżek są ignorowane (nie ma podkładu).",
        "en": ("[yellow]WARNING[/yellow] Input is already isolated vocals: backtrack, harmonies "
               "and separate tracks ignored (there is no instrumental to use)."),
    },
    "main.bpm_ok": {
        "pl": "[green]OK[/green] BPM: {bpm:.2f} (ta wartość trafia bez zmian do #BPM w pliku .txt)",
        "en": "[green]OK[/green] BPM: {bpm:.2f} (this RAW value goes straight into #BPM in the .txt)",
    },
    "main.bpm_auto_warn": {
        "pl": "[yellow]UWAGA[/yellow] BPM wykryto automatycznie - sprawdź, zanim w pełni zaufasz.",
        "en": "[yellow]WARNING[/yellow] BPM detected automatically - check it before trusting it 100%.",
    },
    "main.whisper_model": {
        "pl": "[cyan]Model rozpoznawania:[/cyan] {model}",
        "en": "[cyan]Recognition model:[/cyan] {model}",
    },
    "main.whisper_on_cpu": {
        "pl": "[cyan]Transkrypcja (Whisper) na procesorze; oddzielanie i dopasowanie na karcie graficznej.[/cyan]",
        "en": "[cyan]Transcription (Whisper) on the CPU; separation and alignment on the GPU.[/cyan]",
    },
    "main.rescue4b_skip_duet": {
        "pl": "[dim]Oszacowane: {pct:.0f}%, ale w duecie pomijam próbę z wydzielonym głosem głównym (zgubiłaby drugą osobę).[/dim]",
        "en": ("[dim]{pct:.0f}% interpolated, but in duet mode the isolated-lead-vocal rescue "
               "is skipped (it would discard the 2nd singer).[/dim]"),
    },
    "main.rescue4b_try": {
        "pl": "[yellow]—[/yellow] Oszacowane słowa: {pct:.0f}% - próbuję ratować wynik, oddzielając głos główny od chórków...",
        "en": ("[yellow]—[/yellow] {pct:.0f}% of the words interpolated - trying a rescue with "
               "the lead vocal isolated from the choir/backing vocals..."),
    },
    "main.rescue4b_ok": {
        "pl": "[green]OK[/green] Poprawiono: oszacowane słowa {before} -> {after} (z wydzielonym głosem głównym).",
        "en": ("[green]OK[/green] Rescue improved it: {before} -> {after} interpolated words "
               "(using the isolated lead vocal)."),
    },
    "main.rescue4b_no": {
        "pl": "[dim]Bez poprawy (oszacowane {before} -> {after}) - zostaje dopasowanie na pełnym wokalu.[/dim]",
        "en": ("[dim]Rescue did not improve it ({before} -> {after} interpolated) - keeping "
               "the alignment on the combined stem.[/dim]"),
    },
    "main.rescue4b_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się wydzielić głosu głównego ({err}) - zostaje dopasowanie na pełnym wokalu z Demucs.",
        "en": ("[yellow]WARNING[/yellow] Could not isolate the lead vocal ({err}) - keeping "
               "the alignment on Demucs's combined stem."),
    },
    "main.rescue4d_try": {
        "pl": "[yellow]—[/yellow] Nadal oszacowane: {pct:.0f}% - próbuję z czulszym wykrywaniem głosu...",
        "en": ("[yellow]—[/yellow] Still {pct:.0f}% interpolated - trying a rescue with more "
               "sensitive voice detection..."),
    },
    "main.rescue4d_ok": {
        "pl": "[green]OK[/green] Poprawiono: oszacowane słowa {before} -> {after} (czulsze wykrywanie głosu).",
        "en": ("[green]OK[/green] Rescue improved it: {before} -> {after} interpolated words "
               "(more sensitive voice detection)."),
    },
    "main.rescue4d_no": {
        "pl": "[dim]Bez poprawy (oszacowane {before} -> {after}) - zostaje poprzednie dopasowanie.[/dim]",
        "en": ("[dim]Rescue did not improve it ({before} -> {after} interpolated) - keeping "
               "the previous alignment.[/dim]"),
    },
    "main.rescue4d_fail": {
        "pl": "[yellow]UWAGA[/yellow] Próba z czulszym wykrywaniem głosu nie powiodła się ({err}) - zostaje obecne dopasowanie.",
        "en": ("[yellow]WARNING[/yellow] Could not try the sensitive-VAD rescue ({err}) - "
               "keeping the alignment we already have."),
    },
    "main.rescue4c_try": {
        "pl": "[yellow]—[/yellow] Oszacowane słowa: {pct:.0f}% - dopasowanie się załamało. Oddzielam wokal jeszcze raz (za każdym razem wychodzi inaczej) i dopasowuję ponownie...",
        "en": ("[yellow]—[/yellow] {pct:.0f}% of the words interpolated: the alignment "
               "collapsed. Separating the vocals again (the separation varies on every "
               "attempt) and realigning..."),
    },
    "main.rescue4c_ok": {
        "pl": "[green]OK[/green] Drugie oddzielanie pomogło: oszacowane słowa {before} -> {after}.",
        "en": "[green]OK[/green] The 2nd separation saved it: {before} -> {after} interpolated words.",
    },
    "main.rescue4c_no": {
        "pl": "[dim]Drugie oddzielanie nie pomogło (oszacowane {before} -> {after}) - zostaje pierwsze.[/dim]",
        "en": ("[dim]The 2nd separation did not improve it ({before} -> {after} interpolated) - "
               "keeping the first one.[/dim]"),
    },
    "main.rescue4c_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się ponownie oddzielić wokalu ({err}) - zostaje obecne dopasowanie.",
        "en": ("[yellow]WARNING[/yellow] Could not separate the vocals again ({err}) - "
               "keeping the alignment we already have."),
    },
    "main.aligner_ctc": {
        "pl": "[cyan]Dopasowuję cały tekst naraz do nagrania (CTC)...[/cyan]",
        "en": "[cyan]Aligning the whole lyrics at once against the audio (CTC)...[/cyan]",
    },
    "main.ctc_unsupported": {
        "pl": "[dim]Tekst używa alfabetu nieznanego metodzie CTC - używam dopasowania z Whispera.[/dim]",
        "en": ("[dim]The lyrics use an alphabet the CTC aligner does not know - using the "
               "Whisper alignment.[/dim]"),
    },
    "main.ctc_failed": {
        "pl": "[yellow]UWAGA[/yellow] Dopasowanie CTC nie powiodło się ({err}) - używam dopasowania z Whispera.",
        "en": ("[yellow]WARNING[/yellow] The CTC alignment failed ({err}) - using the "
               "Whisper alignment."),
    },
    "main.ctc_rescue4b_try": {
        "pl": "[yellow]—[/yellow] Słowa w wersach o niskiej pewności: {pct:.0f}% - próbuję ratować wynik, oddzielając głos główny od chórków...",
        "en": ("[yellow]—[/yellow] {pct:.0f}% of the words in low-confidence lines - "
               "trying a rescue with the lead vocal isolated from the choir/backing vocals..."),
    },
    "main.ctc_fallback": {
        "pl": "[yellow]—[/yellow] Słowa w wersach o niskiej pewności: {pct:.0f}% - w takim przypadku Whisper zwykle dopasowuje lepiej, więc go używam.",
        "en": ("[yellow]—[/yellow] {pct:.0f}% of the words in low-confidence lines - "
               "the Whisper alignment is usually better in that case; using it."),
    },
    "main.verify_try": {
        "pl": "[cyan]Tryb weryfikacji:[/cyan] sprawdzam dopasowanie wers po wersie Whisperem (poprawia tylko oznaczanie podejrzanych wersów)...",
        "en": ("[cyan]Verification mode:[/cyan] checking the alignment line by line with "
               "Whisper (only improves the suspicious-line marks)..."),
    },
    "main.ctc_rescue_ok": {
        "pl": "[green]OK[/green] Poprawiono: słowa w wersach o niskiej pewności {before:.0f}% -> {after:.0f}%.",
        "en": ("[green]OK[/green] Rescue improved it: {before:.0f}% -> {after:.0f}% of the words "
               "in low-confidence lines."),
    },
    "main.ctc_rescue_no": {
        "pl": "[dim]Bez poprawy (wersy o niskiej pewności {before:.0f}% -> {after:.0f}%) - zostaje poprzednie dopasowanie.[/dim]",
        "en": ("[dim]Rescue did not improve it ({before:.0f}% -> {after:.0f}% in low-confidence "
               "lines) - keeping the previous alignment.[/dim]"),
    },
    "main.ctc_breakdown": {
        "pl": "    [dim]zmierzone: {ctc} / w wersach o niskiej pewności: {low} / bez liter do dopasowania (oszacowane): {interp}[/dim]",
        "en": ("    [dim]{ctc} measured / {low} in low-confidence lines / {interp} with no "
               "alignable letters (estimated)[/dim]"),
    },
    "main.ctc_low_warn": {
        "pl": "[yellow]UWAGA[/yellow] {pct:.1f}% słów jest w wersach o niskiej pewności - warto sprawdzić w korekcie wersy zaznaczone na czerwono.",
        "en": ("[yellow]WARNING[/yellow] {pct:.1f}% of the words are in low-confidence lines - "
               "worth checking the lines marked in red in the review."),
    },
    "main.words_done": {
        "pl": "[green]OK[/green] Przetworzone słowa: {n}.",
        "en": "[green]OK[/green] {n} words processed.",
    },
    "main.words_breakdown": {
        "pl": "    [dim]dokładne: {anchor} / podobne: {fuzzy} / dopasowane w 2. przejściu: {realign} / początek wersu (.lrc): {lrc} / oszacowane: {interp}[/dim]",
        "en": ("    [dim]{anchor} exact anchor / {fuzzy} fuzzy / {realign} realigned in the 2nd "
               "pass / {lrc} line start (.lrc) / {interp} interpolated (estimated)[/dim]"),
    },
    "main.interp_warn": {
        "pl": "[yellow]UWAGA[/yellow] {pct:.1f}% słów jest oszacowanych (nie dało się ich zmierzyć w nagraniu, nawet w 2. przejściu) - najdłuższe ciągi: {runs}.",
        "en": ("[yellow]WARNING[/yellow] {pct:.1f}% of the words ended up interpolated (they "
               "could not be measured in the audio, not even in the 2nd pass) - longest "
               "consecutive runs: {runs}."),
    },
    "main.align_failed": {
        "pl": "[bold red]UWAGA[/bold red] WIĘKSZOŚĆ słów ({pct:.0f}%) jest oszacowana - nie udało się rozpoznać śpiewu w tej piosence. Paczka pewnie będzie niezsynchronizowana.",
        "en": ("[bold red]ATTENTION[/bold red] MOST of the words ({pct:.0f}%) are estimates "
               "- the alignment could not recognize the singing in this song. The package "
               "will probably be out of sync."),
    },
    "main.align_failed_hint": {
        "pl": "    [yellow]WARTO WYGENEROWAĆ TĘ PIOSENKĘ PONOWNIE: oddzielanie wokalu za każdym razem wychodzi inaczej, a złe psuje całe dopasowanie. Druga próba zwykle się udaje. Jeśli problem się powtórzy, sprawdź, czy tekst pasuje do TEGO nagrania (przeszkadzają wersje koncertowe, remiksy i refren wpisany tylko raz).[/yellow]",
        "en": ("    [yellow]IT IS WORTH GENERATING THIS SONG AGAIN: Demucs's voice separation "
               "varies on every attempt (same input, different output - verified by hash), "
               "and a bad separation brings the whole alignment down. The 2nd attempt usually "
               "works. If it happens again, check that the lyrics match THIS recording (live "
               "versions, remixes and a chorus written only once get in the way).[/yellow]"),
    },
    "main.recall_lrc_ok": {
        "pl": "[green]OK[/green] Whisper rozpoznał niewiele ({recall:.0f}% słów), ale zsynchronizowany tekst został przyjęty i utrzymał dopasowanie (początki wersów: {lrc}, oszacowane: {pct:.1f}%).",
        "en": ("[green]OK[/green] Whisper recognized little ({recall:.0f}% of the words), but "
               "the synced lyrics were accepted and held the alignment ({lrc} line starts, "
               "{pct:.1f}% estimated)."),
    },
    "main.recall_low": {
        "pl": "[bold red]UWAGA[/bold red] Rozpoznano mało tekstu ({recall:.0f}% słów) - Whisper mógł usłyszeć coś innego i zaczepić słowa w złym miejscu. Paczka może być niezsynchronizowana.",
        "en": ("[bold red]ATTENTION[/bold red] Lyrics recognition was low ({recall:.0f}% of "
               "the words) - Whisper may have heard something else and anchored in the wrong "
               "place. The package may be out of sync."),
    },
    "main.recall_low_hint": {
        "pl": "    [yellow]Sprawdź synchronizację i jeśli jest zła, WYGENERUJ PONOWNIE (oddzielanie wokalu za każdym razem wychodzi inaczej). Sprawdź też, czy tekst pasuje do TEGO nagrania.[/yellow]",
        "en": ("    [yellow]Worth checking the sync and, if it is bad, GENERATING AGAIN (the "
               "voice separation varies on every attempt). Also check that the lyrics match "
               "THIS recording.[/yellow]"),
    },
    "main.lang_mismatch": {
        "pl": "[yellow]UWAGA[/yellow] Wybrany język to \"{chosen}\", ale wokal brzmi jak \"{detected}\" (pewność {pct:.0f}%). Automatyczna transkrypcja zostaje przy \"{chosen}\"; jeśli język jest zły, zmień go i wygeneruj ponownie.",
        "en": ("[yellow]WARNING[/yellow] The chosen language is \"{chosen}\", but the vocals "
               "sound like \"{detected}\" ({pct:.0f}% confidence). Auto-transcription keeps "
               "\"{chosen}\"; if the language is wrong, change it and generate again."),
    },
    "main.lyrics_short": {
        "pl": "[yellow]UWAGA[/yellow] Podany tekst kończy się w {last:.1f} s, a nagranie trwa {duration:.1f} s ({uncovered:.1f} s bez słów na końcu). Zwykle oznacza to, że powtarzany refren lub fragment wpisano tylko raz (np. \"(2x)\"/\"(4x)\" zamiast pełnego tekstu). Jeśli tak jest, wpisz go tyle razy, ile jest śpiewany.",
        "en": ("[yellow]WARNING[/yellow] The lyrics provided end at {last:.1f}s, but the audio "
               "is {duration:.1f}s long ({uncovered:.1f}s with no words at the end). This "
               "usually happens when a repeated chorus/section was written only once in the "
               "lyrics (e.g. lyrics sites that use \"(2x)\"/\"(4x)\" instead of writing the "
               "text out). If so, rewrite the lyrics repeating the section as many times as "
               "it is sung."),
    },
    "main.meta_ok": {
        "pl": "[green]OK[/green] Metadane (źródło: {source}):",
        "en": "[green]OK[/green] Metadata (source: {source}):",
    },
    "main.meta_detail": {
        "pl": "    [dim]rok={year} / gatunek={genre} / okładka={cover} / tło={bg}[/dim]",
        "en": "    [dim]year={year} / genre={genre} / cover={cover} / background={bg}[/dim]",
    },
    # Palavras soltas do resumo de metadados acima e da fonte ("arquivo" e
    # "nenhuma" são VALORES internos do metadata.source - traduzimos só na
    # hora de mostrar, sem mexer no dado).
    "main.word_yes": {"pl": "tak", "en": "yes"},
    "main.word_no": {"pl": "nie", "en": "no"},
    "main.word_cover": {"pl": "okładka", "en": "cover"},
    "main.meta_source_file": {"pl": "plik", "en": "file"},
    "main.meta_source_none": {"pl": "brak", "en": "none"},
    "main.video_included": {
        "pl": "[green]OK[/green] Wideo dołączone do paczki: {path}",
        "en": "[green]OK[/green] Video included in the package: {path}",
    },
    "main.stems_converting": {
        "pl": "[cyan]Konwertuję osobne ścieżki (wokal/podkład)...[/cyan]",
        "en": "[cyan]Converting separate tracks (vocals/instrumental)...[/cyan]",
    },
    "main.stems_ok": {
        "pl": "[green]OK[/green] Osobne ścieżki w paczce: {vocals} / {instrumental}",
        "en": "[green]OK[/green] Separate tracks in the package: {vocals} / {instrumental}",
    },
    "main.stems_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się dołączyć osobnych ścieżek: {err}",
        "en": "[yellow]WARNING[/yellow] Could not include the separate tracks: {err}",
    },
    "main.romanized": {
        "pl": "[green]OK[/green] Tekst zapisany alfabetem łacińskim",
        "en": "[green]OK[/green] Lyrics romanized (romaji)",
    },
    "main.romanize_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się zapisać tekstu alfabetem łacińskim (czy pykakasi jest zainstalowane? uruchom ponownie konfigurację środowiska): {err}",
        "en": ("[yellow]WARNING[/yellow] Could not romanize (is pykakasi installed? run the "
               "environment setup again): {err}"),
    },
    "main.txt_ok": {
        "pl": "[green]OK[/green] Utworzono plik UltraStar (Python): {path}",
        "en": "[green]OK[/green] UltraStar file generated (Python): {path}",
    },
    "main.json_ok": {
        "pl": "[green]OK[/green] Zapisano pośredni plik JSON: {path}",
        "en": "[green]OK[/green] Intermediate JSON exported: {path}",
    },
    "main.harmonies_try": {
        "pl": "[cyan]Odzyskuję chórki/harmonie...[/cyan]",
        "en": "[cyan]Recovering backing vocals/harmonies...[/cyan]",
    },
    "main.harmonies_ok": {
        "pl": "[green]OK[/green] Chórki dodane do podkładu.",
        "en": "[green]OK[/green] Backing vocals mixed into the instrumental.",
    },
    "main.harmonies_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się odzyskać chórków: {err}. W paczce będzie zwykły podkład.",
        "en": ("[yellow]WARNING[/yellow] Could not recover the backing vocals: {err}. The "
               "package comes out with the normal instrumental."),
    },
    # {instr} e {tone} são os marcadores opcionais abaixo (ou "").
    "main.audio_converted": {
        "pl": "[green]OK[/green] Dźwięk {instr}{tone}przekonwertowany do .ogg: {path}",
        "en": "[green]OK[/green] Audio {instr}{tone}converted to .ogg: {path}",
    },
    "main.audio_tag_instrumental": {
        "pl": "(PODKŁAD) ",
        "en": "(INSTRUMENTAL) ",
    },
    "main.audio_tag_tone": {
        "pl": "(TONACJA {n:+d}) ",
        "en": "(KEY {n:+d}) ",
    },
    "main.yarg_try": {
        "pl": "[cyan]Eksportuję paczkę do YARG...[/cyan]",
        "en": "[cyan]Exporting the package for YARG...[/cyan]",
    },
    "main.yarg_ok": {
        "pl": "[green]OK[/green] Folder YARG gotowy: {path}",
        "en": "[green]OK[/green] YARG folder ready: {path}",
    },
    "main.yarg_fail": {
        "pl": "[yellow]UWAGA[/yellow] Eksport do YARG nie powiódł się: {err}. Paczka UltraStar jest w porządku.",
        "en": "[yellow]WARNING[/yellow] Could not export for YARG: {err}. The UltraStar package is OK.",
    },
    "main.mp4_no_libass": {
        "pl": "[yellow]UWAGA[/yellow] Znaleziony ffmpeg nie obsługuje napisów (libass), więc nie można umieścić tekstu na filmie. Paczka UltraStar jest w porządku. Uruchom ponownie konfigurację środowiska, żeby pobrać pełny ffmpeg.",
        "en": ("[yellow]WARNING[/yellow] The ffmpeg found has no subtitle support (libass), "
               "so the lyrics cannot be burned into the video. The UltraStar package is OK. "
               "Run the environment setup again to download the full ffmpeg."),
    },
    "main.mp4_rendering": {
        "pl": "[cyan]Tworzę wideo karaoke (.mp4)...[/cyan]",
        "en": "[cyan]Rendering the karaoke video (.mp4)...[/cyan]",
    },
    "main.mp4_ok": {
        "pl": "[green]OK[/green] Wideo karaoke gotowe: {path}",
        "en": "[green]OK[/green] Karaoke video ready: {path}",
    },
    "main.mp4_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się utworzyć wideo karaoke: {err}. Paczka UltraStar jest w porządku.",
        "en": ("[yellow]WARNING[/yellow] Could not render the karaoke video: {err}. The "
               "UltraStar package is OK."),
    },
    "main.clean_ok": {
        "pl": "[green]OK[/green] Usunięto pliki pośrednie: {path}",
        "en": "[green]OK[/green] Intermediate files removed: {path}",
    },
    "main.clean_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się usunąć folderu z plikami pośrednimi ({path}): {err}. Gotowa paczka jest w porządku; folder można usunąć ręcznie.",
        "en": ("[yellow]WARNING[/yellow] Could not remove the intermediate files folder "
               "({path}): {err}. The final package is OK; the folder can be deleted by hand."),
    },
    "main.done": {
        "pl": "[bold green]Przetwarzanie zakończone",
        "en": "[bold green]Pipeline finished",
    },
    "main.out_ready": {
        "pl": "Folder gotowy: [bold]{path}[/bold]",
        "en": "Folder ready at: [bold]{path}[/bold]",
    },
    "main.reminder": {
        "pl": "[yellow]Przypomnienie:[/yellow] zanim uznasz plik .txt za gotowy, przejrzyj go i sprawdź w UltraStar Deluxe.",
        "en": ("[yellow]Reminder:[/yellow] check the .txt by hand against the official spec and "
               "test it by loading it in UltraStar Deluxe before considering it final."),
    },

    # --------------------------------------------------------- download.py
    # Estas viram a mensagem de ERRO que a interface mostra quando o download
    # falha (a exceção sobe até o _job_status.json) - não só log.
    "download.what_audio": {"pl": "dźwięku", "en": "the audio"},
    "download.what_video": {"pl": "wideo", "en": "the video"},
    "download.what_bgvideo": {"pl": "teledysku na tło", "en": "the background music video"},
    "download.cause_age": {
        "pl": "Film ma ograniczenie wiekowe i wymaga zalogowania do YouTube. Wybierz swoją przeglądarkę w polu \"Ciasteczka YouTube\" (w opcjach) i wygeneruj ponownie.",
        "en": ("The video is age-restricted and requires a YouTube login. Pick your browser "
               "under \"YouTube cookies\" (in the options) and generate again."),
    },
    "download.cause_private": {
        "pl": "Film jest prywatny.",
        "en": "The video is private.",
    },
    "download.cause_unavailable": {
        "pl": "Film jest niedostępny (usunięty albo zablokowany w Twoim regionie).",
        "en": "The video is not available (removed or blocked in your region).",
    },
    "download.cause_bot": {
        "pl": "YouTube zażądał potwierdzenia, że nie jesteś botem. W polu \"Ciasteczka YouTube\" (w opcjach) wybierz przeglądarkę, w której jesteś zalogowany do YouTube, i wygeneruj ponownie.",
        "en": ("YouTube asked for a bot check for this video. Pick the browser you are signed "
               "in to YouTube with under \"YouTube cookies\" (in the options) and generate again."),
    },
    "download.cause_format": {
        "pl": "YouTube nie udostępnił dla tego filmu żadnego zgodnego formatu.",
        "en": "YouTube did not offer any compatible format for this video.",
    },
    "download.cause_cookies_locked": {
        "pl": "Brak dostępu do ciasteczek przeglądarki (przeglądarka jest otwarta i zablokowała ich plik). Zamknij ją całkowicie albo ustaw \"Ciasteczka YouTube\" na \"Wyłączone\" w opcjach.",
        "en": ("Could not access browser cookies (Chrome/browser is open and locked its cookie file). "
               "Close the browser completely or set \"YouTube cookies\" to \"Off\" in options."),
    },
    "download.cause_403": {
        "pl": "YouTube odmówił pobrania (403). Zwykle to chwilowe.",
        "en": "YouTube refused the download (403). This is usually temporary.",
    },
    "download.cause_unknown": {
        "pl": "yt-dlp nie zadziałał i nie podał przyczyny",
        "en": "yt-dlp failed without saying why",
    },
    "download.retrying": {
        "pl": "[download] YouTube odmówił ({err}). Zwykle to chwilowe - próbuję jeszcze raz...",
        "en": ("[download] YouTube refused ({err}). This is usually temporary - trying "
               "once more..."),
    },
    "download.failed": {
        "pl": "Nie udało się pobrać {what} z YouTube. {detail} Jeśli problem się powtarza, użyj trybu PLIK Z DYSKU (wskaż programowi plik z piosenką) albo zaktualizuj yt-dlp - YouTube często się zmienia i yt-dlp musi za nim nadążać.",
        "en": ("Could not download {what} from YouTube. {detail} If it persists, use LOCAL "
               "FILE mode (download the song elsewhere and point the app to it) or update "
               "yt-dlp - YouTube changes often and yt-dlp has to keep up."),
    },
    "download.audio_missing": {
        "pl": "yt-dlp zadziałał, ale nie znaleziono {path}.",
        "en": "yt-dlp ran but {path} was not found.",
    },
    "download.video_missing": {
        "pl": "yt-dlp zadziałał, ale nie znaleziono wideo w {path}",
        "en": "yt-dlp ran but no video was found in {path}",
    },
    "download.extract_failed": {
        "pl": "Nie udało się wydobyć dźwięku z pobranego wideo: {path}",
        "en": "Failed to extract the audio from the downloaded video: {path}",
    },
    "download.bgvideo_reuse": {
        "pl": "[OK] Teledysk na tło jest już pobrany, używam go ponownie: {path}",
        "en": "[OK] Background music video already downloaded, reusing: {path}",
    },
    "download.bgvideo_failed": {
        "pl": "[UWAGA] Pobranie teledysku na tło nie powiodło się (kontynuuję bez wideo): {err}",
        "en": "[WARNING] Background music video download failed (continuing without video): {err}",
    },
    "download.bgvideo_none": {
        "pl": "[UWAGA] yt-dlp zadziałał, ale nie znaleziono teledysku na tło (kontynuuję bez wideo).",
        "en": "[WARNING] yt-dlp ran but no background video was found (continuing without video).",
    },
    "download.need_source": {
        "pl": "Podaj --url (YouTube) albo --file (plik mp3/wav z dysku).",
        "en": "Provide --url (YouTube) or --file (local mp3/wav).",
    },

    # --------------------------------------------------------- separate.py
    "separate.diag_before": {
        "pl": "[DIAG] Uruchamiam podproces: {cmd}",
        "en": "[DIAG] About to call subprocess: {cmd}",
    },
    "separate.diag_after": {
        "pl": "[DIAG] Podproces Demucs zakończył się poprawnie.",
        "en": "[DIAG] Demucs subprocess returned successfully.",
    },
    "separate.no_stems": {
        "pl": "Demucs zadziałał, ale nie znaleziono oczekiwanych ścieżek w {path}. Sprawdź zainstalowaną wersję demucs (układ folderów może się różnić).",
        "en": ("Demucs ran but I did not find the expected stems in {path}. Check the "
               "installed demucs version (the folder layout may vary)."),
    },
    "separate.no_lead": {
        "pl": "audio-separator zadziałał, ale nie znaleziono wydzielonego głosu głównego w {path} (zgłoszone pliki: {files}).",
        "en": ("audio-separator ran but I did not find the isolated lead vocal in {path} "
               "(reported output: {files})."),
    },
    "separate.no_backing": {
        "pl": "audio-separator zadziałał, ale nie znaleziono ścieżki chórków w {path} (utworzone pliki: {files}).",
        "en": ("audio-separator ran but I did not find the backing vocals stem in {path} "
               "(files produced: {files})."),
    },

    # --------------------------------------------------------- beatgrid.py
    "beatgrid.manual_out_of_range": {
        "pl": "[BPM] Użyto ręcznie podanej wartości {bpm:.2f}. Uwaga: poza zakresem {lo:.0f}-{hi:.0f} siatka jest mniej dokładna (1 uderzenie = {beat_ms:.0f} ms), więc nuty są mocniej zaokrąglane. Podwojenie tego samego tempa daje tę samą piosenkę z dokładniejszymi nutami.",
        "en": ("[BPM] Manual {bpm:.2f} used as given. Note: outside the {lo:.0f}-{hi:.0f} range "
               "the grid gets coarser (1 beat = {beat_ms:.0f} ms), which rounds the notes "
               "more. Multiplying the same tempo by 2 gives the same song with more precise "
               "notes."),
    },
    "beatgrid.octave_fix": {
        "pl": "[BPM] Korekta podwojenia tempa: {raw:.2f} -> {bpm:.2f} (docelowy zakres {lo:.0f}-{hi:.0f})",
        "en": "[BPM] Octave correction: {raw:.2f} -> {bpm:.2f} (target range {lo:.0f}-{hi:.0f})",
    },

    # ------------------------------------------------------- build_song.py
    # Antes saía em pt E en na mesma mensagem (29/09/2026: agora sai uma só,
    # no idioma da interface).
    "build_song.out_of_order": {
        "pl": "[UWAGA] Nuty w złej kolejności: {n} (nuty {pairs}): czas jakiegoś słowa wyszedł błędnie. Zostały bez zmian, żeby były widoczne w korekcie - sprawdź je i popraw przed użyciem piosenki.",
        "en": ("[WARNING] {n} note(s) out of time order (notes {pairs}): a word timing came "
               "out wrong from alignment. Left as they are so the review screen shows them - "
               "check and fix them before using the song."),
    },

    # ------------------------------------------------- ultrastar_writer.py
    "writer.overlaps_header": {
        "pl": "[UWAGA] Przed zapisem wykryto nakładające się nuty:",
        "en": "[ATTENTION] Overlaps detected before saving:",
    },
    "writer.overlap": {
        "pl": "Nuta {i} (koniec={end}) nakłada się na nutę {j} (początek={start})",
        "en": "Overlap between note {i} (end={end}) and note {j} (start={start})",
    },

    # ------------------------------------------------------------ align.py
    "align.ctc_model_fallback": {
        "pl": "[UWAGA] Nie udało się wczytać modelu dopasowania dla tego języka ({model}): {err} - używam modelu wielojęzycznego.",
        "en": ("[WARNING] Couldn't load the language's alignment model "
               "({model}): {err} - using the multilingual model."),
    },
    "align.unwritten_repeat": {
        "pl": "[UWAGA] Śpiewany fragment bez tekstu {start}-{end} wygląda na powtórzenie \"{text}\", które w tekście występuje mniej razy, niż jest śpiewane (refren wpisany tylko raz, \"(2x)\", \"[Refren]\"). Jeśli tak jest, wpisz każde powtórzenie w całości i wygeneruj ponownie: synchronizacja w pobliżu może być błędna.",
        "en": ("[WARNING] Sung passage with no lyrics at {start}-{end} seems to repeat "
               "\"{text}\", which the lyrics contain fewer times than it is sung (chorus "
               "written only once, \"(2x)\", \"[Chorus]\"). If so, write the passage out at "
               "every repetition and generate again: the sync around it may be wrong."),
    },
    "align.ctc_lrc_blocks": {
        "pl": "[INFO] Zsynchronizowany tekst ZATWIERDZONY przez użytkownika - dopasowanie trzyma się początków wersów sprawdzonych na słuch: {n}.",
        "en": ("[INFO] Synced lyrics APPROVED by the user - {n} line starts checked by ear "
               "bound the alignment."),
    },
    "align.lrc_approved": {
        "pl": "[INFO] Zsynchronizowany tekst ZATWIERDZONY przez użytkownika - początki wersów sprawdzone na słuch mają pierwszeństwo przed Whisperem, a kontrole długości i rozpoznania nie obowiązują.",
        "en": ("[INFO] Synced lyrics APPROVED by the user - the line starts checked by ear "
               "override Whisper's anchors, and the duration/recognition checks do not "
               "apply."),
    },
    "align.approved_seeded": {
        "pl": "[INFO] Zatwierdzony tekst: użyte początki wersów: {n} (pierwszeństwo).",
        "en": "[INFO] Approved lyrics: {n} line starts seeded (priority).",
    },
    "align.approved_demoted": {
        "pl": "[INFO] Zatwierdzony tekst: odrzucone nieprawdopodobne punkty zaczepienia: {n}.",
        "en": "[INFO] Approved lyrics: {n} implausible anchors demoted.",
    },
    "align.lrc_mismatch": {
        "pl": "[UWAGA] Pominięto zsynchronizowany tekst (.lrc): jego długość nie pasuje do pobranego nagrania (pewnie inna wersja - koncert, remiks, skrót). Dopasowanie korzysta tylko z Whispera i wymuszonego dopasowania.",
        "en": ("[WARNING] Synced lyrics (.lrc) ignored: their implied duration does not match "
               "the downloaded recording (probably a different version - live, remix, edit). "
               "Alignment continues with Whisper + forced alignment only."),
    },
    "align.lrc_trusted": {
        "pl": "[INFO] Słabe rozpoznanie ({recall:.0f}%), ale długość .lrc pasuje - początki wersów z .lrc mają teraz pierwszeństwo przed Whisperem.",
        "en": ("[INFO] Low recognition ({recall:.0f}%) and a .lrc with a compatible duration - "
               "the synced lyrics' line starts now take priority over Whisper's anchors."),
    },
    "align.lrc_seeded_priority": {
        "pl": "[INFO] Punkty z .lrc: użyte początki wersów: {n} (pierwszeństwo).",
        "en": "[INFO] .lrc line anchors: {n} line starts seeded (priority).",
    },
    "align.lrc_demoted": {
        "pl": "[INFO] Punkty z .lrc: odrzucone nieprawdopodobne punkty zaczepienia: {n}.",
        "en": "[INFO] .lrc line anchors: {n} implausible anchors demoted.",
    },
    "align.lrc_offset": {
        "pl": "[INFO] Plik .lrc był przesunięty o {offset:+.2f} s względem nagrania (według Whispera) - czasy poprawiono.",
        "en": "[INFO] The .lrc was offset by {offset:+.2f} s from the audio (measured on Whisper's anchors) - timings corrected.",
    },
    "align.lrc_offset_rejected": {
        "pl": "[INFO] Według Whispera plik .lrc był przesunięty o {offset:+.2f} s, ale nagranie tego nie potwierdziło - .lrc bez zmian.",
        "en": "[INFO] Whisper's anchors suggested the .lrc was offset by {offset:+.2f} s, but the audio didn't confirm it - .lrc left as is.",
    },
    "align.lrc_seeded": {
        "pl": "[INFO] Punkty z .lrc: użyte początki wersów: {n}.",
        "en": "[INFO] .lrc line anchors: {n} line starts seeded.",
    },
    "align.realigned": {
        "pl": "[INFO] Ponowne dopasowanie w oknach: słowa zmierzone w 2. przejściu: {n}.",
        "en": "[INFO] Window realignment: {n} words measured in the 2nd pass.",
    },

    # --------------------------------------------------------- metadata.py
    # Prefixo "[metadata]" igual nos dois idiomas (é o nome do módulo).
    "metadata.tags_failed": {
        "pl": "[metadata] uwaga: nie udało się odczytać tagów z pliku ({err}) - kontynuuję bez nich.",
        "en": "[metadata] warning: failed to read embedded tags ({err}) - continuing without them.",
    },
    "metadata.mb_search_failed": {
        "pl": "[metadata] uwaga: wyszukiwanie w MusicBrainz nie powiodło się ({err}) - kontynuuję bez niego.",
        "en": "[metadata] warning: MusicBrainz search failed ({err}) - continuing without it.",
    },
    "metadata.mb_release_failed": {
        "pl": "[metadata] uwaga: nie udało się pobrać wydania z MusicBrainz ({err}).",
        "en": "[metadata] warning: MusicBrainz release lookup failed ({err}).",
    },
    "metadata.caa_failed": {
        "pl": "[metadata] uwaga: nie udało się pobrać okładki z Cover Art Archive ({err}).",
        "en": "[metadata] warning: cover download from the Cover Art Archive failed ({err}).",
    },
    "metadata.itunes_failed": {
        "pl": "[metadata] uwaga: wyszukiwanie w iTunes nie powiodło się ({err}) - kontynuuję bez niego.",
        "en": "[metadata] warning: iTunes search failed ({err}) - continuing without it.",
    },
    "metadata.itunes_cover_failed": {
        "pl": "[metadata] uwaga: nie udało się pobrać okładki z iTunes ({err}).",
        "en": "[metadata] warning: iTunes cover download failed ({err}).",
    },
    "metadata.deezer_failed": {
        "pl": "[metadata] uwaga: wyszukiwanie/okładka z Deezera nie powiodły się ({err}) - kontynuuję bez niego.",
        "en": "[metadata] warning: Deezer search/cover failed ({err}) - continuing without it.",
    },
    "metadata.mb_artist_failed": {
        "pl": "[metadata] uwaga: wyszukiwanie wykonawcy w MusicBrainz nie powiodło się ({err}).",
        "en": "[metadata] warning: MusicBrainz artist search failed ({err}).",
    },
    "metadata.fanart_no_key": {
        "pl": "[metadata] fanart.tv: brak FANARTTV_API_KEY - pomijam tło.",
        "en": "[metadata] fanart.tv: FANARTTV_API_KEY not set in this process - background skipped.",
    },
    "metadata.fanart_failed": {
        "pl": "[metadata] uwaga: zapytanie do fanart.tv nie powiodło się ({err}) - kontynuuję bez tła.",
        "en": "[metadata] warning: fanart.tv query failed ({err}) - continuing without a background.",
    },
    "metadata.fanart_bg_failed": {
        "pl": "[metadata] uwaga: nie udało się pobrać tła z fanart.tv ({err}).",
        "en": "[metadata] warning: fanart.tv background download failed ({err}).",
    },
    "metadata.lastfm_no_key": {
        "pl": "[metadata] Last.fm: brak LASTFM_API_KEY - pomijam to źródło.",
        "en": "[metadata] Last.fm: LASTFM_API_KEY not set in this process - source skipped.",
    },
    "metadata.lastfm_failed": {
        "pl": "[metadata] uwaga: wyszukiwanie w Last.fm nie powiodło się ({err}) - kontynuuję bez niego.",
        "en": "[metadata] warning: Last.fm search failed ({err}) - continuing without it.",
    },
    "metadata.lastfm_cover_failed": {
        "pl": "[metadata] uwaga: nie udało się pobrać okładki z Last.fm ({err}).",
        "en": "[metadata] warning: Last.fm cover download failed ({err}).",
    },
    "metadata.discogs_no_key": {
        "pl": "[metadata] Discogs: brak DISCOGS_TOKEN - pomijam to źródło.",
        "en": "[metadata] Discogs: DISCOGS_TOKEN not set in this process - source skipped.",
    },
    "metadata.discogs_no_image": {
        "pl": "[metadata] Discogs: są wyniki, ale żaden nie ma przydatnego obrazu.",
        "en": "[metadata] Discogs: results found, but none with a usable image.",
    },
    "metadata.discogs_no_result": {
        "pl": "[metadata] Discogs: brak wyników dla '{artist} - {title}'.",
        "en": "[metadata] Discogs: no results for '{artist} - {title}'.",
    },
    "metadata.discogs_failed": {
        "pl": "[metadata] uwaga: wyszukiwanie/okładka z Discogs nie powiodły się ({err}) - kontynuuję bez niego.",
        "en": "[metadata] warning: Discogs search/cover failed ({err}) - continuing without it.",
    },
    "metadata.bad_cover": {
        "pl": "[metadata] uwaga: nieprawidłowy obraz okładki ({err}).",
        "en": "[metadata] warning: invalid/unprocessable cover image ({err}).",
    },
    "realign.no_anchors": {
        "pl": "Nie ustawiono kotwic.",
        "en": "No anchors set.",
    },
    "realign.out_of_order": {
        "pl": "Kotwice wersów {a} i {b} są w złej kolejności czasowej.",
        "en": "The anchors of lines {a} and {b} are out of order in time.",
    },
    "realign.bad_line": {
        "pl": "Kotwica na wersie, którego już nie ma (czy tekst zmienił się po jej ustawieniu?).",
        "en": "Anchor on a line that no longer exists (did the lyrics change after anchoring?).",
    },
    "realign.hits_prev": {
        "pl": "Kotwica wersu {line} wypada przed początkiem ostatniej nuty poprzedniego wersu: zakotwicz też poprzedni wers.",
        "en": "The anchor of line {line} falls before the previous line's last note starts: anchor the previous line too.",
    },
    "realign.hits_next": {
        "pl": "Kotwica wersu {line} wypada na początku następnego wersu lub po nim: zakotwicz też następny wers.",
        "en": "The anchor of line {line} falls at or after the start of the next line: anchor the next line too.",
    },
    "realign.no_words": {
        "pl": "Zakotwiczone wersy nie mają słów do dopasowania.",
        "en": "The anchored lines have no words to align.",
    },
    "realign.failed": {
        "pl": "Tekst nie zmieścił się między kotwicami (za krótki fragment jak na ten tekst?).",
        "en": "The alignment didn't fit between the anchors (section too short for the lyrics?).",
    },
    "realign.no_audio": {
        "pl": "Nie znaleziono dźwięku piosenki w {path}.",
        "en": "Song audio not found in {path}.",
    },
    # ---------------------------------------------- added in mod. PL
    "main.videogap": {
        "pl": "[green]Synchronizacja wideo (#VIDEOGAP): {gap:+.2f} s[/green]",
        "en": "[green]Video sync (#VIDEOGAP): {gap:+.2f}s[/green]",
    },
    "main.music_key": {
        "pl": "[cyan]Wykryta tonacja (#TAGS): {music_key}[/cyan]",
        "en": "[cyan]Musical key detected (#TAGS): {music_key}[/cyan]",
    },
    "main.transcribe_start": {
        "pl": "[yellow]Nie podano tekstu: spisuję go z nagrania za pomocą Whispera...[/yellow]",
        "en": "[yellow]No lyrics given: transcribing them from the audio with Whisper...[/yellow]",
    },
    "main.transcribe_none": {
        "pl": "Nie udało się rozpoznać w nagraniu żadnych słów.",
        "en": "The automatic transcription found no words in the audio.",
    },
    "main.transcribe_ok": {
        "pl": "[green]Tekst spisany automatycznie, wersy: {n}.[/green]",
        "en": "[green]Automatic transcription finished: {n} lines.[/green]",
    },
    "main.missing_lyrics": {
        "pl": "W tekście może brakować fragmentu {start}-{end}: \"{text}\"",
        "en": "Possible missing lyrics at {start}-{end}: \"{text}\"",
    },
    "main.few_words": {
        "pl": "[yellow]Mało słów jak na długość nagrania ({ppm:.1f} na minutę). Sprawdź w edytorze, czy tekst jest równo z muzyką.[/yellow]",
        "en": "[yellow]Very few words for the length of the recording ({ppm:.1f} per minute). Check in the editor that the lyrics are in sync.[/yellow]",
    },
    "server.ready": {
        "pl": "[server] Moduł AI gotowy. Czekam na zadania...",
        "en": "[server] AI module ready. Waiting for jobs...",
    },
    "repitch.no_song": {
        "pl": "Nie znaleziono pliku song_data.json w {path}",
        "en": "song_data.json not found in {path}",
    },
    "repitch.no_audio": {
        "pl": "Nie znaleziono wokalu piosenki w {path}",
        "en": "Vocal audio not found in {path}",
    },
    "main.org_ok": {
        "pl": "[green]OK[/green] Oryginał z wokalem zapisany w folderze piosenki: {path}",
        "en": "[green]OK[/green] Original with vocals kept in the song folder: {path}",
    },
    "main.org_fail": {
        "pl": "[yellow]UWAGA[/yellow] Nie udało się zapisać kopii oryginału z wokalem: {err}. Piosenka jest w porządku.",
        "en": "[yellow]WARNING[/yellow] Could not keep a copy of the original with vocals: {err}. The song is fine.",
    },
    "audio.no_chart": {
        "pl": "W folderze {path} nie ma pliku .txt piosenki.",
        "en": "There is no song .txt in {path}.",
    },
    "audio.no_source": {
        "pl": "Nie znaleziono pliku źródłowego: {path}",
        "en": "Source file not found: {path}",
    },
    "audio.no_voice": {
        "pl": "W pliku {file} nie ma pełnego oryginału z wokalem, więc nie można z niego przebudować dźwięku. Wybierz inne źródło.",
        "en": "{file} is not the full original with vocals, so the sound cannot be rebuilt from it. Pick another source.",
    },
    "audio.locked": {
        "pl": "Nie można podmienić pliku {file}, bo używa go inny program (np. gra). Zamknij go i spróbuj ponownie.",
        "en": "{file} cannot be replaced because another program (such as the game) is using it. Close it and try again.",
    },
    "assets.no_cover": {
        "pl": "Nie znaleziono okładki. Program szuka jej po wykonawcy i tytule.",
        "en": "No cover found. The program looks for it by artist and title.",
    },
    "assets.no_bg": {
        "pl": "Nie znaleziono tła (wymaga klucza FANARTTV_API_KEY).",
        "en": "No background found (needs a FANARTTV_API_KEY).",
    },
    "assets.no_video": {
        "pl": "Nie znaleziono teledysku.",
        "en": "No music video found.",
    },
    "assets.failed_images": {
        "pl": "Nie udało się pobrać okładki lub tła: {err}",
        "en": "Could not download the cover or the background: {err}",
    },
    "assets.failed_video": {
        "pl": "Nie udało się pobrać teledysku: {err}",
        "en": "Could not download the music video: {err}",
    },
}
