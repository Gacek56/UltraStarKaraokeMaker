# -*- coding: utf-8 -*-
"""
fetch_assets.py — baixa capa/fundo/vídeo faltantes de um pacote JÁ EXISTENTE.

Usado pela tela de revisão para sugerir e baixar os assets que faltam num
pacote (nosso, com song_data.json, OU de terceiro, só com o .txt). É LEVE: só
rede (MusicBrainz/Cover Art Archive, fanart.tv, yt-dlp) — nada de GPU ou
modelos de IA. Por isso roda como script avulso chamado pelo Rust (igual ao
read_tags.py), sem passar pelo sidecar persistente.

USO:
    python fetch_assets.py --out-dir DIR --title T --artist A --want cover,bg,video

Imprime UM JSON no stdout:
    {"cover": "<nome>|null", "bg": "...", "video": "...", "errors": ["..."]}

Nunca sai com traceback: qualquer falha por asset vira uma entrada em "errors"
e o download segue para os outros. O caminho de saída é a pasta do pacote
escolhida pelo usuário; os nomes seguem a convenção "[CO]/[BG]" já usada.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from pipeline.download import download_background_video  # noqa: E402
from pipeline.i18n import set_ui_lang, t  # noqa: E402
from pipeline.metadata import fetch_metadata  # noqa: E402
from pipeline.proc_utils import ensure_ffmpeg_on_path  # noqa: E402

_AUDIO_EXTS = (".ogg", ".mp3", ".m4a", ".opus", ".wav", ".flac", ".webm")
_VIDEO_EXTS = (".mp4", ".webm", ".mkv")


def _find_chart_txt(d: Path) -> Path | None:
    """O .txt do chart (ignora auxiliares '_*'; "[DUET]" antigo por último, como o
    chart_txts do Rust)."""
    for p in sorted(d.glob("*.txt"), key=lambda p: ("[DUET]" in p.name.upper(), p.name)):
        if not p.name.startswith("_"):
            return p
    return None


def _base_name(d: Path) -> str:
    """Nome-base dos arquivos do pacote: o stem do .txt, ou o do áudio, ou a
    própria pasta (todos já sanitizados quando o pacote foi criado)."""
    txt = _find_chart_txt(d)
    if txt:
        return txt.stem
    for p in d.iterdir():
        if p.suffix.lower() in _AUDIO_EXTS and not p.name.startswith("_"):
            return p.stem
    return d.name


def _find_audio(d: Path) -> Path | None:
    for p in d.iterdir():
        if p.suffix.lower() in _AUDIO_EXTS and not p.name.startswith("_"):
            return p
    return None


def _read_chart(txt: Path) -> str:
    """UTF-8 (com ou sem BOM) ou Windows-1252, como o decode_txt do Rust."""
    data = txt.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _upsert_header(txt: Path, key: str, value: str) -> None:
    """Insere/atualiza um header '#KEY:value' no .txt UltraStar. Se a chave já
    existe, substitui; senão insere antes da primeira linha de nota."""
    if not txt.exists():
        return
    # regravado em UTF-8, então um #ENCODING antigo passaria a mentir
    lines = [ln for ln in _read_chart(txt).splitlines()
             if not ln.strip().upper().startswith("#ENCODING:")]
    up = key.upper()
    for i, ln in enumerate(lines):
        if ln.strip().upper().startswith(f"#{up}:"):
            lines[i] = f"#{key}:{value}"
            txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return
    # não existia: insere antes da 1ª linha que não é header
    idx = next((i for i, ln in enumerate(lines)
                if not ln.strip().startswith("#")), len(lines))
    lines.insert(idx, f"#{key}:{value}")
    txt.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _update_json(d: Path, field: str, name: str) -> None:
    """Atualiza um campo de nome de arquivo no song_data.json, se existir (para
    a nossa tela de revisão refletir o asset novo)."""
    j = d / "song_data.json"
    if not j.exists():
        return
    try:
        data = json.loads(j.read_text(encoding="utf-8"))
        data[field] = name
        j.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass  # json corrompido não deve travar o download


def main() -> int:
    set_ui_lang(os.environ.get("USKMAKER_LANG"))
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--artist", required=True)
    ap.add_argument("--want", required=True, help="cover,bg,video (vírgula)")
    # mod. PL: what the user chose, and where the recording came from
    ap.add_argument("--source-url", help="YouTube link of the song: its video and thumbnail")
    ap.add_argument("--video-url")
    ap.add_argument("--cover-url")
    ap.add_argument("--search", action="store_true", help="only lists what was found; downloads nothing")
    ap.add_argument("--duration", type=float, default=0.0, help="length of the song, to sort the videos")
    args = ap.parse_args()

    ensure_ffmpeg_on_path()  # yt-dlp/ffmpeg cru (ver proc_utils)
    d = Path(args.out_dir)
    want = {w.strip() for w in args.want.split(",") if w.strip()}
    base = _base_name(d)
    txt = _find_chart_txt(d)
    result: dict = {"cover": None, "bg": None, "video": None, "errors": []}

    # O Rust lê SÓ o JSON da última linha do stdout. fetch_metadata e o yt-dlp
    # imprimem avisos/progresso no stdout - desviamos tudo isso para o stderr
    # (diagnóstico) para que o stdout contenha apenas o JSON final.
    with contextlib.redirect_stdout(sys.stderr):
        if args.search:
            result = search(args.artist, args.title, want, args.duration)
        else:
            _download(d, args.artist, args.title, want, base, txt, result,
                      args.source_url, args.video_url or args.source_url, args.cover_url)

    print(json.dumps(result, ensure_ascii=False))
    return 0


_YT_ID = re.compile(r"(?:v=|youtu\.be/|/shorts/|/embed/|/live/)([A-Za-z0-9_-]{11})")


def youtube_id(url: str | None) -> str | None:
    m = _YT_ID.search(url or "")
    return m.group(1) if m else None


def _get(url: str) -> bytes:
    import requests
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    return r.content


def save_thumbnail(url: str | None, dest: Path, square: bool) -> bool:
    """Thumbnail of a YouTube video, without its black bars; square = cover."""
    import io

    from PIL import Image

    from song_media import dark_bars
    vid = youtube_id(url)
    if not vid:
        return False
    for name in ("maxresdefault", "hq720", "sddefault", "hqdefault"):
        try:
            im = Image.open(io.BytesIO(_get(f"https://i.ytimg.com/vi/{vid}/{name}.jpg"))).convert("RGB")
        except Exception as e:  # noqa: BLE001 - not every size exists
            print(f"[thumbnail] {name}: {e}")
            continue
        left, top, right, bottom = dark_bars([im])
        im = im.crop((round(left * im.width), round(top * im.height),
                      round((1 - right) * im.width), round((1 - bottom) * im.height)))
        if square:
            side = min(im.size)
            x, y = (im.width - side) // 2, (im.height - side) // 2
            im = im.crop((x, y, x + side, y + side))
        im.save(dest, "JPEG", quality=92)
        return True
    return False


def search(artist: str, title: str, want: set, duration: float) -> dict:
    """Up to 5 videos (closest length first) and 5 covers, with previews."""
    folder = Path(tempfile.gettempdir()) / "uskmaker-previews"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)

    def preview(url: str, name: str) -> str | None:
        try:
            (folder / name).write_bytes(_get(url))
            return str(folder / name)
        except Exception as e:  # noqa: BLE001
            print(f"[preview] {e}")
            return None

    found: dict = {"videos": [], "covers": [], "errors": []}
    if "video" in want:
        try:
            videos = search_videos(f"{artist} {title}")
            if duration > 0:
                videos.sort(key=lambda v: abs(v["duration"] - duration) if v["duration"] else 1e9)
            for v in videos[:5]:
                v["preview"] = preview(f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg", f"{v['id']}.jpg")
                found["videos"].append(v)
        except Exception as e:  # noqa: BLE001
            found["errors"].append(t("assets.failed_video", err=e))
    if "cover" in want:
        for i, c in enumerate(search_covers(artist, title)[:5]):
            c["preview"] = preview(c["url"], f"cover{i}.jpg")
            if c["preview"]:
                found["covers"].append(c)
    return found


def search_videos(query: str) -> list[dict]:
    import subprocess

    from pipeline.download import _yt_dlp_base_cmd
    out = subprocess.run([*_yt_dlp_base_cmd(), "--flat-playlist", "-J", f"ytsearch10:{query}"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if out.returncode != 0:
        raise RuntimeError((out.stderr.strip().splitlines() or ["yt-dlp"])[-1])
    entries = json.loads(out.stdout).get("entries") or []
    return [{"id": e["id"], "url": f"https://www.youtube.com/watch?v={e['id']}", "title": e.get("title") or "",
             "channel": e.get("channel") or e.get("uploader") or "", "duration": e.get("duration") or None}
            for e in entries if e.get("id") and len(e["id"]) == 11]


def search_covers(artist: str, title: str) -> list[dict]:
    """Album covers from iTunes and Deezer; the ones that match come first."""
    import requests

    from pipeline.metadata import _HTTP_TIMEOUT, _USER_AGENT, _matches
    rows: list[tuple[bool, dict]] = []

    def ask(url: str, params: dict) -> dict:
        r = requests.get(url, params=params, headers={"User-Agent": _USER_AGENT}, timeout=_HTTP_TIMEOUT)
        r.raise_for_status()
        return r.json()
    try:
        for r in ask("https://itunes.apple.com/search",
                     {"term": f"{artist} {title}", "media": "music", "entity": "song", "limit": 10}).get("results") or []:
            if r.get("artworkUrl100"):
                rows.append((_matches(r.get("artistName"), r.get("trackName"), artist, title), {
                    "url": r["artworkUrl100"].replace("100x100", "600x600"),
                    "label": f"{r.get('artistName') or ''} – {r.get('collectionName') or r.get('trackName') or ''}"}))
    except Exception as e:  # noqa: BLE001
        print(t("metadata.itunes_failed", err=e))
    try:
        for r in ask("https://api.deezer.com/search", {"q": f"{artist} {title}", "limit": 10}).get("data") or []:
            album, who = r.get("album") or {}, (r.get("artist") or {}).get("name") or ""
            if album.get("cover_xl"):
                rows.append((_matches(who, r.get("title"), artist, title), {
                    "url": album["cover_xl"], "label": f"{who} – {album.get('title') or ''}"}))
    except Exception as e:  # noqa: BLE001
        print(t("metadata.deezer_failed", err=e))
    rows.sort(key=lambda x: not x[0])
    seen: set = set()
    out = []
    for _, c in rows:
        if c["url"] not in seen and c["label"].lower() not in seen:
            seen |= {c["url"], c["label"].lower()}
            out.append(c)
    return out


def _package_value(d: Path, txt: Path | None, field: str, header: str) -> str | None:
    """A song_data.json field, or the matching .txt header when it is not there."""
    with contextlib.suppress(OSError, ValueError, AttributeError):
        value = json.loads((d / "song_data.json").read_text(encoding="utf-8")).get(field)
        if value:
            return str(value)
    for line in (_read_chart(txt) if txt else "").splitlines():
        if line.upper().startswith(f"#{header}:"):
            return line.split(":", 1)[1].strip()
    return None


def _source_url(d: Path, txt: Path | None) -> str | None:
    """YouTube link the package was made from."""
    return _package_value(d, txt, "audio_url", "AUDIOURL")


def _language(d: Path, txt: Path | None) -> str | None:
    """Language of the package: "pl" when written by us, "Polish" by others."""
    return _package_value(d, txt, "language", "LANGUAGE")


def _download(d: Path, artist: str, title: str, want: set, base: str,
              txt: Path | None, result: dict, source_url: str | None = None,
              video_url: str | None = None, cover_url: str | None = None) -> None:
    thumbnail = source_url or video_url
    # Capa e/ou fundo: fetch_metadata baixa a capa (MusicBrainz/CAA) e, com
    # FANARTTV_API_KEY, o fundo 16:9. Uma chamada cobre os dois.
    if want & {"cover", "bg"}:
        try:
            cover_out = d / f"{base} [CO].jpg"
            bg_out = (d / f"{base} [BG].jpg") if "bg" in want else None
            # the cover search always writes a file: next to the song only when a
            # cover is wanted, or it would replace the one that is there
            with tempfile.TemporaryDirectory() as tmp:
                found_cover = Path(tmp) / "cover.jpg"
                meta = fetch_metadata(
                    audio_path=_find_audio(d) or d,
                    artist=artist, title=title,
                    out_cover_path=found_cover, use_network=True, out_bg_path=bg_out,
                    language=_language(d, txt),
                )
                if "cover" in want:
                    if cover_url:  # picked by the user
                        from pipeline.metadata import _save_cover_image
                        _save_cover_image(_get(cover_url), found_cover)
                    if found_cover.is_file():
                        shutil.copyfile(found_cover, cover_out)
                        meta.cover_path = cover_out
            if "cover" in want and not cover_out.exists() and save_thumbnail(thumbnail, cover_out, square=True):
                meta.cover_path = cover_out
            if "bg" in want and not bg_out.exists() and save_thumbnail(thumbnail, bg_out, square=False):
                meta.background_path = bg_out
            if "cover" in want and meta.cover_path and Path(meta.cover_path).exists():
                result["cover"] = cover_out.name
                _upsert_header(txt, "COVER", cover_out.name) if txt else None
                _update_json(d, "cover_filename", cover_out.name)
            elif "cover" in want:
                result["errors"].append(t("assets.no_cover"))
            if "bg" in want:
                # Same rule as the pipeline: without a 16:9 image the cover is the background.
                if not meta.background_path and cover_out.exists():
                    bg_out.write_bytes(cover_out.read_bytes())
                    meta.background_path = bg_out
                if meta.background_path and Path(meta.background_path).exists():
                    result["bg"] = bg_out.name
                    _upsert_header(txt, "BACKGROUND", bg_out.name) if txt else None
                    _update_json(d, "background_filename", bg_out.name)
                else:
                    result["errors"].append(t("assets.no_bg"))
        except Exception as e:  # noqa: BLE001
            result["errors"].append(t("assets.failed_images", err=e))

    # Vídeo: clipe do YouTube por busca "artista título".
    if "video" in want:
        try:
            # a folder of its own: a link left by an older download would be
            # taken for the address of this one
            work = d / "_video_work"
            shutil.rmtree(work, ignore_errors=True)
            got, got_url = download_background_video(video_url or f"ytsearch1:{artist} {title}", work)
            if got and Path(got).exists():
                # download_background_video salva como "bgvideo.ext"; renomeia
                # para o padrão do pacote e referencia no header.
                final = d / f"{base}{Path(got).suffix.lower()}"
                if Path(got).resolve() != final.resolve():
                    Path(got).replace(final)
                result["video"] = final.name
                _upsert_header(txt, "VIDEO", final.name) if txt else None
                if got_url and txt:
                    _upsert_header(txt, "VIDEOURL", got_url)
                _update_json(d, "video_filename", final.name)
                if got_url:
                    _update_json(d, "video_url", got_url)
                # the offset belonged to another video
                from song_audio import update_headers, update_song_json
                if txt:
                    update_headers(txt, {"VIDEOGAP": None})
                update_song_json(d, {"video_gap": None})
            else:
                result["errors"].append(t("assets.no_video"))
        except Exception as e:  # noqa: BLE001
            result["errors"].append(t("assets.failed_video", err=e))
        finally:
            shutil.rmtree(d / "_video_work", ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
