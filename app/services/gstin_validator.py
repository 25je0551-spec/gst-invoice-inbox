
import re


# Base-36 character set
CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


# Current GST state/UT codes used by this validator.
# 97 represents Other Territory.
CURRENT_STATE_CODES = {
    "01", "02", "03", "04", "05", "06",
    "07", "08", "09", "10", "11", "12",
    "13", "14", "15", "16", "17", "18",
    "19", "20", "21", "22", "23", "24",
    "26", "27", "29", "30", "31", "32",
    "33", "34", "35", "36", "37", "38",
    "97",
}

# Historical codes retained for older invoice records.
LEGACY_STATE_CODES = {
    "25",  # Former Daman and Diu
    "28",  # Undivided Andhra Pradesh
}


# GSTIN structure:
# 2 digits + PAN + entity code + Z + checksum
GSTIN_PATTERN = re.compile(
    r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"
)


# ==========================================
# 1. NORMALIZE GSTIN
# ==========================================

def normalize_gstin(gstin: str) -> str:
    """
    Remove whitespace and standardize letter case.

    Important:
    Never convert O to 0 or I to 1 automatically.
    """

    return re.sub(
        r"\s+",
        "",
        gstin
    ).upper()


# ==========================================
# 2. CALCULATE CHECKSUM
# ==========================================

def calculate_gstin_checksum(first_14: str) -> str:
    """
    Calculate GSTIN check character.

    Uses base-36 modulo-36 Luhn-style algorithm.
    """

    value = first_14.upper()

    if len(value) != 14:

        raise ValueError(
            "GSTIN checksum requires exactly 14 characters."
        )

    total = 0

    for index, character in enumerate(value):

        if character not in CHARSET:

            raise ValueError(
                f"Invalid GSTIN character: {character}"
            )

        numeric_value = CHARSET.index(character)

        factor = 1 if index % 2 == 0 else 2

        product = numeric_value * factor

        # Add quotient and remainder in base 36
        total += (
            product // 36
            + product % 36
        )

    check_value = (
        36 - (total % 36)
    ) % 36

    return CHARSET[check_value]


# ==========================================
# 3. VERIFY CHECKSUM
# ==========================================

def verify_gstin_checksum(gstin: str) -> bool:

    if len(gstin) != 15:
        return False

    expected = calculate_gstin_checksum(
        gstin[:14]
    )

    return expected == gstin[14]


# ==========================================
# 4. VALIDATION RESULT HELPER
# ==========================================

def create_finding(
    rule_code: str,
    passed: bool,
    message: str,
    severity: str = "error",
    details: dict | None = None
) -> dict:

    return {
        "rule_code": rule_code,
        "severity": severity,
        "passed": passed,
        "message": message,
        "details": details or {}
    }


# ==========================================
# 5. MAIN GSTIN VALIDATOR
# ==========================================

def validate_gstin(
    raw_gstin: str | None
) -> list[dict]:
    """
    Validate GSTIN format, state code and checksum.

    Returns a list of validation findings.
    """

    findings = []

    # Check missing GSTIN
    if not raw_gstin or not raw_gstin.strip():

        findings.append(
            create_finding(
                rule_code="GSTIN_MISSING",
                passed=False,
                message="Supplier GSTIN is missing."
            )
        )

        return findings

    gstin = normalize_gstin(raw_gstin)

    # --------------------------------------
    # FORMAT VALIDATION
    # --------------------------------------

    if not GSTIN_PATTERN.fullmatch(gstin):

        findings.append(
            create_finding(
                rule_code="GSTIN_FORMAT",
                passed=False,
                message=(
                    "GSTIN format is invalid. "
                    "Expected 15 characters with "
                    "a valid state code, PAN structure, "
                    "entity code and reserved Z character."
                ),
                details={
                    "extracted_value": raw_gstin,
                    "normalized_value": gstin
                }
            )
        )

        return findings

    findings.append(
        create_finding(
            rule_code="GSTIN_FORMAT",
            passed=True,
            message="GSTIN has a valid structural format."
        )
    )

    # --------------------------------------
    # STATE CODE VALIDATION
    # --------------------------------------

    state_code = gstin[:2]

    if state_code in CURRENT_STATE_CODES:

        findings.append(
            create_finding(
                rule_code="GSTIN_STATE_CODE",
                passed=True,
                message=(
                    f"GSTIN state code {state_code} is recognized."
                ),
                details={
                    "state_code": state_code
                }
            )
        )

    elif state_code in LEGACY_STATE_CODES:

        findings.append(
            create_finding(
                rule_code="GSTIN_STATE_CODE",
                passed=True,
                severity="warning",
                message=(
                    f"GSTIN uses historical state code "
                    f"{state_code}. Verify the registration "
                    "period and jurisdiction."
                ),
                details={
                    "state_code": state_code,
                    "legacy": True
                }
            )
        )

    else:

        findings.append(
            create_finding(
                rule_code="GSTIN_STATE_CODE",
                passed=False,
                message=(
                    f"GSTIN contains unrecognized state code "
                    f"{state_code}."
                ),
                details={
                    "state_code": state_code
                }
            )
        )

    # --------------------------------------
    # CHECKSUM VALIDATION
    # --------------------------------------

    checksum_valid = verify_gstin_checksum(gstin)

    if checksum_valid:

        findings.append(
            create_finding(
                rule_code="GSTIN_CHECKSUM",
                passed=True,
                message="GSTIN checksum is valid."
            )
        )

    else:

        expected_checksum = calculate_gstin_checksum(
            gstin[:14]
        )

        findings.append(
            create_finding(
                rule_code="GSTIN_CHECKSUM",
                passed=False,
                message=(
                    "GSTIN checksum mismatch. "
                    f"Expected final character: "
                    f"{expected_checksum}; "
                    f"extracted final character: {gstin[-1]}."
                ),
                details={
                    "expected_checksum": expected_checksum,
                    "actual_checksum": gstin[-1]
                }
            )
        )

    return findings
