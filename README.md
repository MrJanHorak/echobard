# EchoBard: local singing conversion experiment

EchoBard is a local Windows desktop experiment for making a short sung vocal sound like a reference voice. It offers two paths:

| Input | What happens | What you provide |
| --- | --- | --- |
| Isolated sung guide | [Seed-VC](https://github.com/Plachtaa/seed-vc) converts the guide to your reference voice. | A short, dry vocal and a clean recording of your voice. |
| MIDI + lyrics | [OpenUtau](https://github.com/openutau/OpenUtau) with the [CHiAKi DiffSinger voicebank](https://huggingface.co/chiakic/chiaki-diffsinger) sings a guide; Seed-VC then converts it. | A monophonic melody track, lyrics aligned to notes, and your voice recording. You do not need to sing. |

Both paths save a vocal WAV without accompaniment. EchoBard does not generate chords, extract vocals from a finished song, read sheet music PDFs, or automatically align a full song's lyrics. The MIDI path is experimental: words were only partly understandable in our short test, and conversion can make them less clear. A speaking reference can also sound unlike your singing voice, particularly at high pitches.

## Quick start on this computer

Open `D:\development\AISingingVoice` in VS Code or PowerShell and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Select **Help** or press **F1** in either window for instructions inside the app. The Help window covers both workflows, note-by-note lyrics, common errors, and this laptop's limits.

The model files, voicebank, renderer, audio, and Python environments used for local tests are in ignored folders. They are **not in GitHub**. On this computer the launcher uses the existing CUDA environment under `D:\development\voiceOverSite` because this project's `.venv` currently has CPU-only PyTorch. The fallback is specific to this computer. A fresh clone needs the setup below before it can run.

**To convert an existing sung guide:** In the main window choose a short isolated Guide vocal, a clean recording in Your voice, and a new Output WAV filename. Keep Pitch shift at `0` and Quality steps at `30` initially. Select **Convert**, wait, and select **Open output**.

**To sing from MIDI without recording a guide:** Select **MIDI + lyrics…**. Choose a MIDI and new Guide WAV and Converted WAV filenames. Use **Inspect tracks** to identify the melody track. **Start note** is the zero-based note index within that track; **Notes** is how many notes to sing from there. Start with about 8 notes and use **Preview length** to check that the passage is at most 30 seconds. Align the lyrics as described below and choose **CPU (tested)** for Guide renderer. Select **Render guide**, then **Open guide** and listen. Correct unclear words and render to a new Guide WAV filename until it sounds right. Then choose your voice reference and select **Convert guide** and **Open output**. Existing outputs are not overwritten.

If you close the MIDI window after rendering, you can still convert the saved guide later from the main window by selecting it as **Guide vocal**.

### Align MIDI notes to lyrics

The MIDI contains pitches and timing, but does not tell EchoBard where each word goes. Select the melody track and passage, then click **Align notes and lyrics…**. Each row shows the note number in the track, pitch, start time, and duration. Times are relative to the first selected note. Type one sung syllable in each row; rests need no token. Click **Apply lyrics** to fill the main Lyrics box.

For example, if five notes sing “hello again,” enter `hel`, `lo`, `+`, `a`, `gain` in the five rows. The `+` holds “lo” across another note. A text-file draft only puts the first words into successive rows; it cannot know syllable boundaries or which note starts each word. For a later passage, use a text file containing that passage's words or fill the rows yourself. After changing the MIDI, lyrics, renderer, or guide path, render a new guide before converting.

## Install from a fresh clone (Windows PowerShell)

This path has not yet been verified on a second computer. Install Python 3.10, as recommended by Seed-VC, and Git. FFmpeg is useful for preparing audio. Downloads are large; allow time and disk space on a slow connection. From this directory:

```powershell
New-Item -ItemType Directory -Force vendor, models
git clone https://github.com/Plachtaa/seed-vc.git vendor/seed-vc
git -C vendor/seed-vc checkout 51383efd921027683c89e5348211d93ff12ac2a8
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r vendor\seed-vc\requirements.txt
.\.venv\Scripts\python.exe -m pip install huggingface-hub==0.28.1
```

This checkout and `.venv` may already exist; do not clone over them. The local environment was created using Python 3.11 from the existing voiceover project because 3.10 was not found. For a fresh install, prefer Python 3.10. Seed-VC's requirements mix nightly CUDA indexes with pinned PyTorch packages, so check the installed GPU support:

```powershell
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

If CUDA is unavailable, install matching PyTorch 2.4.0, torchvision 0.19.0 and torchaudio 2.4.0 CUDA 12.1 wheels using the [PyTorch previous versions instructions](https://pytorch.org/get-started/previous-versions/). For Python 3.10 on Windows, the command is:

```powershell
.\.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps torch==2.4.0 torchvision==0.19.0 torchaudio==2.4.0 --index-url https://download.pytorch.org/whl/cu121
```

Run the CUDA check again. The first conversion downloads several model files from Hugging Face; subsequent runs can use the cache. Network access is needed for setup and initial downloads, not for the intended cached inference. Other dependencies may have their own licenses.

## Input quality and reuse

Use a dry, isolated single-singer guide, about 5–10 seconds, and a clean 10–30 second speaking reference of yourself, without music or long silence. Your existing reference WAV or clean recordings can be reused; the local tests did use a reference WAV from the voiceover project. A VoxCPM LoRA is an adapter for VoxCPM, not a Seed-VC checkpoint; this workflow consumes audio, not that LoRA.

## MIDI + lyrics experiment

The quick start above describes the controls. **Inspect tracks** lists MIDI tracks, but listen in a MIDI editor to identify the vocal. A track name or instrument number does not establish that it is the vocal. The lyric draft is only a guess: review syllables, timing, rests and the chosen melody before generating.

Choose **CPU (tested)** for guide rendering on this machine. The guide is generated with [OpenUtau](https://github.com/openutau/OpenUtau) and the [CHiAKi DiffSinger voicebank](https://huggingface.co/chiakic/chiaki-diffsinger); Seed-VC then converts it on the NVIDIA GPU. An eight-note test completed on this laptop, but the first Creep excerpt was hard to understand without knowing the words. Test short excerpts and compare the saved guide against the converted vocal. `NVIDIA DirectML (experimental)` selects the RTX 3050 (DirectML index 1 here); it failed in our tests with an ONNX Runtime convolution error at roughly 416 MiB sampled GPU memory. That does not establish an out-of-memory condition. DirectML may use CPU for some operations, and OpenUtau may fall back to CPU for unsupported models; choosing DirectML alone does not guarantee GPU execution.

The guide is saved to the chosen Guide WAV path. Conversion steps and voice guidance affect only the later voice conversion. Defaults are 30 conversion steps and guidance 0.7; a 50-step, 0.3-guidance experiment produced a different output but intelligibility remains unproven. Pitch shift transposes the converted vocal in semitones, changing the musical key rather than independently changing vocal timbre. This is vocal synthesis, not accompaniment generation or mixing. The result may be quiet. The guide voicebank permits voice conversion but requires attribution for published results; see its [terms](https://huggingface.co/chiakic/chiaki-diffsinger) and credit it as a guide vocal. The voicebank and vocoder have separate licenses.

The parser trims legato overlaps up to 1/16 beat and rejects larger overlaps, drums, changing tempo and polyphonic passages. You can select a later run of notes, but each run is limited to 30 seconds; EchoBard does not yet join sections into a full song. Edit or export a short vocal melody in a MIDI editor first; EchoBard cannot infer a vocal line from chords or an arrangement. MIDI and OpenUtau project files are ignored by Git; store lyric files under `data/` so they remain private.

### MIDI setup on another Windows computer

The current machine already has the renderer and CHiAKi installed in ignored `vendor/` and `models/` directories. For a fresh setup, install the [.NET SDK 10](https://dotnet.microsoft.com/en-us/download/dotnet/10.0) and Git, complete the Seed-VC setup above, and run `.\.venv\Scripts\python.exe -m pip install mido==1.3.3`. Download the [CHiAKi v1.8.1 voicebank](https://huggingface.co/chiakic/chiaki-diffsinger/resolve/v1.8.1/Chiaki.zip) to `models/chiaki-v1.8.1.zip` and verify its SHA-256 is `3fed3be7766f8f5c87be031fa808f74b7fdfa87a5db5fc3577839dcb84668ef8` with `(Get-FileHash .\models\chiaki-v1.8.1.zip -Algorithm SHA256).Hash.ToLower()`. Stop if it differs. Then in PowerShell from the project root:

```powershell
git clone https://github.com/r3coder/openutau-mcp.git .\vendor\openutau-mcp
git -C .\vendor\openutau-mcp checkout 22a1d66ef6102b19f56fb6e190584f72f1341ac1
git -C .\vendor\openutau-mcp submodule update --init --depth 1
dotnet build .\vendor\openutau-mcp\src\OuRender.csproj -c Release -o .\vendor\openutau-mcp\bin
Remove-Item -LiteralPath .\vendor\openutau-mcp\bin\installed.txt -ErrorAction SilentlyContinue
Expand-Archive -LiteralPath .\models\chiaki-v1.8.1.zip -DestinationPath .\vendor\openutau-mcp\bin\Singers
```

Removing the marker makes this a portable renderer with its voicebank, preferences and cache inside the ignored project folder; it does not change the user's separate OpenUtau installation. The directml device index is currently set to 1 for this laptop; other machines may need the `--directml-index` CLI option. The initial renderer build must be online to fetch its dependencies. Use compatible voicebank and renderer terms before publishing.

If the launcher reports no CUDA environment, finish the Python CUDA setup first.

The model can produce a very quiet result. Increase listening volume or use FFmpeg to make a separate louder copy after checking that it does not clip. A quiet or noisy input can also reduce quality; prepare a clean, audible guide first. Your White Christmas test used an amplified excerpt because the original recording was very quiet.

## Command line (optional)

Place files in `data` and run with a CUDA-enabled Python environment:

```powershell
New-Item -ItemType Directory -Force data, outputs
.\.venv\Scripts\python.exe .\convert.py --guide .\data\guide.wav --reference .\data\me.wav --output .\outputs\first.wav
.\.venv\Scripts\python.exe .\inspect_midi.py "C:\path\song.mid"
.\.venv\Scripts\python.exe .\prepare_lyrics.py --input "C:\path\lyrics.txt" --output .\data\lyrics-draft.txt --notes 8
.\.venv\Scripts\python.exe .\midi_song.py --midi "C:\path\song.mid" --lyrics .\data\lyrics-draft.txt --track 3 --start-note 0 --notes 8 --guide-output .\outputs\midi-guide.wav --guide-only --singer Chiaki --phonemizer OpenUtau.Core.DiffSinger.DiffSingerEnglishPhonemizer --guide-device cpu
.\.venv\Scripts\python.exe .\convert.py --guide .\outputs\midi-guide.wav --reference .\data\me.wav --output .\outputs\midi.wav
```

Guide-only rendering can run without CUDA; conversion needs it. On this computer `.venv` lacks CUDA, so use the desktop launcher for conversion until the dedicated environment is finished. Track `3` is only an example; inspect your MIDI for its actual melody track. The lyrics file needs exactly one whitespace-separated token per selected note. Outputs must not already exist. Defaults preserve source timing and pitch (length 1.0, pitch conditioning on, automatic pitch adjustment off); conversion may still alter phrasing. Try `--steps 40` for quality versus `--steps 10` for a faster trial; `--semitones 0` preserves the guide's key, while e.g. `--semitones -2` lowers it. The CLI also accepts `--cfg` for voice guidance; the MIDI CLI accepts `--directml-index` for other GPUs. A speaking reference may not cover singing vowels or pitch range, so identity and sustained notes can be imperfect.

If you already have the matching Seed-VC singing checkpoint and config, add `--checkpoint .\models\manual\singing.pth --config .\models\manual\singing.yml`. Other components are still downloaded on first use.

`data/`, `outputs/`, `models/`, `vendor/`, `.venv/`, common audio formats and model files are ignored by Git. Keep private recordings and generated files there; check `git status` before committing. The wrapper directs Hugging Face and Torch caches to `models/`, but dependencies may also use their own caches outside the project. Downloads include upstream code and weights; review their licenses separately before distribution or commercial use.

## Troubleshooting

- CUDA out of memory: close other GPU apps, use a shorter guide and reference, then retry. Lower diffusion steps primarily reduce time, not necessarily peak memory. A six-second conversion worked on this 4 GB GPU; longer clips and exact peak memory have not been verified.
- Import or dependency error: confirm the dedicated interpreter and CUDA check above; Python 3.10 is upstream's recommended version. Recreate the environment only after moving any files you want to keep out of it.
- Download or authentication errors: check access to Hugging Face and model license terms. First run requires connectivity.
- Bad pitch or music artifacts: use a clean isolated vocal, no reverb or harmonies. Verify input audio with FFmpeg and avoid pitch shifting initially.
- The model can generate a different voice from the reference or distort consonants, especially for out-of-range singing. Try a different reference and compare by ear.

See [research.md](research.md) for alternatives and hardware caveats.
