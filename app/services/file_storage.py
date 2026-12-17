
import hashlib
import os
import uuid
import warnings

from pathlib import Path

import pymupdf as fitz
from PIL import Image, UnidentifiedImageError
from fastapi import HTTPException, UploadFile


# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
CHUNK_SIZE = 1024 * 1024          # 1 MB
MAX_IMAGE_PIXELS = 40_000_000
MAX_PDF_PAGES = 100

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png"
}

MIME_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png"
}


# ==========================================
# FILE CONTENT VALIDATION
# ==========================================

def verify_uploaded_file(
    file_path: Path,
    extension: str
):
    """
    Verify the actual file content.

    Do not trust the filename or browser MIME type.
    """

    if extension == ".pdf":

        # Check PDF signature
        with file_path.open("rb") as file:
            header = file.read(1024)

        if b"%PDF-" not in header:
            raise HTTPException(
                status_code=415,
                detail="Uploaded file is not a valid PDF."
            )

        try:

            with fitz.open(file_path) as pdf:

                if pdf.needs_pass:
                    raise HTTPException(
                        status_code=415,
                        detail="Password-protected PDFs are not supported."
                    )

                if pdf.page_count == 0:
                    raise HTTPException(
                        status_code=400,
                        detail="PDF contains no pages."
                    )

                if pdf.page_count > MAX_PDF_PAGES:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF exceeds the 100-page limit."
                    )

        except HTTPException:
            raise

        except Exception as exc:
            raise HTTPException(
                status_code=415,
                detail="PDF is corrupted or unreadable."
            ) from exc

    else:

        expected_formats = {
            ".jpg": "JPEG",
            ".jpeg": "JPEG",
            ".png": "PNG"
        }

        try:

            with warnings.catch_warnings():

                warnings.simplefilter(
                    "error",
                    Image.DecompressionBombWarning
                )

                with Image.open(file_path) as image:

                    if image.format != expected_formats[extension]:
                        raise HTTPException(
                            status_code=415,
                            detail="File content does not match its extension."
                        )

                    if image.width * image.height > MAX_IMAGE_PIXELS:
                        raise HTTPException(
                            status_code=413,
                            detail="Image resolution exceeds the allowed limit."
                        )

                    image.verify()

        except HTTPException:
            raise

        except (
            UnidentifiedImageError,
            OSError,
            Image.DecompressionBombWarning,
            Image.DecompressionBombError
        ) as exc:

            raise HTTPException(
                status_code=415,
                detail="Image is corrupted or unreadable."
            ) from exc


# ==========================================
# SAVE UPLOADED DOCUMENT
# ==========================================

async def save_document_upload(
    upload: UploadFile,
    target_dir: Path
) -> dict:

    filename = upload.filename or ""

    # Sanitize the original filename
    original_filename = (
        filename.replace("\\", "/")
        .split("/")[-1]
        .strip()
    )

    if not original_filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    original_filename = original_filename[:255]

    extension = Path(original_filename).suffix.lower()

    # Check allowed extension
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Only PDF, JPG, JPEG and PNG files are supported."
        )

    file_id = uuid.uuid4().hex

    target_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    temp_path = target_dir / f".{file_id}.tmp"

    final_path = target_dir / f"{file_id}{extension}"

    sha256 = hashlib.sha256()

    total_size = 0

    try:

        # Stream the upload to disk
        with temp_path.open("wb") as output:

            while True:

                chunk = await upload.read(CHUNK_SIZE)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds the 10 MB limit."
                    )

                sha256.update(chunk)

                output.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty."
            )

        # Verify actual file contents
        verify_uploaded_file(
            temp_path,
            extension
        )

        # Move completed file to its final location
        os.replace(
            temp_path,
            final_path
        )

        relative_path = final_path.relative_to(
            BASE_DIR
        )

        return {
            "original_filename": original_filename,
            "stored_path": relative_path.as_posix(),
            "absolute_path": final_path,
            "mime_type": MIME_TYPES[extension],
            "file_size_bytes": total_size,
            "sha256": sha256.hexdigest()
        }

    except Exception:

        temp_path.unlink(missing_ok=True)

        raise

    finally:

        await upload.close()
