# UltraStar Karaoke Maker (fork)

**This repository is a copy (fork) of USKMaker by Walter (walterfr).**

Original project: https://github.com/walterfr/UltraStarKaraokeMaker

USKMaker creates UltraStar karaoke files from a YouTube link or a local audio file, using lyrics provided by the user.

## Features

Features of the original program, also available in this version:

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

## Modified

Changes compared to the original USKMaker 2.15.2:

### Polish language

- **Polish syllables** - Polish words are split by Polish rules; "w" and "z" are joined to the next word.
- **Polish interface** - Polish replaces Portuguese in the program, messages, logs, AI setup and installer. English stays available.
- **Polish as the default song language.**

### Sound of the song

- **Instrumental by default** - choose between instrumental, instrumental with backing vocals, and the original with vocals.
- **Original kept as `[ORG]`** - the recording with vocals stays in the song folder and is never overwritten.
- **Rebuild only the sound** - change the audio of a finished song without touching its notes and lyrics.

### Editing and generating

- **Dated backups** - a copy before every save in the editor (can be turned off) and before generating a song again, with restore from a list.
- **Generate again with your corrections** - the form gets the lyrics from the saved `.txt` and can use the `[ORG]` file instead of downloading again.
- **Form restored after an error or a cancel** - nothing has to be typed again.
- **Original with vocals in the editor** - you can listen to it when the song itself is instrumental.

### Program

- **Windows only** - this fork does not build the Linux version.
- **Wider window** and no cut-off labels.
- **Manual AI setup instructions** in the program, with a ready command to copy.
- **Separate version numbers**, starting from 0.1.0, and no updates from the original project.

## License

MIT, Copyright (c) 2026 Walter (@prof.walterfr). See the LICENSE file.

The default alignment model (torchaudio MMS_FA by Meta AI), downloaded when the program runs, is licensed separately under CC-BY-NC 4.0 (non-commercial use only).
