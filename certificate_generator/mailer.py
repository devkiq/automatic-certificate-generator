"""Distribuição explícita de certificados por SMTP com TLS."""
from dataclasses import dataclass, field
from email.message import EmailMessage
from pathlib import Path
import os
import re
import smtplib
import ssl

from .models import InputError, validate_email

MAX_ATTACHMENT_BYTES = 15 * 1024 * 1024


@dataclass(frozen=True)
class MailSettings:
    host: str
    port: int
    security: str
    sender: str
    password: str = field(repr=False)
    subject: str
    body: str


def load_settings(env_path: Path) -> MailSettings:
    from dotenv import load_dotenv

    load_dotenv(env_path, override=False, interpolate=False)
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    security = os.getenv("SMTP_SECURITY", "ssl").strip().lower()
    if not re.fullmatch(r"[A-Za-z0-9.-]+", host) or security not in {"ssl", "starttls"}:
        raise InputError("SMTP_HOST ou SMTP_SECURITY inválido")
    try:
        port = int(os.getenv("SMTP_PORT", "465" if security == "ssl" else "587"))
    except ValueError as exc:
        raise InputError("SMTP_PORT inválida") from exc
    sender = validate_email(os.getenv("EMAIL_REMETENTE"))
    password = os.getenv("SENHA_REMETENTE", "")
    subject = os.getenv("EMAIL_SUBJECT", "Seus certificados")
    body = os.getenv("EMAIL_BODY", "Olá!\n\nSeus certificados estão em anexo.\n\nAtenciosamente.")
    if not 1 <= port <= 65535 or not sender or not password or not subject or any(c in subject for c in "\r\n"):
        raise InputError("configuração SMTP incompleta ou inválida")
    return MailSettings(host, port, security, sender, password, subject, body)


def make_message(settings: MailSettings, recipient: str, attachments: list[Path]) -> EmailMessage:
    recipient = validate_email(recipient)
    if not recipient or not attachments:
        raise InputError("destinatário ou anexos ausentes")
    if sum(path.stat().st_size for path in attachments) > MAX_ATTACHMENT_BYTES:
        raise InputError("anexos excedem 15 MB; não serão enviados")
    message = EmailMessage()
    message["Subject"] = settings.subject
    message["From"] = settings.sender
    message["To"] = recipient
    message.set_content(settings.body)
    for path in attachments:
        message.add_attachment(path.read_bytes(), maintype="image", subtype="png", filename=path.name)
    return message


def send_messages(settings: MailSettings, messages: list[tuple[int, str, list[Path]]], on_attempt, on_sent):
    """Sem retries automáticos: após falha, a entrega pode ser incerta."""
    context = ssl.create_default_context()
    if settings.security == "ssl":
        connection = smtplib.SMTP_SSL(settings.host, settings.port, timeout=30, context=context)
    else:
        connection = smtplib.SMTP(settings.host, settings.port, timeout=30)
    with connection as smtp:
        if settings.security == "starttls":
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
        smtp.login(settings.sender, settings.password)
        for row, recipient, attachments in messages:
            message = make_message(settings, recipient, attachments)
            on_attempt(row)
            # A aceitação pelo servidor SMTP não garante chegada à caixa de entrada.
            smtp.send_message(message)
            on_sent(row)
