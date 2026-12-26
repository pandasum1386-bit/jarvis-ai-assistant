---
name: pdf_master_guide
description: Complete guide for generating clean, executive-grade, multi-language (English & Chinese/Cantonese) PDFs on Windows and verifying layout before delivery.
---

# J.A.R.V.I.S. Master Guide to Creating High-Quality PDFs

Whenever the user asks to create, export, or design a PDF (report, resume, invoice, summary, presentation handout, or document), follow these standards so every PDF looks like it was typeset by a senior designer.

---

## 1. Choose the Best PDF Generation Pipeline on Windows

Use this priority order depending on what is installed on the user's PC:

### Method A: HTML + CSS → Microsoft Edge / Chrome Headless (BEST & MOST RELIABLE)
Every Windows 10/11 PC has **Microsoft Edge** (`msedge.exe`). Converting clean HTML+CSS to PDF via headless Edge gives you:
- **Zero Chinese/Cantonese font bugs** (automatically uses Windows `Microsoft JhengHei` / `Microsoft YaHei` / `Segoe UI`).
- Modern flexbox/grid cards, crisp tables, callout boxes, custom `@page` margins, and SVG charts/diagrams.

**PowerShell command template:**
```powershell
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path $edge)) { $edge = "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe" }
& $edge --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="C:\path\to\output.pdf" "file:///C:/path/to/report.html"
```
> Always check `--no-pdf-header-footer` unless you want browser URL timestamps at the top/bottom. Control page numbers and headers cleanly in CSS `@page` instead!

### Method B: Python (`weasyprint` / `reportlab` / `fpdf2`)
Use when generating PDFs directly in Python scripts:
- **CRITICAL WINDOWS CJK RULE**: Default PDF fonts (`Helvetica`, `Times-Roman`) **CANNOT render Chinese/Cantonese** — they produce `□□□` boxes or crash!
- Always register a Windows system Unicode/CJK font before drawing text:
  - Traditional Chinese / HK: `C:\Windows\Fonts\msjh.ttc` (Microsoft JhengHei)
  - Simplified Chinese: `C:\Windows\Fonts\msyh.ttc` (Microsoft YaHei) or `simhei.ttf`
  - English UI: `C:\Windows\Fonts\segoeui.ttf`

**ReportLab example with CJK font:**
```python
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
pdfmetrics.registerFont(TTFont("MSJH", r"C:\Windows\Fonts\msjh.ttc", subfontIndex=0))
```

### Method C: Word / LibreOffice Conversion
If the user already has a `.docx` file:
- LibreOffice: `soffice --headless --convert-to pdf "input.docx" --outdir "C:\output"`
- Or open in Word and Export → PDF.

---

## 2. Page Setup, Margins & Typography Standards

### 2.1 `@page` CSS Template (Copy & Reuse)
```css
@page {
  size: A4;
  margin: 18mm 18mm 20mm 18mm;
  @bottom-right {
    content: "Page " counter(page) " of " counter(pages);
    font-size: 9pt;
    color: #64748b;
  }
}
```
- **Page size**: Use `A4` (210 × 297 mm) by default (Hong Kong / international standard), or `Letter` if requested.
- **Margins**: Never less than `15mm` (`18mm–22mm` looks cleanest).

### 2.2 Font & Size Hierarchy
- **Font Stack (English + 繁體/簡體中文)**:
  `font-family: "Segoe UI", "Microsoft JhengHei", "Microsoft YaHei", Arial, sans-serif;`
- **Code / Numbers / Tables**:
  `font-family: "Consolas", "Courier New", monospace;`
- **Sizes**:
  - Document Title: `22pt–26pt`, Bold, tight line-height `1.2`
  - Subtitle / Metadata: `10pt–11pt`, muted slate (`#475569`)
  - Section Heading (`H1`): `15pt–17pt`, Bold, bottom border or left accent bar
  - Subheading (`H2`): `12pt–13pt`, SemiBold
  - Body Text: `10pt–10.5pt`, line-height `1.5`, paragraph spacing `6pt–8pt`
  - Table / Caption: `9pt–9.5pt`

---

## 3. Visual Polish & Layout Rules

1. **Color Discipline (Clean Executive Look)**:
   - Background: Pure white (`#ffffff`) for printability unless user explicitly requests a dark-mode PDF.
   - Body text: Deep slate (`#1e293b`), never pure harsh `#000000` everywhere.
   - Primary Accent: 1 cohesive brand color (e.g. Deep Navy `#0f4c81` or Cyan-Blue `#0284c7`).
   - Subtle Surfaces: `#f8fafc` for callout boxes & alternating table rows; `#e2e8f0` for 1px borders.
2. **Prevent Ugly Page Breaks**:
   - Always add `break-inside: avoid; page-break-inside: avoid;` on:
     - `table tr`, `.card`, `.callout`, `figure`, `img`, `pre`
   - Always add `break-after: avoid; page-break-after: avoid;` on headings (`h1, h2, h3`) so a heading never sits orphaned at the bottom of a page!
3. **Tables That Look Crisp**:
   - `width: 100%; border-collapse: collapse;`
   - Generous cell padding (`7px 10px`).
   - Left-align text columns, **right-align numeric/currency/percentage columns**.
   - Repeat `<thead>` across page breaks (`thead { display: table-header-group; }`).
4. **Executive Summary First**:
   - For reports > 2 pages, start with a compact **Executive Summary / Key Takeaways** callout box at the top of Page 1.
5. **Images & Charts**:
   - Use crisp SVG charts or high-DPI PNGs (`>= 200 DPI`), `max-width: 100%; height: auto;`, with a short caption underneath.

---

## 4. Mandatory Verification Before Delivering Any PDF

Never hand over a PDF without checking it first:

1. **File Check**: Confirm the `.pdf` exists at the target path and size > `1,500` bytes.
2. **Text & Encoding Check** (using Python `pypdf`):
   - Verify `len(reader.pages) >= 1`
   - Extract text from page 1 and confirm there are **no missing/garbled characters** (`□□□`, `???`) and all Chinese/English headings are intact.
3. **Visual Inspection**:
   - Open the PDF (`open_file` or Edge) and call `capture_screen` to inspect Page 1 visually:
     - Are margins balanced?
     - Are any tables cut off on the right edge?
     - Are headings or charts awkwardly split across pages?
   - If anything looks cramped or clipped, fix the HTML/CSS/script and regenerate before replying to the user!
