"""Encrypt existing plaintext face images in backend/data/face-images in place.

Run from the project root:
    .\\.venv\\Scripts\\python.exe -m backend.scripts.encrypt_face_images            # encrypt
    .\\.venv\\Scripts\\python.exe -m backend.scripts.encrypt_face_images --check    # verify only
    .\\.venv\\Scripts\\python.exe -m backend.scripts.encrypt_face_images --generate-key

Each file is encrypted to a temporary file, decrypted again and compared with the
original before it atomically replaces the plaintext. Already encrypted files are
skipped, so the script is safe to run repeatedly.
"""

from __future__ import annotations

import argparse
import os
import sys

from backend.app.services import face_image_crypto
from backend.app.services.face_collection import FACE_IMAGE_ROOT


def _files():
    return sorted(path for path in FACE_IMAGE_ROOT.rglob("*") if path.is_file() and not path.name.endswith(".tmp"))


def encrypt_all() -> int:
    encrypted = skipped = 0
    for path in _files():
        relative = path.relative_to(FACE_IMAGE_ROOT).as_posix()
        plaintext = path.read_bytes()
        if face_image_crypto.is_encrypted(plaintext):
            skipped += 1
            continue
        blob = face_image_crypto.encrypt(plaintext, relative)
        if face_image_crypto.decrypt(blob, relative) != plaintext:
            raise SystemExit(f"Kiểm tra giải mã thất bại, dừng lại: {relative}")
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(blob)
        os.replace(temporary, path)
        encrypted += 1
    print(f"Đã mã hóa {encrypted} tệp, bỏ qua {skipped} tệp đã mã hóa.")
    return 0


def check_all() -> int:
    plain, broken, ok = [], [], 0
    for path in _files():
        relative = path.relative_to(FACE_IMAGE_ROOT).as_posix()
        blob = path.read_bytes()
        if not face_image_crypto.is_encrypted(blob):
            plain.append(relative)
            continue
        try:
            face_image_crypto.decrypt(blob, relative)
            ok += 1
        except face_image_crypto.FaceImageCryptoError:
            broken.append(relative)
    print(f"Hợp lệ: {ok}; chưa mã hóa: {len(plain)}; không giải mã được: {len(broken)}.")
    for relative in plain[:10] + broken[:10]:
        print("  ", relative)
    return 1 if plain or broken else 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="chỉ kiểm tra, không thay đổi tệp")
    group.add_argument("--generate-key", action="store_true", help="in một khóa mới cho FACE_IMAGE_ENCRYPTION_KEY")
    args = parser.parse_args()
    if args.generate_key:
        print(face_image_crypto.generate_key())
        return 0
    if not FACE_IMAGE_ROOT.is_dir():
        print(f"Không có thư mục {FACE_IMAGE_ROOT}.")
        return 0
    return check_all() if args.check else encrypt_all()


if __name__ == "__main__":
    sys.exit(main())
