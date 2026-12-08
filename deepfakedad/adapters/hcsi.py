import sys
import numpy as np
from .base import FaceScore
from deepfakedad.model_manager import ensure_hcsi, check_cancel
from deepfakedad.settings import DATA


class HCSIAdapter:
    name = "HCSI-Net"
    simulation = False
    image_size = 224

    def __init__(self, device, notify, cancelled):
        try:
            import torch
            import timm  # noqa: F401
            from retinaface.pre_trained_models import get_model
        except (ImportError, OSError) as exc:
            raise RuntimeError("HCSI dependencies are missing or broken. Run DeepfakeDAD Setup again to repair the installation.\n" + str(exc)) from exc
        self.torch = torch
        if device == "CUDA" and not torch.cuda.is_available():
            raise RuntimeError("GPU acceleration unavailable. Select CPU (compatibility mode), or run DeepfakeDAD Setup again.")
        self.device = "cuda" if device == "CUDA" or (device == "Auto" and torch.cuda.is_available()) else "cpu"
        if self.device == "cuda" and device == "Auto":
            try:
                x = torch.ones((2, 2), device="cuda")
                _ = (x @ x).cpu()
                torch.cuda.synchronize()
                del x
            except (RuntimeError, OSError) as exc:
                notify(f"GPU acceleration unavailable; using CPU. ({exc})")
                self.device = "cpu"
        if self.device == "cuda":
            notify(f"GPU: {torch.cuda.get_device_name(0)}")
        torch.hub.set_dir(str(DATA / "torch"))
        source, weights, manifest = ensure_hcsi(notify, cancelled)
        check_cancel(cancelled)
        notify("Building HCSI-Net architecture...")
        # Import upstream model modules only. Never run main.py or the training scripts.
        if str(source) not in sys.path:
            sys.path.insert(0, str(source))
        from models.architecture.HCSINet import HCSINet
        from models.backbones.Swin.swin_with_intermediate_inputs import build_swin_backbone
        from models.backbones.EfficientNet.EffNet_with_intermediate_inputs import build_efficientnet_backbone
        self.model = HCSINet(cnn_backbone=build_efficientnet_backbone(), vit_backbone=build_swin_backbone())
        notify("Loading pretrained HCSI-Net checkpoint (strict)...")
        checkpoint = torch.load(weights, map_location="cpu", weights_only=True)
        state = checkpoint["state_dict"] if isinstance(checkpoint, dict) and "state_dict" in checkpoint else checkpoint
        self.model.load_state_dict(state, strict=True)
        del checkpoint, state
        self.model.to(self.device).eval()
        check_cancel(cancelled)
        notify("Loading RetinaFace ResNet50 (first run downloads its weights)...")
        self.detector = get_model("resnet50_2020-07-20", max_size=2048, device=self.device)
        self.detector.eval()
        check_cancel(cancelled)
        self.metadata = {**manifest, "score_kind": "fake_class_logit", "display_kind": "sigmoid_of_raw_score", "face_detector": "RetinaFace resnet50_2020-07-20", "face_detector_max_size": 2048, "input_size": 224, "torch_version": str(torch.__version__)}
        notify(f"HCSI-Net ready on {self.device.upper()}.")

    def detect(self, rgb):
        return [item["bbox"] for item in self.detector.predict_jsons(rgb) if len(item.get("bbox", [])) == 4]

    def predict(self, crops, frame_idx):
        torch = self.torch
        images = torch.as_tensor(np.ascontiguousarray(np.asarray(crops).transpose(0, 3, 1, 2)), dtype=torch.float32, device=self.device) / 255.0
        results = []
        with torch.inference_mode():
            # Original test.py uses batches of 8, raw fake-class logit for evaluation.
            for batch in images.split(8):
                logits = self.model(batch)
                if logits.ndim != 2 or logits.shape[1] != 2:
                    raise RuntimeError(f"Unexpected HCSI-Net output shape: {tuple(logits.shape)}")
                raws = logits[:, 1].detach().cpu().tolist()
                results.extend(FaceScore(float(a)) for a in raws)
        return results
