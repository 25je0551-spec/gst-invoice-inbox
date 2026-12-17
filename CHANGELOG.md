
# Changelog

All notable changes to GST Invoice Inbox are documented here.

## [0.1.0] - 2026-12-17

### Added
- Multi-client workspaces and financial-year management models.
- Staff authentication and client-level access restrictions.
- PDF and image document uploads.
- Digital PDF text extraction using PyMuPDF.
- Scanned document OCR using Tesseract.
- Structured invoice extraction using regex and optional Groq.
- GSTIN, supply, arithmetic and duplicate validation.
- Invoice review and approval workflow.
- Audit logging for invoice corrections and approvals.
- Purchase register CSV export.
- Monthly purchase register CSV export.
- Tally purchase voucher XML export.
- Dashboard with invoice processing statistics.
- Browser-based login, upload, invoice inbox and review interfaces.
- Export Center interface.
- Synthetic dataset containing 150 invoice PDFs and image variants.
- Automated tests for core validation, export and tenant-isolation functionality.
- Field-level extraction accuracy evaluation reports.

### Improved
- Responsive dashboard and invoice processing interfaces.
- Invoice document preview and editable extraction fields.
- Review status indicators and validation presentation.
- User navigation across application screens.

### Known Limitations
- Fresh installations require initial client and administrator provisioning.
- Scanned-document GSTIN recognition requires manual verification.
- Line-item editing is not available in the current review interface.
- Production deployment and security auditing are not yet complete.
- Tally XML compatibility should be verified against the target Tally installation.
