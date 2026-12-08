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


## HCSI-Net citation

M. Brodarič, M. Ivanovska, D. K. Jain, P. Peer and V. Štruc, “HCSI-Net: Hierarchical Cross-Stream Interaction for Generalizable Deepfake Detection,” *2026 14th International Workshop on Biometrics and Forensics (IWBF)*, 2026, pp. 1–6. DOI: [10.1109/IWBF68042.2026.11558171](https://doi.org/10.1109/IWBF68042.2026.11558171).

HCSI-Net's public repository is released under the MIT license. RetinaFace implementation: <https://github.com/ternaus/retinaface>.
