# EchoBard: local singing conversion experiment

This early command-line experiment wraps the GPL-3.0 [Seed-VC](https://github.com/Plachtaa/seed-vc) v1 singing model. It takes an isolated guide vocal and a clean recording of your speaking voice and writes a new WAV. There is no training or web interface. A six-second example completed on the 4 GB RTX 3050 using an existing CUDA environment; longer clips and exact peak memory have not been verified.

## First setup (Windows PowerShell)

Use Python 3.10, as recommended by Seed-VC, and Git. FFmpeg is useful for preparing audio. From this directory:

```powershell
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

If CUDA is unavailable, install matching PyTorch 2.4.0, torchvision 0.19.0 and torchaudio 2.4.0 CUDA 12.1 wheels using the [PyTorch previous versions instructions](https://pytorch.org/get-started/previous-versions/). Run the check again. Driver 621.47 and FFmpeg were detected locally. The first conversion downloads several model files from Hugging Face; subsequent runs can use the cache. Network access is needed for setup and initial downloads, not for the intended cached inference. Other dependencies may have their own licenses.

## Convert

Use a dry, isolated single-singer guide, about 5–10 seconds, and a clean 10–30 second speaking reference of yourself, without music or long silence. Your existing reference WAV or clean recordings can be reused. A VoxCPM LoRA is an adapter for VoxCPM, not a Seed-VC checkpoint; this workflow consumes audio, not that LoRA. We have not inspected your actual voice files.

## MIDI experiment (work in progress)

The MIDI pathway is under development and is not yet a working or supported feature of the desktop window. `midi_score.py` parses a selected track and requires explicit lyric-to-note alignment; `midi_song.py` is an experimental adapter to an OpenUtau renderer and the existing Seed-VC converter. It has not yet been validated end to end on this machine. Install `mido==1.3.3` in the Python environment before using the score parser. No full-song, automatic lyric alignment or PDF support is implemented. MIDI and OpenUtau project files are ignored by Git; store lyric files under `data/` so they remain private.

The intended pipeline uses [OpenUtau](https://github.com/openutau/OpenUtau) and an English-capable guide voice, then converts that vocal to the reference with Seed-VC. The candidate [CHiAKi DiffSinger voicebank](https://huggingface.co/chiakic/chiaki-diffsinger) permits guide-vocal conversion but requires credit for published results. Review its full terms before publishing. The guide voice and its vocoder have separate licenses. GPU use and 4 GB fit for this new renderer remain unverified; Seed-VC has been tested separately.

To inspect an arrangement, run `.\.venv\Scripts\python.exe .\inspect_midi.py "C:\path\song.mid"`. Track numbers start at zero. Choose the melody by listening in a MIDI editor; a program name or low note count does not establish that a track is the vocal. For a first lyric draft, `.\.venv\Scripts\python.exe .\prepare_lyrics.py --input "C:\path\lyrics.txt" --output .\data\lyrics-draft.txt --notes 8` removes bracketed section headings and assigns the first eight words to eight notes. This is a guess, not syllable alignment: edit it to one lyric token per note, using `+` for a held syllable, and check against the score. The parser trims legato overlaps up to 1/16 beat; larger overlaps, drums, changing tempo and polyphonic passages are rejected. Only the beginning of a selected track is supported in this initial experiment, with a 30-second limit.

### Desktop window

From PowerShell in this project folder, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Choose a guide vocal, your voice reference, and a new output WAV filename. Leave pitch at 0 and quality steps at 30 for a first try, then select **Convert**. When it finishes, **Open output** opens the WAV in your default player. Keep clips short; conversion is offline once the model files are cached. The app does not accept MIDI or generate lyrics. Close it after conversion completes.

On this machine the launcher uses the dedicated environment when CUDA is available. Until that setup is complete, it falls back to the existing `voiceOverSite` CUDA environment and this project's ignored `cache/smoke-deps` directory. That fallback is specific to this machine. If neither environment is available, follow the setup instructions above.

The model can produce a very quiet result. Increase listening volume or use FFmpeg to make a separate louder copy after checking that it does not clip. A quiet or noisy input can also reduce quality; prepare a clean, audible guide first. Your White Christmas test used an amplified excerpt because the original recording was very quiet.

### Command line

Place files in `data` and run:

```powershell
New-Item -ItemType Directory -Force data, outputs
.\.venv\Scripts\python.exe .\convert.py --guide .\data\guide.wav --reference .\data\me.wav --output .\outputs\first.wav
```

The output must not already exist. Listen to `outputs/first.wav`. Defaults preserve source timing and pitch (length 1.0, pitch conditioning on, automatic pitch adjustment off); it may still alter phrasing or introduce artifacts. Try `--steps 40` for quality versus `--steps 10` for a faster trial; `--semitones 0` preserves the guide's key, while e.g. `--semitones -2` lowers it. Different clear references can change the voice similarity. A speaking reference may not cover singing vowels or pitch range, so identity and sustained notes can be imperfect.

If you already have the matching Seed-VC singing checkpoint and config, add `--checkpoint .\models\manual\singing.pth --config .\models\manual\singing.yml`. Other components are still downloaded on first use.

`data/`, `outputs/`, `models/`, `vendor/`, `.venv/`, common audio formats and model files are ignored by Git. Keep private recordings and generated files there; check `git status` before committing. The wrapper directs Hugging Face and Torch caches to `models/`, but dependencies may also use their own caches outside the project. Downloads include upstream code and weights; review their licenses separately before distribution or commercial use.

## Troubleshooting

- CUDA out of memory: close other GPU apps, use a shorter guide and reference, then retry. Lower diffusion steps primarily reduce time, not necessarily peak memory. A 4 GB fit is unproven. Do not assume system RAM swapping will be fast.
- Import or dependency error: confirm the dedicated interpreter and CUDA check above; Python 3.10 is upstream's recommended version. Recreate the environment only after moving any files you want to keep out of it.
- Download or authentication errors: check access to Hugging Face and model license terms. First run requires connectivity.
- Bad pitch or music artifacts: use a clean isolated vocal, no reverb or harmonies. Verify input audio with FFmpeg and avoid pitch shifting initially.
- The model can generate a different voice from the reference or distort consonants, especially for out-of-range singing. Try a different reference and compare by ear.

See [research.md](research.md) for alternatives and hardware caveats.
