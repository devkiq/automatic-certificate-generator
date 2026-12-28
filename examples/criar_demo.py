"""Cria dados e modelo fictícios, sem sobrescrever arquivos existentes."""
from pathlib import Path
import sys

from openpyxl import Workbook
from PIL import Image, ImageDraw

from certificate_generator.render import Layout, load_font


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("demo_local")
    root.mkdir(exist_ok=False)
    models = root / "modelos"
    models.mkdir()
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Nome", "Curso", "Email"])
    sheet.append(["Pessoa Exemplo", "Programação", "exemplo@example.com"])
    sheet.append(["Outra Pessoa Fictícia", "Programação", None])
    with (root / "alunos.xlsx").open("xb") as f:
        workbook.save(f)
    workbook.close()
    with Image.new("RGB", (1400, 900), "#f3f6fb") as image:
        draw = ImageDraw.Draw(image)
        draw.rectangle((30, 30, 1370, 870), outline="#193b63", width=6)
        draw.text((700, 225), "CERTIFICADO DE PARTICIPAÇÃO", anchor="mm", fill="#193b63", font=load_font(Layout(), 44))
        draw.text((700, 600), "Oficina demonstrativa de programação", anchor="mm", fill="#193b63", font=load_font(Layout(), 28))
        with (models / "certificado_programacao.png").open("xb") as f:
            image.save(f, "PNG")
    print(f"Demonstração criada em {root}. Nenhum dado real foi usado.")


if __name__ == "__main__":
    main()
