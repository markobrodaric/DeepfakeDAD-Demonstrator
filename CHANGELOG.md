# Changelog

## 0.1.6

- Fix pip option order: `install` now precedes `--only-binary=:all:` and other installation options. A single shared command builder covers CPU, CUDA, common dependencies and RetinaFace. Keeps the wheel-only installation policy.
- A pip usage error (exit 2) or process-launch error no longer triggers a CPU retry. A backend package-install failure (exit 1) or backend self-test failure can still trigger automatic CPU fallback.
- Regression tests reproduce both reported pip failures, parse all four actual install commands with pip 25.1.1 and execute an offline dry run. No dependency versions, model scores, user settings or cached files changed. Native Windows setup and actual PyTorch downloads remain to be tested.

## 0.1.5

- Fix Windows pip bootstrap: invoke the verified wheel with the same `runpy.run_module(..., alter_sys=True)` mechanism as CPython ensurepip, then verify pip is installed in the new private environment. Fixes the reported "To modify pip, please run the following command" failure.
- Scan all PATH directories for suitable Python, including registered default InstallPath values, and retain previously downloaded private runtime reuse.
- Fall back to CPU only on AI-backend-specific failures; common Python, pip, package and model dependency errors are reported without repeating the entire installation.
- Regression test reproduces the previous pip error and checks installation in a clean venv; it passes on Linux using a local pip 25.1.1 wheel with the Windows guard enabled. Windows CI is configured to run the same regression with the official hash-verified wheel. Native Windows setup and CUDA still require retesting. No app scoring, model, preference or dependency-version changes.

## 0.1.4

- Native self-contained Windows x64 graphical setup executable; no command line or GPU selection required.
- Detects a suitable existing Python or downloads a private, SHA-256-verified portable CPython. Creates a new private venv and bootstraps pip from a verified wheel; does not modify global Python, PATH or developer environments.
- Automatically selects CUDA or CPU, verifies GPU operations and falls back to CPU if necessary; reuses only healthy installer-owned environments.
- Adds desktop and Start menu shortcuts, repair/retry, setup logging, GUI-only launch and a GitHub Actions build workflow.
- The 16 application tests and installer helper tests pass, and the Windows executable cross-compiles. End-to-end Windows setup is not yet verified. No changes to HCSI-Net scoring, user data or model registry.

## 0.1.3

- HCSI-Net is the default and only public model. The simulation adapter remains internal for automated tests.
- First launch shows a prominent Download model button next to the model selector; Start analysis is disabled until a local model cache or loaded model is available. Existing caches are detected without a network request or blocking checksum computation; checksum verification still runs when the model is loaded.
- The sidebar no longer mentions simulation. No changes to the score calculation, model weights, output files, dependency versions or default video.
- All 16 automated tests passed; the first-launch GUI, preparation button with a mocked adapter and cached-device changes were verified in a virtual display. Actual downloads and CUDA inference were not repeated.

## 0.1.2

- Removed the research prototype banner and redundant note below the current-frame score. Kept the short score interpretation note in the sidebar.
- Open results now verifies the absolute output folder before opening it directly in Windows Explorer (native file managers on other platforms). Missing folders offer the main results directory instead of opening a nonexistent path. Launch errors show the path and copy it to the clipboard when possible.
- Score computation, dependencies, cached models and default-clip preferences are unchanged.
- All 13 automated tests passed; the GUI simulation and Open results button were checked with a mocked file-manager launch. Actual Windows Explorer behavior remains to be verified on Windows.

## 0.1.1

- Main overall deepfake score is the sigmoid of the running mean of maximum raw face scores, rather than the mean of face softmax outputs. Current-frame and face labels use the same raw-score mapping. Raw evaluation scores are preserved in CSV and JSON; GUI and embedded graph no longer show a separate raw research score.
- Larger overall score, progress indicator, explicit live/final/partial/replay status, and clearer graph labels.
- Set or reset a local default startup video; bundle a replacement as `samples/default.mp4`. The existing test video is retained.
- Windows setup now checks Python 3.11 and 3.10 via both the launcher and the python command. Existing virtual environments and downloaded weights are reused.
- Eight automated tests and GUI simulation/replay checks passed in the development environment. The real HCSI checkpoint and Windows setup changes require a local Windows regression test. The sigmoid display is not a calibrated probability.
