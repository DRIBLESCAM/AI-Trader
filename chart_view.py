
from pathlib import Path
import webbrowser
import argparse

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "market_history"


def carregar_dados(symbol, timeframe):
    arquivo = DATA_DIR / symbol / f"{timeframe}.csv"

    if not arquivo.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {arquivo}")

    df = pd.read_csv(arquivo)

    # Normaliza os nomes das colunas
    df.columns = [col.strip().lower() for col in df.columns]

    aliases = {
        "timestamp": ["timestamp", "time", "datetime", "start_time", "open_time"],
        "open": ["open", "o"],
        "high": ["high", "h"],
        "low": ["low", "l"],
        "close": ["close", "c"],
        "volume": ["volume", "vol", "v"],
    }

    colunas = {}

    for destino, possibilidades in aliases.items():
        for nome in possibilidades:
            if nome in df.columns:
                colunas[destino] = nome
                break

    obrigatorias = ["timestamp", "open", "high", "low", "close"]

    for coluna in obrigatorias:
        if coluna not in colunas:
            raise ValueError(
                f"Coluna obrigatória não encontrada: {coluna}. "
                f"Colunas disponíveis: {list(df.columns)}"
            )

    df = df.rename(columns={
        origem: destino
        for destino, origem in colunas.items()
    })

    if "volume" not in df.columns:
        df["volume"] = 0

    # Converte timestamps
    if pd.api.types.is_numeric_dtype(df["timestamp"]):
        df["timestamp"] = pd.to_datetime(
            df["timestamp"],
            unit="ms",
            errors="coerce",
            utc=True
        )
    else:
        df["timestamp"] = pd.to_datetime(
            df["timestamp"],
            errors="coerce",
            utc=True
        )

    for coluna in ["open", "high", "low", "close", "volume"]:
        df[coluna] = pd.to_numeric(df[coluna], errors="coerce")

    df = df.dropna(
        subset=["timestamp", "open", "high", "low", "close"]
    )

    df = df.sort_values("timestamp")
    df = df.drop_duplicates(subset=["timestamp"])

    return df


def criar_grafico(symbol="BTCUSDT", timeframe="1D"):
    df = carregar_dados(symbol, timeframe)

    # Limita a quantidade exibida para manter o gráfico fluido
    df = df.tail(1000).copy()

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=[0.75, 0.25],
        subplot_titles=("Preço", "Volume")
    )

    fig.add_trace(
        go.Candlestick(
            x=df["timestamp"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name="Candles"
        ),
        row=1,
        col=1
    )

    fig.add_trace(
        go.Bar(
            x=df["timestamp"],
            y=df["volume"],
            name="Volume"
        ),
        row=2,
        col=1
    )

    fig.update_layout(
        title=f"AI-TRADER | {symbol} | {timeframe}",
        template="plotly_dark",
        height=850,
        xaxis_rangeslider_visible=False,
        hovermode="x unified"
    )

    fig.update_yaxes(title_text="Preço", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)

    saida = BASE_DIR / f"grafico_{symbol}_{timeframe}.html"

    fig.write_html(
        str(saida),
        include_plotlyjs=True,
        full_html=True
    )

    webbrowser.open(saida.as_uri())

    print(f"\nGráfico criado: {saida}")
    print(f"Ativo: {symbol}")
    print(f"Timeframe: {timeframe}")
    print(f"Candles exibidos: {len(df)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--timeframe", default="1D")

    args = parser.parse_args()

    criar_grafico(args.symbol, args.timeframe)
