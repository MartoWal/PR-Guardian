# 🛡️ PR Guardian — Autonomous AI Code Reviewer

[![CI](https://github.com/MartoWal/PR-Guardian/actions/workflows/ci.yml/badge.svg)](https://github.com/MartoWal/PR-Guardian/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Powered by Gemini](https://img.shields.io/badge/AI-Gemini%20Interactions%20API-4285F4.svg)](https://ai.google.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

**PR Guardian** es un agente autónomo de revisión de Pull Requests impulsado por la **Gemini API (Interactions API + Structured Outputs)**. Se integra en cualquier repositorio de GitHub en menos de 2 minutos mediante GitHub Actions y audita cada PR automáticamente sin intervención manual.

Diseñado tanto para **desarrolladores** como para **equipos multidisciplinarios o que programan asistidos por IA**: traduce los cambios técnicos a lenguaje claro, evalúa el riesgo de *merge*, detecta bugs/vulnerabilidades y deja **sugerencias aplicables en 1 clic** directamente en las líneas exactas del código.

---

## 👀 Demo en vivo (sin instalar nada)

¿Querés ver a **PR Guardian** en acción ahora mismo?

👉 **[Ver Pull Request de demostración (#1)](https://github.com/MartoWal/PR-Guardian/pull/1)**

En ese PR de prueba se introdujeron vulnerabilidades y bugs reales (SQL Injection, secreto hardcodeado, hash débil con MD5, división por cero y manejo inseguro de excepciones). Podés ver en vivo cómo PR Guardian genera automáticamente:
* Un **resumen ejecutivo en lenguaje claro** y **semáforo de riesgo**.
* **Alertas de seguridad y recomendación de merge**.
* **Comentarios línea por línea** sobre el código exacto con explicaciones detalladas y sugerencias aplicables en 1 clic.

---

## ✨ Características principales

* **📖 Resumen en lenguaje claro:** Explica qué cambia y cuál es su impacto real sin jerga innecesaria.
* **🚦 Semáforo de riesgo y veredicto:** Clasifica cada PR en `Bajo`, `Medio`, `Alto` o `Crítico` con una recomendación concreta antes de hacer *merge*.
* **🔍 Detección de bugs y seguridad:** Identifica fallas lógicas, vulnerabilidades (SQLi, XSS, secretos expuestos, manejo inseguro de errores), regresiones de rendimiento y falta de tests.
* **⚡ Sugerencias aplicables en 1 clic:** Genera comentarios inline usando bloques ```` ```suggestion ```` nativos de GitHub.
* **🛡️ Resistente a errores de API:** Mapea exactamente los números de línea `[L<n>]` válidos del diff y mueve automáticamente cualquier comentario fuera de rango al resumen general (evitando errores `422` de GitHub).
* **⚙️ Reglas por repositorio (`.pr-guardian.yml`):** Cada equipo puede personalizar el tono (no técnico, mentor, balanceado o senior estricto), áreas prioritarias y reglas propias en lenguaje natural.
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

> 🧭 **¿Primera vez o trabajás en un equipo no técnico?**  
> Seguí nuestra guía ilustrada paso a paso: **[Primeros pasos y Prueba de funcionamiento](docs/PRIMEROS_PASOS.md)** — explica cómo instalarlo desde el navegador, hacer tu primera prueba sin riesgos y resolver problemas comunes.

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

## 🎨 Modificalo a tu preferencia (`.pr-guardian.yml`)

Cada equipo puede definir sus propias reglas agregando un archivo `.pr-guardian.yml` en la raíz de su repositorio (**PR Guardian lo detecta automáticamente**, sin configuración extra en el workflow).

Podés copiar la plantilla lista para usar en **[`.pr-guardian.example.yml`](.pr-guardian.example.yml)**:

```yaml
language: es
tone: non_technical # non_technical | mentor | balanced | strict_senior

project_context: >
  API de pagos y gestión de usuarios. Priorizamos seguridad y cero caídas.

focus_areas:
  - security
  - bugs
  - testing

custom_rules:
  - "Explicá siempre el impacto en el negocio si el error llega a producción."
  - "Rechazá cualquier API key o contraseña hardcodeada."

ignore_patterns:
  - "docs/*"
```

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
