"""Leitura limitada e validação de planilhas XLSX."""
from pathlib import Path
from zipfile import ZipFile, BadZipFile

from .models import InputError, Participant, clean_name, normalized, split_courses, validate_email

MAX_ROWS = 10_000
MAX_COLUMNS = 100
MAX_FILE_SIZE = 25 * 1024 * 1024
MAX_UNCOMPRESSED_SIZE = 150 * 1024 * 1024
HEADERS = {
    "name": {"nome", "nome completo", "aluno", "participante", "name", "full name"},
    "courses": {"curso", "cursos", "course", "courses", "evento", "event"},
    "email": {"email", "e mail", "endereco de email", "endereco de e mail", "correio eletronico"},
}


def inspect_archive(path: Path) -> None:
    if not path.is_file() or path.suffix.lower() != ".xlsx":
        raise InputError("informe uma planilha .xlsx existente")
    if path.stat().st_size > MAX_FILE_SIZE:
        raise InputError("planilha excede 25 MB")
    try:
        with ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 3000 or sum(e.file_size for e in entries) > MAX_UNCOMPRESSED_SIZE:
                raise InputError("planilha excede os limites de descompactação")
            if any(e.flag_bits & 1 for e in entries):
                raise InputError("planilha criptografada não é suportada")
    except BadZipFile as exc:
        raise InputError("arquivo XLSX inválido") from exc


def header_indices(header, legacy: bool, fixed_course: str | None):
    if legacy:
        return {"name": 1, "courses": 2, "email": 3}
    indices = {}
    for field, aliases in HEADERS.items():
        found = [i for i, cell in enumerate(header) if isinstance(cell.value, str) and normalized(cell.value) in aliases]
        if len(found) > 1:
            raise InputError("cabeçalho ambíguo; mantenha apenas uma coluna para cada campo")
        if found:
            indices[field] = found[0]
    if "name" not in indices or ("courses" not in indices and not fixed_course):
        raise InputError("use cabeçalhos Nome e Curso (ou informe --course); para B/C/D use --legacy-columns")
    return indices


def load_participants(path: Path, *, worksheet: str | None = None, legacy=False, fixed_course: str | None = None, require_email=False):
    inspect_archive(path)
    fixed_courses = split_courses(fixed_course) if fixed_course else None
    if fixed_courses and len(fixed_courses) != 1:
        raise InputError("--course deve informar apenas um curso")
    from openpyxl import load_workbook

    participants = []
    errors = []
    try:
        book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    except Exception as exc:
        raise InputError("não foi possível abrir a planilha XLSX") from exc
    try:
        if worksheet and worksheet not in book.sheetnames:
            raise InputError("aba da planilha não encontrada")
        sheet = book[worksheet] if worksheet else book.active
        if (sheet.max_row and sheet.max_row > MAX_ROWS + 1) or (sheet.max_column and sheet.max_column > MAX_COLUMNS):
            raise InputError("planilha excede 10.000 linhas de dados ou 100 colunas")
        sheet.reset_dimensions()
        rows = sheet.iter_rows(max_col=MAX_COLUMNS)
        header = next(rows, None)
        if header is None:
            raise InputError("planilha vazia")
        indices = header_indices(header, legacy, fixed_course)
        for number, row in enumerate(rows, start=2):
            if number > MAX_ROWS + 1:
                raise InputError("planilha excede 10.000 linhas de dados")
            selected = {field: row[i] for field, i in indices.items()}
            if all(cell.value is None for cell in selected.values()):
                continue
            try:
                if any(cell.data_type == "f" for cell in selected.values()):
                    raise InputError("fórmulas não são aceitas em campos de cadastro")
                name = clean_name(selected["name"].value)
                courses = fixed_courses or split_courses(selected["courses"].value)
                email = validate_email(selected["email"].value) if "email" in selected else None
                if require_email and not email:
                    raise InputError("e-mail ausente para modo de envio")
                participants.append(Participant(number, name, email, courses))
            except InputError as exc:
                errors.append((number, str(exc)))
    except InputError:
        raise
    except Exception as exc:
        raise InputError("falha durante leitura da planilha; confira a integridade do XLSX") from exc
    finally:
        book.close()
    return participants, errors
