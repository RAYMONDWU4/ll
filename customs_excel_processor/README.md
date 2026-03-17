# Customs Excel Processor

Python tool for customs documentation Excel automation. It reads a two-sheet input workbook, reconciles rows strictly by `description`, infers `goods` with an LLM, classifies `hscode` with history and HS code library constraints, checks dual-use status from a PDF, fills the customs template workbook, and exports history updates.

## Features

- Strict two-sheet reconciliation using only `description`
- Immediate stop with conflict Excel if anything is inconsistent
- Header alias normalization, including `volume -> meas` and `Amount/Кол-во(pcs/шт) -> qty`
- LLM-based `goods` inference with structured JSON parsing and retry
- HS code selection priority:
  1. history exact `goods + description`
  2. history exact `description`
  3. history fuzzy `description`
  4. HS code library candidate narrowing by `goods`
  5. LLM chooses only from candidate list
- Dual-use determination by parsing the 2026 PDF customs commodity codes
- Template filling for `发票`, `装箱单`, `报关单`, `申报要素`
- Dynamic row insertion and paged customs declaration sheets
- Separate Excel output for new or updated history rows
- Standard logging with task id and per-item classification details

## Project Structure

```text
customs_excel_processor/
├── .env.example
├── README.md
├── main.py
├── requirements.txt
├── customs_excel_processor/
│   ├── __init__.py
│   ├── config.py
│   ├── models/
│   │   └── schemas.py
│   ├── parsers/
│   │   ├── dual_use_pdf.py
│   │   ├── excel_reader.py
│   │   ├── history_repository.py
│   │   └── hscode_repository.py
│   ├── prompts/
│   │   └── templates.py
│   ├── services/
│   │   ├── declaration_service.py
│   │   ├── goods_classifier.py
│   │   ├── hscode_classifier.py
│   │   ├── llm_client.py
│   │   ├── reconciliation_service.py
│   │   └── workflow.py
│   ├── utils/
│   │   ├── logging_utils.py
│   │   └── text_utils.py
│   └── writers/
│       ├── conflict_writer.py
│       ├── history_writer.py
│       └── template_writer.py
└── tests/
    ├── test_header_normalization.py
    └── test_reconciliation.py
```

## Installation

```bash
cd /Users/raymondwu/Desktop/customs_excel_processor
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Environment Variables

Edit `.env`:

```env
LLM_BASE_URL=https://api.example.com/v1/chat/completions
LLM_API_KEY=your_api_key_here
LLM_MODEL=qwen-max
LLM_TIMEOUT_SECONDS=60
LLM_MAX_RETRIES=2
LLM_TEMPERATURE=0.1
FUZZY_MATCH_THRESHOLD=85
HISTORY_SHEET_NAME=
HSCODE_SHEET_NAME=
LOG_LEVEL=INFO
```

The LLM endpoint is intentionally generic. Any OpenAI-compatible Chinese LLM gateway can be used if it supports `messages` input and returns a `choices[0].message.content` payload.

## CLI Usage

```bash
python main.py \
  --input "箱单.xlsx" \
  --template "M244-25第一票.xls" \
  --history "历史物料库.xlsx" \
  --hscode "hscode编码库.xlsx" \
  --dual-use-pdf "2026年度《两用物项和技术进出口许可证管理目录》.pdf" \
  --output-dir "./output"
```

Exit codes:

- `0`: success
- `2`: conflict detected, only conflict Excel generated
- `1`: runtime failure

## Expected Input Files

### 1. Input Excel `箱单.xlsx`

- Must contain exactly 2 sheets
- Reconciliation key is only `description`
- Supported normalized fields:
  - `part number`
  - `description`
  - `qty`
  - `unit price`
  - `amount`
  - `g.w`
  - `n.w`
  - `meas`

### 2. Template Excel `M244-25第一票.xls`

- Must contain sheets:
  - `发票`
  - `装箱单`
  - `报关单`
  - `申报要素`

### 3. History Library Excel

Expected columns at minimum:

- `description`
- `goods`
- `hscode`
- `declaration elements`
- `dual-use flag`
- `source`
- `yellow-highlight-required`
- `updated_at`
- `created_at`

### 4. HS Code Library Excel

Should contain at least:

- `hscode` or equivalent customs code column
- preferably a description or goods/category column to support candidate filtering

### 5. Dual-use PDF

- `2026年度《两用物项和技术进出口许可证管理目录》.pdf`
- The parser extracts 8 to 10 digit customs commodity codes from text

## Output Files

### Success case

- Completed customs template workbook
- `new/updated history records` workbook

### Conflict case

- Only conflict explanation workbook

Conflict workbook includes:

- `description`
- `conflict_type`
- `sheet1_value`
- `sheet2_value`
- `explanation`

## Template Writing Behavior

The writer uses `xlwings` so the original `.xls` workbook can be opened and saved while preserving as much formatting as Excel itself maintains.

- `发票`: starts at row 14
- `装箱单`: starts at row 16
- `报关单`: starts at row 10, max 45 items per sheet
- `申报要素`: starts at row 3

When more than 45 customs rows are needed:

- original sheet becomes `报关单1`
- more copies are created as `报关单2`, `报关单3`, ...

Yellow highlight is applied only to the `申报要素` sheet HS code cell and to the history-update workbook HS code cell when the final HS code came from HS code library candidate filtering plus LLM selection without a history hit.

## Compatibility Notes

- `.xls` template writing is implemented with `xlwings`, which normally requires Microsoft Excel installed on the machine.
- This project is still pure Python code, but template rendering depends on the local Excel application for high-fidelity `.xls` formatting preservation.
- If your environment cannot run Excel, use `.xlsx` templates or adapt the writer to a LibreOffice conversion flow.
- PDF parsing depends on text being extractable. Scanned-image PDFs may need OCR before use.

## Common Failure Cases

- Missing `description` column in one of the input sheets
- The two input sheets contain different description sets
- Duplicate descriptions inside one sheet
- LLM API key or endpoint is invalid
- HS code library lacks a recognizable customs code column
- Excel is not installed, causing `xlwings` workbook write failures
- Dual-use PDF is image-only and yields no extractable text

## Testing

```bash
pytest
```

Current tests focus on the strict reconciliation rule and header alias normalization.
