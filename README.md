# DeepfakeDAD Demonstrator

A standalone desktop application for AI-based deepfake video detection.

[![Download](https://img.shields.io/badge/Download-Windows%20Installer-blue?style=for-the-badge&logo=windows)](https://github.com/markobrodaric/DeepfakeDAD-Demonstrator/releases/latest)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Version](https://img.shields.io/badge/Version-0.1.6-blue.svg)](https://github.com/markobrodaric/DeepfakeDAD-Demonstrator/releases)

## Bibliographic information

| Field | Information |
| --- | --- |
| Title | DeepfakeDAD Demonstrator |
| Author | Marko Brodarič |
| Year of publication | 2026 |
| Date of first publication | 8 December 2026 |
| Version | 0.1.6 |
| Institution | University of Ljubljana, Faculty of Electrical Engineering |
| Laboratory | Laboratory of Machine Intelligence (LMI) |
| Place of publication | Ljubljana, Slovenia |
| Publication platform | GitHub |
| Publication type | Research software |
| License | MIT License |
| Language | English |
| Research project | DeepFake DAD (J2-50065) |
| COBISS typology | 2.21 – Software |

## Overview

DeepfakeDAD Demonstrator is a standalone software application
developed to demonstrate artificial intelligence methods for
detecting manipulated facial videos, commonly referred to as
deepfakes.

The application provides a graphical user interface for analysing
video files using a deep learning-based detection model. It enables
users to visualise detected faces, frame-level detection scores and
aggregated detection results throughout the analysed video.

The software is intended for research, educational and
demonstration purposes.

## Features

- Standalone Windows desktop application
- Graphical user interface
- Automatic face detection
- AI-based deepfake detection using HCSI-Net
- Visualisation of detected faces
- Frame-level deepfake detection scores
- Aggregated video-level detection scores
- GPU acceleration on supported hardware
- Visualisation of detection results

## Download and installation

The Windows installer is available on the GitHub Releases page:

**[Download DeepfakeDAD Demonstrator](https://github.com/markobrodaric/DeepfakeDAD-Demonstrator/releases/latest)**

1. Download `DeepfakeDAD-Setup.exe`.
2. Run the installer.
3. Follow the installation instructions.
4. Launch DeepfakeDAD Demonstrator.

The installer provides the application and its required software
environment.

## Usage

1. Launch DeepfakeDAD Demonstrator.
2. Select a video file for analysis.
3. Start the detection process.
4. Observe the detected faces and corresponding detection scores.
5. Review the aggregated video-level detection result.

## Detection model

The demonstrator uses HCSI-Net (Hierarchical Cross-Stream
Interaction for Generalizable Deepfake Detection), a deep
learning-based architecture designed for generalizable
deepfake detection.

The original model implementation and pretrained weights
are available at:

https://github.com/markobrodaric/HCSI-Net

## Research project

The software was developed within the research project:

**Deepfake Detection Using Anomaly Detection Methods
(DeepFake DAD)**

Project number: J2-50065

University of Ljubljana, Faculty of Electrical Engineering,
Laboratory of Machine Intelligence.

The demonstrator contributes to project deliverable D5.1 – Demos.

[Official project website](https://lmi.fe.uni-lj.si/en/research/projects/deepfake-detection-using-anomaly-detection-methods-deepfake-dad/)

## Citation

If you use this software in your research, please cite:

Brodarič, M. (2026). *DeepfakeDAD Demonstrator*
(Version 0.1.6) [Computer software].
University of Ljubljana, Faculty of Electrical Engineering.
https://github.com/markobrodaric/DeepfakeDAD-Demonstrator

## Disclaimer

This software is intended for research, educational and
demonstration purposes. Detection results are probabilistic
and should not be considered definitive proof of video
authenticity or manipulation.

## License

This software is distributed under the MIT License.
See the [LICENSE](LICENSE) file for details.

## Contact

**Marko Brodarič**

Laboratory of Machine Intelligence

Faculty of Electrical Engineering

University of Ljubljana, Slovenia

Email: Marko.Brodaric@fe.uni-lj.si

---

Copyright © 2026 Marko Brodarič
