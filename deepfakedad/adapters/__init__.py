from importlib import import_module
from deepfakedad.settings import REGISTRY


def make_adapter(model_id, device, notify, cancelled):
    module, cls = REGISTRY[model_id]["adapter"].split(":")
    return getattr(import_module(module), cls)(device, notify, cancelled)
