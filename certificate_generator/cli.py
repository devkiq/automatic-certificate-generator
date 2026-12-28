"""Interface de linha de comando e orquestração do fluxo."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import smtplib
import tempfile

from .mailer import MAX_ATTACHMENT_BYTES, load_settings, send_messages
from .models import InputError, TemplateCatalog, plan_certificates
from .render import Layout, render_certificate, validate_template
from .workbook import load_participants

ROOT = Path(__file__).resolve().parent.parent


def create_parser():
    parser = argparse.ArgumentParser(description="Gere certificados personalizados a partir de planilhas Excel.")
    parser.add_argument("--sheet", type=Path, default=ROOT / "planilha_alunos" / "alunos.xlsx", help="arquivo XLSX")
    parser.add_argument("--worksheet", help="nome da aba (padrão: ativa)")
    parser.add_argument("--legacy-columns", action="store_true", help="usa colunas B, C e D da planilha antiga")
    parser.add_argument("--templates", type=Path, default=ROOT / "certificados_curso", help="pasta de imagens")
    parser.add_argument("--mapping", type=Path, help="arquivo JSON com associações curso -> nome de imagem")
    parser.add_argument("--template", help="nome exato de um modelo para todos os certificados")
    parser.add_argument("--course", help="nome de um único curso para todos os participantes")
    parser.add_argument("--output", type=Path, default=ROOT / "certificados_gerados", help="pasta de saída")
    parser.add_argument("--font", type=Path, help="fonte TTF/OTF local (opcional)")
    parser.add_argument("--font-size", type=int, default=80, help="tamanho máximo da fonte, em pixels")
    parser.add_argument("--text-y", type=float, default=0.50, help="posição vertical do centro do texto (0 a 1)")
    parser.add_argument("--text-width", type=float, default=0.88, help="largura máxima do texto (fração da imagem)")
    parser.add_argument("--color", default="black", help="cor do texto (ex.: black ou #123456)")
    parser.add_argument("--env", type=Path, default=ROOT / ".env", help="arquivo local de configuração SMTP")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="valida entradas sem gerar arquivos ou enviar e-mails")
    mode.add_argument("--send-email", action="store_true", help="permite enviar após confirmação explícita")
    mode.add_argument("--list-templates", action="store_true", help="lista os modelos disponíveis e encerra")
    return parser


class Journal:
    """Registro local de eventos por linha da planilha, sem credenciais nem endereços."""

    def __init__(self, path: Path):
        self.path = path
        with path.open("x", encoding="utf-8"):
            pass

    def record(self, event: str, row: int | None = None, **details):
        data = {"event": event, "row": row, **details}
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(data, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())


def group_messages(plan, rendered):
    messages = defaultdict(list)
    representatives = {}
    for certificate, path in zip(plan, rendered, strict=True):
        person = certificate.participant
        if not person.email:
            raise InputError("destinatário ausente; envio cancelado")
        key = (person.name.casefold(), person.email.casefold())
        messages[key].append(path)
        representatives.setdefault(key, (person.row, person.email))
    result = []
    for key, attachments in messages.items():
        row, address = representatives[key]
        if sum(path.stat().st_size for path in attachments) > MAX_ATTACHMENT_BYTES:
            raise InputError(f"linha {row}: anexos maiores que 15 MB; nenhum e-mail será enviado")
        result.append((row, address, attachments))
    return result


def run(args):
    mapping = args.mapping
    # A configuração local pertence à pasta padrão; pastas externas usam
    # descoberta automática, exceto quando --mapping é indicado explicitamente.
    if (mapping is None and args.templates.resolve() == (ROOT / "certificados_curso").resolve()
            and (ROOT / "modelos.json").is_file()):
        mapping = ROOT / "modelos.json"
    catalog = TemplateCatalog(args.templates, mapping)
    if args.list_templates:
        for path in catalog.files.values():
            print(path.name)
        return 0

    layout = Layout(args.font, args.font_size, args.text_y, args.text_width, args.color)
    layout.validate()
    participants, errors = load_participants(args.sheet, worksheet=args.worksheet, legacy=args.legacy_columns,
                                             fixed_course=args.course, require_email=args.send_email)
    plan, planning_errors, duplicates = plan_certificates(participants, catalog, args.template)
    errors.extend(planning_errors)
    for template in sorted({item.template for item in plan}):
        try:
            validate_template(template)
        except InputError as exc:
            affected_row = next(item.participant.row for item in plan if item.template == template)
            errors.append((affected_row, str(exc)))

    print(f"Participantes válidos: {len(participants)} | Certificados planejados: {len(plan)} | Duplicatas na execução: {duplicates}")
    if errors:
        for row, reason in errors[:50]:
            print(f"Erro {'na linha ' + str(row) if row else 'de modelo'}: {reason}")
        print(f"{len(errors)} erro(s). Corrija as entradas antes de gerar; nenhum certificado ou e-mail foi produzido.")
        return 2
    if not plan:
        print("Nenhum certificado planejado.")
        return 2
    if args.dry_run:
        print("Validação concluída. Nenhum arquivo foi gerado e nenhum e-mail foi enviado.")
        return 0

    settings = load_settings(args.env) if args.send_email else None
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    # Cada execução recebe uma pasta nova; não mistura resultados de execuções anteriores.
    run_dir = Path(tempfile.mkdtemp(prefix="execucao_", dir=output))
    journal = Journal(run_dir / "registro.jsonl")
    journal.record("generation_started", planned=len(plan), duplicates=duplicates)
    rendered = []
    failed = 0
    for index, certificate in enumerate(plan, start=1):
        try:
            path = render_certificate(certificate, layout, run_dir, index)
        except Exception:
            failed += 1
            journal.record("generation_failed", certificate.participant.row, item=index)
            print(f"Falha de geração na linha {certificate.participant.row}, item {index}.")
            continue
        rendered.append(path)
        journal.record("generated", certificate.participant.row, item=index)
    journal.record("generation_finished", generated=len(rendered), failed=failed)
    print(f"Certificados gerados: {len(rendered)}. Falhas: {failed}. Pasta: {run_dir}")
    if failed:
        print("Envio cancelado: houve falhas na geração. Os certificados bem-sucedidos foram preservados.")
        return 2
    if not args.send_email:
        print("Modo de geração: nenhum e-mail foi enviado.")
        return 0

    batches = group_messages(plan, rendered)
    print(f"Serão enviadas {len(batches)} mensagens reais com os certificados desta execução.")
    print("Revise a planilha e os arquivos. Esta ação externa não pode ser desfeita.")
    try:
        confirmation = input("Digite ENVIAR para confirmar: ")
    except EOFError:
        confirmation = ""
    if confirmation != "ENVIAR":
        journal.record("email_cancelled")
        print("Envio cancelado. Nenhum e-mail foi enviado.")
        return 0
    accepted = []

    def on_attempt(row):
        journal.record("email_attempted", row)

    def on_sent(row):
        accepted.append(row)
        journal.record("email_accepted_by_smtp", row)

    try:
        send_messages(settings, batches, on_attempt, on_sent)
    except (smtplib.SMTPException, OSError, InputError):
        journal.record("email_interrupted", accepted=len(accepted))
        print(f"Envio interrompido. {len(accepted)} mensagem(ns) confirmada(s) pelo servidor. Consulte registro.jsonl; não reenvie automaticamente.")
        return 3
    print(f"{len(accepted)} mensagem(ns) aceita(s) pelo servidor SMTP. Isso não garante entrega final.")
    return 0


def main(argv=None):
    args = create_parser().parse_args(argv)
    try:
        return run(args)
    except InputError as exc:
        print(f"Erro: {exc}")
        return 2
    except ModuleNotFoundError:
        print("Dependência ausente. Instale com: python -m pip install -r requirements.txt")
        return 2
    except OSError:
        print("Erro de acesso a arquivo ou diretório. Verifique os caminhos e as permissões.")
        return 2
    except KeyboardInterrupt:
        print("Execução interrompida pelo usuário. Confira o registro antes de repetir.")
        return 130
    except Exception as exc:
        print(f"Falha inesperada ({type(exc).__name__}). Confira o registro, se criado, antes de repetir.")
        return 1
