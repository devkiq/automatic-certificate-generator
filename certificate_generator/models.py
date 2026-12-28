"""Validação de dados e descoberta de modelos de certificados."""
from dataclasses import dataclass
import json
from pathlib import Path
import re
import unicodedata


class InputError(ValueError):
    """Entrada inválida que deve ser comunicada ao usuário."""


@dataclass(frozen=True)
class Participant:
    row: int
    name: str
    email: str | None
    courses: tuple[str, ...]


@dataclass(frozen=True)
class Certificate:
    participant: Participant
    course: str
    template: Path


def normalized(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", text, flags=re.UNICODE).strip()


def slug(value: str, fallback: str = "certificado") -> str:
    result = re.sub(r"[^a-z0-9]+", "_", normalized(value)).strip("_")[:65]
    return result or fallback


def clean_name(value: object) -> str:
    if not isinstance(value, str) or any(unicodedata.category(c).startswith("C") for c in value):
        raise InputError("nome inválido (use texto sem caracteres de controle)")
    name = unicodedata.normalize("NFC", " ".join(value.split()))
    if not name or len(name) > 160:
        raise InputError("nome vazio ou maior que 160 caracteres")
    return name


def validate_email(value: object) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str) or any(c in value for c in "\r\n"):
        raise InputError("e-mail inválido")
    email = value.strip()
    if len(email) > 254 or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+", email):
        raise InputError("e-mail inválido")
    local, domain = email.rsplit("@", 1)
    if len(local) > 64 or local.startswith(".") or local.endswith(".") or ".." in local:
        raise InputError("e-mail inválido")
    labels = domain.split(".")
    if len(labels) < 2 or len(labels[-1]) < 2 or any(not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label) for label in labels):
        raise InputError("e-mail inválido")
    return local + "@" + domain.lower()


def split_courses(value: object) -> tuple[str, ...]:
    if not isinstance(value, str) or len(value) > 1000:
        raise InputError("cursos ausentes ou inválidos")
    if any(unicodedata.category(c).startswith("C") and c not in "\n\r\t" for c in value):
        raise InputError("curso contém caracteres de controle")
    items: dict[str, str] = {}
    for course in re.split(r"[,/;\n]+", value):
        course = " ".join(course.split())
        if not course:
            continue
        key = normalized(course)
        if not key or len(course) > 150:
            raise InputError("nome de curso inválido")
        items.setdefault(key, course)
    if not items or len(items) > 30:
        raise InputError("informe de 1 a 30 cursos por participante")
    return tuple(items.values())


class TemplateCatalog:
    EXTENSIONS = {".jpg", ".jpeg", ".png"}

    def __init__(self, directory: Path, mapping: Path | None = None):
        self.root = directory.resolve()
        if not self.root.is_dir():
            raise InputError("pasta de modelos não encontrada")
        self.files: dict[str, Path] = {}
        self.aliases: dict[str, set[Path]] = {}
        self.explicit: dict[str, Path] = {}
        for path in sorted(self.root.iterdir()):
            if path.suffix.lower() not in self.EXTENSIONS or not path.is_file():
                continue
            resolved = path.resolve()
            if resolved.parent != self.root or path.is_symlink():
                raise InputError("modelo apontando para fora da pasta ou link simbólico")
            key = path.name.casefold()
            if key in self.files:
                raise InputError("nomes de modelos duplicados")
            self.files[key] = resolved
            alias = normalized(path.stem)
            for name in {alias, re.sub(r"^certificado[s]? ", "", alias)}:
                self.aliases.setdefault(name, set()).add(resolved)
        if not self.files:
            raise InputError("nenhum JPG, JPEG ou PNG encontrado na pasta de modelos")
        if mapping is not None:
            self._load_mapping(mapping)

    def _load_mapping(self, mapping: Path) -> None:
        def unique_pairs(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise InputError("chave duplicada no mapa de modelos")
                result[key] = value
            return result

        try:
            if mapping.stat().st_size > 256_000:
                raise InputError("mapa de modelos excede 256 KB")
            data = json.loads(mapping.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_pairs)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise InputError("mapa de modelos ausente ou inválido") from exc
        if not isinstance(data, dict):
            raise InputError("mapa de modelos deve ser um objeto JSON")
        for course, filename in data.items():
            key = normalized(course)
            if not key or key in self.explicit or not isinstance(filename, str):
                raise InputError("curso duplicado ou nome de arquivo inválido no mapa")
            self.explicit[key] = self.exact(filename)

    def exact(self, filename: str) -> Path:
        if filename != Path(filename).name or any(c in filename for c in "/\\:"):
            raise InputError("use somente o nome do arquivo de modelo, sem caminhos")
        path = self.files.get(filename.casefold())
        if path is None:
            raise InputError("arquivo de modelo não encontrado")
        return path

    def resolve(self, course: str) -> Path:
        key = normalized(course)
        if key in self.explicit:
            return self.explicit[key]
        if course.casefold() in self.files:
            return self.exact(course)
        matches = self.aliases.get(key, set())
        if len(matches) != 1:
            raise InputError("modelo ausente ou ambíguo; confira nomes ou crie um mapa JSON")
        return next(iter(matches))


def plan_certificates(participants: list[Participant], catalog: TemplateCatalog, fixed: str | None = None):
    """Planeja antes de gerar; chaves estáveis evitam duplicatas na mesma execução."""
    fixed_path = catalog.exact(fixed) if fixed else None
    result: list[Certificate] = []
    seen: set[tuple[str, str, str]] = set()
    duplicates = 0
    errors: list[tuple[int, str]] = []
    for participant in participants:
        for course in participant.courses:
            key = (participant.name.casefold(), (participant.email or "").casefold(), normalized(course))
            if key in seen:
                duplicates += 1
                continue
            try:
                template = fixed_path or catalog.resolve(course)
            except InputError as exc:
                errors.append((participant.row, str(exc)))
                continue
            seen.add(key)
            result.append(Certificate(participant, course, template))
            if len(result) > 10_000:
                raise InputError("limite de 10.000 certificados por execução; divida a planilha em lotes")
    return result, errors, duplicates
