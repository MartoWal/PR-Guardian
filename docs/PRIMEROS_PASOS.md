# 🧭 Primeros pasos y Prueba de funcionamiento

Esta guía está pensada para **equipos de trabajo, líderes de proyecto y personas sin conocimientos avanzados de programación** (por ejemplo, equipos que construyen software con ayuda de IA) que quieren tener una red de seguridad automática antes de aprobar cambios en su repositorio de GitHub.

No necesitás instalar servidores ni configurar herramientas complejas: **en menos de 5 minutos PR Guardian queda funcionando solo**.

---

## 🎯 ¿Qué hace PR Guardian en tu flujo de trabajo?

Cada vez que alguien del equipo propone cambios en el código (un **Pull Request** o **PR**):
1. **PR Guardian se activa solo** en segundos.
2. **Lee únicamente los archivos modificados** (ignorando archivos técnicos ruidosos).
3. **Publica un reporte claro en el mismo PR** con:
   * 📖 Un **resumen en lenguaje simple** de qué cambió y cómo afecta al proyecto.
   * 🚦 Un **semáforo de riesgo** (`Bajo`, `Medio`, `Alto` o `Crítico`) y una recomendación de si conviene aprobar o esperar.
   * 🔍 **Comentarios exactos en las líneas con problemas** (bugs, fallas de seguridad o errores lógicos) y, cuando es posible, un botón para **aplicar la corrección en 1 clic**.

---

## 🛠️ Parte 1: Instalación paso a paso (3 pasos, todo desde el navegador)

Podés hacer toda la instalación **directamente desde la web de GitHub**, sin usar consola ni instalar nada en tu computadora.

### Paso 1 — Obtener tu clave gratuita de Google Gemini
> **¿Por qué hacemos esto?** PR Guardian usa la IA de Google Gemini para analizar el código. Cada equipo usa su propia clave privada.

1. Ingresá a **[Google AI Studio — API Keys](https://aistudio.google.com/apikey)** con una cuenta de Google.
2. Hacé clic en **Create API key** (Crear clave de API).
3. Copiá la clave que aparece (empieza con `AIza...`) y guardala un momento.

---

### Paso 2 — Guardar la clave de forma segura en GitHub
> **¿Por qué hacemos esto?** GitHub guarda tu clave encriptada en una "caja fuerte" llamada *Secrets*. Nunca queda visible en el código ni en los registros públicos.

1. Abrí el repositorio de tu empresa o proyecto en GitHub.
2. Arriba, hacé clic en la pestaña **Settings** (Configuración).
3. En el menú izquierdo, entrá en **Secrets and variables → Actions**.
4. Hacé clic en el botón verde **New repository secret**.
5. Completá los dos campos exactamente así:
   * **Name:** `GEMINI_API_KEY` *(todo en mayúsculas, sin espacios)*
   * **Secret:** pegá la clave que copiaste en el Paso 1.
6. Hacé clic en **Add secret**.

---

### Paso 3 — Activar PR Guardian en el repositorio
> **¿Por qué hacemos esto?** Este archivo le avisa a GitHub: *"cada vez que alguien abra o actualice un Pull Request, ejecutá PR Guardian automáticamente"*.

1. Volvé a la pestaña **Code** de tu repositorio.
2. Hacé clic en **Add file → Create new file**.
3. En el campo del nombre del archivo, escribí exactamente:
   ```text
   .github/workflows/pr-guardian.yml
   ```
   *(GitHub crea automáticamente las carpetas `.github` y `workflows` cuando escribís las barras `/`).*
4. Pegá este contenido en el editor:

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
          language: "es"
          model: "gemini-4-hydrogen"
```

5. Hacé clic en **Commit changes...** y guardalo en tu rama principal (`main`).

✅ **¡Listo! PR Guardian ya está instalado y vigilando tu repositorio.**

---

## 🎨 Opcional: "Modificalo a tu preferencia" (`.pr-guardian.yml`)

Si querés que PR Guardian se adapte al estilo de tu equipo (por ejemplo, que explique sin tecnicismos, que revise reglas específicas de tu negocio o que priorice seguridad), creá un archivo llamado **`.pr-guardian.yml`** en la raíz de tu repositorio usando nuestra plantilla [`.pr-guardian.example.yml`](../.pr-guardian.example.yml):

```yaml
language: es
tone: non_technical   # Opciones: non_technical, mentor, balanced, strict_senior

project_context: >
  Plataforma web para clientes. Priorizamos seguridad y estabilidad.

focus_areas:
  - security
  - bugs
  - testing

custom_rules:
  - "Explicá siempre el impacto en el negocio si el error llega a producción."
  - "Rechazá cualquier clave o contraseña escrita directamente en el código."
```

PR Guardian detecta este archivo **automáticamente** en cada PR y te confirma al pie del comentario que aplicó tus reglas personalizadas.

---

## 🧪 Parte 2: Tu primera prueba sin errores (y sin tocar tu código principal)

Vamos a verificar que todo funciona creando un cambio de prueba seguro que **no modifica tu rama principal (`main`)**.

### Paso 1 — Crear un archivo de prueba en una rama separada
1. En tu repositorio, andá a **Code → Add file → Create new file**.
2. Poné como nombre: `prueba_pr_guardian.py`.
3. Pegá este pequeño código con 2 errores intencionales (una clave expuesta y una división por cero):
   ```python
   API_SECRET = "clave-secreta-hardcodeada-123"

   def calcular_promedio(notas: list[int]) -> float:
       return sum(notas) / len(notas)
   ```
4. Hacé clic en **Commit changes...**.
5. **⚠️ MUY IMPORTANTE:** En la ventana emergente, elegí la segunda opción:
   * 🔘 **Create a new branch for this commit and start a pull request** *(Crear una rama nueva e iniciar un Pull Request)*.
6. Hacé clic en **Propose changes** y luego en **Create pull request**.

### Paso 2 — Ver a PR Guardian trabajar en vivo
1. Esperá entre **30 y 60 segundos** sin cerrar la página (si querés ver el progreso en tiempo real, podés abrir la pestaña **Actions**).
2. En el Pull Request va a aparecer automáticamente el reporte de **🛡️ PR Guardian** con:
   * La tabla de riesgo y recomendación de merge.
   * El resumen en lenguaje claro.
   * Comentarios sobre las líneas exactas donde detectó la clave expuesta y el riesgo de división por cero.

### Paso 3 — Cómo usar los comentarios en el día a día
* **Aplicar una sugerencia en 1 clic:** Si PR Guardian propone un arreglo exacto, vas a ver el botón **Commit suggestion**. Al presionarlo, el cambio se aplica solo y PR Guardian vuelve a revisar el PR automáticamente.
* **Resolver conversación (`Resolve conversation`):** Cuando ya corregiste (o decidiste descartar) un punto, hacé clic en **Resolve conversation** para marcarlo como atendido y mantener el PR ordenado.
* **Descartar la prueba sin afectar tu proyecto:** Como este archivo era solo una prueba, **NO** hagas clic en el botón verde *Merge pull request*. Simplemente hacé clic en **Close pull request** (abajo del todo) y tu código principal quedará intacto.

---

## 🛟 Solución rápida de problemas frecuentes

Si algo no salió como esperabas, revisá estos 4 casos comunes (no necesitás saber programar para arreglarlos):

| Síntoma | Causa más probable | Cómo resolverlo |
| :--- | :--- | :--- |
| **No pasa nada al abrir el PR** | El archivo del Paso 3 no está en `.github/workflows/` o tiene otro formato. | Verificá que la ruta sea exactamente `.github/workflows/pr-guardian.yml` en la rama `main`. |
| **Error `GEMINI_API_KEY is required`** | El secreto tiene otro nombre o no se guardó en el repo correcto. | Andá a **Settings → Secrets and variables → Actions** y verificá que el nombre sea exactamente `GEMINI_API_KEY`. |
| **Error `403 Forbidden` al publicar el comentario** | El workflow no tiene permiso para escribir comentarios en Pull Requests. | Asegurate de que tu archivo tenga las líneas `permissions: contents: read` y `pull-requests: write`, y revisá **Settings → Actions → General → Workflow permissions**. |
| **Error de configuración en `.pr-guardian.yml`** | Un valor mal escrito en `tone` o `focus_areas`, o indentación incorrecta en YAML. | Compará tu archivo con [`.pr-guardian.example.yml`](../.pr-guardian.example.yml) y verificá que los valores de `tone` sean `non_technical`, `mentor`, `balanced` o `strict_senior`. |
