from dataclasses import dataclass
import math
from typing import Protocol
import numpy as np


@dataclass(frozen=True)
class FaceScore:
    raw: float  # The score used by the original evaluation protocol.

    @property
    def display(self) -> float:
        # Same monotonic mapping used for frame and aggregated video scores.
        return sigmoid(self.raw)


class Adapter(Protocol):
    name: str
    device: str
    simulation: bool
    metadata: dict
    image_size: int
    def detect(self, rgb: np.ndarray) -> list: ...
    def predict(self, crops: list[np.ndarray], frame_idx: int) -> list[FaceScore]: ...


def sigmoid(x: float) -> float:
    if x >= 0:
        return 1 / (1 + math.exp(-x))
    z = math.exp(x)
    return z / (1 + z)
