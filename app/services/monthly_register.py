
from calendar import month_name
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


ZERO = Decimal("0.00")
CENT = Decimal("0.01")

MONEY_FIELDS = [
    "taxable_value",
    "cgst_amount",
    "sgst_amount",
    "igst_amount",
    "cess_amount",
    "total_amount",
]


def to_money(value) -> Decimal:

    if value is None:
        raise ValueError(
            "Approved invoice has a missing monetary field."
        )

    return Decimal(str(value)).quantize(
        CENT,
        rounding=ROUND_HALF_UP
    )


def iter_months(start_date: date, end_date: date):
    """
    Yield every month between the financial-year dates.
    """

    current_year = start_date.year
    current_month = start_date.month

    while (
        (current_year, current_month)
        <= (end_date.year, end_date.month)
    ):

        yield (
            current_year,
            current_month
        )

        if current_month == 12:
            current_year += 1
            current_month = 1

        else:
            current_month += 1


def create_empty_totals():

    return {
        "invoice_count": 0,
        "taxable_value": ZERO,
        "cgst_amount": ZERO,
        "sgst_amount": ZERO,
        "igst_amount": ZERO,
        "cess_amount": ZERO,
        "total_amount": ZERO,
    }


def build_monthly_purchase_register(
    invoices: list,
    start_date: date,
    end_date: date
) -> dict:
    """
    Build a full financial-year monthly purchase register.

    Only approved invoices should be supplied.

    Returns:
        monthly_summary
        grand_totals
        invoice_details
    """

    if end_date < start_date:
        raise ValueError(
            "Financial year end date cannot precede its start date."
        )

    # --------------------------------------
    # 1. CREATE MONTH BUCKETS
    # --------------------------------------

    monthly_data = {}

    for year, month in iter_months(
        start_date,
        end_date
    ):

        key = f"{year:04d}-{month:02d}"

        monthly_data[key] = create_empty_totals()

    grand_totals = create_empty_totals()

    invoice_details = []

    # --------------------------------------
    # 2. PROCESS APPROVED INVOICES
    # --------------------------------------

    for invoice in invoices:

        if invoice.review_status != "approved":

            raise ValueError(
                f"Invoice {invoice.id} is not approved."
            )

        if invoice.invoice_date is None:

            raise ValueError(
                f"Invoice {invoice.id} has no invoice date. "
                "Cannot assign it to a reporting month."
            )

        if not (
            start_date <= invoice.invoice_date <= end_date
        ):

            raise ValueError(
                f"Invoice {invoice.id} date "
                f"{invoice.invoice_date} is outside "
                "the selected financial year."
            )

        month_key = (
            invoice.invoice_date.strftime("%Y-%m")
        )

        # ----------------------------------
        # 3. VALIDATE MONETARY DATA
        # ----------------------------------

        amounts = {}

        for field in MONEY_FIELDS:

            amounts[field] = to_money(
                getattr(invoice, field)
            )

        # ----------------------------------
        # 4. UPDATE MONTHLY TOTALS
        # ----------------------------------

        monthly = monthly_data[month_key]

        monthly["invoice_count"] += 1

        grand_totals["invoice_count"] += 1

        for field, value in amounts.items():

            monthly[field] += value

            grand_totals[field] += value

        # ----------------------------------
        # 5. ADD INVOICE DETAIL
        # ----------------------------------

        invoice_details.append({

            "invoice_id": invoice.id,

            "month": (
                month_name[invoice.invoice_date.month]
                + " "
                + str(invoice.invoice_date.year)
            ),

            "invoice_number": invoice.invoice_number,

            "invoice_date": invoice.invoice_date,

            "supplier_name": invoice.supplier_name,

            "supplier_gstin": invoice.supplier_gstin,

            "place_of_supply_state_code": (
                invoice.place_of_supply_state_code
            ),

            **amounts

        })

    # --------------------------------------
    # 6. BUILD MONTHLY SUMMARY
    # --------------------------------------

    monthly_summary = []

    for key, totals in monthly_data.items():

        year, month = map(
            int,
            key.split("-")
        )

        monthly_summary.append({

            "period": (
                month_name[month]
                + " "
                + str(year)
            ),

            "period_key": key,

            **totals

        })

    # --------------------------------------
    # 7. SORT INVOICE DETAILS
    # --------------------------------------

    invoice_details.sort(
        key=lambda item: (
            item["invoice_date"],
            item["invoice_id"]
        )
    )

    return {

        "monthly_summary": monthly_summary,

        "grand_totals": grand_totals,

        "invoice_details": invoice_details,

    }
