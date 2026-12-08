from pathlib import Path
import os
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("DEEPFAKEDAD_HOME", str(Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "DeepfakeDAD")))
MODELS = DATA / "models"
RESULTS = DATA / "results"
SAMPLE = ROOT / "samples" / "face_motion_test.mp4"
BUNDLED_DEFAULT = ROOT / "samples" / "default.mp4"
PREFERENCES = DATA / "preferences.json"
REGISTRY = json.loads((ROOT / "models.json").read_text(encoding="utf-8"))


def public_model_ids():
    """Only expose actual detection models in the end-user interface."""
    return [model_id for model_id, cfg in REGISTRY.items() if not cfg.get("internal_only", False)]


def init_dirs():
    for path in (DATA, MODELS, RESULTS):
        path.mkdir(parents=True, exist_ok=True)


def bundled_sample():
    return BUNDLED_DEFAULT if BUNDLED_DEFAULT.is_file() else SAMPLE


def default_video():
    try:
        value = json.loads(PREFERENCES.read_text(encoding="utf-8")).get("default_video")
        if isinstance(value, str) and value:
            path = Path(value)
            if path.is_file():
                return path
    except (OSError, ValueError, AttributeError):
        pass
    return bundled_sample()


def save_default_video(path):
    init_dirs()
    if path is None:
        if PREFERENCES.exists():
            PREFERENCES.unlink()
        return
    p = Path(path).resolve()
    if not p.is_file():
        raise FileNotFoundError(p)
    temp = PREFERENCES.with_suffix(".tmp")
    temp.write_text(json.dumps({"default_video": str(p)}, indent=2), encoding="utf-8")
    temp.replace(PREFERENCES)
