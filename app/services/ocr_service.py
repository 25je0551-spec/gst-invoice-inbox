
import re
import shutil
from pathlib import Path

import pymupdf as fitz
import pytesseract

from PIL import Image, ImageOps


# Common Tesseract installation path on Windows
WINDOWS_TESSERACT_PATH = Path(
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def configure_tesseract():
    """
    Locate the Tesseract executable.
    """

    executable = shutil.which("tesseract")

    if executable:
        pytesseract.pytesseract.tesseract_cmd = executable

    elif WINDOWS_TESSERACT_PATH.exists():
        pytesseract.pytesseract.tesseract_cmd = str(
            WINDOWS_TESSERACT_PATH
        )

    else:
        raise RuntimeError(
            "Tesseract OCR was not found. "
            "Install it and add it to Windows PATH."
        )


def preprocess_image(image: Image.Image) -> Image.Image:
    """
    Prepare an image to improve OCR recognition.
    """

    # Convert to grayscale
    processed = ImageOps.grayscale(image)

    # Improve contrast
    processed = ImageOps.autocontrast(processed)

    # Upscale small images for better character recognition
    target_width = 1600

    if processed.width < target_width:

        scale = target_width / processed.width

        new_size = (
            target_width,
            int(processed.height * scale)
        )

        processed = processed.resize(
            new_size,
            Image.Resampling.LANCZOS
        )

    return processed


def recognize_image(image: Image.Image) -> str:
    """
    Run Tesseract on a PIL image.
    """

    configure_tesseract()

    processed = preprocess_image(image)

    text = pytesseract.image_to_string(
        processed,
        lang="eng",
        config="--oem 3 --psm 6"
    )

    return text.strip()


def extract_image_text(image_path: Path) -> str:
    """
    Extract text from JPG, JPEG or PNG.
    """

    try:

        with Image.open(image_path) as image:

            # Fully load the image before closing the file
            image.load()

            return recognize_image(image)

    except Exception as exc:

        raise ValueError(
            f"Image OCR failed: {exc}"
        ) from exc


def extract_pdf_text_with_ocr(pdf_path: Path) -> tuple[str, str]:
    """
    Extract text from digital and scanned PDFs.

    Digital pages:
        Use PyMuPDF.

    Scanned pages:
        Convert page into an image and use Tesseract.

    Returns:
        (extracted_text, extraction_method)
    """

    page_texts = []
    methods = []

    try:

        with fitz.open(pdf_path) as pdf:

            if pdf.needs_pass:
                raise ValueError(
                    "Password-protected PDFs are not supported."
                )

            if pdf.page_count == 0:
                raise ValueError(
                    "PDF contains no pages."
                )

            for page in pdf:

                # First attempt normal PDF text extraction
                text = page.get_text("text").strip() # type: ignore

                # Count non-whitespace characters
                meaningful_chars = len(
                    re.sub(r"\s+", "", text)
                )

                if meaningful_chars >= 30:

                    page_texts.append(text)
                    methods.append("pdf_text")

                else:

                    # No usable text layer; apply OCR
                    pix = page.get_pixmap(
                        matrix=fitz.Matrix(
                            300 / 72,
                            300 / 72
                        ),
                        alpha=False
                    )

                    image = Image.frombytes(
                        "RGB",
                        [pix.width, pix.height], # type: ignore
                        pix.samples
                    )

                    page_ocr = recognize_image(image)

                    page_texts.append(page_ocr)
                    methods.append("tesseract_ocr")

    except ValueError:
        raise

    except Exception as exc:

        raise ValueError(
            f"PDF extraction failed: {exc}"
        ) from exc

    extracted_text = "\n\n".join(page_texts).strip()

    if not extracted_text:
        raise ValueError(
            "No readable text was found in the PDF."
        )

    unique_methods = set(methods)

    if unique_methods == {"pdf_text"}:
        extraction_method = "pdf_text"

    elif unique_methods == {"tesseract_ocr"}:
        extraction_method = "tesseract_ocr"

    else:
        extraction_method = "mixed_pdf_text_ocr"

    return extracted_text, extraction_method


def extract_document_text(
    file_path: Path
) -> tuple[str, str]:
    """
    Main entry point for document extraction.

    Supported:
        PDF
        JPG
        JPEG
        PNG
    """

    extension = file_path.suffix.lower()

    if not file_path.is_file():

        raise ValueError(
            "Document file does not exist."
        )

    if extension == ".pdf":

        return extract_pdf_text_with_ocr(file_path)

    if extension in {".jpg", ".jpeg", ".png"}:

        text = extract_image_text(file_path)

        if not text:
            raise ValueError(
                "No readable text found in the image."
            )

        return text, "tesseract_ocr"

    raise ValueError(
        f"Unsupported document format: {extension}"
    )
