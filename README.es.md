# Job Radar Skill · 4.1.0

Dile a tu asistente dónde quieres trabajar, en qué y qué condiciones necesitas. Job Radar consulta en tu equipo ofertas para recién graduados, prácticas, puestos con experiencia y calendarios de selección, con enlaces a los anuncios originales.

**[Descargar la habilidad · jobradar-skill.zip](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/v4.1.0/jobradar-skill.zip)** · [Guía de instalación](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/SKILL-GUIDE.md) · [Ejemplos de conversación](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest"><img src="https://img.shields.io/github/v/release/lijiaqi-AI-Product-Manager/job_radar?cacheSeconds=300&color=58bfa5" alt="Latest release"></a>
  <a href="https://pypi.org/project/jobsearchradar/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fjobsearchradar%2Fjson&query=%24.info.version&label=PyPI&prefix=v&color=58bfa5&cacheSeconds=300" alt="PyPI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml"><img src="https://github.com/lijiaqi-AI-Product-Manager/job_radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-7bb7ff" alt="Python 3.11+"></a>
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-7bb7ff" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.md">简体中文</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.en.md">English</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ja.md">日本語</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ko.md">한국어</a> · Español · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.fr.md">Français</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.de.md">Deutsch</a> · <a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/README.ru.md">Русский</a>
</p>

## Primera conexión

Usa un asistente que pueda ejecutar herramientas locales mediante una habilidad o MCP. Un chat web básico o un conector que solo admita URL remotas no puede ejecutar el servicio local por sí solo.

> Comprueba si es posible usar aquí la habilidad de búsqueda de empleo de https://github.com/lijiaqi-AI-Product-Manager/job_radar y sigue la guía para configurarla. Busca tres prácticas de gestión de producto en Shanghái e indica los enlaces originales, los plazos y la fecha de los datos.

Si te pide un archivo, descarga **jobradar-skill.zip** de la [última versión](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest). La primera vez hay que instalar las herramientas y descargar los datos por separado. No necesitas subir tu currículum y el programa no envía candidaturas.

> Compara la segunda oferta con la primera, en ese orden. Puedo trabajar tres días por semana durante dos meses. Separa las incompatibilidades de los datos que faltan.

[Compatibilidad](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/PLATFORMS.md) · [Primeros pasos](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/GETTING-STARTED.md) · [Descargas y espacio](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/STORAGE.md)

## Prueba estas dos preguntas

> Termino el grado en 2027. Busca puestos de finanzas para recién graduados en Suzhou o Wuxi. Descarta los que también incluyan Shanghái. Ordena por fecha de cierre y separa los anuncios sin año de graduación.

> Conserva solo los que aparecieron en la fuente en los últimos dos días. ¿Qué carrera exige el segundo? Dame la cita y el enlace.

El asistente puede recuperar el segundo anuncio por su identificador. Los datos que faltan quedan pendientes de confirmar. Si consta una fecha de cierre, la oferta sale de la búsqueda general al terminar ese día en Pekín.

> Ordena solo las vacantes que acabas de mostrarme por fecha límite. Aparte, busca las que no indiquen la titulación o la ciudad.

[Filtrar la lista y revisar datos ausentes](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/candidate-workflow.md) · `within_ids` · `review_unknowns`

## Compara ofertas

| Tu pregunta | Qué comprobar |
| :--- | :--- |
| ¿Basta con el grado? | Filtra por el nivel mínimo registrado. Repite sin filtro para revisar requisitos ausentes o contradictorios en el original. |
| ¿Por cuál empiezo? | Ordena por cierre más próximo, con las fechas desconocidas al final, o por última observación. Esta puede diferir de la fecha de publicación. |
| ¿Se puede trabajar en remoto tres días por semana? | Pide la frase exacta y distingue entre obligatorio, preferente y sin especificar. |
| ¿Dónde presento mi candidatura? | Un anuncio universitario puede abarcar varios puestos. Busca el título en el listado y confirma la convocatoria con la empresa. |

## Cómo continuar la búsqueda

El asistente conserva el orden de las ofertas y cita el texto original. Pide cinco resultados más o pega el enlace público de una oferta para consultar su historial. Si varias ofertas comparten un enlace, confirma el puesto y la ciudad.

Una oferta detectada esta semana puede haberse publicado antes. Si el total se mantiene estable, comprueba cuántos días se pudieron consultar las fuentes.

<details>
<summary><strong>Instalación manual y MCP local</strong></summary>

Python 3.11+ · Windows · macOS · Linux

```bash
python -m pip install --upgrade "jobsearchradar[mcp]"
jobradar --version
jobradar doctor --quick
jobradar update
jobradar doctor
```

La primera actualización descarga ofertas, descripciones y calendarios. Si eliges otro directorio, configura el mismo `JOBRADAR_HOME` en el terminal y en el cliente. Elige la habilidad o MCP local.

Añade este servicio stdio con la ruta absoluta del ejecutable si hace falta. Hay nueve herramientas para buscar, leer detalles, seguir cambios y novedades por categoría, comparar empresas, consultar tendencias, estado de los datos, calendarios y estadísticas.

```json
{
  "mcpServers": {
    "jobradar": {
      "command": "jobradar-mcp"
    }
  }
}
```

</details>

<details>
<summary><strong>Consultas locales que usa la habilidad</strong></summary>

La salida predeterminada es JSON. El primer ejemplo pide un resumen en español. Sustituye `<job_id>` por el identificador del puesto para consultar el texto original por tema.

`zh` · `en` · `ja` · `ko` · `es` · `fr` · `de` · `ru`

```bash
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务 --degree 本科 --sort-by deadline --format text --lang es
jobradar show "<job_id>" --focus attendance --focus duration
```

**CLI · JSON**

```bash
jobradar sources --summary
jobradar search --city 上海 --type intern --sort-by recent --limit 5
jobradar search --company 复星医药 --type campus --grad-year 2027 --limit 3
jobradar search --text "PyTorch 大模型" --type campus --limit 3
jobradar search --city 上海 --category 算法 --type intern --dedupe
jobradar search --cities 苏州 无锡 --exclude-city 上海 --category 财务
jobradar calendar --group 阿里巴巴 --grad-year 2027
jobradar diff --company 腾讯 --period this-week --types open --limit 5
jobradar diff --days 3 --types close --type campus --by company --limit 10
jobradar diff --days 7 --by category --company 腾讯
jobradar trends 美团 --step-days 7
jobradar compare 药明康德 正大天晴 --type campus --keyword 研发 --per-company 2
```

`jobradar --help` · `jobradar show --help` · `jobradar search --help` · `jobradar update --prepare-index`

</details>

## Datos y cobertura

| Fecha de los datos | Registros totales | Visibles por defecto | Visibles con descripción | Entradas del calendario | Manuales |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-27T02:12:06Z` | 384,318 | 300,212 | 97.4% | 5,593 | 2,081 |

| Fuentes activas | Empresas configuradas | Adaptadores | Cobertura del grupo de referencia | Oficiales / agregadores |
| :--- | :--- | :--- | :--- | :--- |
| 2,202 | 2,168 | 27 | 916 / 1,655 · 55.35% | 597 / 319 |

El recuento de registros visibles corresponde al 2026-12-27, hora de Pekín. Una empresa configurada puede no tener vacantes. La recopilación es diaria, pero las fuentes se actualizan a horas distintas. Si una consulta falla, se conserva el historial. Verifica en origen las ofertas sin confirmación reciente.

[Últimos datos](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) · [Metodología](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/COVERAGE.md) · [Distribución](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DISTRIBUTION.md) · `jobradar stats`

## Guías y colaboración

[Uso de la habilidad](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/SKILL.md) · [Filtros personales](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/CANDIDATE-SEARCH.md) · [Campos](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/fields.md) · [Solución de problemas](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/INSTALLATION.md) · [Verificación de versiones](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/RELEASE.md) · [Ejemplos de conversación](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/skill/jobradar/references/examples.md)

[Documentación](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/README.md) · [Preguntas frecuentes](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/FAQ.md) · [Cambios](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CHANGELOG.md) · [Contribuir](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/CONTRIBUTING.md) · [Desarrollo](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DEVELOPMENT.md) · [Hoja de ruta](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/ROADMAP.md) · [Informar de un problema](https://github.com/lijiaqi-AI-Product-Manager/job_radar/issues/new/choose)

Código bajo licencia [MIT](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/LICENSE). Los derechos sobre los anuncios pertenecen a sus titulares. Para comunicar un enlace roto, incluye la fecha de los datos, la URL original y los pasos para reproducir el error.

[Política de recopilación](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/COMPLIANCE.md) · [Uso de datos](https://github.com/lijiaqi-AI-Product-Manager/job_radar/blob/main/docs/DATA-LICENSE.md)

<!-- project-growth:start -->

## Evolución del proyecto

El historial de Stars se actualiza a diario. Las fechas de actualización usan UTC; las fechas de Stars siguen los agregados de GitHub. También se muestran las solicitudes diarias de descarga de PyPI.

<a href="https://github.com/lijiaqi-AI-Product-Manager/job_radar/stargazers">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/stars-light.svg" width="960" alt="job_radar · Historial de Stars de GitHub">
</picture>
</a>

<a href="https://pypistats.org/packages/jobsearchradar">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-dark.svg">
  <img src="https://raw.githubusercontent.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/main/assets/growth/job_radar/downloads-light.svg" width="960" alt="job_radar · Solicitudes diarias de descarga">
</picture>
</a>

Las solicitudes incluyen accesos repetidos y automatizados; no equivalen a usuarios únicos o activos.

[Fuentes de datos y definición de métricas](https://github.com/lijiaqi-AI-Product-Manager/lijiaqi-AI-Product-Manager/blob/main/docs/growth.md)

<!-- project-growth:end -->
