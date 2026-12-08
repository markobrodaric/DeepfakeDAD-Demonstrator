import math
import cv2
from .base import FaceScore


class DemoAdapter:
    name = "Simulation (NO AI)"
    device = "CPU"
    simulation = True
    image_size = 224
    metadata = {"score_kind": "simulated", "face_detector": "OpenCV Haar", "warning": "Artificial scores; not forensic evidence"}

    def __init__(self, device, notify, cancelled):
        self.detector = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if self.detector.empty():
            raise RuntimeError("OpenCV Haar cascade could not be loaded.")
        notify("Simulation ready: scores are artificial, not AI predictions.")

    def detect(self, rgb):
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        faces = self.detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(28, 28))
        return [(int(x), int(y), int(x+w), int(y+h)) for x,y,w,h in faces]

    def predict(self, crops, frame_idx):
        # Intentionally unrelated to whether a face has been manipulated.
        values = [1.7 * math.sin(frame_idx / 19 + i) + .6 * math.cos(frame_idx / 7) for i in range(len(crops))]
        return [FaceScore(v) for v in values]
