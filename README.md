# EchoBard

EchoBard is a local Windows experiment for making a sung vocal sound more like a reference recording of your voice. It has two workflows:

| Input | What EchoBard does | What you provide |
| --- | --- | --- |
| An isolated sung guide | Converts its voice with [Seed-VC](https://github.com/Plachtaa/seed-vc). | A short sung vocal and a clean voice recording. |
| MIDI melody and lyrics | Sings a guide with [OpenUtau](https://github.com/openutau/OpenUtau) and [CHiAKi](https://huggingface.co/chiakic/chiaki-diffsinger), then converts it with Seed-VC. | A monophonic melody track, syllables aligned to notes, and a clean voice recording. You need not sing. |

The output is a **vocal-only WAV**. EchoBard does not generate chords or backing music, extract vocals from a mix, read sheet music PDFs, or automatically match lyrics to MIDI. The VoxCPM LoRA cannot be loaded into Seed-VC; its clean recordings or reference WAV can be reused. MIDI pronunciation and voice resemblance remain experimental, especially with a speaking reference at high pitches.

## Run on this computer

Open PowerShell in `D:\development\AISingingVoice` and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -CheckOnly
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

The dedicated `.venv` has CUDA-enabled PyTorch. **Help** or **F1** in either window opens instructions in the app. Models, renderer, voicebank, private audio, and results are in ignored folders and are not in GitHub.

## Convert a recorded guide

In the main window choose a short, dry, isolated **Guide vocal**, a clean 10–30 second recording under **Your voice**, and a new **Output WAV** path. Start with **Pitch shift 0** and **Quality steps 30**. Select **Convert**, then **Open output**. The guide provides melody, timing and words. A quiet guide or music behind it reduces quality. Every attempt needs a new output filename; EchoBard will not replace existing audio.

## Make a vocal from MIDI and lyrics

1. Select **MIDI + lyrics…**, choose a MIDI, and use **Inspect tracks** to identify a *single-note vocal melody* track. Track and note indices start at zero. A track name or instrument number alone does not identify the vocal melody.
2. Choose **Start note** and **Notes**. Begin with eight notes. **Preview length** checks the passage; each rendered section is limited to 30 seconds.
3. Select **Align notes and lyrics…** and enter one sung syllable per note. For “hello again” over five notes, enter `hel`, `lo`, `+`, `a`, `gain`. `+` continues the preceding syllable. **Draft from lyrics text file…** is only a starting guess; check every row against the melody.
4. Choose **CPU (tested)** for Guide renderer on this laptop, a new **Guide WAV**, then **Render guide**. Open and listen to it. If words are unclear, change syllables or note lengths and render to a *new* filename. Voice conversion cannot repair words the guide did not pronounce clearly.
5. Choose **Your voice**, a new **Converted WAV**, then **Convert guide**. Open and listen to the output. This stage runs on the RTX 3050 GPU.

For an experiment with expression, select **Gentle vibrato** before rendering a new guide. Notes of at least 0.45 seconds get a small 15-cent pitch movement over their second half. The MIDI pitches, timing and lyrics stay the same, but the synthesized voice and converted result can differ. Listen to both versions for clarity and naturalness; it is off by default and has not been judged superior. A project remembers this setting. Changing it requires a new guide and output WAV.

Alternatively, select **Shape pitch (no vibrato)** before rendering a new guide. This uses the renderer's pitch shaping for note transitions, phrase starts and ends, plus small pitch fluctuations; EchoBard disables its vibrato and checks that note pitches, timing and lyrics remain unchanged. Connected notes are needed to exercise transitions. Listen to the guide and converted voice before deciding whether it helps; the option is experimental and saved with the project. It cannot be combined with Gentle vibrato. Turning either option on or off requires a new guide.

The number beside Shape pitch controls the amount: `0.5` is gentler, `1.0` is the original shaping and `1.5` is stronger. It scales the tuner’s pitch deviations and fine fluctuations while preserving the starting pitch of transitions; it does not transpose the MIDI notes. Render to a new guide file after changing it, then convert to a new vocal file and compare by ear. The command line accepts `--shape-pitch --shape-strength 0.5` on `midi_song.py`. For controlled conversion comparisons, `convert.py` also accepts `--seed 1234`; identical seeds reduce random differences, though complete reproducibility across hardware is not guaranteed.

To compare voice quality, use **Try settings** in the MIDI window: default (30 steps, 0.7 guidance), more steps (50, 0.7), or lower guidance (30, 0.3). Convert the same guide to a new WAV for each and listen for clear words as well as a natural voice. These combinations completed on the RTX 3050 in short tests, but no option is proven better; more steps take longer. [Seed-VC's documentation](https://github.com/Plachtaa/seed-vc/blob/main/README.md) suggests 30–50 steps for quality.

The tested singing checkpoint prints a misleading warning about skipped keys. An audit of the local manual checkpoint and configuration found all 267 learned parameters present with matching shapes; ten extra parameters belong to a WaveNet output branch unused by this configuration. The shorter stored position buffer matches the beginning of the longer buffer generated by the model. A separate frequency buffer is generated from a formula. This explains the warning for those files; it does not prove the model is ideal or that a different checkpoint is compatible. To check the local manual files, run `.\.venv\Scripts\python.exe .\check_singing_checkpoint.py`. Only audit trusted checkpoints: PyTorch checkpoint files can execute code when loaded.

### Make a longer vocal

After converting the first section, select **Save project**. Projects default to ignored `data/*.echobard.json` because they contain lyrics and private file paths. **Next section** advances the start note, creates new output filenames, and clears the old lyrics. Align, render, listen, and convert the next passage. Repeat with short sections. **Sections…** opens or removes a converted passage. **Export song** joins available converted WAVs at their original MIDI times, including silent gaps, into a new vocal-only WAV. Save the project again to keep the updated section list, and use **Load project…** later.

Joining uses the MIDI note timing and trims each rendered guide's one-beat lead-in. Conversion can shift consonants or sustain lengths slightly, so transitions may need manual editing in an audio editor. The parser accepts constant-tempo, monophonic passages, trims tiny legato overlaps, and rejects larger overlaps, drums, and tempo changes. It cannot infer a vocal melody from chords or a full arrangement.

### Try the included original example

This creates a 16-note melody and two eight-word lyric files in ignored `data/`:

```powershell
.\.venv\Scripts\python.exe .\examples\make_demo_song.py
```

In the MIDI window select `data\demo-song.mid`, track **1**, start note **0**, notes **8**, and the words from `data\demo-lyrics-1.txt`. For the second passage use **Next section** and `data\demo-lyrics-2.txt`. The melody stays in a lower range than the earlier Creep test and uses one-syllable words to help assess pronunciation. You still need to align notes and words.

## Set up a fresh Windows clone

Install **Git**, **Python 3.11**, and the **.NET 10 SDK**. Allow several gigabytes of free space and an internet connection for dependencies and model downloads. In PowerShell from the clone:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -CheckOnly
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

If Python 3.11 is installed without the `py` launcher, pass its path: `powershell -ExecutionPolicy Bypass -File .\setup.ps1 -PythonExe 'C:\path\to\python.exe'`. Setup creates `.venv`, fetches pinned Seed-VC and OpenUtau renderer revisions, installs CUDA PyTorch 2.4.0 and other Python dependencies, builds the renderer, and downloads and checks the CHiAKi v1.8.1 voicebank. On this laptop the base Python is copied into ignored `vendor\python311`, so the project no longer depends on the voiceover project's interpreter. A fresh install on another machine has **not** been verified. The first conversion also downloads Seed-VC weights; later runs use the local cache.

Check CUDA manually:

```powershell
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

The last value must be `True`. Short CUDA conversions have worked on this RTX 3050 Laptop GPU with 4 GB VRAM. More diffusion steps increase processing time and do not reliably lower peak memory. The OpenUtau **NVIDIA DirectML (experimental)** guide option failed locally with an ONNX Runtime convolution error; CPU guide rendering works. The cause was not established.

## Command line

The UI is the easiest path. The same steps are available from PowerShell:

```powershell
.\.venv\Scripts\python.exe .\convert.py --guide .\data\guide.wav --reference .\data\me.wav --output .\outputs\first.wav
.\.venv\Scripts\python.exe .\inspect_midi.py "C:\path\song.mid"
.\.venv\Scripts\python.exe .\midi_song.py --midi .\data\demo-song.mid --lyrics .\data\demo-lyrics-1.txt --track 1 --start-note 0 --notes 8 --guide-output .\outputs\demo-guide.wav --guide-only --singer Chiaki --phonemizer OpenUtau.Core.DiffSinger.DiffSingerEnglishPhonemizer --guide-device cpu
.\.venv\Scripts\python.exe .\convert.py --guide .\outputs\demo-guide.wav --reference .\data\me.wav --output .\outputs\demo-voice.wav
.\.venv\Scripts\python.exe .\assemble_song.py --project .\data\my-song.echobard.json --output .\outputs\my-song.wav
```

The lyrics file for `midi_song.py` needs exactly one whitespace-separated syllable token per selected note. `assemble_song.py` needs a project saved in the UI with converted sections. `convert.py` also accepts `--steps`, `--cfg`, and `--semitones`. Semitones transpose the musical key, so keep zero initially. MIDI defaults are 30 steps and guidance 0.7. CHiAKi requires attribution for published results; check its [terms](https://huggingface.co/chiakic/chiaki-diffsinger) and other dependencies' licenses before sharing or commercial use.

## Troubleshooting and privacy

- **Unclear guide:** Correct the syllable rows, choose a lower or simpler melody, and give consonants enough time.
- **Clear guide, unclear conversion:** Try a different clean voice reference and compare by ear. High notes may sound like another singer. Guidance can change the result but does not guarantee identity.
- **Quiet output:** Make a separate amplified copy in an audio editor after checking for clipping.
- **Missing CUDA, package, renderer, or singer:** Run `setup.ps1 -CheckOnly` and the CUDA check above. The launcher uses only this project's `.venv`.
- **Out of memory:** Close other GPU programs and shorten the passage or voice reference. CPU guide rendering uses RAM and time, but no GPU VRAM.
- **Missing section WAV after loading a project:** Restore it to its original path or remove the section in **Sections…**, then save. A project stores paths and settings, not audio.
- **Existing output:** Choose a new filename. The app does not overwrite generated audio.

`data/`, `outputs/`, `models/`, `vendor/`, `.venv/`, `cache/`, project JSON, common audio and MIDI files, and model weights are ignored by Git. Keep personal recordings, lyrics, models, and results there. Check `git status` before committing. See [research.md](research.md) for model comparisons and hardware caveats.
