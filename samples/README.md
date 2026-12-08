# Sample clip

`face_motion_test.mp4` is a six-second, silent, pan/zoom animation of the public-domain NASA photograph distributed as `skimage.data.astronaut()`.

Source and rights: https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut (public domain, no known copyright restrictions); original source https://flic.kr/p/r9qvLn . The original is a still photograph, not a video recording. The motion test is **not a real-vs-deepfake benchmark**, contains no face swap, and must not be used to evaluate detection quality. The sample is solely for verifying video decoding, face crops, scoring display and export. Replace/add samples with expressly redistributable real and manipulated clips before the official release.

To bundle a different startup clip, add `default.mp4` to this folder (only if redistribution is allowed). The original test fixture is still required by automated tests. Local users can instead remember any clip via Browse... → Set as default; this does not add their video to the source repository.
