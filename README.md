# GST Invoice Inbox

A multi-client GST invoice management system designed for CA firms and accounting teams. It helps staff upload invoices, extract invoice information, validate GST details, review doubtful records, and export approved invoices.

## Features

- **Multi-client management:** Separate client workspaces and financial years.
- **Invoice uploads:** Support for PDF invoices and image-based documents.
- **OCR and extraction:** Extract invoice information from digital and scanned documents.
- **GST validation:** Validate GSTIN, place of supply, tax splits, arithmetic, and duplicate invoices.
- **Human review:** Review extracted invoice details and validation results before approval.
- **Exports:** Generate purchase register CSV, monthly purchase register CSV, and Tally XML.
- **Authentication:** Staff login, role-based permissions, and client-level access restrictions.
- **Audit logs:** Record important review and approval activities.

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Jinja2
- PyMuPDF
- Tesseract OCR
- Pydantic
- Pillow
- ReportLab
- Groq API (optional LLM-assisted extraction)

## Project Structure

```text
gst-invoice-inbox/
│
├── app/
│   ├── routers/
│   ├── services/
│   ├── templates/
│   ├── static/
│   ├── database.py
│   ├── dependencies.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   └── security.py
│
├── sample_data/
│   ├── pdfs/
│   ├── images/
│   └── manifest.csv
│
├── scripts/
├── storage/
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.14 (development environment used for this project)
- pip
- Tesseract OCR installed and available on your system PATH for scanned-document OCR
- Git (optional)

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd gst-invoice-inbox
```

Replace `<repository-url>` with the actual repository URL.

### 2. Create a virtual environment

Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file:

```powershell
Copy-Item .env.example .env
```

Configure the values in `.env`:

```dotenv
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
EXTRACTION_MODE=regex

SESSION_SECRET=replace_with_a_random_secret_of_at_least_32_characters
SESSION_HTTPS_ONLY=false
```

Generate a strong, unique session secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into `SESSION_SECRET`.

Keep `.env` private and never commit it to Git.

A Groq API key is only needed when using LLM-assisted extraction. Regex extraction can be used without it.

`SESSION_HTTPS_ONLY=false` is for local development. Set it to `true` when deploying behind HTTPS.

### 5. Run the application

```powershell
uvicorn app.main:app --reload
```

Open the application at:

http://127.0.0.1:8000

FastAPI API documentation:

http://127.0.0.1:8000/docs

The application creates its database tables during startup. The SQLite database is stored under `storage/`.

## Staff Accounts and Client Setup

The application uses client memberships to control which workspaces each staff member can access.

To create a staff account for an existing active client, run:

```powershell
python -m scripts.create_staff_user
```

The script asks for:

1. Full name
2. Email address
3. Existing active client ID
4. Role (`admin`, `staff`, or `reviewer`)
5. Password and confirmation

Passwords must contain at least 12 characters.

The account is assigned to the selected client. Additional client memberships are required to grant access to other client workspaces.

**Fresh-install limitation:** The current project does not yet provide an automated first-client and first-administrator setup flow. The staff creation script requires an existing active client, and the application's client-creation endpoint is currently disabled. A fresh database therefore needs initial workspace provisioning before normal staff account creation and use.

## Sample Data

The `sample_data/` directory contains synthetic invoice PDFs, image variants, and a manifest file for development and demonstration.

Use synthetic data during development. Do not upload real client invoices into an unapproved development environment.

## Storage and Security

- Local SQLite database: `storage/gst_inbox.db`
- Uploaded documents: `storage/uploads/`
- Environment secrets: `.env`
- Session authentication uses a secret key.
- Client access is restricted through staff-client memberships.
- Production deployments should use HTTPS and secure session cookies.
- Back up the database and uploaded documents together.

The `.gitignore` file excludes the local environment, database, and uploaded documents from Git.

## Using the Application

### 1. Login

Open the application in your browser:

http://127.0.0.1:8000

Sign in using an existing staff account.

### 2. Dashboard

The dashboard provides an overview of document processing, invoice statuses, approval progress and recent invoices.

Select a client and financial year to view workspace-specific information.

### 3. Upload Invoices

Navigate to Upload Invoices.

Select the client and financial year, choose PDF or image documents, and submit them.

The application supports up to 20 documents per upload batch.

### 4. Process Invoices

Open the Invoice Inbox.

Select an uploaded document and click Extract to process it.

The application extracts invoice information using the configured extraction mode and stores the resulting invoice record.

### 5. Review Invoices

Open the Review Queue to view invoices requiring attention.

Open an invoice to:

- View the original document.
- Inspect extracted invoice fields.
- Review GST validation results.
- Correct supported invoice fields.
- Save corrections and rerun validation.
- Approve invoices when validation requirements are satisfied.

### 6. Export Reports

Open Export Center from the dashboard.

Select the client and financial year using the dashboard filters, then choose the required export:

- Purchase Register (CSV)
- Monthly Purchase Register (CSV)
- Tally Purchase Vouchers (XML)

Exports follow the application's existing approval and export rules.

## Troubleshooting

### Application does not start

Make sure the virtual environment is activated and dependencies are installed.

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Check that the `.env` file exists and contains a valid session secret.

### Port 8000 is already in use

Start the application using another port:

```powershell
uvicorn app.main:app --reload --port 8001
```

Then open:

http://127.0.0.1:8001

### OCR is not working

Install Tesseract OCR separately and make sure its executable is available through the system PATH.

Restart the terminal after changing PATH.

The current OCR configuration uses the English language.

### Login fails

Check that:

- The email address is correct.
- The password is correct.
- The staff account is active.
- The account has been assigned to the required client.

The project does not currently provide a complete automated first-client setup flow for fresh installations.

### Invoice extraction fails

Check that:

- The uploaded file is supported.
- The document contains readable text.
- Tesseract is installed for scanned documents.
- The configured Groq API key is valid when using LLM extraction.

OCR results may contain character-recognition errors. Verify important invoice information against the original document, particularly GSTINs.

### Export buttons are disabled

Select a client and financial year in the dashboard filters, then click Apply Filters.

Return to Export Center and select the required download.

### Uploaded documents cannot be found

Check the local storage directory:

```text
storage/uploads/
```

Do not delete uploaded documents while the application is in use.

## Uninstalling the Application

1. Stop the running FastAPI server using `Ctrl + C`.
2. Deactivate the virtual environment:

```powershell
deactivate
```

3. Before removing the project, back up the database and uploaded documents.

The important persistent files are:

```text
storage/gst_inbox.db
storage/uploads/
```

4. Once the backup is confirmed, remove the project directory if you no longer need the application.

Deleting the project directory also removes its local database and uploaded documents unless they have been backed up separately.

## Current Limitations

This project is a development-stage application and should not yet be treated as a fully production-audited accounting system.

Automated extraction and GST validation results should be reviewed by a qualified person before accounting or filing decisions are made. Tally XML generation should also be tested against the target Tally installation before operational use.

## Disclaimer

This project is intended for demonstration, development, and evaluation using synthetic invoice data. It does not replace professional accounting or GST compliance review.
