
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from pybit.unified_trading import HTTP

from data_validation import validate_candles


# ==========================================
# CONFIGURAÇÕES
# ==========================================

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]

TIMEFRAMES = {
    "1D": "D",
    "4H": "240",
    "1H": "60",
    "30m": "30",
    "15m": "15",
    "5m": "5",
    "1m": "1",
}

HISTORY_DAYS = 180
LIMIT = 1000
REQUEST_DELAY = 0.3

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "market_history"

session = HTTP(testnet=False)


# ==========================================
# COLETA DE CANDLES
# ==========================================

def get_historical_candles(symbol, interval):
    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=HISTORY_DAYS)

    start_ms = int(start_time.timestamp() * 1000)
    end_ms = int(end_time.timestamp() * 1000)

    all_candles = []
    cursor = end_ms

    while cursor > start_ms:

        response = session.get_kline(
            category="spot",
            symbol=symbol,
            interval=interval,
            end=cursor,
            limit=LIMIT
        )

        candles = response["result"]["list"]

        if not candles:
            break

        all_candles.extend(candles)

        oldest_timestamp = min(
            int(candle[0]) for candle in candles
        )

        if oldest_timestamp >= cursor:
            break

        cursor = oldest_timestamp - 1

        if oldest_timestamp <= start_ms:
            break

        time.sleep(REQUEST_DELAY)

    # A paginacao de 180 dias pode levar varios minutos.
    # Atualiza a janela mais recente ao final para que os candles
    # nao envelhecam enquanto os lotes historicos sao baixados.
    refresh_end_time = datetime.now(timezone.utc)
    refresh_end_ms = int(refresh_end_time.timestamp() * 1000)

    latest_response = session.get_kline(
        category="spot",
        symbol=symbol,
        interval=interval,
        end=refresh_end_ms,
        limit=LIMIT
    )
    latest_candles = latest_response["result"]["list"]

    # Substitui os candles recentes antigos pelos valores atualizados,
    # evitando duplicidades conflitantes no processo de validacao.
    latest_timestamps = {
        int(candle[0]) for candle in latest_candles
    }
    all_candles = [
        candle for candle in all_candles
        if int(candle[0]) not in latest_timestamps
    ]
    all_candles.extend(latest_candles)
    end_ms = refresh_end_ms

    records = []

    for candle in all_candles:

        timestamp = int(candle[0])

        if not start_ms <= timestamp < end_ms:
            continue

        records.append({
            "timestamp": pd.to_datetime(
                timestamp, unit="ms", utc=True
            ),
            "open": float(candle[1]),
            "high": float(candle[2]),
            "low": float(candle[3]),
            "close": float(candle[4]),
            "volume": float(candle[5]),
            "turnover": float(candle[6])
        })

    df = pd.DataFrame(records)

    if df.empty:
        return df

    return df.set_index("timestamp")


# ==========================================
# CONSTRUÇÃO DO TIMEFRAME DE 2 MINUTOS
# ==========================================

def build_2m_candles(df_1m):

    if df_1m.empty:
        return df_1m.copy()

    df_2m = df_1m.resample(
        "2min",
        origin="epoch",
        label="left",
        closed="left"
    ).agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
        "turnover": "sum"
    })

    # Só aceita candles completos com dois candles de 1 minuto.
    counts = df_1m["close"].resample(
        "2min",
        origin="epoch",
        label="left",
        closed="left"
    ).count()

    df_2m = df_2m[counts == 2].dropna()

    return df_2m


# ==========================================
# SALVAMENTO DOS DADOS
# ==========================================

def save_candles(symbol, timeframe, df):

    folder = DATA_DIR / symbol
    folder.mkdir(parents=True, exist_ok=True)

    file_path = folder / f"{timeframe}.csv"

    df.to_csv(file_path)

    print(
        f"{symbol} | {timeframe}: "
        f"{len(df)} candles salvos."
    )


# ==========================================
# ATUALIZAÇÃO FINAL DOS DADOS RECENTES
# ==========================================

def refresh_saved_market_data():
    """Atualiza todos os arquivos após a coleta histórica completa."""
    print("\n" + "=" * 60)
    print("ATUALIZANDO CANDLES RECENTES DE TODOS OS ATIVOS")
    print("=" * 60)

    for symbol in SYMBOLS:
        for timeframe, interval in TIMEFRAMES.items():
            file_path = DATA_DIR / symbol / f"{timeframe}.csv"
            if not file_path.exists():
                raise FileNotFoundError(f"Arquivo necessário não encontrado: {file_path}")

            print(f"Atualização final: {symbol} {timeframe}...")
            existing = pd.read_csv(file_path, index_col="timestamp")
            existing.index = pd.to_datetime(existing.index, utc=True, errors="coerce")

            response = session.get_kline(
                category="spot",
                symbol=symbol,
                interval=interval,
                end=int(datetime.now(timezone.utc).timestamp() * 1000),
                limit=LIMIT
            )
            records = [
                {
                    "timestamp": pd.to_datetime(int(c[0]), unit="ms", utc=True),
                    "open": float(c[1]),
                    "high": float(c[2]),
                    "low": float(c[3]),
                    "close": float(c[4]),
                    "volume": float(c[5]),
                    "turnover": float(c[6])
                }
                for c in response["result"]["list"]
            ]
            if not records:
                raise ValueError(f"A Bybit não retornou candles recentes para {symbol} {timeframe}.")

            latest = pd.DataFrame(records).set_index("timestamp")
            combined, quality = validate_candles(
                pd.concat([existing, latest]), timeframe
            )
            print(
                f"Último candle final {symbol} {timeframe}: "
                f"{quality['last_closed_candle']} | {quality['status']}"
            )
            save_candles(symbol, timeframe, combined)
            time.sleep(REQUEST_DELAY)

        one_minute_path = DATA_DIR / symbol / "1m.csv"
        df_1m = pd.read_csv(one_minute_path, index_col="timestamp")
        df_1m.index = pd.to_datetime(df_1m.index, utc=True)
        df_2m = build_2m_candles(df_1m)
        df_2m, quality = validate_candles(df_2m, "2m")
        print(
            f"Último candle final {symbol} 2m: "
            f"{quality['last_closed_candle']} | {quality['status']}"
        )
        save_candles(symbol, "2m", df_2m)


# ==========================================
# EXECUÇÃO
# ==========================================

def main():

    print("=" * 60)
    print("       AI-TRADER | HISTÓRICO DE MERCADO")
    print("=" * 60)

    print(f"\nAtivos: {', '.join(SYMBOLS)}")
    print(f"Histórico: {HISTORY_DAYS} dias")
    print("Timeframes: Diário até 1 minuto\n")

    try:

        for symbol in SYMBOLS:

            print(f"\n{'=' * 45}")
            print(f"COLETANDO {symbol}")
            print(f"{'=' * 45}")

            collected = {}

            for timeframe, interval in TIMEFRAMES.items():

                print(f"\nBuscando candles de {timeframe}...")

                df = get_historical_candles(
                    symbol,
                    interval
                )

                if df.empty:
                    print(
                        f"Nenhum candle encontrado: "
                        f"{symbol} {timeframe}"
                    )
                    continue

                print(
                    f"Último candle recebido da Bybit ({symbol} {timeframe}): "
                    f"{df.index.max()}"
                )

                df, quality = validate_candles(df, timeframe)

                print(
                    f"Último candle após validação ({symbol} {timeframe}): "
                    f"{quality['last_closed_candle']}"
                )

                print(
                    f"Qualidade {symbol} {timeframe}: "
                    f"{quality['status']} | "
                    f"{quality['candles_validated']} candles | "
                    f"{quality['gap_count']} intervalo(s) com lacunas"
                )

                for warning in quality["warnings"]:
                    print(f"AVISO: {warning}")

                collected[timeframe] = df

                save_candles(
                    symbol,
                    timeframe,
                    df
                )

            # O timeframe de 2 minutos é construído
            # a partir dos candles de 1 minuto.

            if "1m" in collected:

                print("\nConstruindo candles de 2 minutos...")

                df_2m = build_2m_candles(
                    collected["1m"]
                )

                if not df_2m.empty:
                    df_2m, quality = validate_candles(df_2m, "2m")

                    print(
                        f"Qualidade {symbol} 2m: "
                        f"{quality['status']} | "
                        f"{quality['candles_validated']} candles | "
                        f"{quality['gap_count']} intervalo(s) com lacunas"
                    )

                    for warning in quality["warnings"]:
                        print(f"AVISO: {warning}")

                    save_candles(
                        symbol,
                        "2m",
                        df_2m
                    )

        refresh_saved_market_data()

        print("\n" + "=" * 60)
        print("COLETA DE HISTÓRICO CONCLUÍDA!")
        print("=" * 60)

    except Exception as error:

        print("\nERRO NA COLETA DE DADOS:")
        print(error)


if __name__ == "__main__":
    main()
