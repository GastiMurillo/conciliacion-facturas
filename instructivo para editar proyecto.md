# Instructivo para editar el proyecto

## Flujo general

Flask app local: el usuario sube un Excel maestro + carpeta de PDFs → se extrae texto con `pdfplumber` → GPT-4o devuelve JSON con campos de cada factura → se empareja por número de factura → se comparan campos → reporte Excel de salida.

---

## `config.py` es el único archivo que normalmente hay que editar

**`EXCEL_COLUMN_MAP`** — keys: encabezados exactos del Excel (case-sensitive). Values: nombres internos del sistema. Cambiar solo las keys para que coincidan con el Excel real.

**`EXTRACTION_FIELDS`** — keys: nombres internos (deben coincidir con los values de `EXCEL_COLUMN_MAP`). Values: descripción del campo que recibe GPT en el prompt. Ajustar las descripciones según la estructura real de las facturas. El prompt se construye dinámicamente desde aquí.

**`AMOUNT_FIELDS`** / **`DATE_FIELDS`** — conjuntos con los nombres internos de campos numéricos y de fecha respectivamente. Actualizar si cambian.

**`CURRENCY_ALIASES`** — normaliza variantes de moneda → "ARS" o "USD". Agregar entradas si las facturas usan otras denominaciones.

Cambios en `config.py` se propagan automáticamente al prompt de GPT, a la comparación y al reporte Excel. No hay lógica hardcodeada en otros archivos.

---

## Casos excepcionales que requieren editar otros archivos

- **Campo con lógica de comparación especial** (ej. número de orden de compra): `reconciler/comparator.py` → función `compare()`.
- **Formato de fecha inusual en el Excel**: `reconciler/normalizer.py` → función `normalize_date()`.
- **PDFs con tablas multi-columna** que pdfplumber extrae en orden incorrecto: `reconciler/pdf_extractor.py`.

---

## Mapa de archivos

| Archivo | Rol |
|---|---|
| `config.py` | **Editar aquí.** Columnas Excel, campos GPT, tolerancias. |
| `reconciler/excel_reader.py` | Lee y normaliza el Excel |
| `reconciler/pdf_extractor.py` | Extrae texto crudo de PDFs |
| `reconciler/gpt_parser.py` | Llama a GPT-4o, devuelve dict normalizado |
| `reconciler/normalizer.py` | Normalización compartida (fechas, montos, CUIT, moneda, nro. factura) |
| `reconciler/matcher.py` | Empareja PDFs con filas del Excel |
| `reconciler/comparator.py` | Compara campos, genera mensajes de error |
| `reconciler/report_writer.py` | Escribe el Excel de salida (2 hojas) |
| `app.py` | Servidor Flask, rutas, pipeline |
| `templates/index.html` | UI |
| `.env` | `OPENAI_API_KEY` — no tocar ni commitear |
