"""Download only the explicitly registered upstream code and release assets."""
import hashlib
import json
import re
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from .settings import MODELS, REGISTRY


class Cancelled(Exception):
    pass


def check_cancel(cancelled):
    if cancelled():
        raise Cancelled("Stopped by user.")


def request(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "DeepfakeDAD-Demonstrator/0.1", "Accept": "application/json"} if "api.github.com" in url else {"User-Agent": "DeepfakeDAD-Demonstrator/0.1"}), timeout=45)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def download(url, dest, notify, cancelled, title):
    part = dest.with_suffix(dest.suffix + ".part")
    try:
        check_cancel(cancelled)
        with request(url) as r, part.open("wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            n = 0
            last = -1
            while True:
                check_cancel(cancelled)
                chunk = r.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                n += len(chunk)
                step = int(n * 100 / total) // 2 if total else n // (20 * 1024**2)
                if step != last:
                    notify(f"{title}: {n / 1024**2:.1f} MB" + (f" / {total / 1024**2:.1f} MB ({100*n/total:.0f}%)" if total else ""))
                    last = step
            if not n or (total and n != total):
                raise IOError(f"Incomplete download: {n} of {total} bytes")
        part.replace(dest)
    finally:
        part.unlink(missing_ok=True)


def extract_source(archive, target):
    # Reject path traversal and extract only the upstream model code and license.
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            parts = PurePosixPath(info.filename).parts
            if len(parts) < 2 or any(p in ("..", "/") or "\\" in p or ":" in p for p in parts):
                continue
            rel = parts[1:]
            if rel[0] != "models" and rel != ("LICENSE",):
                continue
            if info.is_dir():
                continue
            dest = target.joinpath(*rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as inp, dest.open("wb") as out:
                shutil.copyfileobj(inp, out)
    if not (target / "models/architecture/HCSINet.py").is_file():
        raise RuntimeError("Downloaded repository does not contain the expected HCSI-Net architecture.")


def _read_manifest(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _cache_matches(cfg, source, weights, manifest):
    """Fast metadata/file check only; actual checksum verification is on load."""
    try:
        commit = manifest.get("commit")
        digest = manifest.get("weight_sha256")
        return bool(
            manifest.get("release") == cfg["release"]
            and manifest.get("repository") == cfg["repository"]
            and isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit)
            and isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest)
            and (not cfg.get("weight_sha256") or cfg["weight_sha256"] == digest)
            and (not re.fullmatch(r"[0-9a-f]{40}", cfg["source_ref"]) or cfg["source_ref"] == commit)
            and (source / "models/architecture/HCSINet.py").is_file()
            and weights.is_file() and weights.stat().st_size > 0
            and (manifest.get("weight_bytes") is None or manifest["weight_bytes"] == weights.stat().st_size)
        )
    except OSError:
        return False


def model_downloaded(model_id):
    """Does the registered model have a plausible local cache? No network or hashing."""
    if model_id != "hcsi":
        return False
    cfg = REGISTRY[model_id]
    target = MODELS / model_id
    return _cache_matches(cfg, target / "source", target / cfg["weight_file"], _read_manifest(target / "manifest.json"))


def ensure_hcsi(notify, cancelled):
    cfg = REGISTRY["hcsi"]
    target = MODELS / "hcsi"
    target.mkdir(parents=True, exist_ok=True)
    manifest_path = target / "manifest.json"
    weights = target / cfg["weight_file"]
    source = target / "source"
    manifest = _read_manifest(manifest_path)
    if _cache_matches(cfg, source, weights, manifest):
        notify("Checking cached HCSI-Net weights...")
        if sha256(weights) == manifest["weight_sha256"]:
            check_cancel(cancelled)
            return source, weights, manifest
        notify("Cached weights are invalid; downloading again.")
    check_cancel(cancelled)
    repo = cfg["repository"]
    # Freeze the first resolved source commit in the cache. A release manifest should
    # replace main with a tested full SHA before public distribution.
    commit = cfg["source_ref"] if re.fullmatch(r"[0-9a-f]{40}", cfg["source_ref"]) else (manifest.get("commit") if manifest.get("repository") == repo else None)
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        ref = cfg["source_ref"]
        notify(f"Resolving {repo}@{ref}...")
        if re.fullmatch(r"[0-9a-f]{40}", ref):
            commit = ref
        else:
            with request(f"https://api.github.com/repos/{repo}/commits/{ref}") as r:
                commit = json.load(r)["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise RuntimeError("Unexpected GitHub commit identifier.")
    with tempfile.TemporaryDirectory(dir=target) as temp:
        tmp = Path(temp)
        archive = tmp / "source.zip"
        download(f"https://codeload.github.com/{repo}/zip/{commit}", archive, notify, cancelled, "Source code")
        unpack = tmp / "source"
        unpack.mkdir()
        extract_source(archive, unpack)
        new_weights = tmp / cfg["weight_file"]
        url = f"https://github.com/{repo}/releases/download/{cfg['release']}/{cfg['weight_file']}"
        download(url, new_weights, notify, cancelled, "HCSI-Net weights")
        digest = sha256(new_weights)
        if cfg.get("weight_sha256") and digest != cfg["weight_sha256"]:
            raise RuntimeError("Downloaded weights do not match the configured SHA-256 digest.")
        check_cancel(cancelled)
        if source.exists():
            shutil.rmtree(source)
        shutil.move(str(unpack), str(source))
        new_weights.replace(weights)
        manifest = {"repository": repo, "commit": commit, "release": cfg["release"], "weight_url": url, "weight_sha256": digest, "weight_bytes": weights.stat().st_size}
        p = manifest_path.with_suffix(".tmp")
        p.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        p.replace(manifest_path)
    return source, weights, manifest
