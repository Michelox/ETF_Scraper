from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

from justetf_adapter import compare_charts, fetch_charts, patch_justetf_session, resolve_etfs_to_isins
from portfolio_analysis import build_delta_vs_base, build_summary, clean_wide_chart
from report_exporter import export_excel_report
from settings import DEFAULT_QUERIES, JustEtfSettings, ReportSettings


def run_etf_report(
    report_settings: ReportSettings | None = None,
    justetf_settings: JustEtfSettings | None = None,
    *,
    debug: bool = False,
) -> Path:
    report_settings = report_settings or ReportSettings()
    justetf_settings = justetf_settings or JustEtfSettings()

    patch_justetf_session()

    isin_by_query, matches, _ = resolve_etfs_to_isins(
        report_settings.queries,
        local_country=justetf_settings.local_country,
        language=justetf_settings.language,
        strategy=justetf_settings.strategy,
        debug=debug,
    )

    if not isin_by_query:
        raise RuntimeError("No ETF could be resolved to an ISIN.")

    charts = fetch_charts(
        isin_by_query,
        currency=justetf_settings.currency,
        reduce_data=justetf_settings.reduce_data,
        values_type=justetf_settings.values_type,
        include_dividends=justetf_settings.include_dividends,
        locale=justetf_settings.locale,
        debug=debug,
    )

    wide_all = compare_charts(
        charts,
        input_value=report_settings.input_series,
        dates="longest",
        output_value=report_settings.output_value,
        debug=debug,
    )
    wide_common = compare_charts(
        charts,
        input_value=report_settings.input_series,
        dates="shortest",
        output_value=report_settings.output_value,
        debug=debug,
    )

    wide_all = clean_wide_chart(wide_all)
    wide_common = clean_wide_chart(wide_common, drop_missing=True)

    base_isin = report_settings.base_isin or next(iter(isin_by_query.values()))
    delta_vs_base = build_delta_vs_base(wide_common, base_isin=base_isin)
    summary = build_summary(wide_common)

    return export_excel_report(
        output_path=report_settings.output_path,
        matches=matches,
        charts=charts,
        wide_all=wide_all,
        wide_common=wide_common,
        delta_vs_base=delta_vs_base,
        summary=summary,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build an ETF comparison Excel report.")
    parser.add_argument("--query", action="append", dest="queries", help="ETF name or ISIN. Can be repeated.")
    parser.add_argument("--out", default="etf_report.xlsx", help="Output Excel path.")
    parser.add_argument("--currency", default="EUR", help="Chart currency.")
    parser.add_argument("--base-isin", default=None, help="Base ISIN for delta comparison.")
    parser.add_argument("--input-series", default="quote_with_reinvested_dividends", help="Chart column used by compare_charts.")
    parser.add_argument("--debug", action="store_true", help="Print progress logs.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    queries = args.queries or DEFAULT_QUERIES

    report_settings = ReportSettings(
        queries=queries,
        output_path=args.out,
        input_series=args.input_series,
        base_isin=args.base_isin,
    )
    justetf_settings = replace(JustEtfSettings(), currency=args.currency)

    output = run_etf_report(report_settings, justetf_settings, debug=args.debug)
    print(f"Report written to: {output}")


if __name__ == "__main__":
    main()
