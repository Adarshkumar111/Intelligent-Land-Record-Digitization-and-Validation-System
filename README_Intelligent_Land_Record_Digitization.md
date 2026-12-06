# Intelligent Land Record Digitization and Validation System

A Django-based web application that digitizes sample land-record
documents using **Tesseract OCR** and applies transparent, rule-based
validation checks to the extracted information.

The project is designed around the theme of **MART Automation** by
automating repetitive document-handling activities such as uploading,
text extraction, field validation, status tracking, manual verification,
and report generation.

> **Project approach:** Python + Django + Tesseract/Indic OCR +
> relational database.\
> **AI/ML policy:** This project does not require machine learning, deep
> learning, or AI APIs. OCR is performed by the Tesseract engine;
> validation is performed using predefined Python rules.

------------------------------------------------------------------------

## Table of Contents

-   [1. Project Overview](#1-project-overview)
-   [2. Objectives](#2-objectives)
-   [3. Key Features](#3-key-features)
-   [4. User Roles](#4-user-roles)
-   [5. System Workflow](#5-system-workflow)
-   [6. Technology Stack](#6-technology-stack)
-   [7. Supported Documents and
    Languages](#7-supported-documents-and-languages)
-   [8. Validation Rules](#8-validation-rules)
-   [9. Project Structure](#9-project-structure)
-   [10. Prerequisites](#10-prerequisites)
-   [11. Installation and Setup](#11-installation-and-setup)
-   [12. Tesseract and Indic OCR
    Setup](#12-tesseract-and-indic-ocr-setup)
-   [13. Database Design](#13-database-design)
-   [14. Document Status Flow](#14-document-status-flow)
-   [15. Reports and Exports](#15-reports-and-exports)
-   [16. Security and Privacy](#16-security-and-privacy)
-   [17. Testing](#17-testing)
-   [18. Limitations](#18-limitations)
-   [19. Future Enhancements](#19-future-enhancements)
-   [20. Disclaimer](#20-disclaimer)
-   [21. Team Members](#21-team-members)
-   [22. License](#22-license)

------------------------------------------------------------------------

## 1. Project Overview

Land records are commonly maintained in documents such as Jamabandi,
Khasra, Khatauni, and other land-related registers. When these records
are available as scanned images or PDF files, manually reading and
entering their information into a digital system can take time and may
introduce data-entry mistakes.

The **Intelligent Land Record Digitization and Validation System**
provides a web-based workflow to:

1.  Upload a scanned land-record document.
2.  Extract text using Tesseract OCR.
3.  Present extracted text and selected structured fields for review.
4.  Apply predefined validation rules to the structured information.
5.  Highlight missing, invalid, or potentially duplicate data.
6.  Allow an administrator to review and correct the extracted
    information.
7.  Track document status and generate reports.

The system is intended for academic demonstration and processing of
sample land records. It is not connected to official government
land-record databases.

## 2. Objectives

-   Reduce manual retyping of information from sample land-record
    documents.
-   Convert scanned document text into machine-readable text.
-   Support English and selected Indic languages, subject to installed
    OCR language data.
-   Organize extracted information into structured fields.
-   Detect missing values and values that do not follow configured
    validation rules.
-   Provide a human-review process for correcting OCR mistakes.
-   Maintain document processing and verification history.
-   Generate downloadable validation and record reports.

## 3. Key Features

### 3.1 User Module

-   User registration and login, if enabled by the implementation.
-   Upload land-record documents in supported formats.
-   View uploaded document details and processing status.
-   View OCR-extracted text.
-   Review structured land-record fields.
-   View field-wise validation results.
-   View permitted document history.
-   Download reports where access is allowed.

### 3.2 Document Management

-   Upload PDF and image documents.
-   Validate file type, size, and basic readability.
-   Generate a unique document reference.
-   Store original uploaded files.
-   Categorize sample records, for example:
    -   Jamabandi
    -   Khasra
    -   Khatauni
    -   Other Land Records
-   Track document processing status.

### 3.3 OCR Processing

-   Start processing automatically after a document upload.
-   Read embedded text from searchable PDFs; use Tesseract on image files and PDF pages without a text layer.
-   Use Tesseract OCR through Python integration.
-   Offer English and Hindi when Hindi language data is installed.
-   Display raw OCR output for manual inspection.
-   Retain OCR output against its source document.
-   Allow retry where OCR processing fails.

### 3.4 Structured Data Review

The application maps recognized labels to fields using deterministic
Python regular expressions, aligned-column parsing, and adjacent-line matching:

-   Owner Name
-   Khasra Number
-   Khata Number
-   Village
-   District
-   State
-   Land Area
-   Area Unit
-   Record Date

OCR may not identify every field correctly because land records can have
different layouts. Uncertain or missing values remain blank and are
flagged for manual review rather than guessed. The area unit is populated
only when it appears in the OCR text; no default unit is assumed.
Multiple parcel Khasra numbers found in a tabular record are retained as a
comma-separated list, and a stated total area is preferred over individual
parcel areas for the single Land Area field.
Manual corrections record the last editing user and modification time.

The default label patterns cover sample English and Hindi labels. For other
sample documents, set `LAND_RECORD_FIELD_PATTERNS` and, when needed,
`LAND_RECORD_FIELD_LABELS` in
`config/settings.py`. It accepts global field-name-to-regex overrides and
optional `JAMABANDI`, `KHASRA`, `KHATAUNI`, or `OTHER` mappings for
category-specific templates. Field-value patterns must capture the value
in their first group.

### 3.5 Rule-Based Validation

The validation module checks structured fields using predefined Python
rules. It can identify:

-   Missing mandatory fields.
-   Invalid or unexpected identifier formats.
-   Invalid dates.
-   Non-numeric, zero, or negative land-area values.
-   Invalid mobile-number format, if the field is included.
-   Possible duplicate records based on configured matching fields.

Every validation result should explain which field failed and why.

### 3.6 Admin Module

-   View uploaded documents.
-   View records pending verification.
-   Compare original documents with OCR output.
-   Correct extracted fields.
-   View validation results.
-   Mark records as Verified or Rejected within the application.
-   Add review comments.
-   View verification history.
-   Search and filter records.
-   Export permitted records and reports.

### 3.7 Reports

-   Individual document validation summary.
-   CSV export of tabular records.
-   PDF validation report.
-   Summary of valid, missing, and invalid fields.
-   Processing and verification status summary.

## 4. User Roles

  -----------------------------------------------------------------------
  Role                                Responsibilities
  ----------------------------------- -----------------------------------
  Normal User                         Upload documents, view permitted
                                      OCR results, check validation
                                      status, and view own document
                                      history.

  Admin / Verifier                    Manage records, review OCR output,
                                      correct fields, perform internal
                                      verification, and generate reports.
  -----------------------------------------------------------------------

Access to each page and action must be enforced on the Django backend,
not only hidden in the user interface.

## 5. System Workflow

``` text
                +----------------------+
                |       User           |
                +----------+-----------+
                           |
                           v
                +----------------------+
                | Upload Land Document |
                | PDF / JPG / PNG      |
                +----------+-----------+
                           |
                           v
                +----------------------+
                | File Validation      |
                | Type / Size / Read   |
                +----------+-----------+
                           |
                           v
                +----------------------+
                | OCR Text Extraction  |
                | Tesseract / Indic     |
                +----------+-----------+
                           |
                           v
                +----------------------+
                | Structured Fields    |
                | Review and Editing   |
                +----------+-----------+
                           |
                           v
                +----------------------+
                | Rule-Based Validation|
                +----------+-----------+
                           |
                           v
                +----------------------+
                | Admin Manual Review  |
                +----------+-----------+
                           |
                 +---------+---------+
                 |                   |
                 v                   v
          +-------------+     +-------------+
          |   Verified  |     |  Rejected / |
          |             |     | Needs Review|
          +------+------+     +------+------+
                 |                   |
                 +---------+---------+
                           |
                           v
                +----------------------+
                | CSV / PDF Reports    |
                +----------------------+
```

### Workflow Explanation

1.  A user uploads a sample land-record document.
2.  The system checks the file type, size, and readability.
3.  The OCR component extracts text from the document.
4.  Extracted text is displayed and selected values are organized into
    structured fields.
5.  The validation module checks the fields using configured rules.
6.  The administrator compares the extracted values with the original
    document.
7.  The administrator corrects the data and records an internal
    verification decision.
8.  The system updates the document status and makes permitted reports
    available.

## 6. Technology Stack

  -----------------------------------------------------------------------
  Layer                   Technology              Purpose
  ----------------------- ----------------------- -----------------------
  Backend                 Python                  Application logic and
                                                  validation

  Web Framework           Django                  Routing,
                                                  authentication, forms,
                                                  permissions, and
                                                  backend

  OCR Engine              Tesseract OCR           Text recognition from
                                                  scanned documents

  Python OCR Integration  pytesseract             Calling Tesseract from
                                                  Python

  Indic OCR               Tesseract Indic         Recognition for
                          language data           configured Indic
                                                  languages

  Image Processing        Pillow / OpenCV         Optional image
                                                  preparation

  Frontend                HTML, CSS, Bootstrap,   User interface
                          JavaScript              

  Database                SQLite / MySQL          Store users, documents,
                                                  records, and validation
                                                  results

  PDF Reports             ReportLab or another    Generate PDF reports
                          selected PDF library    

  CSV Export              Python CSV module       Export tabular data

  Version Control         Git and GitHub          Source-code management
  -----------------------------------------------------------------------

> The final implementation should document the exact versions used in
> the project's dependency file and setup instructions.

## 7. Supported Documents and Languages

### Document Formats

The proposed application supports:

-   PDF
-   JPG / JPEG
-   PNG

The actual accepted formats and maximum file size must be configured in
the application.

### OCR Languages

-   English (`eng`)
-   Hindi (`hin`) only when the Hindi Tesseract language data is installed.

OCR language availability depends on the Tesseract installation.
Installing `pytesseract` alone does not install the Tesseract OCR engine
or its language data.

## 8. Validation Rules

The following are example rules. They must be adjusted to match the
sample documents selected for the project.

  -----------------------------------------------------------------------
  Field                               Example Validation
  ----------------------------------- -----------------------------------
  Owner Name                          Required; must not be blank.

  Khasra Number                       Check against a configured format
                                      for the selected sample dataset.

  Khata Number                        Validate using the configured
                                      character set and format.

  Village                             Required for the selected record
                                      type.

  District                            Required where applicable.

  State                               Required where applicable.

  Land Area                           Must be numeric and greater than
                                      zero; record the unit where
                                      available.

  Record Date                         Must be a valid calendar date in
                                      the configured format.

  Mobile Number                       If included, validate as a 10-digit
                                      Indian mobile number after
                                      normalization.

  Duplicate Check                     Compare configured fields such as
                                      village and khasra number.
  -----------------------------------------------------------------------

### Validation Result Types

  -----------------------------------------------------------------------
  Result                              Meaning
  ----------------------------------- -----------------------------------
  Valid                               The field passed the configured
                                      rule.

  Missing                             A required value is blank or
                                      unavailable.

  Invalid                             The value does not satisfy the
                                      configured rule.

  Review Required                     The value is uncertain or needs
                                      human confirmation.

  Possible Duplicate                  A matching record was found using
                                      configured comparison fields.
  -----------------------------------------------------------------------

**Important:** Land-record identifier formats and mandatory fields can
vary by state, document type, and jurisdiction. The example rules are
application-level checks, not universal legal rules.

## 9. Project Structure

The following is a suggested Django project structure. Actual folder and
app names may differ depending on the implementation.

``` text
land-record-digitization/
│
├── manage.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
│
├── config/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── accounts/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── urls.py
│   └── admin.py
│
├── documents/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── urls.py
│   └── admin.py
│
├── ocr_engine/
│   ├── services.py
│   └── image_processing.py
│
├── validation/
│   ├── rules.py
│   └── services.py
│
├── verification/
│   ├── models.py
│   ├── views.py
│   └── services.py
│
├── reports/
│   ├── views.py
│   └── services.py
│
├── templates/
│   ├── base.html
│   ├── accounts/
│   ├── documents/
│   ├── admin_panel/
│   └── reports/
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
├── media/
│   └── documents/
│
└── tests/
    ├── test_ocr.py
    ├── test_validation.py
    └── test_documents.py
```

This structure is a recommendation, not a claim that every listed file
or Django app has already been implemented.

## 10. Prerequisites

Install the following before running the application:

-   Python 3.10 or a compatible version supported by the selected Django
    release.
-   pip.
-   Git.
-   Tesseract OCR engine.
-   Required Tesseract language data.
-   SQLite (included with standard Python distributions) or a configured
    MySQL server.
-   A modern web browser.

Check Python and pip:

``` bash
python --version
python -m pip --version
```

Check Git:

``` bash
git --version
```

Check Tesseract:

``` bash
tesseract --version
```

List installed OCR languages:

``` bash
tesseract --list-langs
```

## 11. Installation and Setup

The commands below describe a typical Django setup. Replace the
repository URL and project-specific settings with the actual values.

### Step 1: Clone the Repository

``` bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd land-record-digitization
```

### Step 2: Create a Virtual Environment

**Windows:**

``` bash
python -m venv venv
venv\Scripts\activate
```

**Linux / macOS:**

``` bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

``` bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If the project does not yet contain a `requirements.txt`, install the
selected dependencies and generate one:

``` bash
pip install django pytesseract pillow pymupdf
pip freeze > requirements.txt
```

Install additional packages, such as OpenCV, MySQL drivers, or a
PDF-generation library, only if the implementation uses them.

### Step 4: Configure Environment Variables

Create a local `.env` file if the project uses environment-based
configuration. Use `.env.example` as a reference.

Example configuration:

``` env
DEBUG=True
SECRET_KEY=replace-with-a-local-development-secret
ALLOWED_HOSTS=127.0.0.1,localhost

# Configure database values if using MySQL.
DB_NAME=land_records
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=127.0.0.1
DB_PORT=3306

# Set this only if Tesseract is not available through PATH.
TESSERACT_CMD=C:\Path\To\Tesseract-OCR\tesseract.exe
MAX_OCR_PDF_PAGES=50
OCR_MAX_IMAGE_DIMENSION=3000
```

Do not commit the real `.env` file, passwords, secret keys, or private
data to GitHub. The variable names must match the project's Django
settings.

### Step 5: Apply Database Migrations

``` bash
python manage.py makemigrations
python manage.py migrate
```

### Step 6: Create an Administrator Account

``` bash
python manage.py createsuperuser
```

Follow the prompts to set the administrator username, email, and
password.

### Step 7: Run the Development Server

``` bash
python manage.py runserver
```

Open the application:

``` text
http://127.0.0.1:8000/
```

Django Admin, if enabled and configured, is generally available at:

``` text
http://127.0.0.1:8000/admin/
```

## 12. Tesseract and Indic OCR Setup

### Windows

1.  Install the Tesseract OCR engine using a trusted Windows
    distribution.
2.  Confirm that the Tesseract installation directory is available in
    the system `PATH`.
3.  Install or copy the required language data files into the Tesseract
    `tessdata` directory.
4.  Open a new terminal and run:

``` bash
tesseract --version
tesseract --list-langs
```

If Tesseract is not available through `PATH`, configure its executable
path with the `TESSERACT_CMD` environment variable. The upload form
offers Hindi only when Tesseract reports the `hin` language data as
installed. OCR processing reports a clear setup error if Tesseract or
the selected language data is unavailable.

Example Windows environment configuration:

``` env
TESSERACT_CMD=C:\Path\To\Tesseract-OCR\tesseract.exe
```

### Ubuntu / Debian Linux

Install the OCR engine and the language packs required by the project:

``` bash
sudo apt update
sudo apt install tesseract-ocr
sudo apt install tesseract-ocr-eng
sudo apt install tesseract-ocr-hin
```

Check the installed languages:

``` bash
tesseract --list-langs
```

### Example OCR Usage

After uploading a document, open its detail page and select **Process
OCR**. The OCR service preprocesses images with Pillow and processes PDF
pages in order, up to `MAX_OCR_PDF_PAGES` (50 by default). PDF pages are
rendered in memory; no page-image temporary files are created. Failed
attempts can be retried from the document page.

``` python
from PIL import Image
import pytesseract

image = Image.open("sample_land_record.png")

text = pytesseract.image_to_string(
    image,
    lang="eng"
)

print(text)
```

For English and Hindi together, when both language packs are installed:

``` python
text = pytesseract.image_to_string(
    image,
    lang="eng+hin"
)
```

The OCR language code must match an installed Tesseract language file.
OCR output should always be checked against the original document.

## 13. Database Design

The following entities are recommended for the application.

  -----------------------------------------------------------------------
  Entity / Table          Example Fields          Purpose
  ----------------------- ----------------------- -----------------------
  User                    id, username, email,    User accounts and
                          password hash, role,    access roles. Prefer
                          is_active               Django's authentication
                                                  model.

  LandDocument            id, document_code,      Uploaded document
                          uploaded_by,            details.
                          original_file,          
                          file_type, category,    
                          upload_date, status     

  ExtractedRecord         id, document_id,        OCR output and
                          owner_name,             structured fields.
                          khasra_number,          
                          khata_number, village,  
                          district, state, area,  
                          area_unit, record_date, 
                          raw_ocr_text            

  ValidationResult        id, record_id,          Field-level validation
                          field_name, rule_code,  results.
                          result_status, message, 
                          checked_at              

  Verification            id, record_id,          Internal admin review
                          reviewed_by, decision,  history.
                          comments, reviewed_at   

  ActivityLog             id, actor_id, action,   Important
                          entity_type, entity_id, administrative actions.
                          timestamp, details      
  -----------------------------------------------------------------------

The final schema should use appropriate foreign keys, indexes,
uniqueness constraints, and deletion rules. A possible duplicate should
be flagged for review rather than automatically merged or deleted.

## 14. Document Status Flow

Suggested status sequence:

``` text
Uploaded
   |
   v
Processing
   |
   v
Extracted
   |
   v
Validation Completed
   |
   v
Pending Review
   |
   +--------------------+
   |                    |
   v                    v
Verified             Rejected
```

Additional states may include:

-   `OCR_FAILED`
-   `NEEDS_REVIEW`

The application should enforce valid status transitions and record who
made an administrative decision and when.
An authorized verifier may explicitly reprocess a previously verified
document; this clears its current Verified status while retaining the
historical verification entry for audit purposes.

## 15. Reports and Exports

The reporting module may provide:

### Individual Document Report

-   Document reference ID.
-   Document category.
-   Upload and processing dates.
-   Extracted field values.
-   Validation status for each field.
-   Overall validation summary.
-   Admin verification status.

### CSV Export

CSV may contain structured record fields and selected validation
information for spreadsheet analysis.

### PDF Export

PDF may contain a readable validation summary for one record or a
filtered set of records.

Exports should respect user permissions and should not expose records to
unauthorized users.

## 16. Security and Privacy

-   Use Django authentication and password hashing.
-   Apply role-based permissions on backend views and actions.
-   Validate uploaded file extensions, MIME types, sizes, and actual
    file content where practical.
-   Generate safe storage names rather than trusting user-provided
    filenames.
-   Keep uploaded files in controlled storage.
-   Enable CSRF protection for state-changing forms.
-   Use HTTPS in a deployed environment.
-   Keep secrets and database credentials outside source control.
-   Avoid placing real personal land-record data in public repositories.
-   Use anonymized or permission-approved sample documents for
    demonstrations.
-   Restrict report downloads to authorized users.

## 17. Testing

The project should be tested with different document and data
conditions.

  -----------------------------------------------------------------------
  Test Case               Input / Scenario        Expected Result
  ----------------------- ----------------------- -----------------------
  TC-01                   Upload a valid JPG file File is stored and a
                                                  document reference is
                                                  created.

  TC-02                   Upload an unsupported   Upload is rejected with
                          file type               a clear message.

  TC-03                   Upload a file above the Upload is rejected.
                          configured size limit   

  TC-04                   Process a clear English OCR returns readable
                          sample image            text where supported by
                                                  the sample.

  TC-05                   Process a Hindi sample  OCR attempts Hindi
                          with Hindi language     recognition.
                          data installed          

  TC-06                   Process an unreadable   Document is marked for
                          or blank image          review or OCR failure.

  TC-07                   Submit a record with a  The field is marked
                          blank required field    Missing.

  TC-08                   Submit a negative       The field is marked
                          land-area value         Invalid.

  TC-09                   Submit an invalid date  Date validation fails.

  TC-10                   Submit a record         A possible-duplicate
                          matching configured     warning is displayed.
                          duplicate fields        

  TC-11                   User attempts to open   Access is denied.
                          an Admin-only page      

  TC-12                   Admin verifies a        Status and reviewer
                          reviewed record         details are saved.

  TC-13                   Export a filtered set   Only permitted matching
                          of records              records are exported.
  -----------------------------------------------------------------------

### Testing Recommendations

-   Test OCR using clear, low-resolution, rotated, and noisy sample
    scans.
-   Test validation rules independently from OCR.
-   Test role permissions for both normal users and administrators.
-   Confirm that failed OCR does not delete the original uploaded file.
-   Verify that report exports contain the expected fields.
-   Use Django's automated test framework for repeatable tests.

## 18. Limitations

-   OCR accuracy depends on scan quality, handwriting, fonts, tables,
    page layout, and installed language data.
-   Tesseract may not accurately recognize handwritten text or complex
    layouts.
-   Extracted fields may require manual correction.
-   Rule-based validation checks only the conditions programmed into the
    application.
-   Duplicate detection can produce false positives because identifiers
    may be reused or interpreted differently across locations.
-   The prototype does not verify legal ownership or authenticity.
-   The application does not connect to official government land-record
    databases.
-   The system does not provide legal decisions about land ownership,
    boundaries, or disputes.

## 19. Future Enhancements

Possible future improvements, if permitted by the project scope,
include:

-   Additional Indic language support after testing the corresponding
    language data.
-   More document categories and configurable field templates.
-   Better table and column extraction using deterministic
    document-processing techniques.
-   Batch processing for multiple documents.
-   More detailed audit and activity reports.
-   Improved reviewer workflow and configurable validation rules.
-   Deployment with automated backups and monitoring.

These are optional enhancements and are not required for the basic
academic implementation.

## 20. Disclaimer

This project is an academic prototype intended for digitization and
preliminary validation of sample land-record documents. OCR output may
contain recognition errors, and validation results only indicate whether
configured application rules have passed or failed.

A record marked **Verified** means it has been reviewed within this
application workflow. It does **not** mean that the record has been
legally verified, authenticated by a government authority, or confirmed
as proof of ownership.

Use only sample, anonymized, or appropriately authorized documents for
development and demonstration.

## 21. Team Members

  S. No.   Student Name         Registration Number
  -------- -------------------- -------------------------
  1        \[Student 1 Name\]   \[Registration Number\]
  2        \[Student 2 Name\]   \[Registration Number\]
  3        \[Student 3 Name\]   \[Registration Number\]
  4        \[Student 4 Name\]   \[Registration Number\]

**Course Code:** \[Enter Course Code\]\
**Course Name:** \[Enter Course Name\]\
**Project Guide:** \[Enter Faculty / Guide Name\]\
**Institution:** \[Enter Institution Name\]

## 22. License

This project is developed for academic and educational purposes. Add the
license selected by the project team before making the repository
public. If no open-source license is selected, do not assume that others
have permission to reuse or redistribute the project.

------------------------------------------------------------------------

**Project:** Intelligent Land Record Digitization and Validation System\
**Theme:** MART Automation\
**Backend:** Python and Django\
**OCR:** Tesseract OCR with configured Indic language data\
**Validation:** Predefined Python validation rules\
**AI/ML:** Not used
