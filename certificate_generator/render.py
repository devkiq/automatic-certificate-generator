"""Renderização e armazenamento sem sobrescrever certificados existentes."""
from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
import warnings

from .models import Certificate, InputError, slug

MAX_IMAGE_PIXELS = 24_000_000
MAX_IMAGE_BYTES = 30 * 1024 * 1024


@dataclass(frozen=True)
class Layout:
    font: Path | None = None
    font_size: int = 80
    y: float = 0.50
    width: float = 0.88
    color: str = "black"

    def validate(self):
        from PIL import ImageColor

        if not 12 <= self.font_size <= 400 or not 0.05 <= self.y <= 0.95 or not 0.1 <= self.width <= 0.98:
            raise InputError("configuração visual fora dos limites permitidos")
        try:
            ImageColor.getrgb(self.color)
            load_font(self, self.font_size)
        except (ValueError, OSError) as exc:
            raise InputError("fonte ou cor inválida") from exc


@lru_cache(maxsize=64)
def load_font(layout: Layout, size: int):
    from PIL import ImageFont

    if layout.font is not None:
        if layout.font.suffix.lower() not in {".ttf", ".otf"} or not layout.font.is_file():
            raise InputError("informe uma fonte TTF ou OTF disponível localmente")
        return ImageFont.truetype(str(layout.font), size)
    windows_fonts = Path(os.getenv("WINDIR", r"C:\Windows")) / "Fonts"
    candidates = (
        windows_fonts / "arial.ttf",
        windows_fonts / "segoeui.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("DejaVuSans.ttf"),
    )
    for path in candidates:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    raise InputError("nenhuma fonte de sistema compatível encontrada; informe --font caminho.ttf")


def validate_glyphs(font, text: str) -> None:
    """Detecta substituição pelo glifo ausente; não é uma cobertura Unicode formal."""
    missing = font.getmask("\U0010ffff")
    signature = (missing.size, bytes(missing))
    for char in set(text):
        if not char.isspace():
            glyph = font.getmask(char)
            if (glyph.size, bytes(glyph)) == signature:
                raise InputError("a fonte não possui todos os caracteres do nome; escolha outra fonte")


def open_checked(path: Path):
    from PIL import Image

    if path.stat().st_size > MAX_IMAGE_BYTES:
        raise InputError("imagem excede 30 MB")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        image = Image.open(path, formats=["JPEG", "PNG"])
    if image.width * image.height > MAX_IMAGE_PIXELS or getattr(image, "n_frames", 1) != 1:
        image.close()
        raise InputError("imagem excede 24 milhões de pixels ou contém múltiplos quadros")
    return image


def validate_template(path: Path) -> None:
    try:
        with open_checked(path) as image:
            image.verify()
    except InputError:
        raise
    except Exception as exc:
        raise InputError("modelo de imagem inválido ou corrompido") from exc


def draw_name(image, name: str, layout: Layout) -> None:
    from PIL import ImageDraw

    draw = ImageDraw.Draw(image)
    w, h = image.size
    center_y = h * layout.y
    max_width = w * layout.width
    max_height = 2 * min(center_y, h - center_y)
    validate_glyphs(load_font(layout, layout.font_size), name)
    for size in range(layout.font_size, 11, -1):
        font = load_font(layout, size)
        left, top, right, bottom = draw.textbbox((0, 0), name, font=font)
        text_w, text_h = right - left, bottom - top
        if text_w <= max_width and text_h <= max_height:
            x = (w - text_w) / 2 - left
            y = center_y - text_h / 2 - top
            draw.text((x, y), name, fill=layout.color, font=font)
            return
    raise InputError("nome não cabe na imagem, mesmo com tamanho mínimo de fonte")


def render_certificate(certificate: Certificate, layout: Layout, run_dir: Path, index: int) -> Path:
    from PIL import ImageOps

    course_dir = run_dir / ("curso_" + slug(certificate.course))
    course_dir.mkdir(exist_ok=True)
    filename = f"cert_{certificate.participant.row:05d}_{index:05d}_{slug(certificate.participant.name, 'aluno')}.png"
    target = course_dir / filename
    with open_checked(certificate.template) as source:
        with ImageOps.exif_transpose(source).convert("RGB") as image:
            draw_name(image, certificate.participant.name, layout)
            # Modo exclusivo: nunca sobrescreve arquivos já existentes.
            stream = target.open("xb")
            try:
                with stream:
                    image.save(stream, format="PNG")
            except BaseException:
                target.unlink(missing_ok=True)
                raise
    return target
