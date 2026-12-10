
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


BASE_URL = "https://api.bybit.com"

TIMEOUT = 15
QUOTE_COIN = "USDT"
DISPLAY_LIMIT = 30


def request_bybit(endpoint, params=None):
    """
    Consulta um endpoint público da API Bybit V5.
    """

    url = f"{BASE_URL}{endpoint}"

    if params:
        url += "?" + urlencode(params)

    request = Request(
        url,
        headers={
            "User-Agent": "AI-Trader/1.0",
            "Accept": "application/json"
        }
    )

    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))

        if data.get("retCode") != 0:
            raise RuntimeError(
                f"Erro da Bybit: {data.get('retMsg')}"
            )

        return data.get("result", {})

    except HTTPError as error:
        raise RuntimeError(
            f"Erro HTTP {error.code} ao consultar a Bybit."
        ) from error

    except URLError as error:
        raise RuntimeError(
            f"Falha de conexão com a Bybit: {error.reason}"
        ) from error

    except TimeoutError as error:
        raise RuntimeError(
            "Tempo limite de conexão com a Bybit."
        ) from error


def get_spot_symbols():
    """
    Busca os pares Spot disponíveis na Bybit.
    """

    result = request_bybit(
        "/v5/market/instruments-info",
        {
            "category": "spot"
        }
    )

    instruments = result.get("list", [])

    symbols = {}

    for instrument in instruments:

        if instrument.get("status") != "Trading":
            continue

        if instrument.get("quoteCoin") != QUOTE_COIN:
            continue

        symbol = instrument.get("symbol")

        if symbol:
            symbols[symbol] = {
                "symbol": symbol,
                "base_coin": instrument.get("baseCoin"),
                "quote_coin": instrument.get("quoteCoin")
            }

    return symbols


def get_spot_tickers():
    """
    Busca preços e movimentações de todos os pares Spot.
    """

    result = request_bybit(
        "/v5/market/tickers",
        {
            "category": "spot"
        }
    )

    return result.get("list", [])


def to_float(value):
    try:
        return float(value or 0)
    except (ValueError, TypeError):
        return 0.0


def get_market_data():
    """
    Combina os pares disponíveis com os dados de mercado.
    Retorna todos os pares Spot cotados em USDT.
    """

    symbols = get_spot_symbols()
    tickers = get_spot_tickers()

    market_data = []

    for ticker in tickers:

        symbol = ticker.get("symbol")

        if symbol not in symbols:
            continue

        instrument = symbols[symbol]

        item = {
            "symbol": symbol,
            "base_coin": instrument["base_coin"],
            "quote_coin": instrument["quote_coin"],
            "last_price": to_float(ticker.get("lastPrice")),
            "change_24h": to_float(
                ticker.get("price24hPcnt")
            ) * 100,
            "volume_24h": to_float(ticker.get("volume24h")),
            "turnover_24h": to_float(
                ticker.get("turnover24h")
            ),
            "high_24h": to_float(ticker.get("highPrice24h")),
            "low_24h": to_float(ticker.get("lowPrice24h"))
        }

        market_data.append(item)

    market_data.sort(
        key=lambda item: item["turnover_24h"],
        reverse=True
    )

    return market_data


def format_number(value):
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f}B"

    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"

    if value >= 1_000:
        return f"{value / 1_000:.2f}K"

    return f"{value:.2f}"


def show_market(market_data):
    """
    Exibe os ativos com maior volume financeiro em 24 horas.
    """

    print("\n" + "=" * 85)
    print("                 AI-TRADER | BYBIT SPOT")
    print("=" * 85)

    print(f"\nPares Spot USDT encontrados: {len(market_data)}")
    print(f"Exibindo os {min(DISPLAY_LIMIT, len(market_data))} "
          "com maior volume financeiro.\n")

    print(
        f"{'ATIVO':<15}"
        f"{'PREÇO (USDT)':>17}"
        f"{'VAR. 24H':>13}"
        f"{'VOLUME 24H':>15}"
        f"{'MÁX. 24H':>13}"
        f"{'MÍN. 24H':>13}"
    )

    print("-" * 85)

    for item in market_data[:DISPLAY_LIMIT]:

        change = item["change_24h"]

        print(
            f"{item['symbol']:<15}"
            f"{item['last_price']:>17.8f}"
            f"{change:>+12.2f}%"
            f"{format_number(item['turnover_24h']):>15}"
            f"{item['high_24h']:>13.6f}"
            f"{item['low_24h']:>13.6f}"
        )

    print("\n" + "=" * 85)
    print("Consulta de mercado concluída.")
    print("=" * 85)


def main():

    print("\nIniciando monitoramento do mercado Spot...")
    print("Conectando à API pública da Bybit...\n")

    try:
        market_data = get_market_data()

        if not market_data:
            print("Nenhum par Spot USDT encontrado.")
            return

        show_market(market_data)

    except Exception as error:
        print(f"\nERRO AO CONSULTAR O MERCADO: {error}")


if __name__ == "__main__":
    main()
