from __future__ import annotations

from dataclasses import dataclass, field


DEFAULT_QUERIES = [
    "Vanguard FTSE All-World UCITS ETF (USD) Accumulating",
    "iShares Core MSCI World UCITS ETF USD (Acc)",
    "Invesco Physical Gold ETC",
]


@dataclass(frozen=True)
class JustEtfSettings:
    local_country: str = "IT"
    language: str = "en"
    strategy: str = "epg-longOnly"
    currency: str = "EUR"
    reduce_data: bool = False
    values_type: str = "MARKET_VALUE"
    include_dividends: bool = True
    locale: str = "en"


@dataclass(frozen=True)
class ReportSettings:
    queries: list[str] = field(default_factory=lambda: DEFAULT_QUERIES.copy())
    output_path: str = "etf_report.xlsx"
    input_series: str = "quote_with_reinvested_dividends"
    output_value: str = "relative"
    base_isin: str | None = None
