# Automatic Certificate Generator

Ferramenta em Python para personalizar certificados em JPG/PNG com dados de uma planilha Excel, para cursos, oficinas e eventos. O padrão é **somente geração local**. O envio de e-mails é opcional, usa TLS e exige confirmação explícita.

## Instalação

Requer Python 3.11 ou superior. No Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python gerador_certificado.py --help
```

## Primeiro teste com dados fictícios

```powershell
python -m examples.criar_demo
python gerador_certificado.py --sheet demo_local/alunos.xlsx --templates demo_local/modelos --output demo_local/saida --dry-run
python gerador_certificado.py --sheet demo_local/alunos.xlsx --templates demo_local/modelos --output demo_local/saida
```

Cada geração cria uma pasta `execucao_...` nova, com subpastas de cursos e um arquivo `registro.jsonl`. Um teste não sobrescreve resultados anteriores. Para repetir a demonstração do zero, use uma nova pasta com o argumento do script: `python -m examples.criar_demo outra_demo`.

## Planilhas e imagens

Por padrão, utilize `planilha_alunos/alunos.xlsx` e `certificados_curso/`. Exemplo da primeira linha e dos dados:

| Nome | Curso | Email |
| --- | --- | --- |
| Aluno Exemplo | Programação | aluno@example.com |
| Outra Pessoa | Programação; Planilhas | outra@example.com |

Os cabeçalhos são reconhecidos independentemente da ordem. A coluna Email pode ser omitida ou ficar vazia no modo de geração sem envio; se preenchida, será validada. Cursos podem ser separados por vírgula, ponto e vírgula, barra ou quebra de linha. Use um único curso por linha se o nome do curso contiver um desses separadores. Para planilhas antigas com B=nome, C=curso, D=e-mail, informe `--legacy-columns`. Para uma planilha com somente nomes, informe `--course "Nome do curso"`.

O programa encontra imagens automaticamente pelo nome do curso, ignorando acentos, espaços, pontuação, caixa e o prefixo `certificado_`. Por exemplo, `Programação Básica` encontra `certificado_programacao_basica.jpg`. Se houver nomes ambíguos, corrija-os. Para nomes de arquivo abreviados na pasta padrão, copie `modelos.example.json` para `modelos.json` e associe cada curso ao nome exato da imagem; o mapa local é ignorado pelo Git. Pastas alternativas selecionadas com `--templates` usam descoberta automática; para usar um mapa com elas, informe `--mapping caminho.json` explicitamente.

Para conhecer os nomes disponíveis:

```powershell
python gerador_certificado.py --list-templates
```

Para usar uma imagem específica em todos os certificados de um único curso:

```powershell
python gerador_certificado.py --course "Oficina" --template "oficina.jpg" --dry-run
python gerador_certificado.py --course "Oficina" --template "oficina.jpg" --font-size 80 --text-y 0.55
```

`--text-y` é a posição vertical relativa do centro do nome (0.50 = meio da imagem); `--text-width` controla o limite horizontal. O tamanho da fonte diminui automaticamente caso o nome seja muito longo. O programa procura uma fonte local do sistema (por exemplo, Arial ou DejaVu Sans), sem redistribuí-la; se não houver uma disponível, informe `--font caminho.ttf`. A verificação de glifos ausentes reduz o risco de nomes com caracteres inválidos, mas não substitui revisão visual. Para fontes próprias, confira a licença de redistribuição. Para diferentes layouts, execute separadamente com os argumentos visuais adequados. Revise visualmente a primeira geração antes de distribuir.

## Envio por e-mail (opcional)

Crie um `.env` local a partir de `.env.example` e preencha suas credenciais do provedor. Não publique senhas, tokens ou senhas de aplicativo. Use SSL (465) ou STARTTLS (587), conforme seu provedor. A configuração existente `EMAIL_REMETENTE` / `SENHA_REMETENTE` continua compatível.

```powershell
python gerador_certificado.py --dry-run
python gerador_certificado.py --send-email
```

Ao usar `--send-email`, o programa valida todos os dados, gera os documentos e só abre a conexão após você digitar `ENVIAR`. Se uma geração falhar, não há envio. Cada participante recebe seus próprios certificados em uma mensagem; cadastros são agrupados pelo nome e e-mail, então confirme a planilha para pessoas homônimas. Duplicatas com mesma combinação de nome, e-mail e curso são ignoradas dentro da execução. O limite de anexos por mensagem é de 15 MB antes da codificação.

**Importante:** a confirmação SMTP indica aceitação pelo servidor, não entrega final. Em caso de interrupção, o registro diferencia `email_attempted` de `email_accepted_by_smtp`. Não há retries automáticos. A ferramenta não garante deduplicação entre execuções: confira registros e entregas anteriores antes de repetir um lote. Nunca teste o envio com uma planilha real sem revisar seus destinatários.

## Limites e segurança

- Apenas XLSX, JPG, JPEG e PNG; não aceita modelos externos por URL, macros ou fórmulas nos campos de entrada.
- Limites de tamanho de arquivos, linhas, colunas, descompactação, pixels e até 10.000 certificados por execução reduzem consumo excessivo de recursos. Use arquivos de origem confiável; não é um sandbox para entradas hostis.
- As imagens são regravadas sem copiar metadados do modelo. Arquivos novos são criados em modo exclusivo.
- O registro não inclui endereços de e-mail ou credenciais. As imagens contêm nomes pessoais: proteja as pastas e limite o acesso.
- A validação de e-mail é sintática, não confirma existência, titularidade ou autorização do destinatário.
- Não há garantia absoluta contra falhas, entradas maliciosas ou perda de dados; mantenha backups e dependências atualizadas.
- Os arquivos e fontes da instituição anterior não fazem parte dos exemplos públicos. Revise o histórico do Git e licenças antes de publicar qualquer alteração.

## Organização

```text
gerador_certificado.py       # ponto de entrada
certificate_generator/
    cli.py                  # fluxo, parâmetros e relatório
    models.py               # dados, validação e escolha de modelo
    workbook.py             # leitura do Excel
    render.py               # desenho e salvamento
    mailer.py               # envio SMTP seguro por padrão
examples/criar_demo.py      # exemplo inteiramente fictício
tests/                      # testes automatizados
```

## Testes

```powershell
python -m unittest discover -s tests -v
```

Os testes não enviam e-mails reais. Eles cobrem entrada inválida, nomes de arquivos, duplicatas, resolução de modelos, planilhas, renderização e confirmação do envio.

## Autor

Caique Rodrigues — KiQHub | [@devkiq](https://github.com/devkiq)

## Licença

O código autoral deste projeto é disponibilizado sob a [licença MIT](LICENSE). As dependências, fontes de sistema e modelos que o usuário fornece permanecem sujeitos às suas próprias licenças; consulte [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Nenhuma fonte proprietária é distribuída pelo código atual.
