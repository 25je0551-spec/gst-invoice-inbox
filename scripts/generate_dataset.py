
import csv
import random
import shutil

from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import fitz

from PIL import (
    Image,
    ImageDraw,
    ImageEnhance,
    ImageFilter,
)

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

SAMPLE_DIR = BASE_DIR / "sample_data"
PDF_DIR = SAMPLE_DIR / "pdfs"
IMAGE_DIR = SAMPLE_DIR / "images"

MANIFEST_PATH = SAMPLE_DIR / "manifest.csv"

SEED = 20261211

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

STATE_NAMES = {
    "09": "Uttar Pradesh",
    "27": "Maharashtra",
}

SUPPLIER_NAMES = [
    "Aster Components Pvt Ltd",
    "Vertex Industrial Supplies",
    "Nova Electronics Pvt Ltd",
    "Prime Trading Company",
    "Orion Manufacturing Ltd",
    "Apex Engineering Works",
    "Bluepeak Technologies",
    "Zenith Hardware Pvt Ltd",
]

DESCRIPTIONS = [
    "Electronic Components",
    "Industrial Bearings",
    "Computer Equipment",
    "Electrical Equipment",
    "Steel Fasteners",
    "Office Furniture",
    "Power Supply Units",
    "Industrial Machinery",
]

HSN_CODES = [
    "8542",
    "8482",
    "8471",
    "8504",
    "7318",
    "9403",
]

MANIFEST_COLUMNS = [
    "document_id",
    "pdf_filename",
    "image_filename",
    "supplier_name",
    "supplier_gstin",
    "recipient_gstin",
    "invoice_number",
    "invoice_date",
    "place_of_supply_state_code",
    "taxable_value",
    "cgst_amount",
    "sgst_amount",
    "igst_amount",
    "cess_amount",
    "total_amount",
    "description",
    "hsn_sac",
    "quantity",
    "unit_price",
    "expected_valid",
    "expected_error_code",
    "expected_error_subtype",
    "expected_error_detail",
    "duplicate_of_document_id",
]


# ==========================================
# FINANCIAL HELPERS
# ==========================================

def money(value: Decimal) -> Decimal:

    return value.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def money_text(value: Decimal) -> str:

    return f"{money(value):.2f}"


def number_text(value: Decimal) -> str:

    return f"{value.normalize():f}"


# ==========================================
# GSTIN CHECKSUM GENERATOR
# ==========================================

def gstin_checksum(first_14: str) -> str:
    """
    Generate the base-36 GSTIN check character.

    Uses alternating weights 1 and 2.
    """

    if len(first_14) != 14:
        raise ValueError(
            "GSTIN base must contain exactly 14 characters."
        )

    total = 0

    for index, char in enumerate(first_14):

        value = CHARS.index(char)

        factor = 1 if index % 2 == 0 else 2

        product = value * factor

        total += (
            product // 36
            + product % 36
        )

    check_value = (36 - (total % 36)) % 36

    return CHARS[check_value]


def make_gstin(
    state_code: str,
    serial: int
) -> str:
    """
    Generate a fictional, checksum-valid GSTIN.

    PAN-like portion:
    ABCCA0001Z

    These identifiers are synthetic and do not
    represent actual registered taxpayers.
    """

    pan = f"ABCCA{serial:04d}Z"

    base = f"{state_code}{pan}1Z"

    return base + gstin_checksum(base)


def corrupt_gstin_checksum(gstin: str) -> str:
    """
    Change only the final checksum character.
    """

    current = CHARS.index(gstin[-1])

    wrong_character = CHARS[
        (current + 1) % 36
    ]

    return gstin[:14] + wrong_character


def checksum_is_valid(gstin: str) -> bool:

    if len(gstin) != 15:
        return False

    if any(char not in CHARS for char in gstin):
        return False

    return (
        gstin_checksum(gstin[:14]) == gstin[-1]
    )


# ==========================================
# CREATE INVOICE DATA
# ==========================================

def create_invoice_data(
    sequence: int,
    category: str,
    subcategory: str | None = None
) -> dict:

    rng = random.Random(SEED + sequence)

    # Generate supplier identity
    supplier_name = (
        SUPPLIER_NAMES[
            (sequence - 1) % len(SUPPLIER_NAMES)
        ]
        + f" {sequence:03d}"
    )

    supplier_gstin = make_gstin(
        "09",
        sequence
    )

    # Introduce checksum error
    if category == "GSTIN_CHECKSUM_INVALID":

        supplier_gstin = corrupt_gstin_checksum(
            supplier_gstin
        )

    # Determine intra-state/inter-state supply
    if category == "CLEAN" and sequence % 4 == 0:
        place_of_supply = "27"
    else:
        place_of_supply = "09"

    recipient_serial = (
        9002 if place_of_supply == "27" else 9001
    )

    recipient_gstin = make_gstin(
        place_of_supply,
        recipient_serial
    )

    # Generate invoice number
    invoice_number = (
        f"SYN/2026-27/{sequence:04d}"
    )

    # Generate invoice date within FY 2026-27
    invoice_date = (
        date(2026, 4, 1)
        + timedelta(days=rng.randint(0, 364))
    )

    # Generate a simple line item
    quantity = Decimal(
        rng.choice([1, 2, 5, 10])
    )

    unit_price = Decimal(
        rng.choice([
            250, 375, 500, 750,
            1200, 1800, 2400
        ])
    )

    taxable_value = quantity * unit_price

    # Default tax values
    cgst = Decimal("0.00")
    sgst = Decimal("0.00")
    igst = Decimal("0.00")
    cess = Decimal("0.00")

    if place_of_supply == "09":

        # Same state: CGST + SGST
        cgst = money(taxable_value * Decimal("0.09"))
        sgst = money(taxable_value * Decimal("0.09"))

    else:

        # Different states: IGST
        igst = money(taxable_value * Decimal("0.18"))

    error_detail = "No planted error"

    # ======================================
    # PLANT TAX SPLIT ERRORS
    # ======================================

    if category == "TAX_SPLIT_MISMATCH":

        if subcategory == "INTRASTATE_SPLIT_UNEQUAL":

            cgst = money(
                taxable_value * Decimal("0.12")
            )

            sgst = money(
                taxable_value * Decimal("0.06")
            )

            igst = Decimal("0.00")

            error_detail = "CGST and SGST are unequal for an intra-state supply."

        elif subcategory == "INTRASTATE_IGST_USED":

            cgst = Decimal("0.00")
            sgst = Decimal("0.00")

            igst = money(
                taxable_value * Decimal("0.18")
            )

            error_detail = "IGST used despite supplier state and place of supply both being 09."

    # ======================================
    # CALCULATE INVOICE TOTAL
    # ======================================

    correct_total = money(
        taxable_value + cgst + sgst + igst + cess
    )

    invoice_total = correct_total

    # Plant wrong invoice total
    if category == "INVOICE_TOTAL_MISMATCH":

        invoice_total = correct_total + Decimal("100.00")

        error_detail = (
            "Invoice total is overstated by Rs. 100.00."
        )

    # Error descriptions
    if category == "GSTIN_CHECKSUM_INVALID":

        error_detail = "Supplier GSTIN has an intentionally incorrect checksum."

    elif category == "INVOICE_TOTAL_MISMATCH":

        error_detail = "Invoice total differs from taxable value plus tax and cess."

    # Determine whether the invoice is expected to pass
    expected_valid = category == "CLEAN"

    # Build structured record
    return {

        "supplier_name": supplier_name,

        "supplier_gstin": supplier_gstin,

        "recipient_gstin": recipient_gstin,

        "invoice_number": invoice_number,

        "invoice_date": invoice_date.strftime("%d-%m-%Y"),

        "place_of_supply_state_code": place_of_supply,

        "taxable_value": money_text(taxable_value),

        "cgst_amount": money_text(cgst),

        "sgst_amount": money_text(sgst),

        "igst_amount": money_text(igst),

        "cess_amount": money_text(cess),

        "total_amount": money_text(invoice_total),

        "description": rng.choice(DESCRIPTIONS),

        "hsn_sac": rng.choice(HSN_CODES),

        "quantity": number_text(quantity),

        "unit_price": money_text(unit_price),

        "expected_valid": str(expected_valid).lower(),

        "expected_error_code": (
            "NONE" if category == "CLEAN" else category
        ),
        "expected_error_subtype": subcategory or "",

        "expected_error_detail": error_detail,

        "duplicate_of_document_id": "",

    }


# ==========================================
# GENERATE PDF INVOICE
# ==========================================

def generate_pdf(
    output_path: Path,
    data: dict
):

    pdf = canvas.Canvas(
        str(output_path),
        pagesize=A4,
        pageCompression=1,
        invariant=1
    )

    pdf.setTitle("Synthetic GST Tax Invoice")

    pdf.setAuthor("GST Invoice Inbox Synthetic Dataset")

    lines = [

        "TAX INVOICE",

        f"Supplier Name: {data['supplier_name']}",

        f"Supplier GSTIN: {data['supplier_gstin']}",

        f"Recipient GSTIN: {data['recipient_gstin']}",

        f"Invoice Number: {data['invoice_number']}",

        f"Invoice Date: {data['invoice_date']}",

        (
            "Place of Supply: "
            f"{data['place_of_supply_state_code']} - "
            f"{STATE_NAMES[data['place_of_supply_state_code']]}"
        ),

        f"Description: {data['description']}",

        f"HSN: {data['hsn_sac']}",

        f"Quantity: {data['quantity']}",

        f"Unit Price: {data['unit_price']}",

        f"Taxable Value: {data['taxable_value']}",

        f"CGST: {data['cgst_amount']}",

        f"SGST: {data['sgst_amount']}",

        f"IGST: {data['igst_amount']}",

        f"Cess: {data['cess_amount']}",

        f"TOTAL AMOUNT: {data['total_amount']}",

    ]

    y = 800

    for line in lines:

        if line == "TAX INVOICE":

            pdf.setFont("Helvetica-Bold", 16)

        else:

            pdf.setFont("Helvetica", 10)

        pdf.drawString(55, y, line)

        y -= 27

    pdf.setFont("Helvetica-Oblique", 8)

    pdf.drawString(
        55,
        35,
        "Synthetic invoice. Not valid for accounting or tax filing."
    )

    pdf.save()


# ==========================================
# CREATE PHOTOGRAPHED-STYLE IMAGE
# ==========================================

def create_photo_variant(
    pdf_path: Path,
    image_path: Path,
    seed: int
):
    """
    Convert the PDF page into a simulated phone photograph.

    Adds:
    - Slight camera rotation
    - Off-white background
    - Page shadow
    - Mild brightness/contrast variation
    - Subtle blur and image noise
    """

    rng = random.Random(seed)

    # Render the first PDF page
    with fitz.open(pdf_path) as pdf:

        page = pdf.load_page(0)

        pix = page.get_pixmap(
            matrix=fitz.Matrix(1.4, 1.4),
            alpha=False
        )

        paper = Image.frombytes(
            "RGB",
            [pix.width, pix.height], # type: ignore
            pix.samples
        )

    paper.thumbnail((1000, 1400))

    # Slight camera rotation
    paper = paper.rotate(
        rng.uniform(-3.0, 3.0),
        resample=Image.Resampling.BICUBIC,
        expand=True,
        fillcolor=(246, 244, 237)
    )

    margin = 45

    canvas_size = (
        paper.width + margin * 2,
        paper.height + margin * 2
    )

    # Warm desk/background
    background = Image.new(
        "RGBA",
        canvas_size,
        (226, 223, 215, 255)
    )

    # Create paper shadow
    shadow_layer = Image.new(
        "RGBA",
        canvas_size,
        (0, 0, 0, 0)
    )

    draw = ImageDraw.Draw(shadow_layer)

    draw.rounded_rectangle(
        (
            margin + 8,
            margin + 10,
            margin + paper.width + 8,
            margin + paper.height + 10
        ),
        radius=8,
        fill=(30, 30, 30, 65)
    )

    shadow_layer = shadow_layer.filter(
        ImageFilter.GaussianBlur(13)
    )

    background = Image.alpha_composite(
        background,
        shadow_layer
    )

    background.alpha_composite(
        paper.convert("RGBA"),
        (margin, margin)
    )

    photo = background.convert("RGB")

    # Simulate camera exposure
    photo = ImageEnhance.Brightness(photo).enhance(
        rng.uniform(0.90, 1.04)
    )

    photo = ImageEnhance.Contrast(photo).enhance(
        rng.uniform(0.93, 1.08)
    )

    if rng.random() < 0.6:

        photo = photo.filter(
            ImageFilter.GaussianBlur(
                radius=0.35
            )
        )

    # Add subtle image noise
    noise = Image.effect_noise(
        photo.size,
        3.5
    ).convert("RGB")

    photo = Image.blend(
        photo,
        noise,
        0.015
    )

    image_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    photo.save(
        image_path,
        format="JPEG",
        quality=88,
        optimize=True
    )


# ==========================================
# MANIFEST ROW
# ==========================================

def manifest_row(
    document_id: str,
    pdf_filename: str,
    image_filename: str,
    data: dict
) -> dict:

    row = {
        "document_id": document_id,
        "pdf_filename": pdf_filename,
        "image_filename": image_filename,
    }

    row.update(data)

    return row


# ==========================================
# MAIN DATASET GENERATOR
# ==========================================

def generate_dataset():

    PDF_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    IMAGE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Remove only previously generated SYN files.
    for folder, extension in [
        (PDF_DIR, ".pdf"),
        (IMAGE_DIR, ".jpg")
    ]:

        for file in folder.glob(f"SYN-*{extension}"):

            file.unlink()

    rows = []

    original_pdf_paths = {}

    original_clean_rows = {}

    # --------------------------------------
    # 80 CLEAN INVOICES
    # --------------------------------------

    specifications = []

    for i in range(1, 81):

        specifications.append(
            ("CLEAN", i, None)
        )

    # --------------------------------------
    # 20 INVALID GSTIN CHECKSUMS
    # --------------------------------------

    for i in range(81, 101):

        specifications.append(
            ("GSTIN_CHECKSUM_INVALID", i, None)
        )

    # --------------------------------------
    # 20 TAX SPLIT ERRORS
    # --------------------------------------

    for i in range(101, 121):

        subcategory = (
            "INTRASTATE_SPLIT_UNEQUAL"
            if i <= 110
            else "INTRASTATE_IGST_USED"
        )

        specifications.append(
            ("TAX_SPLIT_MISMATCH", i, subcategory)
        )

    # --------------------------------------
    # 20 WRONG TOTALS
    # --------------------------------------

    for i in range(121, 141):

        specifications.append(
            ("INVOICE_TOTAL_MISMATCH", i, None)
        )

    # --------------------------------------
    # GENERATE THE FIRST 140 DOCUMENTS
    # --------------------------------------

    for sequence, specification in enumerate(
        specifications,
        start=1
    ):

        category, serial, subcategory = specification

        document_id = f"SYN-{sequence:04d}"

        pdf_filename = f"{document_id}.pdf"

        image_filename = f"{document_id}.jpg"

        pdf_path = PDF_DIR / pdf_filename

        image_path = IMAGE_DIR / image_filename

        data = create_invoice_data(
            serial,
            category,
            subcategory
        )

        generate_pdf(
            pdf_path,
            data
        )

        create_photo_variant(
            pdf_path,
            image_path,
            seed=SEED + sequence
        )

        row = manifest_row(
            document_id,
            pdf_filename,
            image_filename,
            data
        )

        rows.append(row)

        original_pdf_paths[document_id] = pdf_path

        if category == "CLEAN" and sequence <= 10:

            original_clean_rows[document_id] = row.copy()

    # --------------------------------------
    # GENERATE 10 DUPLICATE DOCUMENTS
    # --------------------------------------

    for index in range(1, 11):

        duplicate_sequence = 140 + index

        duplicate_id = f"SYN-{duplicate_sequence:04d}"

        original_id = f"SYN-{index:04d}"

        pdf_filename = f"{duplicate_id}.pdf"

        image_filename = f"{duplicate_id}.jpg"

        pdf_path = PDF_DIR / pdf_filename

        image_path = IMAGE_DIR / image_filename

        original_path = original_pdf_paths[original_id]

        # Exact copy of the original PDF.
        shutil.copyfile(
            original_path,
            pdf_path
        )

        # Create another photograph-style version.
        create_photo_variant(
            pdf_path,
            image_path,
            seed=SEED + duplicate_sequence
        )

        row = original_clean_rows[original_id].copy()

        row.update({

            "document_id": duplicate_id,

            "pdf_filename": pdf_filename,

            "image_filename": image_filename,

            "expected_valid": "false",

            "expected_error_code": "DUPLICATE_INVOICE",

            "expected_error_detail": (
                f"Duplicate of document {original_id}; "
                "same supplier GSTIN and invoice number."
            ),

            "duplicate_of_document_id": original_id,

        })

        rows.append(row)

    # --------------------------------------
    # WRITE CSV MANIFEST
    # --------------------------------------

    with MANIFEST_PATH.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=MANIFEST_COLUMNS
        )

        writer.writeheader()

        writer.writerows(rows)

    # --------------------------------------
    # DATASET SELF-CHECKS
    # --------------------------------------

    assert len(rows) == 150

    assert len(list(PDF_DIR.glob("SYN-*.pdf"))) == 150

    assert len(list(IMAGE_DIR.glob("SYN-*.jpg"))) == 150

    for row in rows:

        checksum_valid = checksum_is_valid(
            row["supplier_gstin"]
        )

        expected_invalid_checksum = (
            row["expected_error_code"]
            == "GSTIN_CHECKSUM_INVALID"
        )

        if expected_invalid_checksum:

            assert not checksum_valid, (
                f"Expected invalid GSTIN: {row['document_id']}"
            )

        else:

            assert checksum_valid, (
                f"Unexpected invalid GSTIN: {row['document_id']}"
            )

    # Ensure duplicate PDFs have identical bytes.
    for index in range(1, 11):

        original_id = f"SYN-{index:04d}"

        duplicate_id = f"SYN-{140 + index:04d}"

        assert (
            original_pdf_paths[original_id].read_bytes()
            == (PDF_DIR / f"{duplicate_id}.pdf").read_bytes()
        )

    # --------------------------------------
    # PRINT GENERATION SUMMARY
    # --------------------------------------

    counts = Counter(
        row["expected_error_code"]
        for row in rows
    )

    print("\n====================================")
    print("GST SYNTHETIC DATASET GENERATED")
    print("====================================")

    print(f"PDF documents : {len(rows)}")

    print(
        f"Image documents: "
        f"{len(list(IMAGE_DIR.glob('SYN-*.jpg')))}"
    )

    print(f"Manifest       : {MANIFEST_PATH}")

    print("\nError distribution:")

    for category, count in sorted(counts.items()):

        print(f"{category:30s}: {count}")

    print("\nAll dataset self-checks passed.")

    print("====================================\n")


if __name__ == "__main__":

    generate_dataset()
