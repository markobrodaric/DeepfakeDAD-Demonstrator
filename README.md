# DeepfakeDAD Demonstrator

A desktop application for exploring face-based deepfake detection, developed as part of the DeepFake DAD research project at the University of Ljubljana.

## Bibliographic information

| Field | Information |
| --- | --- |
| Title | DeepfakeDAD Demonstrator |
| Author | Marko Brodarič |
| Year of publication | 2026 |
| Institution | University of Ljubljana, Faculty of Electrical Engineering |
| Laboratory | Laboratory for Machine Intelligence (LMI) |
| Place of publication | Ljubljana, Slovenia |
| Publication type | Research software |
| Publication platform | GitHub |
| Language | English |
| License | MIT License |
| Research project | DeepFake DAD (ARIS J2-50065) |
| Repository | https://github.com/markobrodaric/DeepfakeDAD-Demonstrator |
| Published versions | [GitHub Releases](https://github.com/markobrodaric/DeepfakeDAD-Demonstrator/releases) |

## Download

[![Download for Windows](https://img.shields.io/badge/Download_for_Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/markobrodaric/DeepfakeDAD-Demonstrator/releases/latest/download/DeepfakeDAD-Setup.exe)

**Windows 10/11 (64-bit) · Automatic setup · CPU and compatible NVIDIA GPU support**

![DeepfakeDAD desktop application](docs/preview.png)

## Getting started

1. Download **[DeepfakeDAD-Setup.exe](https://github.com/markobrodaric/DeepfakeDAD-Demonstrator/releases/latest/download/DeepfakeDAD-Setup.exe)** and open it.
2. Click **Install**. Setup automatically configures an isolated Python environment and the required libraries, and selects compatible NVIDIA GPU acceleration or CPU processing.
3. Launch DeepfakeDAD from the installer or the desktop / Start menu shortcut.
4. Click **Download model** to prepare HCSI-Net on first use.
5. Use the bundled demonstration clip or select your own video with **Browse...**, then click **Start analysis**.

Internet access is required for initial installation and model download. No command line, existing Python installation, separate CUDA Toolkit installation, or administrator access is normally required. The initial download may be several gigabytes; allow at least 12 GB of free disk space. CPU processing can be slower than GPU processing.

The current installer is unsigned, so Windows SmartScreen may show a warning. Only download the installer from this repository's official [Releases page](https://github.com/markobrodaric/DeepfakeDAD-Demonstrator/releases). If you are unsure about a warning, contact the project team rather than disabling Windows security features.

## Features

- Local video analysis using HCSI-Net, with bounding boxes around detected faces.
- Frame-level and running overall deepfake scores, with a live temporal graph.
- Every-frame, reduced sampling and 32-frame research analysis modes.
- Video review, annotated MP4 export, and CSV and JSON results.
- Extensible detector adapters for future research models.

Videos are processed locally; the application does not upload them. Initial setup and first-use model preparation contact external package and model repositories.

## Interpreting the results

The overall deepfake score is a sigmoid transformation of the running mean of the maximum raw fake-class score per scored frame, following the aggregation in the public HCSI-Net evaluation implementation. Higher values indicate stronger model evidence of facial manipulation. The score is **not a calibrated probability**, a percentage of manipulated frames, or definitive proof that a video is genuine or fake. A low score does not establish authenticity. Frames without eligible faces are excluded from the average; incomplete analyses are marked accordingly. Exported MP4 files are silent.

The application is intended for research demonstration and educational use. It should not be used as the sole basis for consequential decisions about people or media authenticity.

## Supported model

| Model | Description | Reference |
| --- | --- | --- |
| [HCSI-Net](https://github.com/markobrodaric/HCSI-Net) | Two-stream CNN–Transformer detector using hierarchical cross-stream interaction | [IWBF 2026](https://doi.org/10.1109/IWBF68042.2026.11558171) |

The model code and pretrained weights are downloaded on demand and cached locally. The HCSI-Net source is pinned to [commit `85944b3`](https://github.com/markobrodaric/HCSI-Net/tree/85944b39ee2e509f5b8d10b03eb95a82e9c17752); pretrained weights are taken from release `v0.1.0` and checked against the SHA-256 digest in [`models.json`](models.json).

## Research project and funding

This application was developed within **DeepFake DAD – DeepFake detection using anomaly detection methods**, a fundamental research project funded by the Slovenian Research and Innovation Agency (ARIS), grant **J2-50065** (2023–2026).

Project partners: Laboratory for Machine Intelligence, Faculty of Electrical Engineering, University of Ljubljana; Computer Vision Laboratory, Faculty of Computer and Information Science, University of Ljubljana; and Alpineon Ltd.

[Official project website](https://lmi.fe.uni-lj.si/en/research/projects/deepfake-detection-using-anomaly-detection-methods-deepfake-dad/)

## Citation

### DeepfakeDAD Demonstrator (software)

If you use the DeepfakeDAD Demonstrator in your research, please cite the software as follows:

Brodarič, M. (2026). *DeepfakeDAD Demonstrator* [Computer software]. University of Ljubljana, Faculty of Electrical Engineering, Laboratory for Machine Intelligence. https://github.com/markobrodaric/DeepfakeDAD-Demonstrator

```bibtex
@misc{brodaric2026deepfakedad,
  author       = {Brodarič, Marko},
  title        = {DeepfakeDAD Demonstrator},
  year         = {2026},
  howpublished = {Computer software},
  organization = {University of Ljubljana, Faculty of Electrical Engineering},
  address      = {Ljubljana, Slovenia},
  url          = {https://github.com/markobrodaric/DeepfakeDAD-Demonstrator}
}
```

When citing a specific version of the software, please include the corresponding version number and release URL.

### HCSI-Net (research paper)

If you use HCSI-Net in your research, please also cite:

```bibtex
@inproceedings{brodaric2026hcsinet,
  author    = {Brodarič, Marko and Ivanovska, Marija and Jain, Deepak Kumar and Peer, Peter and Štruc, Vitomir},
  title     = {HCSI-Net: Hierarchical Cross-Stream Interaction for Generalizable Deepfake Detection},
  booktitle = {2026 14th International Workshop on Biometrics and Forensics (IWBF)},
  year      = {2026},
  pages     = {1--6},
  doi       = {10.1109/IWBF68042.2026.11558171}
}
```

## Documentation and support

- [Developer documentation and scoring protocol](docs/DEVELOPMENT.md)
- [Windows installer documentation](installer/README.md)
- [Sample media and attribution](samples/README.md)
- [Changelog](CHANGELOG.md)
- [Report an issue](https://github.com/markobrodaric/DeepfakeDAD-Demonstrator/issues)

## License

The demonstrator's own source code is licensed under the [MIT License](LICENSE). Third-party software, model assets and sample media retain their respective license terms. See [HCSI-Net](https://github.com/markobrodaric/HCSI-Net) and [sample media information](samples/README.md).
