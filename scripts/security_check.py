#!/usr/bin/env python3
"""Scanner SecOps automatizado do projeto PJ_Psicologa (apenas stdlib).

Executa verificações estáticas de segurança (segredos, .gitignore, padrões
inseguros, CSRF, CSP em templates e endurecimento do Dockerfile).

Código de saída:
    0 — Todas as verificações passaram sem violações.
    1 — Uma ou mais violações de segurança foram detectadas.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

SCAN_EXTENSIONS = {".py", ".html", ".js", ".css", ".yml", ".yaml", ".sh"}
SCAN_FILENAMES = {"Dockerfile"}
EXCLUDED_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "instance",
    "htmlcov",
    ".pytest_cache",
    "docs",
}
SECRET_SCAN_EXCLUDED_FILES = {
    ".env.example",
    "scripts/security_check.py",
    "scripts/pre-commit-hook.sh",
}

REQUIRED_GITIGNORE_RULES = (
    ".env",
    ".env.*",
    "!.env.example",
    "instance/",
    "*.db",
    "*.key",
    "*.pem",
)

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "Chave privada embutida",
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    ),
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b")),
    ("OpenAI/Stripe-like Secret Key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{10,}\b")),
    ("Twilio Account SID literal", re.compile(r"\bAC[0-9a-fA-F]{32}\b")),
    (
        "Possível segredo/senha hardcoded",
        re.compile(
            r"""(?i)\b(?:SECRET_KEY|EMAIL_PASS|TWILIO_AUTH_TOKEN|EVOLUTION_API_KEY|ADMIN_PASSWORD|API_KEY|AWS_SECRET_ACCESS_KEY)\b\s*[:=]\s*["'](?!\s*["'])(?!<)[^"']{8,}["']"""
        ),
    ),
]

INSECURE_PATTERNS: list[tuple[str, re.Pattern[str], set[str]]] = [
    ("Uso de eval()", re.compile(r"\beval\s*\("), {".py", ".js"}),
    ("Uso de exec()", re.compile(r"\bexec\s*\("), {".py"}),
    ("Uso de pickle.loads()", re.compile(r"\bpickle\.loads\s*\("), {".py"}),
    (
        "Subprocesso com shell=True",
        re.compile(r"subprocess\.[A-Za-z_]+\([^)]*shell\s*=\s*True", re.DOTALL),
        {".py"},
    ),
    ("Filtro Jinja |safe", re.compile(r"\|\s*safe\b"), {".html", ".py"}),
    ("Uso de Markup() manual", re.compile(r"\bMarkup\s*\("), {".py"}),
    ("Uso de hashlib.md5()", re.compile(r"\bhashlib\.md5\s*\("), {".py"}),
    ("Uso de hashlib.sha1()", re.compile(r"\bhashlib\.sha1\s*\("), {".py"}),
    ("debug=True literal em código", re.compile(r"\bdebug\s*=\s*True\b"), {".py"}),
]

FORM_TAG_RE = re.compile(
    r"<form\b([^>]*)>(.*?)</form>", re.IGNORECASE | re.DOTALL
)
METHOD_POST_RE = re.compile(r"""method\s*=\s*["']?post["']?\b""", re.IGNORECASE)
CSRF_INPUT_RE = re.compile(r"csrf_token", re.IGNORECASE)
SCRIPT_TAG_RE = re.compile(
    r"<script\b([^>]*)>(.*?)</script>", re.IGNORECASE | re.DOTALL
)
INLINE_STYLE_ATTR_RE = re.compile(r"""\sstyle\s*=\s*["']""", re.IGNORECASE)
INLINE_HANDLER_ATTR_RE = re.compile(
    r"""\son[a-z]+\s*=\s*["']""", re.IGNORECASE
)
TEST_ALLOWLIST_MARKER = "# secops: allow-test-secret"


def _rel(path: Path) -> str:
    return path.relative_to(ROOT_DIR).as_posix()


def _iter_files() -> list[Path]:
    resultado: list[Path] = []
    for path in sorted(ROOT_DIR.rglob("*")):
        if not path.is_file():
            continue
        if any(parte in EXCLUDED_DIRS for parte in path.relative_to(ROOT_DIR).parts):
            continue
        resultado.append(path)
    return resultado


def check_env_files(violations: list[str]) -> None:
    """1. Garante ausência de arquivos `.env` reais no workspace e no Git."""
    for path in ROOT_DIR.rglob(".env*"):
        if any(parte in EXCLUDED_DIRS for parte in path.relative_to(ROOT_DIR).parts):
            continue
        if not path.is_file():
            continue
        if path.name != ".env.example":
            violations.append(
                f"[ENV] Arquivo de ambiente sensível encontrado: {_rel(path)}"
            )

    if (ROOT_DIR / ".git").exists():
        try:
            proc = subprocess.run(
                ["git", "ls-files"],
                cwd=ROOT_DIR,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if proc.returncode == 0:
                for linha in proc.stdout.splitlines():
                    nome = Path(linha.strip()).name
                    if nome.startswith(".env") and nome != ".env.example":
                        violations.append(
                            f"[ENV-GIT] Arquivo .env rastreado pelo Git: {linha.strip()}"
                        )
        except OSError:
            pass


def check_gitignore(violations: list[str]) -> None:
    """2. Valida existência e regras mínimas obrigatórias no `.gitignore`."""
    gitignore_path = ROOT_DIR / ".gitignore"
    if not gitignore_path.is_file():
        violations.append("[GITIGNORE] Arquivo .gitignore não encontrado na raiz.")
        return

    regras = {
        linha.strip()
        for linha in gitignore_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        if linha.strip() and not linha.strip().startswith("#")
    }
    for obrigatoria in REQUIRED_GITIGNORE_RULES:
        if obrigatoria not in regras:
            violations.append(
                f"[GITIGNORE] Regra obrigatória ausente no .gitignore: {obrigatoria}"
            )


def check_secrets_and_insecure_patterns(
    files: list[Path], violations: list[str]
) -> None:
    """3 & 4. Varre segredos hardcoded e funções/padrões inseguros."""
    for path in files:
        if path.suffix.lower() not in SCAN_EXTENSIONS and path.name not in SCAN_FILENAMES:
            continue
        rel = _rel(path)
        if rel in SECRET_SCAN_EXCLUDED_FILES:
            continue

        conteudo = path.read_text(encoding="utf-8", errors="ignore")
        linhas = conteudo.splitlines()

        # Ignora arquivos de teste apenas em linhas marcadas explicitamente.
        is_test_file = rel.startswith("tests/")

        for idx, linha in enumerate(linhas, start=1):
            if is_test_file and TEST_ALLOWLIST_MARKER in linha:
                continue
            for nome, regex in SECRET_PATTERNS:
                if regex.search(linha):
                    violations.append(f"[SECRET] {nome} em {rel}:{idx}")

        # Checagem de padrões inseguros (para app/, run.py, scripts/ etc.)
        ext = path.suffix.lower()
        for nome, regex, exts in INSECURE_PATTERNS:
            if ext not in exts:
                continue
            if rel.startswith("tests/") and nome == "debug=True literal em código":
                continue
            if regex.search(conteudo):
                # Aponta primeira linha correspondente para facilitar correção.
                linha_num = 1
                for idx, linha in enumerate(linhas, start=1):
                    if regex.search(linha):
                        linha_num = idx
                        break
                violations.append(f"[INSECURE] {nome} em {rel}:{linha_num}")


def check_templates(violations: list[str]) -> None:
    """5 & 6. Verifica CSRF em forms POST e ausência de JS/CSS/handlers inline."""
    templates_dir = ROOT_DIR / "app" / "templates"
    if not templates_dir.is_dir():
        violations.append("[TEMPLATES] Diretório app/templates não encontrado.")
        return

    for tpl in sorted(templates_dir.rglob("*.html")):
        rel = _rel(tpl)
        conteudo = tpl.read_text(encoding="utf-8", errors="ignore")

        # 5. CSRF em todos os <form method="post">
        for match in FORM_TAG_RE.finditer(conteudo):
            attrs, corpo = match.group(1), match.group(2)
            if METHOD_POST_RE.search(attrs) and not CSRF_INPUT_RE.search(corpo):
                linha_num = conteudo[: match.start()].count("\n") + 1
                violations.append(
                    f"[CSRF] <form method='post'> sem csrf_token em {rel}:{linha_num}"
                )

        # 6a. <script> inline com corpo JavaScript
        for match in SCRIPT_TAG_RE.finditer(conteudo):
            corpo_js = match.group(2).strip()
            if corpo_js:
                linha_num = conteudo[: match.start()].count("\n") + 1
                violations.append(
                    f"[CSP] Tag <script> com código inline em {rel}:{linha_num}"
                )

        # 6b. Atributos style= e on*=
        for idx, linha in enumerate(conteudo.splitlines(), start=1):
            if INLINE_STYLE_ATTR_RE.search(linha):
                violations.append(
                    f"[CSP] Atributo style= inline em {rel}:{idx}"
                )
            if INLINE_HANDLER_ATTR_RE.search(linha):
                violations.append(
                    f"[CSP] Handler de evento inline (on*=) em {rel}:{idx}"
                )


def check_dockerfile(violations: list[str]) -> None:
    """7. Garante usuário não-root e HEALTHCHECK no Dockerfile."""
    dockerfile = ROOT_DIR / "Dockerfile"
    if not dockerfile.is_file():
        violations.append("[DOCKER] Arquivo Dockerfile não encontrado na raiz.")
        return

    linhas = [
        linha.strip()
        for linha in dockerfile.read_text(encoding="utf-8", errors="ignore").splitlines()
        if linha.strip() and not linha.strip().startswith("#")
    ]

    users = [
        linha.split(None, 1)[1].strip()
        for linha in linhas
        if linha.upper().startswith("USER ") and len(linha.split(None, 1)) > 1
    ]
    if not users:
        violations.append("[DOCKER] Dockerfile não define diretiva USER não-root.")
    elif users[-1].lower() in {"root", "0", "0:0"}:
        violations.append(
            f"[DOCKER] Dockerfile executa como usuário privilegiado: USER {users[-1]}"
        )

    tem_healthcheck = any(
        linha.upper().startswith("HEALTHCHECK ") for linha in linhas
    )
    if not tem_healthcheck:
        violations.append("[DOCKER] Dockerfile não define diretiva HEALTHCHECK.")


def main() -> int:
    violations: list[str] = []
    files = _iter_files()

    check_env_files(violations)
    check_gitignore(violations)
    check_secrets_and_insecure_patterns(files, violations)
    check_templates(violations)
    check_dockerfile(violations)

    if violations:
        print(f"FALHA SecOps: {len(violations)} violação(ões) encontrada(s):")
        for item in violations:
            print(f"  - {item}")
        return 1

    print("APROVADO SecOps: nenhuma violação detectada (7/7 verificações OK).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
