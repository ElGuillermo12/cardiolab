import hashlib
import io
import json
import os
import uuid
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from .security import fail

ROOT = Path(os.getenv("ATTACHMENTS_DIR", "/tmp/cardiolab-attachments"))
MAX_FILE = 10 * 1024 * 1024
MAX_TOTAL = 40 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 30_000_000


def validate_file(filename, content, original=False):
    filename = Path(filename.replace("\\", "/")).name
    if not filename or len(filename) > 240 or any(ord(c) < 32 for c in filename):
        fail(422, "El nom d’un fitxer no és vàlid.")
    if not content or len(content) > MAX_FILE:
        fail(413, "Cada fitxer ha de tenir entre 1 byte i 10 MiB.")
    ext = Path(filename).suffix.lower()
    if ext in [".png", ".jpg", ".jpeg", ".webp"]:
        try:
            with Image.open(io.BytesIO(content)) as img:
                if img.width * img.height > 30_000_000:
                    raise ValueError()
                fmt = img.format
                img.verify()
            if fmt not in ["PNG", "JPEG", "WEBP"]:
                raise ValueError()
            mime = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}[fmt]
            if (
                ext
                not in {"PNG": [".png"], "JPEG": [".jpg", ".jpeg"], "WEBP": [".webp"]}[
                    fmt
                ]
            ):
                raise ValueError()
        except Exception:
            fail(422, "La imatge no és vàlida o supera la mida permesa.")
    elif ext == ".csv":
        try:
            content.decode("utf-8-sig")
        except UnicodeError:
            fail(422, "El CSV ha d’utilitzar la codificació UTF-8.")
        if b"\x00" in content:
            fail(422, "El CSV conté dades no vàlides.")
        mime = "text/csv"
    elif ext == ".json" and original:
        mime = "application/json"
    else:
        fail(422, "Tipus de fitxer no admès. Utilitza PNG, JPEG, WebP o CSV.")
    return {
        "filename": filename,
        "content": content,
        "mime": mime,
        "digest": hashlib.sha256(content).hexdigest(),
        "size": len(content),
        "role": "original" if original else "evidence",
    }


def store_file(file):
    ROOT.mkdir(parents=True, exist_ok=True)
    target = ROOT / file["digest"]
    if not target.exists():
        temporary = ROOT / (".upload-" + uuid.uuid4().hex)
        try:
            with temporary.open("xb") as f:
                f.write(file["content"])
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary, target)
            descriptor = os.open(ROOT, os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        finally:
            temporary.unlink(missing_ok=True)
    return target
