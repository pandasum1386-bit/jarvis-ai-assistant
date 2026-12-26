---
name: deepseek_pdf_maker
description: Step-by-step workflow for using DeepSeek (deepseek-chat / deepseek-reasoner) to generate polished, CJK-ready PDF files on Windows.
---

# Using DeepSeek to Make High-Quality PDFs

DeepSeek (`deepseek-chat` and `deepseek-reasoner`) cannot output binary `.pdf` files directly in chat. To create a clean, executive-grade PDF with DeepSeek, ALWAYS use this 4-step tool pipeline:

## Step 1: Plan the Document Structure (DeepSeek)
- Organize the content into: **Title + Subtitle**, **Executive Summary**, **Numbered Sections**, **Clean Data Tables**, and **Key Takeaways**.
- Keep all styling inside a single self-contained HTML5 + CSS3 file (no external CDNs so it works offline and renders instantaneously).

## Step 2: Write the HTML + CSS File (`write_file`)
Write `report.html` into the user's workspace (or Desktop/Documents if requested) using this template ruleset:
- **Page & Margins**: `@page { size: A4; margin: 18mm; }`
- **English + Chinese/Cantonese Font Stack**:
  `font-family: "Segoe UI", "Microsoft JhengHei", "Microsoft YaHei", Arial, sans-serif;`
- **Print-Safe Page Breaks**:
  Add `break-inside: avoid; page-break-inside: avoid;` on `tr`, `.card`, `.callout`, `figure`, and `break-after: avoid;` on `h1, h2, h3`.
- **Clean Colors**: White background (`#ffffff`), slate body text (`#1e293b`), navy/cyan accent (`#0f4c81`), subtle borders (`#e2e8f0`).

## Step 3: Convert HTML → PDF with Edge Headless (`run_powershell`)
Run this exact PowerShell command to convert `report.html` to `output.pdf`:
```powershell
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path $edge)) { $edge = "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe" }
& $edge --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="C:\path\to\output.pdf" "file:///C:/path/to/report.html"
```
- If `msedge.exe` is unavailable, fall back to Chrome (`chrome.exe --headless --print-to-pdf=...`) or Python `reportlab` with `C:\Windows\Fonts\msjh.ttc` registered for Chinese text.

## Step 4: Verify & Open (`run_powershell` + `open_file`)
1. Verify the PDF exists, is non-empty (`> 1500` bytes), and has readable text via `pypdf`:
   ```powershell
   python -c "from pypdf import PdfReader; r=PdfReader(r'C:\path\to\output.pdf'); print('pages:', len(r.pages)); print(r.pages[0].extract_text()[:300])"
   ```
2. Call `open_file` on the generated `.pdf` (or `capture_screen` after opening) so the user can see it immediately, and reply concisely:
   `Sir, I have created your PDF at <path> (<N> pages).`
