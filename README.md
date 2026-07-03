# ETF Comparison Report

Small Python tool that fetches ETF price series from justETF, compares multiple instruments, and exports the result to an Excel report.

The project started as a notebook and was refactored into small scripts so the scraping, analysis, configuration, and export logic stay separate.

![Project flowchart](assets/project_flowchart.png)

## What it does

- Resolves ETF names or ISINs into justETF instruments.
- Downloads historical chart data through `justetf-scraping`.
- Builds comparable time series on both the longest and common available date windows.
- Computes summary metrics such as total return, approximate CAGR, and max drawdown.
- Computes deltas against a configurable base ISIN.
- Exports everything to a multi-sheet Excel file.

## Project structure

```text
.
├── src/
│   ├── main.py                # CLI entrypoint and workflow orchestration
│   ├── settings.py            # Default ETF queries and runtime settings
│   ├── justetf_adapter.py     # justETF integration and data normalization
│   ├── portfolio_analysis.py  # Time-series cleaning, summary metrics, deltas
│   ├── report_exporter.py     # Excel export logic
│   └── text_utils.py          # Small text and Excel helper functions
├── assets/
│   └── project_flowchart.png
├── .gitignore
└── requirements.txt       # Python dependencies
```

## Requirements

- Python 3.10+
- Internet access
- Access to justETF endpoints through the `justetf-scraping` package

Install dependencies with:

```bash
pip install -r requirements.txt
```

The dependency list includes:

```text
pandas
numpy
requests
openpyxl
git+https://github.com/druzsan/justetf-scraping.git
```

## Usage

Run the default report:

```bash
python src/main.py
```

Run with debug logs:

```bash
python src/main.py --debug
```

Write the report to a custom file:

```bash
python src/main.py --out reports/etf_report.xlsx
```

Compare specific ETFs by name or ISIN:

```bash
python src/main.py \
  --query "Vanguard FTSE All-World UCITS ETF (USD) Accumulating" \
  --query "iShares Core MSCI World UCITS ETF USD (Acc)" \
  --query "Invesco Physical Gold ETC"
```

Use a specific base ISIN for the delta comparison:

```bash
python src/main.py --base-isin IE00B3RBWM25
```

Change the chart currency:

```bash
python src/main.py --currency EUR
```

## Configuration

Default values live in `settings.py`.

The most useful settings are:

| Setting | Purpose |
| --- | --- |
| `DEFAULT_QUERIES` | Default ETF names or ISINs used when no `--query` is passed. |
| `JustEtfSettings.currency` | Currency used for chart data. Default: `EUR`. |
| `JustEtfSettings.local_country` | justETF local country. Default: `IT`. |
| `ReportSettings.output_path` | Default Excel output path. |
| `ReportSettings.input_series` | Chart series passed to `compare_charts`. |
| `ReportSettings.base_isin` | Base instrument used for delta comparison. If empty, the first resolved ETF is used. |

## Excel output

The generated workbook contains these sheets when data is available:

| Sheet | Content |
| --- | --- |
| `01_Matches` | Input query, selected ISIN, selected name, and resolution status. |
| `02_Summary` | Start/end values, total return, approximate CAGR, and max drawdown. |
| `03_Chart_Wide_All` | Aligned series using the longest available date range. |
| `04_Chart_Wide_Common` | Aligned series using only dates shared by all ETFs. |
| `05_Delta_vs_Base` | Absolute and percentage differences against the base ISIN. |
| `CH_<ISIN>` | Raw normalized chart data for each ETF. |

## CLI options

| Option | Description |
| --- | --- |
| `--query` | ETF name or ISIN. Can be passed multiple times. |
| `--out` | Output Excel path. Default: `etf_report.xlsx`. |
| `--currency` | Chart currency. Default: `EUR`. |
| `--base-isin` | Base ISIN for delta comparison. |
| `--input-series` | Chart column used by `compare_charts`. |
| `--debug` | Prints progress logs. |

## Notes and limitations

- ETF name resolution depends on the data returned by justETF. If multiple matches are found, the largest fund is preferred when size data is available.
- Passing ISINs directly is usually more reliable than passing long fund names.
- justETF pages and endpoints can change over time, so scraping may occasionally break.
- The report is meant for analysis and research. It is not investment advice.
- CAGR is calculated as an approximation based on the first and last available values.

## Development checks

Run a quick syntax check with:

```bash
python -m py_compile src/main.py src/settings.py src/justetf_adapter.py src/portfolio_analysis.py src/report_exporter.py src/text_utils.py
```

## Suggested workflow

1. Add or change ETF names/ISINs in `settings.py`, or pass them with `--query`.
2. Run the report with `--debug` the first time.
3. Check `01_Matches` to confirm the selected ISINs are correct.
4. Use `04_Chart_Wide_Common` and `02_Summary` for like-for-like comparisons.
5. Use `05_Delta_vs_Base` to inspect relative behavior against the selected benchmark.
