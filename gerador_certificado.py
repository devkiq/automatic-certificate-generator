import os
import smtplib
import openpyxl
from email.message import EmailMessage
from PIL import Image, ImageDraw, ImageFont
from dotenv import load_dotenv
import re
import unicodedata

# 1) Carrega variáveis de ambiente do .env
load_dotenv()

# 2) Mapeamento de cada curso ao seu template de certificado
TEMPLATE_MAP = {
    "curso exemplo 01": "./certificados_curso/certificado_exemplo_01.jpg",
    "curso exemplo 02": "./certificados_curso/certificado_exemplo_02.jpg",
    "curso exemplo 04": "./certificados_curso/certificado_exemplo_04.jpg",
    "curso exemplo 05": "./certificados_curso/certificado_exemplo_05.jpg",
    "curso exemplo 06": "./certificados_curso/certificado_exemplo_06.jpg",
    "curso exemplo 07": "./certificados_curso/certificado_exemplo_07.jpg",
    "curso exemplo 08": "./certificados_curso/certificado_exemplo_08.jpg",
    "curso exemplo 09": "./certificados_curso/certificado_exemplo_09.jpg",
    "curso exemplo 10": "./certificados_curso/certificado_exemplo_10.jpg",
    "curso exemplo 11": "./certificados_curso/certificado_exemplo_11.jpg",
    "curso exemplo 12": "./certificados_curso/certificado_exemplo_12.jpg",
    "curso exemplo 13": "./certificados_curso/certificado_exemplo_13.jpg",
    "curso exemplo 14": "./certificados_curso/certificado_exemplo_14.jpg",
    "curso exemplo 15": "./certificados_curso/certificado_exemplo_15.jpg",
    "curso exemplo 16": "./certificados_curso/certificado_exemplo_16.jpg",
}

# 3) Constantes de configuração
SHEET_PATH   = "./planilha_alunos/alunos.xlsx"
FONT_PATH    = "./fonts/comici.TTF"
FONT_SIZE    = 35
OUTPUT_DIR   = "./certificados_gerados"
TEXT_Y       = 325

# 4) Configuração do servidor SMTP de teste local
SMTP_HOST = "smtp.gmail.com"         # ou outro provedor como smtp.office365.com
SMTP_PORT = 465                      # 587 para STARTTLS ou 465 para SSL
SENDER_EMAIL = os.getenv("EMAIL_REMETENTE")
SENDER_PASS  = os.getenv("SENHA_REMETENTE")

# ---------------------- FUNÇÕES ----------------------

def ensure_dir(path):
    os.makedirs(path, exist_ok=True)

def load_sheet(path):
    try:
        wb = openpyxl.load_workbook(path)
        return wb.active
    except FileNotFoundError:
        print(f"Erro: planilha '{path}' não encontrada.")
        exit()

def load_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except IOError:
        print(f"Erro: fonte '{path}' não encontrada.")
        exit()

def is_valid_email(email):
    return bool(re.match(r"[^@]+@[^@]+\.[^@]+", email))

def center_text(draw, text, font, img_width):
    bbox = draw.textbbox((0,0), text, font=font)
    text_w = bbox[2] - bbox[0]
    x = (img_width - text_w) // 2
    return x, TEXT_Y

def create_certificate(name, course, font):
    key = course.lower().strip()
    template = TEMPLATE_MAP.get(key)
    if not template:
        print(f"⚠️ Sem template para curso '{course}'. Pulando.")
        return None

    img = Image.open(template)
    draw = ImageDraw.Draw(img)
    w, _ = img.size

    text = f"{name}"
    x, y = center_text(draw, text, font, w)
    draw.text((x, y), text, fill="black", font=font)

    # Define subpasta para o curso (remove acentos e caracteres especiais)
    curso_folder = unicodedata.normalize("NFKD", key).encode("ASCII", "ignore").decode("ASCII")
    curso_folder = re.sub(r"[^\w\s-]", "", curso_folder).replace(" ", "_")
    curso_path = os.path.join(OUTPUT_DIR, curso_folder)

    # Cria a subpasta, se não existir
    ensure_dir(curso_path)

    # Define o caminho final do certificado
    clean_name = re.sub(r'[\n\r]+', '', name). strip().replace(' ', '_')
    filename = f"{curso_path}/{clean_name}_{curso_folder}.png"
    img.save(filename)
    return filename


def send_email(recipient, name, attachments):
    msg = EmailMessage()
    msg["Subject"] = "Certificados"
    msg["From"] = SENDER_EMAIL
    msg["To"] = recipient
    msg.set_content("Seus certificados estão em anexo.")

    for filepath in attachments:
        with open(filepath, "rb") as f:
            file_data = f.read()
            filename = os.path.basename(filepath)
            msg.add_attachment(file_data, maintype="image", subtype="png", filename=filename)

    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as smtp:
            smtp.login(SENDER_EMAIL, SENDER_PASS)
            smtp.send_message(msg)
            print(f"✅ E‑mail enviado para {recipient}")
    except Exception as e:
        print(f"❌ Falha ao enviar e‑mail para {recipient}: {e}")

def main():
    ensure_dir(OUTPUT_DIR)
    sheet = load_sheet(SHEET_PATH)
    font  = load_font(FONT_PATH, FONT_SIZE)

    for row in sheet.iter_rows(min_row=2, values_only=True):
        nome  = row[1]  # Coluna B
        curso = row[2]  # Coluna C
        email = row[3]  # Coluna D

        if not (nome and email and curso):
            print("⚠️ Linha incompleta. Pulando.")
            continue
        if not is_valid_email(email):
            print(f"⚠️ E‑mail inválido: {email}. Pulando.")
            continue

        # Separa cursos por vírgula, barra ou quebra de linha
        cursos = re.split(r'[,/\n]+', curso)
        cursos = [c.strip() for c in cursos if c.strip()]
        print(f"📚 {nome} está matriculado em: {', '.join(cursos)}")

        arquivos = []
        for c in cursos:
            cert = create_certificate(nome, c, font)
            if cert:
                arquivos.append(cert)

        if arquivos:
            send_email(email, nome, arquivos)

if __name__ == "__main__":
    main()
