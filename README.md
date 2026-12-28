# Automatic Certificate Generator

## Overview

A Python automation tool designed to simplify certificate generation
and distribution for courses, training programs and events.

The project automates the processing of participant data, generates
personalized certificates from image templates and distributes them
via email, reducing repetitive manual work.

## Features

- Participant data processing from Excel spreadsheets.
- Personalized certificate generation.
- Support for multiple courses and certificate templates.
- Automatic text positioning.
- Basic email address validation.
- Certificate distribution via SMTP.
- Environment-based credential configuration.

## Tech Stack

- Python
- OpenPyXL
- Pillow
- Python-dotenv
- SMTP
- Git

## Workflow

1. Read participant information from an Excel spreadsheet.
2. Validate the required information and email address.
3. Select the certificate template for each course.
4. Generate personalized certificates in PNG format.
5. Save the generated certificates locally.
6. Send the certificates as email attachments.

## Project Structure

```text
automatic-certificate-generator/
├── certificados_curso/
├── certificados_gerados/
├── fonts/
├── planilha_alunos/
├── .gitignore
├── gerador_certificado.py
└── README.md
```

## Installation

Clone the repository:

```bash
git clone https://github.com/devkiq/automatic-certificate-generator.git
cd automatic-certificate-generator
```

Install the dependencies:

```bash
pip install openpyxl pillow python-dotenv
```

## Configuration

Create a local `.env` file:

```env
EMAIL_REMETENTE=your_email@example.com
SENHA_REMETENTE=your_app_password
```

Prepare your certificate templates and Excel spreadsheet according
to the paths and course mapping defined in `gerador_certificado.py`.

The spreadsheet must contain participant names in column B,
courses in column C and email addresses in column D.

## Usage

```bash
python gerador_certificado.py
```

The current version automatically attempts to send emails during
execution. Use fictional participant data and a test mailbox you
control when testing.

## Roadmap

- [ ] Add a requirements.txt file.
- [ ] Provide sample data and certificate templates.
- [ ] Implement a generation-only mode.
- [ ] Improve error handling and logging.
- [ ] Implement automated tests.
- [ ] Add continuous integration using GitHub Actions.

## Author

Caique Rodrigues

GitHub: [@devkiq](https://github.com/devkiq)
