# UltraStar Karaoke Maker (fork)

**This repository is a copy (fork) of USKMaker by Walter (walterfr).**

Original project: https://github.com/walterfr/UltraStarKaraokeMaker

USKMaker creates UltraStar karaoke files from a YouTube link or a local audio file, using lyrics provided by the user.

## Purpose of this fork

This fork adds the Polish language and several improvements to USKMaker. We are rebuilding it on top of the author's current version, so that it stays close to the original and the author can easily take over our changes, in whole or in part, if he wants to.

Since version 0.2.0:

- the fork is based on USKMaker 2.18.1,
- Polish is an additional, third language next to English and Portuguese, instead of replacing Portuguese,
- the Linux and macOS code of the original is kept, but this fork builds and tests only the Windows version.

## Features

Features that come from the original program, with the version of this fork that has them.

### Since 0.1.0 (from the original 2.15.2)

- **Song sources** - a YouTube link or a local audio/video file.
- **Lyrics alignment** - matches the lyrics you provide to the recording, syllable by syllable.
- **Lyrics search** - finds lyrics in LRCLIB, with line timing when available.
- **Automatic transcription** - writes the lyrics down from the recording when you have none.
- **Vocal separation** - splits the voice from the music with AI.
- **Pitch and BPM detection** - creates the notes for the game.
- **Cover, year and genre** - downloaded automatically when found.
- **Note editor** - timeline with playback, piano, microphone and MIDI keyboard support.
- **Duets, transposition and a queue** for generating many songs.
- **Exports** - UltraStar package, karaoke video (.mp4), YARG and MIDI.
- **Local processing** - the AI runs on your own computer, on an NVIDIA graphics card or on the CPU.

### Since 0.2.0 (from the original 2.16.0)

- **YouTube subtitles as lyrics** - loads the subtitles of the video together with their timing.
- **Sing-along difficulty** - easy, medium or hard, with the percentage of notes hit.
- **Microphone delay calibration** in the note editor.
- **Export for USDB** - a `.txt` prepared for the UltraStar song database.
- **Better syllables** in English, Portuguese, Spanish, German, Italian, French and Japanese (romaji).

### Since 0.6.0 (from the original 2.18.1)

- **Get cover** - pick an image from YouTube, iTunes or Deezer, paste a link or use a file; in the queue, the song window and the note editor.
- **Search Tekstowo / Letras** - for Polish and Portuguese songs, a button opens a search on tekstowo.pl or letras.mus.br in the browser.
- **Other versions of the lyrics** - a list to choose from, and a second search without extras such as "(Official Video)".
- **Links to YouTube searches, playlists and channels are refused**, with an explanation, instead of downloading everything.
- **iTunes store of the song language** and, when no cover is found, the thumbnail of the video.
- **AI environment without the Visual C++ files is recognised** at start; running the setup again adds them.

## Modified

Changes made in this fork, by the version that introduced them.

### Since 0.1.0

- **Polish syllables** - Polish words are split by Polish rules; "w" and "z" are joined to the next word.
- **Polish interface** - program, messages, logs and AI setup. In 0.1.x Polish replaces Portuguese; English stays available.
- **Polish as the default song language.**
- **Windows only** - the Linux version is not built.
- **Separate version numbers**, starting from 0.1.0, and no automatic updates from the original project.

### Since 0.1.1

- **Polish installer** with complete texts.
- **Dated backups** - a copy before every save in the editor (can be turned off) and before generating a song again, with restore from a list.
- **Manual AI setup instructions** in the program, with a ready command to copy.
- **Wider window** and no cut-off labels.

### Since 0.1.2

- **Form restored after an error or a cancel** - nothing has to be typed again.

### Since 0.1.3

- **Instrumental by default** - choose between instrumental, instrumental with backing vocals, and the original with vocals.
- **Original kept as `[ORG]`** - the recording with vocals stays in the song folder and is never overwritten.
- **Rebuild only the sound** - change the audio of a finished song without touching its notes and lyrics.
- **Generate again with your corrections** - the form gets the lyrics from the saved `.txt` and can use the `[ORG]` file instead of downloading again.
- **Original with vocals in the editor** - you can listen to it when the song itself is instrumental.

### Since 0.2.0

- **Three languages** - English, Polish and Portuguese in the program, logs and setup scripts.
- **Language choice in the installer** - the first window suggests the system language, or English when it is neither Polish nor Portuguese. The program starts in the chosen language.
- **Working links** - the links in the "About" window open in the browser; the window also links to this fork.

### Since 0.2.1

- **Language tags in the lyrics** - `[EN]`, `[PL]` and so on mark a part sung in another language; its words are split into syllables by the rules of that language. The tags are not sung and come back when the song is generated again.
- **Section headers skipped** - lines such as `[Chorus]` or `[Zwrotka 2]` no longer have to be removed by hand.
- **New window for a finished song** - previews of the cover, background and video, enlarging, playback of every sound file and the link to the source, on one screen.
- **Your own cover, background or video** - picked from the disk and copied to the song; the replaced file is kept.
- **Video conversion to MP4 (H.264)** - for videos the program cannot play; never larger than the original, which is kept as `[ORG]`.
- **Honest update of the AI tools** - shows what would change before installing, or says that everything is up to date.

### Since 0.2.2

- **Voice curve in the note editor** - the measured pitch of the singer glows under the notes, so a wrong note is seen at once. Another colour marks places where the measurement is uncertain.
- **Second voice** - found on demand and drawn as a curve of its own; each voice can be hidden.
- **Median filter** - removes single wrong pitch jumps from the curves; turned off, it shows the raw measurement.
- **Colours of the curves** - with brightness, width, a mode for slow computers and the colour of the microphone trail.
- **Frame from the video** - saved as the cover (a movable square) or as the background (with black bars cut off).
- **Delete a cover, background or video** - moved to the Recycle Bin and removed from the `.txt`.
- **Missing pictures and video from the source** - taken from the link the song was made from. When there is no link, the program shows up to five videos and covers to choose from instead of guessing.
- **Warning about the length** - when the video is clearly longer or shorter than the song.
- **Larger previews** that use the whole window, and full texts in the verse list of the editor.

### Since 0.3.0

- **Scores in MusicXML** (`.musicxml`, `.xml`, `.mxl`) in the note editor - the program finds the melody in the recording by itself, with free pauses, repeated choruses, a separate key for every part and men and women singing an octave apart. Nothing changes until you apply it.
- **Every line is rated** - lines that differ from the score are dashed and wait for your decision; a line can be placed by hand and the rest is fitted again.
- **Verses in the right place** - words are taken from the song, from the score or from a songbook file (`.txt`), and a sung verse without words is reported.
- **All voices of the score** - main voice, second voice and choir as lines in their own colours; you choose which one is sung, for the whole song, for a single line or as a duet.
- **New songs from a score** - with a recording from YouTube or the disk, or without any recording: then the program plays the notes itself.
- **Line styles** - outline, core or glow, separately for the score and for the measured voice.
- **Movable toolbars** in the note editor - right-click to choose what is visible, unlock to change the order.
- **Messages in the editor can be closed.**

### Since 0.4.0

- **Test songs in UltraStar Deluxe** - see 0.4.1, which replaced the first form of it.
- **Text encoding** - finds song files in which the game shows wrong characters (CP1250, ISO-8859-2, CP852, CP1252, CP1251, UTF-16, a wrong `#ENCODING` tag or a needless mark at the start) and converts them to UTF-8. With a preview before and after, uncertain files left for you to decide, backups that can be restored file by file, optional removal of header fields the game does not use, and scores and playlists that follow the corrected names. The backups are compatible with the file encoding tool of [our UltraStar Deluxe](https://github.com/Gacek56/USDX/tree/file-encoding-tool).
- **Clearer checking of notes** - three colours: blue is fine, red and orange have to be checked, green was checked by you and is never marked again. Every verse shows its state in the list, a click on a note tells in words why it is marked, one counter leads to the next verse, a confirmation can be taken back, and "Confirm all" confirms the whole song (or one voice of a duet).

### Since 0.4.1

- **Test a song in UltraStar Deluxe with one click** - "Test" starts the installed (or portable) game where it is, with its own parameter `-song`: the song starts at once and the game closes afterwards. In the queue, the list of songs, the song window, the note editor (after saving) and after generating. Needs UltraStar Deluxe 2026.12.1 or later. The copy of the game that 0.4.0 made is removed; your installation is not touched.
- **List of your songs** - next to the queue there is a tab with every song of the output folder: search by title or artist while typing (accents do not matter), test, edit, open the song window or its folder, or move the song to the recycle bin.
- **Sections of the main window can be closed** - UltraStar Deluxe, package, options and the queue; a closed one shows a short summary, and the choice is remembered.
- **Audio/video source of a score in one row**, with an explanation why the recording needs vocals.

### Since 0.5.0

- **Based on USKMaker 2.17.0** of the author. From his version: "1st note to cursor" in the editor moves the whole song so that the first sung note starts where the playback is; a click on a doubtful verse in the result opens the editor there; the program asks before generating when it has doubts about the lyrics; the steps say what takes longer without a graphics card and that the first song downloads the models; a click on "?" no longer ticks its option; a missing field gets the cursor; clearer names of the options. His groups of options and the "Advanced" section are left out, because the sections of the main window can already be closed here.

### Since 0.6.0

- **Based on USKMaker 2.18.1** of the author (see Features).
- **"Get cover" keeps your files** - the previous cover stays in the folder under a dated name, and a background the song already has is replaced only when "Use it as the background too" is ticked.
- **"Confirm verse" without a selected note** confirms the verse that is being played, as in the original; here a second click does not take it back.
- **Polish texts and syllables stay the ones of this fork**, including the logs, which are in Polish too.
- The macOS version is not built here.

## License

MIT, Copyright (c) 2026 Walter (@prof.walterfr). See the LICENSE file.

The default alignment model (torchaudio MMS_FA by Meta AI), downloaded when the program runs, is licensed separately under CC-BY-NC 4.0 (non-commercial use only).
