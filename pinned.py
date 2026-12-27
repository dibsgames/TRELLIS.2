"""Local model inventory. Only the standard library is needed for verification."""
import hashlib
import json
import os
import stat
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE / "_reviewed"
MANIFEST = json.loads((HERE / "reviewed.json").read_text(encoding="utf-8"))
FILES = MANIFEST["files"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path, record):
    size = path.stat().st_size
    require(size == record["size"], f"Wrong size for {path.name}")
    sha = hashlib.sha256()
    blob = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(4 << 20), b""):
            sha.update(chunk)
            if not record.get("published"):
                blob.update(chunk)
    if record.get("published"):
        require(sha.hexdigest() == record["published"], f"Publisher mismatch for {path.name}")
    else:
        require(blob.hexdigest() == record["blob"], f"Git blob mismatch for {path.name}")
    reviewed = record.get("reviewed_sha256")
    if reviewed:
        require(sha.hexdigest() == reviewed, f"Review mismatch for {path.name}")
    return sha.hexdigest()


def verify(root=ROOT, records=FILES):
    require(root.is_dir() and not root.is_symlink(), f"Missing or linked model directory {root}")
    seen = set()
    for path in root.rglob("*"):
        key = path.relative_to(root).as_posix()
        st = path.lstat()
        if stat.S_ISDIR(st.st_mode):
            require(any(name.startswith(key + "/") for name in records), f"Unexpected directory {key!r}")
            continue
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and key in records,
                f"Mixed, linked or unexpected file {key!r}")
        seen.add(key)
    require(seen == set(records), f"Missing files {sorted(set(records) - seen)}")
    pending = {}
    for key, entry in records.items():
        sha = digest(root / key, entry)
        if not entry.get("reviewed_sha256"):
            pending[key] = sha
    if pending:
        raise ValueError("Access-gated files still need independent review. No execution. " +
                         json.dumps(pending, sort_keys=True))
    return len(seen)


def offline():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                      TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", PYTHONNOUSERSITE="1")
    for key in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "BFL_API_KEY", "GITHUB_TOKEN", "GH_TOKEN"):
        os.environ.pop(key, None)
    os.umask(0o077)
    verify()


def local(name):
    require(name in FILES, "Unknown model file")
    return ROOT / name


def check_glb(raw, rig=False):
    require(28 <= len(raw) <= 90 * 1024**2, "GLB size out of range")
    magic, version, total, length, kind = struct.unpack_from("<4sIII4s", raw)
    require((magic, version, total, kind) == (b"glTF", 2, len(raw), b"JSON"), "Invalid GLB")
    stop = 20 + length
    require(length % 4 == 0 and length <= 8 * 1024**2 and stop + 8 <= total, "Invalid JSON chunk")
    size, tag = struct.unpack_from("<I4s", raw, stop)
    require(tag == b"BIN\0" and size % 4 == 0 and stop+8+size == total, "Invalid BIN")
    def checked(pairs):
        d = {}
        for k, v in pairs:
            require(k not in d and k.casefold() not in ("uri","script","extensionsrequired"),
                    "External data, scripts, duplicate keys and required extensions are disabled")
            d[k] = v
        return d
    tree = json.loads(raw[20:stop].decode("utf-8"), object_pairs_hook=checked)
    require(tree["asset"]["version"] == "2.0" and tree["meshes"] and tree["scenes"], "Missing mesh")
    require(len(tree["buffers"]) == 1 and size-tree["buffers"][0]["byteLength"] in range(4), "Bad buffer")
    require(tree.get("images") and all(i.get("mimeType") in ("image/png","image/jpeg") and
            "bufferView" in i for i in tree["images"]), "Embed PNG or JPEG textures")
    if rig:
        require(tree.get("skins") and any("skin" in n for n in tree["nodes"]), "Missing skin")


def publish(path, raw):
    with path.open("xb") as f:
        f.write(raw)


if __name__ == "__main__":
    if sys.argv[1:] == ["--list"]:
        print(json.dumps(MANIFEST, indent=2))
    elif not sys.argv[1:]:
        print("Verified local model files", verify())
    else:
        raise SystemExit("Use pinned.py [--list]")
