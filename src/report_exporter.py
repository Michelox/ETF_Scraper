from __future__ import annotations

from pathlib import Path

import pandas as pd

from text_utils import safe_excel_sheet_name


def export_excel_report(
    *,
    output_path: str | Path,
    matches: pd.DataFrame,
    charts: dict[str, pd.DataFrame],
    wide_all: pd.DataFrame | None,
    wide_common: pd.DataFrame | None,
    delta_vs_base: pd.DataFrame,
    summary: pd.DataFrame,
) -> Path:
    output = Path(output_path)

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        matches.to_excel(writer, sheet_name="01_Matches", index=False)

        if not summary.empty:
            summary.to_excel(writer, sheet_name="02_Summary", index=False)
        if wide_all is not None and not wide_all.empty:
            wide_all.to_excel(writer, sheet_name="03_Chart_Wide_All")
        if wide_common is not None and not wide_common.empty:
            wide_common.to_excel(writer, sheet_name="04_Chart_Wide_Common")
        if not delta_vs_base.empty:
            delta_vs_base.to_excel(writer, sheet_name="05_Delta_vs_Base", index=False)

        for isin, chart in charts.items():
            chart.to_excel(writer, sheet_name=safe_excel_sheet_name(isin, prefix="CH_"))

    return output
