# 🛡️ PR Guardian — Autonomous AI Code Reviewer

**PR Guardian** es un agente autónomo de revisión de Pull Requests impulsado por la **Gemini API (Interactions API + Structured Outputs)**. Se integra en cualquier repositorio de GitHub en menos de 2 minutos mediante GitHub Actions y audita cada PR automáticamente sin intervención manual.

Diseñado tanto para **desarrolladores** como para **equipos multidisciplinarios o que programan asistidos por IA**: traduce los cambios técnicos a lenguaje claro, evalúa el riesgo de *merge*, detecta bugs/vulnerabilidades y deja **sugerencias aplicables en 1 clic** directamente en las líneas exactas del código.

---

## ✨ Características principales

* **📖 Resumen en lenguaje claro:** Explica qué cambia y cuál es su impacto real sin jerga innecesaria.
* **🚦 Semáforo de riesgo y veredicto:** Clasifica cada PR en `Bajo`, `Medio`, `Alto` o `Crítico` con una recomendación concreta antes de hacer *merge*.
* **🔍 Detección de bugs y seguridad:** Identifica fallas lógicas, vulnerabilidades (SQLi, XSS, secretos expuestos, manejo inseguro de errores), regresiones de rendimiento y falta de tests.
* **⚡ Sugerencias aplicables en 1 clic:** Genera comentarios inline usando bloques ```` ```suggestion ```` nativos de GitHub.
* **🛡️ Resistente a errores de API:** Mapea exactamente los números de línea `[L<n>]` válidos del diff y mueve automáticamente cualquier comentario fuera de rango al resumen general (evitando errores `422` de GitHub).
* **🔒 Privacidad por defecto:** Usa `store=False` en Gemini Interactions API y filtra archivos ruidosos (`package-lock.json`, binarios, `dist/`, etc.).
* **💻 Modo CLI local:** Permite revisar tu `git diff` local antes de subir un commit o abrir un PR.

---

## 🏗️ Arquitectura

```mermaid
flowchart LR
    A[Pull Request en GitHub] --> B[GitHub Action / CLI]
    B --> C[GitHub REST API<br/>Obtiene metadata + diff]
    C --> D[Diff Parser<br/>Filtra ruido y anota líneas L]
    D --> E[Gemini Interactions API<br/>Structured Output JSON Schema]
    E --> F[Pydantic Validator<br/>PRReviewResult]
    F --> G[Formatter & Partitioner<br/>Inline vs Fallback]
    G --> H[GitHub PR Review<br/>Resumen + Sugerencias 1-clic]
```

---

## 🚀 Cómo usarlo en tu repositorio (2 minutos)

1. Generá una API Key gratuita en [Google AI Studio](https://aistudio.google.com/apikey).
2. En tu repositorio de GitHub, andá a **Settings → Secrets and variables → Actions** y creá el secreto `GEMINI_API_KEY`.
3. Creá el archivo `.github/workflows/pr-guardian.yml`:

```yaml
name: PR Guardian Review

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read
  pull-requests: write

jobs:
  ai-review:
    runs-on: ubuntu-latest
    steps:
      - name: Run PR Guardian
        uses: MartoWal/PR-Guardian@v1
        with:
          gemini_api_key: ${{ secrets.GEMINI_API_KEY }}
          language: "es"               # "es" o "en"
          model: "gemini-4-hydrogen"   # modelo de Gemini
          request_changes: "false"     # "true" para bloquear PRs críticos
```

> ¡Listo! A partir del próximo Pull Request, PR Guardian revisará tus cambios automáticamente.

---

## 💻 Uso local (CLI)

También podés instalarlo localmente para auditar tus propios cambios antes de hacer *push*:

```bash
# Clonar e instalar
git clone https://github.com/MartoWal/PR-Guardian.git
cd PR-Guardian
python -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# Configurar tu API key
export GEMINI_API_KEY="tu_api_key"  # En PowerShell: $env:GEMINI_API_KEY="tu_api_key"

# Revisar cambios locales sin commit
pr-guardian review-local

# Revisar cambios en staging
pr-guardian review-local --staged

# Comparar tu rama actual contra main
pr-guardian review-local --base main

# Simular una revisión de un PR de GitHub sin publicar comentarios
pr-guardian review-pr --repo owner/repo --pr 12 --dry-run
```

---

## ⚙️ Parámetros de configuración

| Input (Action) | Variable de entorno | Default | Descripción |
| :--- | :--- | :--- | :--- |
| `gemini_api_key` | `GEMINI_API_KEY` | *(requerido)* | API Key de Google Gemini. |
| `github_token` | `GITHUB_TOKEN` | `github.token` | Token automático de GitHub Actions. |
| `model` | `PR_GUARDIAN_MODEL` | `gemini-4-hydrogen` | Modelo de Gemini a utilizar. |
| `language` | `PR_GUARDIAN_LANGUAGE` | `es` | Idioma de la revisión (`es`, `en`, etc.). |
| `request_changes` | `PR_GUARDIAN_REQUEST_CHANGES` | `false` | Si es `true`, emite `REQUEST_CHANGES` en PRs críticos. |
| `ignore_patterns` | `PR_GUARDIAN_IGNORE_PATTERNS` | *(lockfiles/assets)* | Patrones glob extra separados por coma. |
| `max_diff_chars` | `PR_GUARDIAN_MAX_DIFF_CHARS` | `60000` | Límite máximo de caracteres del diff enviado al LLM. |

---

## 🧪 Tests y desarrollo

```bash
# Ejecutar tests unitarios
pytest -v

# Verificar estilo y linting
ruff check src tests
```

---

## 📄 Licencia

MIT — libre para usar, modificar y compartir.
