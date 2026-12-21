# BrushBeats Video Workbench

Local Windows tool for generating original visuals from an existing WAV, song JSON and optional age-specific BrushBeats template. No paid generation services. This first version uses Stable Diffusion 1.5 stills and FFmpeg pan/zoom montage; full AI motion and word-level lyric alignment are future additions. MoviePy is available for future editorial features; FFmpeg is the current assembly engine.

## Getting started
- Python 3.11, FFmpeg/ffprobe in PATH, NVIDIA CUDA-compatible driver.
- Double-click launch.cmd to plan a storyboard before installing AI dependencies.
- Run setup.cmd when convenient. It installs a dedicated environment, not the music environment. Model weights download only when the first approved job is actually rendered.
- Select WAV, matching JSON sidecar and optional template. Preview defaults to 10 seconds. Set style if desired.
- Review prompts and timing in Render queue. Edit JSON if needed. Approve selected job, then explicitly start queue. Worker waits until GPU has at least 5500 MiB free; it does not stop other software and cannot guarantee another process will not start during rendering.
- Outputs and metadata are retained under jobs/<id>/. Images with matching settings are reused after failure. Files include job.json, individual generated PNGs, motion clips and video.mp4. Review before publishing.

## Important constraints
Audio is never stretched. Actual WAV duration controls export. Template timing is proportionally mapped only for visual pacing and is NOT verified lyric alignment or a clinical timer. The draft is not safe to use as instructional material without human clinical review. For young children prompts depict caregiver supervision and avoid generated brushing close-ups. Explicitly choose an age template when none can be matched. No video model is automatically downloaded or rendered during planning. Model license terms apply; verify rights for intended distribution. GPU usage threshold is conservative but not a guarantee of successful inference. Do not start simultaneous music and video generation.

## CLI
`py -3.11 pipeline.py queue path/to/song.wav --preview` creates an unapproved job. The GUI can approve it. `python pipeline.py worker` runs approved jobs sequentially. `python pipeline.py render path/to/job.json --mock` tests the assembly without AI and produces a clearly named preview-test.mp4, not production visuals.
