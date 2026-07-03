from __future__ import annotations

import inspect
import re
from collections.abc import Sequence
from typing import Any

import pandas as pd
import requests
import justetf_scraping as js

from text_utils import is_isin, normalize_text


def patch_justetf_session() -> None:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/121.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,it;q=0.8",
            "Connection": "keep-alive",
            "DNT": "1",
            "Upgrade-Insecure-Requests": "1",
        }
    )

    js.helpers.get_requests_session = lambda: session


def resolve_etfs_to_isins(
    queries: Sequence[str],
    *,
    local_country: str = "IT",
    language: str = "en",
    strategy: str = "epg-longOnly",
    prefer_largest_fund: bool = True,
    debug: bool = False,
) -> tuple[dict[str, str], pd.DataFrame, pd.DataFrame]:
    if not queries:
        return {}, pd.DataFrame(), pd.DataFrame()

    if all(is_isin(query) for query in queries):
        mapping = {query: query.strip().upper() for query in queries}
        matches = [
            {
                "query": query,
                "chosen_isin": mapping[query],
                "chosen_name": None,
                "status": "OK(ISIN)",
            }
            for query in queries
        ]
        return mapping, pd.DataFrame(matches), pd.DataFrame()

    try:
        overview = js.load_overview(
            strategy=strategy,
            language=language,
            local_country=local_country,
        )
        if debug:
            print(f"load_overview OK: {len(overview)} rows, {len(overview.columns)} columns")
    except Exception as exc:
        return _build_failed_overview_result(queries, exc, debug=debug)

    name_col = _find_name_column(overview)
    size_col = "size" if "size" in overview.columns else None

    work = overview.copy()
    work["_name_norm"] = work[name_col].astype(str).map(normalize_text)

    mapping: dict[str, str] = {}
    match_rows: list[dict[str, Any]] = []

    for query in queries:
        query_clean = query.strip()

        if is_isin(query_clean):
            mapping[query] = query_clean.upper()
            match_rows.append(
                {
                    "query": query,
                    "chosen_isin": mapping[query],
                    "chosen_name": None,
                    "status": "OK(ISIN)",
                }
            )
            continue

        candidates = _find_candidates(work, query_clean)
        if candidates.empty:
            match_rows.append(
                {
                    "query": query,
                    "chosen_isin": None,
                    "chosen_name": None,
                    "status": "NOT_FOUND",
                }
            )
            continue

        candidates = _sort_candidates(candidates, size_col, prefer_largest_fund)
        chosen = candidates.iloc[0]
        isin = str(chosen.name).strip().upper() if chosen.name is not None else None
        chosen_name = str(chosen.get(name_col, ""))

        if not isin or isin == "NAN":
            match_rows.append(
                {
                    "query": query,
                    "chosen_isin": None,
                    "chosen_name": chosen_name,
                    "status": "FOUND_BUT_NO_ISIN",
                }
            )
            continue

        mapping[query] = isin
        status = "OK(NAME->ISIN)" if len(candidates) == 1 else f"OK(MULTI_MATCH; picked by {size_col or 'order'})"
        match_rows.append(
            {
                "query": query,
                "chosen_isin": isin,
                "chosen_name": chosen_name,
                "status": status,
            }
        )

    return mapping, pd.DataFrame(match_rows), overview


def fetch_charts(
    isin_by_query: dict[str, str],
    *,
    currency: str = "EUR",
    reduce_data: bool = False,
    values_type: str = "MARKET_VALUE",
    include_dividends: bool = True,
    locale: str = "en",
    debug: bool = False,
) -> dict[str, pd.DataFrame]:
    charts: dict[str, pd.DataFrame] = {}
    accepted_params = inspect.signature(js.load_chart).parameters.keys()

    if debug:
        print("load_chart params:", list(accepted_params))

    for isin in isin_by_query.values():
        kwargs = _build_load_chart_kwargs(
            accepted_params,
            currency=currency,
            reduce_data=reduce_data,
            values_type=values_type,
            include_dividends=include_dividends,
            locale=locale,
        )
        df = js.load_chart(isin, **kwargs)
        charts[isin] = _normalize_chart(df)

        if debug:
            print(f"load_chart OK: {isin} ({len(charts[isin])} rows)")

    return charts


def compare_charts(
    charts: dict[str, pd.DataFrame],
    *,
    input_value: str,
    dates: str,
    output_value: str = "relative",
    debug: bool = False,
) -> pd.DataFrame:
    if debug:
        print(f"compare_charts: dates={dates}, input_value={input_value}, output_value={output_value}")

    wide = js.compare_charts(
        charts=charts,
        dates=dates,
        input_value=input_value,
        output_value=output_value,
    )

    if not isinstance(wide.index, pd.DatetimeIndex):
        wide.index = pd.to_datetime(wide.index)

    return wide.sort_index()


def _build_failed_overview_result(
    queries: Sequence[str],
    exc: Exception,
    *,
    debug: bool,
) -> tuple[dict[str, str], pd.DataFrame, pd.DataFrame]:
    if debug:
        print(f"load_overview failed: {type(exc).__name__}: {exc}")

    mapping: dict[str, str] = {}
    rows: list[dict[str, Any]] = []

    for query in queries:
        if is_isin(query):
            mapping[query] = query.strip().upper()
            rows.append(
                {
                    "query": query,
                    "chosen_isin": mapping[query],
                    "chosen_name": None,
                    "status": "OK(ISIN)",
                }
            )
        else:
            rows.append(
                {
                    "query": query,
                    "chosen_isin": None,
                    "chosen_name": None,
                    "status": f"FAILED_OVERVIEW: {type(exc).__name__}: {exc}",
                }
            )

    return mapping, pd.DataFrame(rows), pd.DataFrame()


def _find_name_column(overview: pd.DataFrame) -> str:
    if "name" in overview.columns:
        return "name"

    candidates = [column for column in overview.columns if "name" in column.lower()]
    return candidates[0] if candidates else str(overview.columns[0])


def _find_candidates(work: pd.DataFrame, query: str) -> pd.DataFrame:
    query_norm = normalize_text(query)
    exact = work[work["_name_norm"] == query_norm]

    if not exact.empty:
        return exact

    return work[work["_name_norm"].str.contains(re.escape(query_norm), na=False)]


def _sort_candidates(
    candidates: pd.DataFrame,
    size_col: str | None,
    prefer_largest_fund: bool,
) -> pd.DataFrame:
    if not prefer_largest_fund or not size_col or size_col not in candidates.columns:
        return candidates

    sorted_candidates = candidates.copy()
    sorted_candidates[size_col] = pd.to_numeric(sorted_candidates[size_col], errors="coerce")
    return sorted_candidates.sort_values(size_col, ascending=False, na_position="last")


def _build_load_chart_kwargs(
    accepted_params: Sequence[str],
    *,
    currency: str,
    reduce_data: bool,
    values_type: str,
    include_dividends: bool,
    locale: str,
) -> dict[str, object]:
    params = set(accepted_params)
    kwargs: dict[str, object] = {}

    if "currency" in params:
        kwargs["currency"] = currency
    if "reduce_data" in params:
        kwargs["reduce_data"] = reduce_data
    if "values_type" in params:
        kwargs["values_type"] = values_type
    if "include_dividends" in params:
        kwargs["include_dividends"] = include_dividends
    if "locale" in params:
        kwargs["locale"] = locale
    if "language" in params:
        kwargs["language"] = locale

    return kwargs


def _normalize_chart(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()

    if "date" in result.columns:
        result["date"] = pd.to_datetime(result["date"])
        result = result.set_index("date")

    return result.sort_index()
