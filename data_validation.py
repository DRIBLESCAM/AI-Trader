from datetime import datetime, timezone

import numpy as np
import pandas as pd


TIMEFRAME_MILLISECONDS = {
    "1m": 60_000,
    "2m": 120_000,
    "5m": 300_000,
    "15m": 900_000,
    "30m": 1_800_000,
    "1H": 3_600_000,
    "4H": 14_400_000,
    "1D": 86_400_000,
}

REQUIRED_COLUMNS = ["open", "high", "low", "close", "volume"]


def validate_candles(df, timeframe, now=None):
    """
    Validate market candles before they are saved or analyzed.

    Returns the normalized DataFrame and a quality report.
    Critical inconsistencies raise ValueError instead of being silently removed.
    """
    if timeframe not in TIMEFRAME_MILLISECONDS:
        raise ValueError(f"Timeframe não suportado para validação: {timeframe}")

    if df is None or df.empty:
        raise ValueError(f"Nenhum candle recebido para o timeframe {timeframe}.")

    result = df.copy()
    original_count = len(result)
    warnings = []

    has_timestamp_column = "timestamp" in result.columns

    if has_timestamp_column:
        timestamps = pd.to_datetime(
            result["timestamp"],
            utc=True,
            errors="coerce"
        )
    elif isinstance(result.index, pd.DatetimeIndex):
        timestamps = pd.Series(
            pd.to_datetime(result.index, utc=True, errors="coerce"),
            index=result.index
        )
    else:
        raise ValueError(
            "Dados sem coluna 'timestamp' ou índice DatetimeIndex."
        )

    if timestamps.isna().any():
        invalid_count = int(timestamps.isna().sum())
        raise ValueError(
            f"Qualidade dos dados reprovada: {invalid_count} timestamp(s) inválido(s)."
        )

    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in result.columns
    ]
    if missing_columns:
        raise ValueError(
            f"Qualidade dos dados reprovada: colunas ausentes {missing_columns}."
        )

    numeric_columns = REQUIRED_COLUMNS.copy()
    if "turnover" in result.columns:
        numeric_columns.append("turnover")

    for column in numeric_columns:
        result[column] = pd.to_numeric(result[column], errors="coerce")

    invalid_numeric = result[numeric_columns].isna().any(axis=1)
    if invalid_numeric.any():
        raise ValueError(
            "Qualidade dos dados reprovada: "
            f"{int(invalid_numeric.sum())} candle(s) com valores numéricos ausentes ou inválidos."
        )

    numeric_values = result[numeric_columns].to_numpy(dtype=float)
    if not np.isfinite(numeric_values).all():
        raise ValueError(
            "Qualidade dos dados reprovada: valores infinitos ou não finitos encontrados."
        )

    if (result[["open", "high", "low", "close"]] <= 0).any().any():
        raise ValueError(
            "Qualidade dos dados reprovada: preço OHLC zero ou negativo."
        )

    if (result["volume"] < 0).any():
        raise ValueError(
            "Qualidade dos dados reprovada: volume negativo."
        )

    if "turnover" in result.columns and (result["turnover"] < 0).any():
        raise ValueError(
            "Qualidade dos dados reprovada: turnover negativo."
        )

    invalid_ohlc = (
        (result["high"] < result[["open", "close", "low"]].max(axis=1))
        | (result["low"] > result[["open", "close", "high"]].min(axis=1))
    )
    if invalid_ohlc.any():
        raise ValueError(
            "Qualidade dos dados reprovada: "
            f"{int(invalid_ohlc.sum())} candle(s) com relações OHLC impossíveis."
        )

    timestamp_values = pd.DatetimeIndex(timestamps)
    interval_ms = TIMEFRAME_MILLISECONDS[timeframe]
    # DatetimeIndex.asi8 uses the index's native resolution (s, ms, us or ns).
    # Normalize explicitly to milliseconds before comparing with timeframe intervals.
    timestamp_ms = timestamp_values.as_unit("ms").asi8

    misaligned = (timestamp_ms % interval_ms) != 0
    if misaligned.any():
        raise ValueError(
            "Qualidade dos dados reprovada: "
            f"{int(misaligned.sum())} timestamp(s) fora do alinhamento de {timeframe}."
        )

    if has_timestamp_column:
        result["timestamp"] = timestamp_values
        ordered = timestamp_values.is_monotonic_increasing
        result = result.assign(_validation_timestamp=timestamp_values)
    else:
        ordered = timestamp_values.is_monotonic_increasing
        result = result.copy()
        result.index = timestamp_values
        result.index.name = "timestamp"
        result = result.assign(_validation_timestamp=timestamp_values)

    reordered = not ordered
    if reordered:
        warnings.append("Candles estavam fora de ordem cronológica e foram reordenados.")

    duplicate_mask = result["_validation_timestamp"].duplicated(keep=False)
    duplicates_removed = 0

    if duplicate_mask.any():
        duplicate_rows = result.loc[duplicate_mask]
        compare_columns = [
            column for column in result.columns
            if column != "_validation_timestamp"
        ]

        for _, group in duplicate_rows.groupby("_validation_timestamp"):
            if any(group[column].nunique(dropna=False) > 1 for column in compare_columns):
                raise ValueError(
                    "Qualidade dos dados reprovada: timestamps duplicados "
                    "com valores OHLCV divergentes."
                )

        duplicates_removed = int(result["_validation_timestamp"].duplicated().sum())
        result = result.drop_duplicates(
            subset="_validation_timestamp",
            keep="last"
        )
        warnings.append(
            f"{duplicates_removed} candle(s) duplicado(s) idêntico(s) foram removidos."
        )

    result = result.sort_values("_validation_timestamp")

    current_time = pd.Timestamp(now or datetime.now(timezone.utc))
    if current_time.tzinfo is None:
        current_time = current_time.tz_localize("UTC")
    else:
        current_time = current_time.tz_convert("UTC")

    candle_times = (
        result["timestamp"]
        if has_timestamp_column
        else pd.Series(result.index, index=result.index)
    )
    incomplete_mask = (
        candle_times + pd.to_timedelta(interval_ms, unit="ms")
    ) > current_time
    incomplete_removed = int(incomplete_mask.sum())

    if incomplete_removed:
        result = result.loc[~incomplete_mask]
        warnings.append(
            f"{incomplete_removed} candle(s) ainda em formação foram excluídos."
        )

    if result.empty:
        raise ValueError(
            f"Nenhum candle fechado e válido restou para {timeframe}."
        )

    clean_timestamps = (
        pd.DatetimeIndex(result["timestamp"])
        if has_timestamp_column
        else pd.DatetimeIndex(result.index)
    )
    latest_age = current_time - clean_timestamps[-1]
    maximum_age = pd.Timedelta(milliseconds=interval_ms * 3)

    if latest_age > maximum_age:
        raise ValueError(
            f"Qualidade dos dados reprovada: último candle fechado de {timeframe} "
            f"está desatualizado há {latest_age}."
        )

    deltas = clean_timestamps.to_series().diff().dropna()
    gaps = deltas[deltas > pd.Timedelta(milliseconds=interval_ms)]
    missing_candles = int(
        ((gaps / pd.Timedelta(milliseconds=interval_ms)).round() - 1)
        .clip(lower=1)
        .sum()
    )

    if len(gaps):
        warnings.append(
            f"Foram detectados {len(gaps)} intervalo(s) com lacunas, "
            f"totalizando aproximadamente {missing_candles} candle(s) ausente(s)."
        )

    result = result.drop(columns=["_validation_timestamp"])
    if not has_timestamp_column:
        result.index.name = "timestamp"

    report = {
        "status": "VALIDADO COM AVISOS" if warnings else "VALIDADO",
        "timeframe": timeframe,
        "candles_received": original_count,
        "candles_validated": len(result),
        "duplicates_removed": duplicates_removed,
        "reordered": reordered,
        "incomplete_removed": incomplete_removed,
        "gap_count": len(gaps),
        "missing_candles_estimate": missing_candles,
        "last_closed_candle": str(clean_timestamps[-1]),
        "latest_age_seconds": int(latest_age.total_seconds()),
        "warnings": warnings,
    }

    return result, report
