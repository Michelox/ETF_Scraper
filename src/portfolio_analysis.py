from __future__ import annotations

import numpy as np
import pandas as pd

PREFERRED_CHART_COLUMNS = [
    "relative_with_reinvested_dividends",
    "quote_with_reinvested_dividends",
    "relative_with_dividends",
    "quote_with_dividends",
    "relative",
    "quote",
]


def build_wide_chart(
    charts: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame | None, dict[str, str | None]]:
    chosen_column_by_isin: dict[str, str | None] = {}
    wide_parts: list[pd.Series] = []

    for isin, df in charts.items():
        column = _choose_chart_column(df)
        chosen_column_by_isin[isin] = column

        if column is not None:
            wide_parts.append(df[column].rename(isin))

    if not wide_parts:
        return None, chosen_column_by_isin

    return pd.concat(wide_parts, axis=1).sort_index(), chosen_column_by_isin


def build_common_window(wide: pd.DataFrame | None) -> pd.DataFrame | None:
    if wide is None:
        return None
    return wide.dropna(how="any")


def build_from_common_start(wide: pd.DataFrame | None) -> pd.DataFrame | None:
    if wide is None:
        return None

    common = wide.dropna(how="any")
    if common.empty:
        return wide.iloc[0:0]

    return wide.loc[common.index.min() :]


def build_delta_vs_base(
    wide: pd.DataFrame,
    *,
    base_isin: str,
) -> pd.DataFrame:
    if base_isin not in wide.columns:
        raise ValueError(f"base_isin {base_isin} not found in columns: {list(wide.columns)}")

    base = wide[base_isin]
    rows: list[pd.DataFrame] = []

    for isin in wide.columns:
        if isin == base_isin:
            continue

        other = wide[isin]
        pct_diff = np.where(base.values == 0, np.nan, (other.values / base.values) - 1.0)
        rows.append(
            pd.DataFrame(
                {
                    "date": wide.index,
                    "base_isin": base_isin,
                    "other_isin": isin,
                    "base": base.values,
                    "other": other.values,
                    "diff": (other - base).values,
                    "pct_diff": pct_diff,
                }
            )
        )

    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def build_summary(series_wide: pd.DataFrame | None) -> pd.DataFrame:
    if series_wide is None or series_wide.empty or len(series_wide) < 5:
        return pd.DataFrame()

    start_date = series_wide.index.min()
    end_date = series_wide.index.max()
    years = _year_fraction(start_date, end_date)
    rows: list[dict[str, object]] = []

    for isin in series_wide.columns:
        series = series_wide[isin].dropna()
        if len(series) < 2:
            continue

        start_value = float(series.iloc[0])
        end_value = float(series.iloc[-1])
        total_return = (end_value / start_value - 1.0) if start_value else np.nan
        cagr = (end_value / start_value) ** (1 / years) - 1.0 if start_value and years > 0 else np.nan
        drawdown = series / series.cummax() - 1.0

        rows.append(
            {
                "isin": isin,
                "start": start_date.date(),
                "end": end_date.date(),
                "start_value": start_value,
                "end_value": end_value,
                "total_return": total_return,
                "cagr_approx": cagr,
                "max_drawdown": float(drawdown.min()),
            }
        )

    summary = pd.DataFrame(rows)
    if not summary.empty:
        summary = summary.sort_values("total_return", ascending=False)

    return summary


def clean_wide_chart(wide: pd.DataFrame, *, drop_missing: bool = False) -> pd.DataFrame:
    result = wide.replace([np.inf, -np.inf], np.nan)
    return result.dropna(how="any") if drop_missing else result


def _choose_chart_column(df: pd.DataFrame) -> str | None:
    for column in PREFERRED_CHART_COLUMNS:
        if column in df.columns:
            return column

    numeric_columns = df.select_dtypes(include=["number"]).columns.tolist()
    return numeric_columns[0] if numeric_columns else None


def _year_fraction(start_date: pd.Timestamp, end_date: pd.Timestamp) -> float:
    days = (end_date - start_date).days
    return days / 365.25 if days > 0 else float("nan")
