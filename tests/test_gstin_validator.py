
import pytest

from app.services.gstin_validator import (
    calculate_gstin_checksum,
    normalize_gstin,
    validate_gstin,
    verify_gstin_checksum,
)


# Known checksum example
VALID_GSTIN = "27AAACR5055K1Z7"


def get_finding(findings, rule_code):

    return next(
        item for item in findings
        if item["rule_code"] == rule_code
    )


# ==========================================
# 1. VALID GSTIN
# ==========================================

def test_valid_gstin():

    findings = validate_gstin(VALID_GSTIN)

    assert all(item["passed"] for item in findings)

    assert get_finding(
        findings, "GSTIN_FORMAT"
    )["passed"] is True

    assert get_finding(
        findings, "GSTIN_CHECKSUM"
    )["passed"] is True


# ==========================================
# 2. INVALID CHECKSUM
# ==========================================

def test_invalid_checksum():

    invalid_gstin = VALID_GSTIN[:-1] + "8"

    findings = validate_gstin(invalid_gstin)

    checksum = get_finding(
        findings, "GSTIN_CHECKSUM"
    )

    assert checksum["passed"] is False

    assert "checksum mismatch" in (
        checksum["message"].lower()
    )


# ==========================================
# 3. INVALID LENGTH
# ==========================================

def test_invalid_length():

    findings = validate_gstin(
        "27AAACR5055K1Z"
    )

    format_result = get_finding(
        findings, "GSTIN_FORMAT"
    )

    assert format_result["passed"] is False

    # Checksum must not be evaluated for malformed input.
    assert not any(
        item["rule_code"] == "GSTIN_CHECKSUM"
        for item in findings
    )


# ==========================================
# 4. OCR CONFUSION: O INSTEAD OF 0
# ==========================================

def test_ocr_zero_confused_with_letter_o():

    gstin = "O9AAACR5055K1Z7"

    findings = validate_gstin(gstin)

    format_result = get_finding(
        findings, "GSTIN_FORMAT"
    )

    assert format_result["passed"] is False

    assert "O9" in format_result["details"]["extracted_value"]


# ==========================================
# 5. INVALID STATE CODE
# ==========================================

def test_invalid_state_code():

    first_14 = "00AAACR5055K1Z"

    gstin = first_14 + calculate_gstin_checksum(first_14)

    findings = validate_gstin(gstin)

    state_result = get_finding(
        findings, "GSTIN_STATE_CODE"
    )

    assert state_result["passed"] is False


# ==========================================
# 6. LEGACY STATE CODE
# ==========================================

def test_legacy_state_code_warning():

    first_14 = "25AAACR5055K1Z"

    gstin = first_14 + calculate_gstin_checksum(first_14)

    findings = validate_gstin(gstin)

    state_result = get_finding(
        findings, "GSTIN_STATE_CODE"
    )

    assert state_result["passed"] is True

    assert state_result["severity"] == "warning"


# ==========================================
# 7. MISSING GSTIN
# ==========================================

def test_missing_gstin():

    findings = validate_gstin(None)

    assert len(findings) == 1

    assert findings[0]["rule_code"] == "GSTIN_MISSING"

    assert findings[0]["passed"] is False


# ==========================================
# 8. LOWERCASE NORMALIZATION
# ==========================================

def test_lowercase_gstin():

    assert normalize_gstin(
        VALID_GSTIN.lower()
    ) == VALID_GSTIN


# ==========================================
# 9. CHECKSUM CALCULATION
# ==========================================

def test_known_checksum_calculation():

    assert (
        calculate_gstin_checksum(
            "27AAACR5055K1Z"
        ) == "7"
    )


# ==========================================
# 10. CHECKSUM VERIFICATION
# ==========================================

def test_verify_checksum():

    assert verify_gstin_checksum(
        VALID_GSTIN
    ) is True


def test_wrong_checksum_verification():

    assert verify_gstin_checksum(
        VALID_GSTIN[:-1] + "8"
    ) is False


# ==========================================
# 11. WHITESPACE HANDLING
# ==========================================

def test_gstin_with_whitespace():

    formatted = "27 AAACR 5055K 1Z7"

    findings = validate_gstin(formatted)

    assert all(item["passed"] for item in findings)


# ==========================================
# 12. INVALID PAN STRUCTURE
# ==========================================

def test_invalid_pan_structure():

    gstin = "27AAAA1234551Z7"

    findings = validate_gstin(gstin)

    format_result = get_finding(
        findings, "GSTIN_FORMAT"
    )

    assert format_result["passed"] is False
