# DeepfakeDAD — Deepfake Detection Demonstrator

**Version 0.1.6 · Windows installer test release**

A local desktop demonstration of face-based deepfake detection, developed for the DeepfakeDAD project. Select a model and a video, watch face-level inference and temporal scores, and export an annotated video with a running score graph. Each detector uses its own adapter.

![Demonstrator preview (v0.1.3)](docs/preview.png)

## Install on Windows

1. Download `DeepfakeDAD-Setup-v0.1.6.exe` from the release (Windows 10/11 x64).
2. Double-click it and click **Install**. No Python, GPU choice, terminal, administrator rights or manual library installation is needed. The setup checks for a suitable Python, downloads a private runtime if necessary, creates a dedicated virtual environment and automatically selects/tests NVIDIA CUDA or CPU. Internet access and up to 12 GB of free disk space are recommended. The first AI-runtime download can be large.
3. Click **Launch DeepfakeDAD**. The app can subsequently be opened from the desktop or Start menu shortcut (or from `%LOCALAPPDATA%\DeepfakeDAD\program\DeepfakeDAD.exe`).
4. **HCSI-Net** is preselected. Click **Download model** the first time, then **Start analysis**. The model and RetinaFace weights are cached locally. Existing model caches and video preferences are retained. The app defaults to automatic device selection; manual CPU/CUDA overrides are available for troubleshooting.
5. Choose a clip, watch the results, and export or open the result files.

The installer uses only the current user's local application folder. It does not change PATH, global Python packages or other virtual environments. It can reuse a previously verified installer-owned environment, but creates a separate one from developer checkouts. Setup logs are available through **Open setup log** or `%LOCALAPPDATA%\DeepfakeDAD\program\setup.log`. Rerun Setup to repair or update. See [installer documentation](installer/README.md).

**Test release:** v0.1.6 fixes the pip install argument-order failure reported in v0.1.5, while retaining the v0.1.5 bootstrap fix. Regression tests reproduce both reported errors, parse all four production package-install commands with pip 25.1.1, and exercise an offline dry run in a clean environment. A pip usage error no longer triggers a CPU retry. The executable is cross-compiled for Windows and unsigned. Core tests pass, but its complete installation has not been run on Windows in this development environment. The first installer test should be on a machine with Python and CUDA, followed by a clean Windows VM with no Python or NVIDIA GPU. Model download/inference was reported working by the maintainer in the earlier developer release. The bundled test clip is unchanged. Before publication, add licensed demo videos and validate the clean install, model provenance and institutional license.

## Developer checkout and build

The earlier `setup_windows.bat` / `run_windows.bat` flow remains available for developers. The batch setup expects Python 3.10/3.11 x64 and prompts for GPU/CPU/test dependencies; it is **not** the public installation process. Use the existing `.venv` if updating a developer checkout. To build the user installer from this source, install Go 1.22+ and run:

```powershell
python installer/build.py
```

The output is in `dist/`. Put an authorised `samples/default.mp4` in the source checkout before building to embed it in the public installer. The GitHub Actions **Build Windows installer** workflow also generates a downloadable release artifact without requiring Go on your PC. It does not automatically publish a public release. See `installer/README.md` for build details, diagnostic paths, and removal instructions.

To test the actual model without the GUI in a developer checkout:

```powershell
.\.venv\Scripts\python.exe -m deepfakedad.smoke_hcsi --device Auto --video "C:\Videos\example.mp4"
```

## Features

- Model dropdown and independent adapter for each detection method.
- Automatic first-use download and local caching of registered model code and pretrained weights.
- CPU/CUDA device selection, background worker, responsive UI, pause and cooperative cancellation. During a large download or GPU forward pass, a pause/stop may take effect only after the current operation finishes.
- Every-frame analysis, every fifth frame, or the HCSI-Net research protocol with up to 32 unique uniformly sampled frames. Unanalysed frames are explicitly marked, not assigned fabricated scores.
- Bounding boxes and display scores for selected faces. Smaller detected faces are greyed out and excluded from aggregation in accordance with the HCSI protocol.
- Live frame-level and prominent overall video score, raw research score retained in exported data only, replay and scrubbing, annotated video with an embedded graph.
- CSV and JSON exports; videos are processed locally. No upload or telemetry is implemented.

## Default startup clip

- To use your own clip locally, click **Browse...**, select it, then click **Set as default**. The app remembers the absolute path in `%LOCALAPPDATA%\DeepfakeDAD\preferences.json`. It does not copy or upload the video. **Default clip** reopens the remembered clip; **Reset default** clears the local setting and loads the bundled clip.
- To distribute your own sample with the source repository, save it as `samples/default.mp4`. The app uses that file automatically when no valid local override is set. Keep `samples/face_motion_test.mp4` as a technical test fixture. Publish only videos you are allowed to redistribute.

## Overall deepfake score

The adapter follows the public [HCSI-Net evaluation code](https://github.com/markobrodaric/HCSI-Net/blob/main/test.py): RGB input, RetinaFace `resnet50_2020-07-20` (`max_size=2048`), 12.5% crop margin, retaining faces at least 50% of the largest detected face area, 224 × 224 resize, pixel values divided by 255, inference in evaluation mode, batch size up to 8. The original implementation aggregates `logits[:, 1]`, **not** the softmax probability and not the difference between logits.

For analysed frame t with eligible faces i:

- Raw research frame score: `f[t] = max_i(logit_fake[t,i])`.
- Raw running video score: `S[t] = mean(f[k])` over all scored frames through t.
- Current frame score: `100 * sigmoid(f[t])`.
- Overall deepfake score: `100 * sigmoid(S[t])`.

The sigmoid is applied **after** aggregation, not averaged across frames. This preserves the ordering of raw research scores mathematically (apart from finite-precision ties). A percentage is a monotonic presentation score, not a calibrated probability or a percentage of manipulated frames. The default transform is uncalibrated; 50% is not a validated decision threshold. A later model-specific calibration on independent labelled development videos can make the scale more meaningful. The original raw frame and video scores remain in CSV/JSON; no raw score is shown in the GUI or embedded graph. The displayed numbers and research aggregation are unchanged from v0.1.1–0.1.3.

Frames without valid faces do not enter the average. A video with no valid face shows `--`, and the JSON records the original HCSI evaluation's no-face fallback (0.5) separately. Sampling mode `Research (32 frames)` is intended to reproduce the public HCSI protocol; verify numerical parity on your own reference videos before treating it as equivalent. Analysing every frame is a separate demonstration protocol. During replay, the overall score follows the selected timestamp and is explicitly labelled as a score up to that point. Stopped/incomplete results are marked partial.

## Model cache and provenance

HCSI-Net repository: <https://github.com/markobrodaric/HCSI-Net>.

- Checkpoint release: `v0.1.0`, asset `HCSI_pretrained.pth`.
- Source: the `source_ref` field in `models.json` initially points to `main`. At first use, the application resolves this ref to an exact commit SHA, downloads that archive, and retains the SHA in its local manifest. The same locally cached revision is reused. Before public release, set `source_ref` to the full SHA that passed testing on your machines; this is important because upstream changes may break compatibility.
- HCSI checkpoints are loaded with `torch.load(..., weights_only=True)` and `strict=True`. Training scripts and upstream `main.py` are never run. The downloaded upstream model modules are nevertheless executable Python code; only the project's explicitly registered and trusted repository should be used.
- SHA-256 of the checkpoint is computed and checked on subsequent loads to detect local corruption. This is not a publisher-provided integrity guarantee. After validating the official checkpoint, you can add `"weight_sha256": "<64 hex digits>"` to the HCSI entry in `models.json` to enforce it on downloads as well.
- The first setup also downloads third-party Python packages from PyPI/PyTorch. RetinaFace fetches its own pretrained weights through PyTorch's model cache.

Windows cache location: `%LOCALAPPDATA%\DeepfakeDAD\models\hcsi\` (model `source/`, weights and `manifest.json`), plus `%LOCALAPPDATA%\DeepfakeDAD\torch\` for RetinaFace. To force a fresh HCSI download, close the app and delete only the `models\hcsi` folder. Alternatively set the environment variable `DEEPFAKEDAD_HOME` before starting to redirect the entire cache and results directory.

## Exports

Each run is saved to a unique folder under `%LOCALAPPDATA%\DeepfakeDAD\results\`. **Open results** opens the current analysis folder directly. If it has been moved or deleted, the app offers to open the main results folder instead. On a file-manager launch error, the app displays the path and attempts to copy it to the clipboard.

| File | Contents |
|---|---|
| `annotated.mp4` | Source frames at their nominal FPS, with face boxes, scoring state, graph and running score. It is re-encoded as MP4 (`mp4v`) and is silent; original audio is not preserved. Video resolution is limited for demonstration export. Variable-frame-rate timing is approximated using the reported FPS. |
| `frames.csv` | One row per processed source frame; index, time, analysed flag, detected/scored face counts, raw/display frame and cumulative values, face boxes and scores. Empty values mean not scored, not zero. |
| `summary.json` | Model/device, provenance, analysis mode, final scores, valid frame counts, timings, status and other metadata. Includes the source file path; keep results private if they contain sensitive videos. |

A stopped run is explicitly marked `stopped`. An early decoder end may be marked `incomplete_decode`. Failures store any partial results and an error traceback in `%LOCALAPPDATA%\DeepfakeDAD\last_error.log`. Output files are not uploaded or added to the repository.

## Add another detector

```text
DeepfakeDAD-Demonstrator/
├── main.py
├── models.json                  # model registry
├── deepfakedad/
│   ├── gui.py                   # desktop interface
│   ├── pipeline.py              # video, faces, aggregation, export
│   ├── model_manager.py         # source and weight download/cache
│   ├── settings.py
│   ├── smoke_hcsi.py            # optional actual model integration test
│   └── adapters/
│       ├── base.py              # adapter interface + FaceScore
│       ├── hcsi.py              # HCSI-Net adapter
│       └── demo.py              # explicitly simulated scores
├── samples/
├── docs/
├── tests/
├── installer/                  # native Windows setup and build script
├── setup_windows.bat            # developer-only
├── run_windows.bat
└── .github/workflows/test.yml
```

Implement a new adapter with constructor `(device, notify, cancelled)`, attributes `name`, `device`, `simulation`, `image_size`, `metadata`, and methods `detect(rgb)` (returns xyxy boxes) and `predict(crops, frame_idx)` (returns one `FaceScore(raw)` per crop). Add its entry in `models.json` and extend `model_downloaded` for the new model cache format. Entries marked `internal_only` are excluded from the public selector. The shared pipeline currently implements HCSI-style face filtering, raw-score averaging and a sigmoid display mapping; if a new model does not output a suitable raw logit, add a model-specific display mapping. If a new model needs another sampling, crop, preprocessing or aggregation protocol, extend the pipeline/adapter contract rather than silently changing the existing behavior. For larger incompatible dependency sets, consider separate model-worker environments in a future version.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

These tests require only the lightweight environment. They exercise running max/mean aggregation and sigmoid display consistency, default clip preferences, face selection, 32-frame sampling, safe archive extraction, full simulation export, no-face handling, cancellation, model visibility and local cache detection. The optional `smoke_hcsi` command is the separate real-model integration check. The GitHub Actions workflow runs the core tests on Windows after publication; it does not download the model weights.

## Sample media and publication checklist

The included clip animates a public-domain NASA still photograph solely for technical testing. It is not a genuine real/fake benchmark pair (see `samples/README.md`). Replace or supplement it with real and deepfake video samples for which public redistribution is permitted before an official release.

Before publishing the first official release:

- Run CPU and CUDA HCSI-Net smoke tests on Windows; compare raw 32-frame scores against the original `test.py` on a few known videos.
- Freeze the verified source SHA and official weight SHA-256 in `models.json`, test offline cached operation, and verify install/launch from a clean Windows machine.
- Approve project ownership, license and funding/acknowledgement wording. The `LICENSE-DRAFT.txt` is a proposed MIT license, not a declaration that the institution has approved publication. Upstream code and media retain their respective licenses.
- Add authorised demonstration videos, rebuild and test the Windows setup executable, and arrange code signing for public distribution.

To publish a source repository, create a new empty repository on GitHub, for example `DeepfakeDAD-Demonstrator`, then run in this folder:

```bash
git init
git add .
git commit -m "Initial DeepfakeDAD demonstrator prototype"
git branch -M main
git remote add origin https://github.com/YOUR-ACCOUNT/DeepfakeDAD-Demonstrator.git
git push -u origin main
```

Review the files and complete the license/publication checklist before pushing publicly. Do not commit `.venv`, cached weights, private input videos, or analysis outputs.

## HCSI-Net citation

M. Brodarič, M. Ivanovska, D. K. Jain, P. Peer and V. Štruc, “HCSI-Net: Hierarchical Cross-Stream Interaction for Generalizable Deepfake Detection,” *2026 14th International Workshop on Biometrics and Forensics (IWBF)*, 2026, pp. 1–6. DOI: [10.1109/IWBF68042.2026.11558171](https://doi.org/10.1109/IWBF68042.2026.11558171).

HCSI-Net's public repository is released under the MIT license. RetinaFace implementation: <https://github.com/ternaus/retinaface>.
