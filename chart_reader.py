from pathlib import Path
import webbrowser

import pandas as pd
import plotly.graph_objects as go


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "market_history"

SYMBOL = "BTCUSDT"
TIMEFRAME = "1D"

# ESTRUTURA EXTERNA
SWING_WINDOW = 5

# MICROESTRUTURA INTERNA
INTERNAL_SWING_WINDOW = 2

ATR_PERIOD = 14
ATR_MULTIPLIER = 1.0

LIQUIDITY_ATR_TOLERANCE = 0.20
FVG_MIN_ATR_SIZE = 0.15

OB_LOOKBACK = 10
OB_MIN_DISPLACEMENT_ATR = 1.0

# POIs
POI_NEAR_ATR = 1.0
POI_RELEVANT_ATR = 2.0

# CONTEXTO E HIERARQUIA
CONTEXT_RECENCY_CANDLES = 30

# WYCKOFF
WYCKOFF_MIN_RANGE_CANDLES = 20
WYCKOFF_MAX_RANGE_CANDLES = 60
WYCKOFF_RANGE_ATR_MULTIPLIER = 12.0
WYCKOFF_CLIMAX_VOLUME_MULTIPLIER = 1.5
WYCKOFF_CONFIRM_VOLUME_MULTIPLIER = 1.2
WYCKOFF_EVENT_LOOKAHEAD = 15
WYCKOFF_BREAKOUT_ATR_MULTIPLIER = 1.0


def load_candles(symbol=SYMBOL, timeframe=TIMEFRAME):
    file_path = DATA_DIR / symbol / f"{timeframe}.csv"

    if not file_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

    df = pd.read_csv(file_path)
    df.columns = [str(col).strip().lower() for col in df.columns]

    aliases = {
        "timestamp": ["timestamp", "time", "datetime", "start_time", "open_time"],
        "open": ["open", "o"],
        "high": ["high", "h"],
        "low": ["low", "l"],
        "close": ["close", "c"],
        "volume": ["volume", "vol", "v"],
    }

    rename = {}

    for target, possibilities in aliases.items():
        for name in possibilities:
            if name in df.columns:
                rename[name] = target
                break

    df = df.rename(columns=rename)

    required = ["timestamp", "open", "high", "low", "close"]
    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(
            f"Colunas ausentes: {missing}. "
            f"Encontradas: {list(df.columns)}"
        )

    if "volume" not in df.columns:
        df["volume"] = 0

    if pd.api.types.is_numeric_dtype(df["timestamp"]):
        df["timestamp"] = pd.to_datetime(
            df["timestamp"], unit="ms", utc=True, errors="coerce"
        )
    else:
        df["timestamp"] = pd.to_datetime(
            df["timestamp"], utc=True, errors="coerce"
        )

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=required)
    df = df.sort_values("timestamp")
    df = df.drop_duplicates(subset="timestamp")
    df = df.reset_index(drop=True)

    return df


def calculate_atr(df, period=ATR_PERIOD):
    previous_close = df["close"].shift(1)

    true_range = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - previous_close).abs(),
            (df["low"] - previous_close).abs()
        ],
        axis=1
    ).max(axis=1)

    df["atr"] = true_range.rolling(
        window=period,
        min_periods=period
    ).mean()

    return df


# =============================================================
# IDENTIFICAÇÃO DE PIVÔS
# =============================================================

def identify_swings(df, window=SWING_WINDOW):
    swings = []

    for i in range(window, len(df) - window):
        current_high = df.loc[i, "high"]
        current_low = df.loc[i, "low"]

        previous = df.iloc[i - window:i]
        following = df.iloc[i + 1:i + window + 1]

        is_high = (
            current_high > previous["high"].max()
            and current_high >= following["high"].max()
        )

        is_low = (
            current_low < previous["low"].min()
            and current_low <= following["low"].min()
        )

        if is_high:
            swings.append({
                "index": i,
                "timestamp": df.loc[i, "timestamp"],
                "price": current_high,
                "atr": df.loc[i, "atr"],
                "type": "HIGH"
            })

        if is_low:
            swings.append({
                "index": i,
                "timestamp": df.loc[i, "timestamp"],
                "price": current_low,
                "atr": df.loc[i, "atr"],
                "type": "LOW"
            })

    swings.sort(key=lambda item: item["index"])
    return swings


def compress_swings(swings):
    compressed = []

    for swing in swings:
        if not compressed:
            compressed.append(swing)
            continue

        previous = compressed[-1]

        if swing["type"] == previous["type"]:
            if swing["type"] == "HIGH":
                if swing["price"] > previous["price"]:
                    compressed[-1] = swing
            else:
                if swing["price"] < previous["price"]:
                    compressed[-1] = swing
        else:
            compressed.append(swing)

    return compressed


def filter_significant_swings(
    swings,
    atr_multiplier=ATR_MULTIPLIER
):
    filtered = compress_swings(swings)
    changed = True

    while changed and len(filtered) >= 3:
        changed = False

        for i in range(1, len(filtered) - 1):
            left = filtered[i - 1]
            middle = filtered[i]
            right = filtered[i + 1]

            left_move = abs(middle["price"] - left["price"])
            right_move = abs(right["price"] - middle["price"])

            atr_values = [
                value
                for value in [left["atr"], middle["atr"], right["atr"]]
                if pd.notna(value) and value > 0
            ]

            if not atr_values:
                continue

            threshold = max(atr_values) * atr_multiplier

            if left_move < threshold or right_move < threshold:
                del filtered[i]
                filtered = compress_swings(filtered)
                changed = True
                break

    return filtered


def classify_structure(swings):
    previous_high = None
    previous_low = None

    for swing in swings:
        if swing["type"] == "HIGH":
            if previous_high is None:
                swing["classification"] = "H"
            elif swing["price"] > previous_high:
                swing["classification"] = "HH"
            else:
                swing["classification"] = "LH"

            previous_high = swing["price"]

        else:
            if previous_low is None:
                swing["classification"] = "L"
            elif swing["price"] > previous_low:
                swing["classification"] = "HL"
            else:
                swing["classification"] = "LL"

            previous_low = swing["price"]

    return swings


# =============================================================
# MICROESTRUTURA INTERNA
# =============================================================

def identify_internal_structure(df):
    raw_internal_swings = identify_swings(
        df,
        window=INTERNAL_SWING_WINDOW
    )

    internal_swings = compress_swings(raw_internal_swings)
    internal_swings = classify_structure(internal_swings)

    return raw_internal_swings, internal_swings


def detect_internal_structure_events(df, internal_swings):
    confirmed_swings = sorted(
        internal_swings,
        key=lambda swing: (
            swing["index"] + INTERNAL_SWING_WINDOW,
            swing["index"]
        )
    )

    active_highs = []
    active_lows = []
    events = []

    swing_position = 0
    internal_bias = "NEUTRAL"

    for candle_index in range(1, len(df)):
        while swing_position < len(confirmed_swings):
            swing = confirmed_swings[swing_position]
            confirmation_index = (
                swing["index"] + INTERNAL_SWING_WINDOW
            )

            if confirmation_index > candle_index:
                break

            level = {
                **swing,
                "confirmation_index": confirmation_index,
                "broken": False
            }

            if swing["type"] == "HIGH":
                active_highs.append(level)
            else:
                active_lows.append(level)

            swing_position += 1

        previous_close = df.loc[candle_index - 1, "close"]
        current_close = df.loc[candle_index, "close"]

        crossed_highs = [
            level for level in active_highs
            if (
                not level["broken"]
                and level["index"] < candle_index
                and previous_close <= level["price"]
                and current_close > level["price"]
            )
        ]

        crossed_lows = [
            level for level in active_lows
            if (
                not level["broken"]
                and level["index"] < candle_index
                and previous_close >= level["price"]
                and current_close < level["price"]
            )
        ]

        if crossed_highs and crossed_lows:
            for crossed in crossed_highs + crossed_lows:
                crossed["broken"] = True
            continue

        if crossed_highs:
            level = max(crossed_highs, key=lambda item: item["index"])

            event_type = (
                "CHoCH INTERNO DE ALTA"
                if internal_bias == "BEARISH"
                else "BOS INTERNO DE ALTA"
            )

            for crossed in crossed_highs:
                crossed["broken"] = True

            events.append({
                "index": candle_index,
                "timestamp": df.loc[candle_index, "timestamp"],
                "price": current_close,
                "level": level["price"],
                "level_timestamp": level["timestamp"],
                "type": event_type,
                "direction": "BULLISH",
                "internal": True
            })

            internal_bias = "BULLISH"

        elif crossed_lows:
            level = max(crossed_lows, key=lambda item: item["index"])

            event_type = (
                "CHoCH INTERNO DE BAIXA"
                if internal_bias == "BULLISH"
                else "BOS INTERNO DE BAIXA"
            )

            for crossed in crossed_lows:
                crossed["broken"] = True

            events.append({
                "index": candle_index,
                "timestamp": df.loc[candle_index, "timestamp"],
                "price": current_close,
                "level": level["price"],
                "level_timestamp": level["timestamp"],
                "type": event_type,
                "direction": "BEARISH",
                "internal": True
            })

            internal_bias = "BEARISH"

    return events


def get_structural_bias(highs, lows):
    if len(highs) < 2 or len(lows) < 2:
        return "NEUTRAL"

    higher_high = highs[-1]["price"] > highs[-2]["price"]
    higher_low = lows[-1]["price"] > lows[-2]["price"]

    lower_high = highs[-1]["price"] < highs[-2]["price"]
    lower_low = lows[-1]["price"] < lows[-2]["price"]

    if higher_high and higher_low:
        return "BULLISH"

    if lower_high and lower_low:
        return "BEARISH"

    return "NEUTRAL"


def identify_market_trend(swings):
    highs = [s for s in swings if s["type"] == "HIGH"]
    lows = [s for s in swings if s["type"] == "LOW"]

    last_high = highs[-1] if highs else None
    last_low = lows[-1] if lows else None

    bias = get_structural_bias(highs, lows)

    if bias == "BULLISH":
        trend = "TENDÊNCIA DE ALTA"
    elif bias == "BEARISH":
        trend = "TENDÊNCIA DE BAIXA"
    else:
        trend = "LATERALIZAÇÃO OU TRANSIÇÃO"

    return {
        "trend": trend,
        "bias": bias,
        "last_high": last_high,
        "last_low": last_low
    }


# =============================================================
# PREMIUM, DISCOUNT, EQUILIBRIUM E DEALING RANGE
# =============================================================

def calculate_premium_discount(df, swings):
    highs = [s for s in swings if s["type"] == "HIGH"]
    lows = [s for s in swings if s["type"] == "LOW"]

    if not highs or not lows:
        return None

    last_high = highs[-1]
    last_low = lows[-1]

    range_high = max(last_high["price"], last_low["price"])
    range_low = min(last_high["price"], last_low["price"])
    range_width = range_high - range_low

    if range_width <= 0:
        return None

    equilibrium = range_low + range_width * 0.50
    current_price = df.iloc[-1]["close"]

    position_percentage = (
        (current_price - range_low) / range_width
    ) * 100

    confirmation_index = (
        max(last_high["index"], last_low["index"]) + SWING_WINDOW
    )

    if confirmation_index >= len(df):
        return None

    breakout = None

    for i in range(confirmation_index + 1, len(df)):
        candle = df.iloc[i]
        close = candle["close"]

        if close > range_high:
            breakout = {
                "index": i,
                "timestamp": candle["timestamp"],
                "price": close,
                "boundary": range_high,
                "direction": "ACIMA",
                "type": "ROMPIMENTO DE RANGE HIGH"
            }
            break

        if close < range_low:
            breakout = {
                "index": i,
                "timestamp": candle["timestamp"],
                "price": close,
                "boundary": range_low,
                "direction": "ABAIXO",
                "type": "ROMPIMENTO DE RANGE LOW"
            }
            break

    if breakout is not None:
        range_status = (
            "ROMPIDO ACIMA"
            if breakout["direction"] == "ACIMA"
            else "ROMPIDO ABAIXO"
        )
        position = f"RANGE {range_status}"
        range_end_index = breakout["index"]
        premium_discount_status = "INATIVO - RANGE ROMPIDO"

    else:
        range_status = "ATIVO"

        if current_price > range_high:
            position = "ACIMA DO DEALING RANGE"
        elif current_price < range_low:
            position = "ABAIXO DO DEALING RANGE"
        elif current_price > equilibrium:
            position = "PREMIUM"
        elif current_price < equilibrium:
            position = "DISCOUNT"
        else:
            position = "EQUILIBRIUM"

        range_end_index = len(df) - 1
        premium_discount_status = position

    return {
        "range_high": range_high,
        "range_low": range_low,
        "range_width": range_width,
        "equilibrium": equilibrium,
        "premium_start": equilibrium,
        "discount_end": equilibrium,
        "current_price": current_price,
        "position_percentage": position_percentage,
        "position": position,
        "range_status": range_status,
        "premium_discount_status": premium_discount_status,
        "breakout": breakout,
        "confirmation_index": confirmation_index,
        "high_swing": last_high,
        "low_swing": last_low,
        "range_start_index": min(last_high["index"], last_low["index"]),
        "range_end_index": range_end_index
    }


# =============================================================
# EVENTOS DE ESTRUTURA EXTERNA
# =============================================================

def detect_structure_events(df, swings):
    confirmed_swings = sorted(
        swings,
        key=lambda swing: swing["index"] + SWING_WINDOW
    )

    active_highs = []
    active_lows = []
    events = []
    swing_position = 0
    bias = "NEUTRAL"

    for candle_index in range(1, len(df)):
        while swing_position < len(confirmed_swings):
            swing = confirmed_swings[swing_position]
            confirmation_index = swing["index"] + SWING_WINDOW

            if confirmation_index > candle_index:
                break

            level = {**swing, "broken": False}

            if swing["type"] == "HIGH":
                active_highs.append(level)
            else:
                active_lows.append(level)

            if bias == "NEUTRAL":
                structural_bias = get_structural_bias(
                    active_highs,
                    active_lows
                )

                if structural_bias != "NEUTRAL":
                    bias = structural_bias

            swing_position += 1

        previous_close = df.loc[candle_index - 1, "close"]
        current_close = df.loc[candle_index, "close"]

        crossed_highs = [
            level for level in active_highs
            if not level["broken"]
            and level["index"] < candle_index
            and previous_close <= level["price"]
            and current_close > level["price"]
        ]

        crossed_lows = [
            level for level in active_lows
            if not level["broken"]
            and level["index"] < candle_index
            and previous_close >= level["price"]
            and current_close < level["price"]
        ]

        if crossed_highs:
            level = max(crossed_highs, key=lambda item: item["index"])
            event_type = (
                "CHoCH DE ALTA"
                if bias == "BEARISH"
                else "BOS DE ALTA"
            )

            for crossed in crossed_highs:
                crossed["broken"] = True

            events.append({
                "index": candle_index,
                "timestamp": df.loc[candle_index, "timestamp"],
                "price": current_close,
                "level": level["price"],
                "type": event_type,
                "direction": "BULLISH"
            })

            bias = "BULLISH"

        elif crossed_lows:
            level = max(crossed_lows, key=lambda item: item["index"])
            event_type = (
                "CHoCH DE BAIXA"
                if bias == "BULLISH"
                else "BOS DE BAIXA"
            )

            for crossed in crossed_lows:
                crossed["broken"] = True

            events.append({
                "index": candle_index,
                "timestamp": df.loc[candle_index, "timestamp"],
                "price": current_close,
                "level": level["price"],
                "type": event_type,
                "direction": "BEARISH"
            })

            bias = "BEARISH"

    return events


# =============================================================
# LIQUIDEZ
# =============================================================

def detect_liquidity_pools(swings):
    pools = []

    for swing_type in ["HIGH", "LOW"]:
        selected = sorted(
            [s for s in swings if s["type"] == swing_type],
            key=lambda item: item["index"]
        )

        clusters = []

        for swing in selected:
            matching_cluster = None
            smallest_distance = None

            for cluster in clusters:
                prices = [
                    member["price"]
                    for member in cluster["members"]
                ]

                cluster_level = sum(prices) / len(prices)
                distance = abs(swing["price"] - cluster_level)

                atr_values = [
                    member["atr"]
                    for member in cluster["members"]
                    if pd.notna(member["atr"]) and member["atr"] > 0
                ]

                if pd.notna(swing["atr"]) and swing["atr"] > 0:
                    atr_values.append(swing["atr"])

                if not atr_values:
                    continue

                tolerance = max(atr_values) * LIQUIDITY_ATR_TOLERANCE

                if distance <= tolerance:
                    if smallest_distance is None or distance < smallest_distance:
                        matching_cluster = cluster
                        smallest_distance = distance

            if matching_cluster is not None:
                matching_cluster["members"].append(swing)
            else:
                clusters.append({"members": [swing]})

        for cluster in clusters:
            members = cluster["members"]

            if len(members) < 2:
                continue

            prices = [member["price"] for member in members]
            level = sum(prices) / len(prices)
            zone_top = max(prices)
            zone_bottom = min(prices)

            first_index = min(member["index"] for member in members)
            last_index = max(member["index"] for member in members)

            pool_type = "EQH" if swing_type == "HIGH" else "EQL"

            pools.append({
                "id": None,
                "type": pool_type,
                "level": level,
                "zone_top": zone_top,
                "zone_bottom": zone_bottom,
                "first_index": first_index,
                "last_index": last_index,
                "activation_index": last_index + SWING_WINDOW,
                "touches": len(members),
                "status": "ACTIVE",
                "sweep_count": 0,
                "first_sweep_index": None,
                "last_sweep_index": None,
                "breakout_index": None
            })

    pools.sort(
        key=lambda item: (
            item["first_index"],
            item["last_index"],
            item["type"]
        )
    )

    counters = {"EQH": 0, "EQL": 0}

    for pool in pools:
        counters[pool["type"]] += 1
        pool["id"] = f"{pool['type']}-{counters[pool['type']]}"

    return pools


def detect_liquidity_events(df, pools):
    events = []

    for pool in pools:
        activation_index = pool["activation_index"]

        if activation_index >= len(df):
            pool["status"] = "SEM CANDLES POSTERIORES"
            continue

        boundary = (
            pool["zone_top"]
            if pool["type"] == "EQH"
            else pool["zone_bottom"]
        )

        activation_candle = df.iloc[activation_index]
        activation_close = activation_candle["close"]

        if pool["type"] == "EQH" and activation_close > boundary:
            pool["status"] = "ROMPIDO NA CONFIRMAÇÃO"
            pool["breakout_index"] = activation_index
            continue

        if pool["type"] == "EQL" and activation_close < boundary:
            pool["status"] = "ROMPIDO NA CONFIRMAÇÃO"
            pool["breakout_index"] = activation_index
            continue

        if (
            pool["type"] == "EQH"
            and activation_candle["high"] > boundary
            and activation_close <= boundary
        ):
            events.append({
                "index": activation_index,
                "timestamp": activation_candle["timestamp"],
                "price": activation_candle["high"],
                "level": boundary,
                "pool_level": pool["level"],
                "zone_top": pool["zone_top"],
                "zone_bottom": pool["zone_bottom"],
                "type": "SWEEP DE LIQUIDEZ ACIMA",
                "direction": "BEARISH",
                "pool_id": pool["id"],
                "after_sweep": False
            })

            pool["sweep_count"] += 1
            pool["first_sweep_index"] = activation_index
            pool["last_sweep_index"] = activation_index
            pool["status"] = "VARREDO"

        elif (
            pool["type"] == "EQL"
            and activation_candle["low"] < boundary
            and activation_close >= boundary
        ):
            events.append({
                "index": activation_index,
                "timestamp": activation_candle["timestamp"],
                "price": activation_candle["low"],
                "level": boundary,
                "pool_level": pool["level"],
                "zone_top": pool["zone_top"],
                "zone_bottom": pool["zone_bottom"],
                "type": "SWEEP DE LIQUIDEZ ABAIXO",
                "direction": "BULLISH",
                "pool_id": pool["id"],
                "after_sweep": False
            })

            pool["sweep_count"] += 1
            pool["first_sweep_index"] = activation_index
            pool["last_sweep_index"] = activation_index
            pool["status"] = "VARREDO"

        previous_close = activation_close

        for candle_index in range(activation_index + 1, len(df)):
            candle = df.iloc[candle_index]
            current_close = candle["close"]

            if pool["type"] == "EQH":
                if previous_close <= boundary and current_close > boundary:
                    events.append({
                        "index": candle_index,
                        "timestamp": candle["timestamp"],
                        "price": current_close,
                        "level": boundary,
                        "pool_level": pool["level"],
                        "zone_top": pool["zone_top"],
                        "zone_bottom": pool["zone_bottom"],
                        "type": "ROMPIMENTO DE EQH",
                        "direction": "BULLISH",
                        "pool_id": pool["id"],
                        "after_sweep": pool["sweep_count"] > 0
                    })

                    pool["status"] = (
                        "ROMPIDO APÓS SWEEP"
                        if pool["sweep_count"] > 0
                        else "ROMPIDO"
                    )
                    pool["breakout_index"] = candle_index
                    break

                if candle["high"] > boundary and current_close <= boundary:
                    events.append({
                        "index": candle_index,
                        "timestamp": candle["timestamp"],
                        "price": candle["high"],
                        "level": boundary,
                        "pool_level": pool["level"],
                        "zone_top": pool["zone_top"],
                        "zone_bottom": pool["zone_bottom"],
                        "type": "SWEEP DE LIQUIDEZ ACIMA",
                        "direction": "BEARISH",
                        "pool_id": pool["id"],
                        "after_sweep": False
                    })

                    pool["sweep_count"] += 1

                    if pool["first_sweep_index"] is None:
                        pool["first_sweep_index"] = candle_index

                    pool["last_sweep_index"] = candle_index
                    pool["status"] = "VARREDO"

            elif pool["type"] == "EQL":
                if previous_close >= boundary and current_close < boundary:
                    events.append({
                        "index": candle_index,
                        "timestamp": candle["timestamp"],
                        "price": current_close,
                        "level": boundary,
                        "pool_level": pool["level"],
                        "zone_top": pool["zone_top"],
                        "zone_bottom": pool["zone_bottom"],
                        "type": "ROMPIMENTO DE EQL",
                        "direction": "BEARISH",
                        "pool_id": pool["id"],
                        "after_sweep": pool["sweep_count"] > 0
                    })

                    pool["status"] = (
                        "ROMPIDO APÓS SWEEP"
                        if pool["sweep_count"] > 0
                        else "ROMPIDO"
                    )
                    pool["breakout_index"] = candle_index
                    break

                if candle["low"] < boundary and current_close >= boundary:
                    events.append({
                        "index": candle_index,
                        "timestamp": candle["timestamp"],
                        "price": candle["low"],
                        "level": boundary,
                        "pool_level": pool["level"],
                        "zone_top": pool["zone_top"],
                        "zone_bottom": pool["zone_bottom"],
                        "type": "SWEEP DE LIQUIDEZ ABAIXO",
                        "direction": "BULLISH",
                        "pool_id": pool["id"],
                        "after_sweep": False
                    })

                    pool["sweep_count"] += 1

                    if pool["first_sweep_index"] is None:
                        pool["first_sweep_index"] = candle_index

                    pool["last_sweep_index"] = candle_index
                    pool["status"] = "VARREDO"

            previous_close = current_close

    events.sort(key=lambda item: item["index"])
    return events


# =============================================================
# FAIR VALUE GAPS
# =============================================================

def detect_fair_value_gaps(df):
    gaps = []

    for i in range(2, len(df)):
        first_candle = df.iloc[i - 2]
        third_candle = df.iloc[i]
        atr = third_candle["atr"]

        if pd.isna(atr) or atr <= 0:
            continue

        bullish_gap = third_candle["low"] - first_candle["high"]

        if bullish_gap > 0 and bullish_gap >= atr * FVG_MIN_ATR_SIZE:
            gaps.append({
                "id": f"FVG-ALTA-{len(gaps) + 1}",
                "type": "BULLISH",
                "index": i,
                "timestamp": third_candle["timestamp"],
                "bottom": first_candle["high"],
                "top": third_candle["low"],
                "size": bullish_gap,
                "atr": atr,
                "status": "ABERTO",
                "mitigation_index": None,
                "fill_index": None
            })

        bearish_gap = first_candle["low"] - third_candle["high"]

        if bearish_gap > 0 and bearish_gap >= atr * FVG_MIN_ATR_SIZE:
            gaps.append({
                "id": f"FVG-BAIXA-{len(gaps) + 1}",
                "type": "BEARISH",
                "index": i,
                "timestamp": third_candle["timestamp"],
                "bottom": third_candle["high"],
                "top": first_candle["low"],
                "size": bearish_gap,
                "atr": atr,
                "status": "ABERTO",
                "mitigation_index": None,
                "fill_index": None
            })

    return gaps


def evaluate_fvg_status(df, gaps):
    for gap in gaps:
        for i in range(gap["index"] + 1, len(df)):
            candle = df.iloc[i]

            if gap["type"] == "BULLISH":
                if candle["low"] <= gap["bottom"]:
                    gap["status"] = "PREENCHIDO"
                    gap["mitigation_index"] = i
                    gap["fill_index"] = i
                    break

                if candle["low"] <= gap["top"] and gap["status"] == "ABERTO":
                    gap["status"] = "MITIGADO"
                    gap["mitigation_index"] = i

            elif gap["type"] == "BEARISH":
                if candle["high"] >= gap["top"]:
                    gap["status"] = "PREENCHIDO"
                    gap["mitigation_index"] = i
                    gap["fill_index"] = i
                    break

                if candle["high"] >= gap["bottom"] and gap["status"] == "ABERTO":
                    gap["status"] = "MITIGADO"
                    gap["mitigation_index"] = i

    return gaps


# =============================================================
# ORDER BLOCKS
# =============================================================

def detect_order_blocks(df, structure_events, liquidity_events):
    order_blocks = []
    used_origin_indices = set()

    for event in structure_events:
        direction = event["direction"]
        event_index = event["index"]

        search_start = max(0, event_index - OB_LOOKBACK)
        origin_index = None

        for i in range(event_index - 1, search_start - 1, -1):
            candle = df.iloc[i]

            if direction == "BULLISH" and candle["close"] < candle["open"]:
                origin_index = i
                break

            if direction == "BEARISH" and candle["close"] > candle["open"]:
                origin_index = i
                break

        if origin_index is None:
            continue

        if (origin_index, direction) in used_origin_indices:
            continue

        origin = df.iloc[origin_index]
        breakout = df.iloc[event_index]
        atr = origin["atr"]

        if pd.isna(atr) or atr <= 0:
            continue

        if direction == "BULLISH":
            displacement = breakout["close"] - origin["open"]
        else:
            displacement = origin["open"] - breakout["close"]

        displacement_atr = displacement / atr

        if displacement_atr < OB_MIN_DISPLACEMENT_ATR:
            continue

        related_sweeps = [
            liquidity_event
            for liquidity_event in liquidity_events
            if search_start <= liquidity_event["index"] < event_index
            and liquidity_event["direction"] == direction
            and liquidity_event["type"].startswith("SWEEP")
        ]

        liquidity_sweep = (
            max(related_sweeps, key=lambda item: item["index"])
            if related_sweeps
            else None
        )

        order_blocks.append({
            "id": f"OB-{direction}-{len(order_blocks) + 1}",
            "type": direction,
            "index": origin_index,
            "timestamp": origin["timestamp"],
            "confirmation_index": event_index,
            "confirmation_timestamp": event["timestamp"],
            "confirmation_type": event["type"],
            "structure_level": event["level"],
            "top": origin["high"],
            "bottom": origin["low"],
            "displacement": displacement,
            "displacement_atr": displacement_atr,
            "liquidity_sweep": liquidity_sweep,
            "status": "ATIVO",
            "mitigation_index": None,
            "invalidation_index": None
        })

        used_origin_indices.add((origin_index, direction))

    return order_blocks


def evaluate_order_block_status(df, order_blocks):
    for ob in order_blocks:
        for i in range(ob["confirmation_index"] + 1, len(df)):
            candle = df.iloc[i]

            if ob["type"] == "BULLISH":
                if candle["close"] < ob["bottom"]:
                    ob["status"] = "INVALIDADO"
                    ob["invalidation_index"] = i
                    break

                if candle["low"] <= ob["top"] and ob["status"] == "ATIVO":
                    ob["status"] = "MITIGADO"
                    ob["mitigation_index"] = i

            elif ob["type"] == "BEARISH":
                if candle["close"] > ob["top"]:
                    ob["status"] = "INVALIDADO"
                    ob["invalidation_index"] = i
                    break

                if candle["high"] >= ob["bottom"] and ob["status"] == "ATIVO":
                    ob["status"] = "MITIGADO"
                    ob["mitigation_index"] = i

    return order_blocks


# =============================================================
# CONFLUÊNCIAS OB + FVG
# =============================================================

def detect_ob_fvg_confluences(df, order_blocks, fvgs):
    confluences = []

    for ob in order_blocks:
        for fvg in fvgs:
            overlap_bottom = max(ob["bottom"], fvg["bottom"])
            overlap_top = min(ob["top"], fvg["top"])
            overlap_width = overlap_top - overlap_bottom

            if overlap_width <= 0:
                continue

            start_index = max(ob["confirmation_index"], fvg["index"])
            end_candidates = [len(df) - 1]

            if ob["invalidation_index"] is not None:
                end_candidates.append(ob["invalidation_index"])

            if fvg["fill_index"] is not None:
                end_candidates.append(fvg["fill_index"])

            end_index = min(end_candidates)

            if end_index < start_index:
                continue

            ob_width = ob["top"] - ob["bottom"]
            fvg_width = fvg["top"] - fvg["bottom"]

            if ob_width <= 0 or fvg_width <= 0:
                continue

            ob_coverage = overlap_width / ob_width * 100
            fvg_coverage = overlap_width / fvg_width * 100

            relative_overlap = (
                overlap_width / min(ob_width, fvg_width)
            ) * 100

            if relative_overlap < 20:
                intensity = "BAIXA"
            elif relative_overlap < 50:
                intensity = "MEDIA"
            elif relative_overlap < 75:
                intensity = "ALTA"
            else:
                intensity = "MUITO ALTA"

            if ob["status"] == "INVALIDADO":
                quality = "DESCARTADA"
            elif ob["type"] != fvg["type"]:
                quality = "CONFLITO"
            elif fvg["status"] == "PREENCHIDO":
                quality = "HISTORICA"
            elif ob["status"] == "ATIVO" and fvg["status"] == "ABERTO":
                quality = "FORTE"
            else:
                quality = "MODERADA"

            confluences.append({
                "ob_id": ob["id"],
                "fvg_id": fvg["id"],
                "ob_type": ob["type"],
                "fvg_type": fvg["type"],
                "ob_status": ob["status"],
                "fvg_status": fvg["status"],
                "quality": quality,
                "intensity": intensity,
                "bottom": overlap_bottom,
                "top": overlap_top,
                "overlap_width": overlap_width,
                "ob_coverage": ob_coverage,
                "fvg_coverage": fvg_coverage,
                "relative_overlap": relative_overlap,
                "start_index": start_index,
                "end_index": end_index,
                "start_timestamp": df.loc[start_index, "timestamp"],
                "end_timestamp": df.loc[end_index, "timestamp"],
                "duration_candles": end_index - start_index + 1
            })

    confluences.sort(
        key=lambda item: (
            item["start_index"],
            item["bottom"],
            item["ob_id"],
            item["fvg_id"]
        )
    )

    return confluences


# =============================================================
# POINTS OF INTEREST (POIs)
# =============================================================

def detect_points_of_interest(
    df,
    order_blocks,
    fvgs,
    liquidity_pools,
    confluences,
    premium_discount
):
    pois = []
    used_ob_ids = set()
    used_fvg_ids = set()

    current_price = df.iloc[-1]["close"]
    current_atr = df.iloc[-1]["atr"]

    if pd.isna(current_atr) or current_atr <= 0:
        current_atr = None

    def get_location_context(midpoint):
        if premium_discount is None:
            return "SEM DEALING RANGE"

        if premium_discount["range_status"] != "ATIVO":
            return "SEM RANGE ATIVO"

        if midpoint > premium_discount["range_high"]:
            return "ACIMA DO DEALING RANGE"

        if midpoint < premium_discount["range_low"]:
            return "ABAIXO DO DEALING RANGE"

        if midpoint > premium_discount["equilibrium"]:
            return "PREMIUM"

        if midpoint < premium_discount["equilibrium"]:
            return "DISCOUNT"

        return "EQUILIBRIUM"

    def get_distance(midpoint):
        distance = abs(current_price - midpoint)

        if current_atr is None:
            return distance, None, "NÃO CALCULADA"

        distance_atr = distance / current_atr

        if distance_atr <= POI_NEAR_ATR:
            proximity = "MUITO PRÓXIMO"
        elif distance_atr <= POI_RELEVANT_ATR:
            proximity = "PRÓXIMO"
        else:
            proximity = "DISTANTE"

        return distance, distance_atr, proximity

    def add_poi(
        poi_type,
        direction,
        bottom,
        top,
        score,
        sources,
        status,
        start_index,
        details
    ):
        if top <= bottom:
            return

        midpoint = (bottom + top) / 2
        distance, distance_atr, proximity = get_distance(midpoint)

        if score >= 7:
            relevance = "ALTA"
        elif score >= 4:
            relevance = "MODERADA"
        else:
            relevance = "BAIXA"

        pois.append({
            "id": f"POI-{len(pois) + 1}",
            "type": poi_type,
            "direction": direction,
            "bottom": bottom,
            "top": top,
            "midpoint": midpoint,
            "width": top - bottom,
            "score": score,
            "relevance": relevance,
            "sources": sources,
            "status": status,
            "start_index": start_index,
            "start_timestamp": df.loc[start_index, "timestamp"],
            "current_price": current_price,
            "distance": distance,
            "distance_atr": distance_atr,
            "proximity": proximity,
            "location_context": get_location_context(midpoint),
            "details": details
        })

    for item in confluences:
        if item["quality"] not in ["FORTE", "MODERADA"]:
            continue

        if item["ob_type"] != item["fvg_type"]:
            continue

        if item["ob_status"] == "INVALIDADO":
            continue

        if item["fvg_status"] == "PREENCHIDO":
            continue

        ob = next(
            (ob for ob in order_blocks if ob["id"] == item["ob_id"]),
            None
        )

        fvg = next(
            (gap for gap in fvgs if gap["id"] == item["fvg_id"]),
            None
        )

        if ob is None or fvg is None:
            continue

        if ob["status"] not in ["ATIVO", "MITIGADO"]:
            continue

        if fvg["status"] not in ["ABERTO", "MITIGADO"]:
            continue

        score = 5

        if ob["status"] == "ATIVO":
            score += 2

        if fvg["status"] == "ABERTO":
            score += 2

        if item["relative_overlap"] >= 50:
            score += 1

        if ob["liquidity_sweep"] is not None:
            score += 1

        direction = item["ob_type"]

        add_poi(
            poi_type="CONFLUÊNCIA OB + FVG",
            direction=direction,
            bottom=item["bottom"],
            top=item["top"],
            score=score,
            sources=[item["ob_id"], item["fvg_id"]],
            status=item["quality"],
            start_index=item["start_index"],
            details=(
                f"Sobreposição de {item['relative_overlap']:.1f}% | "
                f"OB {ob['status']} | FVG {fvg['status']}"
            )
        )

        used_ob_ids.add(item["ob_id"])
        used_fvg_ids.add(item["fvg_id"])

    for ob in order_blocks:
        if ob["id"] in used_ob_ids:
            continue

        if ob["status"] not in ["ATIVO", "MITIGADO"]:
            continue

        score = 3

        if ob["status"] == "ATIVO":
            score += 2

        if ob["displacement_atr"] >= 2:
            score += 1

        if ob["liquidity_sweep"] is not None:
            score += 1

        add_poi(
            poi_type="ORDER BLOCK",
            direction=ob["type"],
            bottom=ob["bottom"],
            top=ob["top"],
            score=score,
            sources=[ob["id"]],
            status=ob["status"],
            start_index=ob["confirmation_index"],
            details=(
                f"Deslocamento: {ob['displacement_atr']:.2f} ATR | "
                f"Formação: {ob['timestamp']}"
            )
        )

    for gap in fvgs:
        if gap["id"] in used_fvg_ids:
            continue

        if gap["status"] not in ["ABERTO", "MITIGADO"]:
            continue

        score = 2 if gap["status"] == "ABERTO" else 1

        if gap["size"] >= gap["atr"] * 1.0:
            score += 1

        add_poi(
            poi_type="FAIR VALUE GAP",
            direction=gap["type"],
            bottom=gap["bottom"],
            top=gap["top"],
            score=score,
            sources=[gap["id"]],
            status=gap["status"],
            start_index=gap["index"],
            details=(
                f"Tamanho: {gap['size']:.2f} | "
                f"ATR na formação: {gap['atr']:.2f}"
            )
        )

    for pool in liquidity_pools:
        if pool["status"] != "ACTIVE":
            continue

        direction = (
            "ALVO ACIMA"
            if pool["type"] == "EQH"
            else "ALVO ABAIXO"
        )

        score = 2

        if pool["touches"] >= 3:
            score += 1

        add_poi(
            poi_type="LIQUIDEZ",
            direction=direction,
            bottom=pool["zone_bottom"],
            top=pool["zone_top"],
            score=score,
            sources=[pool["id"]],
            status=pool["status"],
            start_index=pool["activation_index"],
            details=(
                f"{pool['type']} | "
                f"{pool['touches']} toques | "
                f"{pool['sweep_count']} sweep(s)"
            )
        )

    pois.sort(
        key=lambda item: (
            -item["score"],
            item["distance"]
        )
    )

    for index, poi in enumerate(pois, start=1):
        poi["id"] = f"POI-{index}"

    return pois


# =============================================================
# WYCKOFF — DETECÇÃO CONSERVADORA DE ACUMULAÇÃO E DISTRIBUIÇÃO
# =============================================================

def detect_wyckoff(df, liquidity_events, structure_events):
    """
    Procura estruturas de acumulação e distribuição com critérios
    conservadores. Não transforma qualquer sweep em Spring/UTAD.

    A identificação exige:
    - Range com duração e amplitude compatíveis com ATR.
    - Volume válido para confirmar clímax e deslocamentos.
    - Reação automática após clímax.
    - Reteste ou teste posterior.
    - Confirmação estrutural para SOS/SOW.
    - Rompimento confirmado para a fase E.

    O resultado é contextual e não constitui sinal de entrada.
    """

    result = {
        "status": "SEM SETUP WYCKOFF CONFIRMADO",
        "phase": "INDEFINIDA",
        "type": "INDEFINIDO",
        "range_high": None,
        "range_low": None,
        "start_index": None,
        "end_index": None,
        "events": [],
        "confidence": 0,
        "volume_available": False,
        "reason": "Dados insuficientes para identificar uma estrutura Wyckoff.",
        "candidate": False
    }

    if len(df) < WYCKOFF_MIN_RANGE_CANDLES + ATR_PERIOD:
        result["reason"] = (
            f"Histórico insuficiente: são necessários pelo menos "
            f"{WYCKOFF_MIN_RANGE_CANDLES + ATR_PERIOD} candles."
        )
        return result

    valid_volume = (
        "volume" in df.columns
        and df["volume"].notna().sum() >= WYCKOFF_MIN_RANGE_CANDLES
        and (df["volume"] > 0).sum() >= WYCKOFF_MIN_RANGE_CANDLES
    )

    result["volume_available"] = valid_volume

    if not valid_volume:
        result["reason"] = (
            "Volume ausente, zerado ou insuficiente. "
            "Sem volume válido, não é possível confirmar clímax "
            "ou esforço versus resultado."
        )
        return result

    data = df.reset_index(drop=True)
    current_index = len(data) - 1

    # Procura uma faixa recente. O período é testado do maior
    # para o menor para privilegiar ranges mais completos.
    candidates = []

    max_window = min(WYCKOFF_MAX_RANGE_CANDLES, len(data) - ATR_PERIOD)

    for window in range(max_window, WYCKOFF_MIN_RANGE_CANDLES - 1, -1):
        start = len(data) - window
        section = data.iloc[start:]

        atr_values = section["atr"].dropna()

        if atr_values.empty:
            continue

        median_atr = atr_values.median()

        if pd.isna(median_atr) or median_atr <= 0:
            continue

        range_high = section["high"].max()
        range_low = section["low"].min()
        range_width = range_high - range_low

        if range_width <= 0:
            continue

        width_atr = range_width / median_atr

        # Uma faixa excessivamente larga não é tratada como range.
        if width_atr > WYCKOFF_RANGE_ATR_MULTIPLIER:
            continue

        # Exige que os fechamentos permaneçam razoavelmente
        # contidos na região, evitando classificar tendência como range.
        close_span = section["close"].max() - section["close"].min()

        if close_span > range_width * 0.95:
            continue

        # Um range precisa demonstrar rejeições reais nos dois lados.
        # Um pivô só conta quando o preço se afasta do limite após testá-lo.
        rejection_tolerance = median_atr * 0.75
        minimum_rejection = median_atr * 0.50
        rejection_lookahead = 3

        local_section = section.reset_index(drop=True)
        local_swings = identify_swings(local_section, window=2)

        top_rejection_indices = []
        bottom_rejection_indices = []

        for swing in local_swings:
            pivot_index = swing["index"]
            reaction_end = min(
                len(local_section),
                pivot_index + rejection_lookahead + 1
            )
            reaction = local_section.iloc[pivot_index + 1:reaction_end]

            if reaction.empty:
                continue

            if (
                swing["type"] == "HIGH"
                and swing["price"] >= range_high - rejection_tolerance
            ):
                downward_reaction = (
                    swing["price"] - reaction["low"].min()
                )
                if downward_reaction >= minimum_rejection:
                    top_rejection_indices.append(start + pivot_index)

            elif (
                swing["type"] == "LOW"
                and swing["price"] <= range_low + rejection_tolerance
            ):
                upward_reaction = (
                    reaction["high"].max() - swing["price"]
                )
                if upward_reaction >= minimum_rejection:
                    bottom_rejection_indices.append(start + pivot_index)

        def count_separated_rejections(indices, min_gap=3):
            separated = []

            for rejection_index in indices:
                if (
                    not separated
                    or rejection_index - separated[-1] >= min_gap
                ):
                    separated.append(rejection_index)

            return len(separated)

        top_touches = count_separated_rejections(top_rejection_indices)
        bottom_touches = count_separated_rejections(bottom_rejection_indices)

        # Exige pelo menos duas rejeições confirmadas em cada limite.
        if top_touches < 2 or bottom_touches < 2:
            continue

        touch_score = (
            min(top_touches, bottom_touches) * 3
            + top_touches
            + bottom_touches
        )

        candidates.append({
            "start_index": start,
            "end_index": current_index,
            "range_high": range_high,
            "range_low": range_low,
            "range_width": range_width,
            "median_atr": median_atr,
            "width_atr": width_atr,
            "window": window,
            "top_touches": top_touches,
            "bottom_touches": bottom_touches,
            "touch_score": touch_score
        })

    if not candidates:
        result["reason"] = (
            "Não foi encontrada consolidação recente com duração, "
            "amplitude e pelo menos dois testes separados em cada "
            "limite do range Wyckoff."
        )
        return result

    # Prioriza ranges com testes equilibrados; duração desempata.
    candidate = max(
        candidates,
        key=lambda item: (item["touch_score"], item["window"])
    )

    start = candidate["start_index"]
    end = candidate["end_index"]
    range_high = candidate["range_high"]
    range_low = candidate["range_low"]
    range_width = candidate["range_width"]

    result.update({
        "range_high": range_high,
        "range_low": range_low,
        "start_index": start,
        "end_index": end,
        "candidate": True
    })

    section = data.iloc[start:end + 1].copy()
    section["volume_median"] = (
        section["volume"].rolling(20, min_periods=5).median()
    )

    def relative_volume(index):
        candle = data.iloc[index]
        history = data.iloc[max(0, index - 20):index]["volume"]
        history = history[history > 0]

        if history.empty or candle["volume"] <= 0:
            return None

        baseline = history.median()

        if pd.isna(baseline) or baseline <= 0:
            return None

        return candle["volume"] / baseline

    def candle_range_atr(index):
        candle = data.iloc[index]
        atr = candle["atr"]

        if pd.isna(atr) or atr <= 0:
            return None

        return (candle["high"] - candle["low"]) / atr

    def add_event(index, event_type, direction, detail, confirmed=False):
        result["events"].append({
            "index": index,
            "timestamp": data.loc[index, "timestamp"],
            "price": (
                data.loc[index, "low"]
                if direction == "BULLISH"
                else data.loc[index, "high"]
            ),
            "type": event_type,
            "direction": direction,
            "detail": detail,
            "confirmed": confirmed
        })

    # Identifica candidatos de clímax nos extremos do range.
    bottom_candidates = []
    top_candidates = []

    for i in range(start, end + 1):
        candle = data.iloc[i]
        volume_ratio = relative_volume(i)
        range_atr = candle_range_atr(i)

        if volume_ratio is None or range_atr is None:
            continue

        if (
            candle["low"] <= range_low + range_width * 0.15
            and volume_ratio >= WYCKOFF_CLIMAX_VOLUME_MULTIPLIER
            and range_atr >= 1.0
        ):
            bottom_candidates.append((i, volume_ratio, range_atr))

        if (
            candle["high"] >= range_high - range_width * 0.15
            and volume_ratio >= WYCKOFF_CLIMAX_VOLUME_MULTIPLIER
            and range_atr >= 1.0
        ):
            top_candidates.append((i, volume_ratio, range_atr))

    # ---------------------------------------------------------
    # ACUMULAÇÃO: PS, SC, AR, ST, SPRING, TEST, SOS, LPS
    # ---------------------------------------------------------

    accumulation = None

    for climax_index, volume_ratio, range_atr in reversed(bottom_candidates):
        search_end = min(end, climax_index + WYCKOFF_EVENT_LOOKAHEAD)

        reaction_indices = [
            i for i in range(climax_index + 1, search_end + 1)
            if data.loc[i, "high"] >= (
                data.loc[climax_index, "low"] + range_width * 0.35
            )
        ]

        if not reaction_indices:
            continue

        ar_index = max(
            reaction_indices,
            key=lambda i: data.loc[i, "high"]
        )

        # O SC precisa ocorrer na região inferior e mostrar
        # volume e amplitude superiores à referência recente.
        sc_index = climax_index

        # O teste deve voltar à região do SC sem repetir o esforço.
        test_candidates = []

        for i in range(ar_index + 1, min(end, ar_index + 20) + 1):
            candle = data.iloc[i]
            volume_test = relative_volume(i)

            near_sc = (
                candle["low"]
                <= data.loc[sc_index, "low"] + range_width * 0.20
            )

            if near_sc and volume_test is not None:
                if volume_test < volume_ratio:
                    test_candidates.append((i, volume_test))

        if not test_candidates:
            continue

        st_index, st_volume = test_candidates[0]

        # Spring só existe se houver penetração abaixo do range
        # e fechamento de volta para dentro.
        spring_candidates = []

        for i in range(st_index + 1, end + 1):
            candle = data.iloc[i]

            if (
                candle["low"] < range_low
                and candle["close"] > range_low
            ):
                spring_candidates.append(i)

        spring_index = spring_candidates[0] if spring_candidates else None

        # Sem Spring, o teste pode continuar sendo um ST,
        # mas não é suficiente para afirmar fase D.
        confirmation_start = (
            spring_index + 1
            if spring_index is not None
            else st_index + 1
        )

        sos_index = None

        for i in range(confirmation_start, end + 1):
            candle = data.iloc[i]
            atr = candle["atr"]
            volume_ratio_now = relative_volume(i)

            if pd.isna(atr) or atr <= 0 or volume_ratio_now is None:
                continue

            displacement = candle["close"] - candle["open"]

            if (
                candle["close"] > data.loc[ar_index, "high"]
                and displacement >= atr * WYCKOFF_BREAKOUT_ATR_MULTIPLIER
                and volume_ratio_now >= WYCKOFF_CONFIRM_VOLUME_MULTIPLIER
            ):
                sos_index = i
                break

        test_index = None

        if spring_index is not None:
            spring_low = data.loc[spring_index, "low"]

            for i in range(spring_index + 1, end + 1):
                candle = data.iloc[i]
                volume_now = relative_volume(i)

                if volume_now is None:
                    continue

                if (
                    candle["low"] <= spring_low + candidate["median_atr"] * 0.5
                    and candle["close"] > spring_low
                    and volume_now < volume_ratio
                ):
                    test_index = i
                    break

        lps_index = None

        if sos_index is not None:
            for i in range(sos_index + 1, end + 1):
                candle = data.iloc[i]

                if (
                    candle["low"] <= data.loc[sos_index, "close"]
                    and candle["close"] > data.loc[ar_index, "high"]
                ):
                    lps_index = i
                    break

        phase_e_index = None

        # A fase E só começa após o LPS quando o preço rompe
        # o limite superior do range e confirma continuidade.
        if lps_index is not None and sos_index is not None:
            for i in range(lps_index + 1, end):
                if (
                    data.loc[i, "close"] > range_high
                    and data.loc[i + 1, "close"] > range_high
                ):
                    phase_e_index = i + 1
                    break

        accumulation = {
            "sc_index": sc_index,
            "ar_index": ar_index,
            "st_index": st_index,
            "spring_index": spring_index,
            "test_index": test_index,
            "sos_index": sos_index,
            "lps_index": lps_index,
            "phase_e_index": phase_e_index,
            "climax_volume": volume_ratio,
            "st_volume": st_volume
        }

        break

    # ---------------------------------------------------------
    # DISTRIBUIÇÃO: PSY, BC, AR, ST, UT, UTAD, SOW, LPSY
    # ---------------------------------------------------------

    distribution = None

    for climax_index, volume_ratio, range_atr in reversed(top_candidates):
        search_end = min(end, climax_index + WYCKOFF_EVENT_LOOKAHEAD)

        reaction_indices = [
            i for i in range(climax_index + 1, search_end + 1)
            if data.loc[i, "low"] <= (
                data.loc[climax_index, "high"] - range_width * 0.35
            )
        ]

        if not reaction_indices:
            continue

        ar_index = min(
            reaction_indices,
            key=lambda i: data.loc[i, "low"]
        )

        bc_index = climax_index

        test_candidates = []

        for i in range(ar_index + 1, min(end, ar_index + 20) + 1):
            candle = data.iloc[i]
            volume_test = relative_volume(i)

            near_bc = (
                candle["high"]
                >= data.loc[bc_index, "high"] - range_width * 0.20
            )

            if near_bc and volume_test is not None:
                if volume_test < volume_ratio:
                    test_candidates.append((i, volume_test))

        if not test_candidates:
            continue

        st_index, st_volume = test_candidates[0]

        # UT/UTAD exige ultrapassagem do topo e fechamento de volta.
        ut_candidates = []

        for i in range(st_index + 1, end + 1):
            candle = data.iloc[i]

            if (
                candle["high"] > range_high
                and candle["close"] < range_high
            ):
                ut_candidates.append(i)

        ut_index = ut_candidates[0] if ut_candidates else None

        confirmation_start = (
            ut_index + 1
            if ut_index is not None
            else st_index + 1
        )

        sow_index = None

        for i in range(confirmation_start, end + 1):
            candle = data.iloc[i]
            atr = candle["atr"]
            volume_now = relative_volume(i)

            if pd.isna(atr) or atr <= 0 or volume_now is None:
                continue

            displacement = candle["open"] - candle["close"]

            if (
                candle["close"] < data.loc[ar_index, "low"]
                and displacement >= atr * WYCKOFF_BREAKOUT_ATR_MULTIPLIER
                and volume_now >= WYCKOFF_CONFIRM_VOLUME_MULTIPLIER
            ):
                sow_index = i
                break

        test_index = None

        if ut_index is not None:
            ut_high = data.loc[ut_index, "high"]

            for i in range(ut_index + 1, end + 1):
                candle = data.iloc[i]
                volume_now = relative_volume(i)

                if volume_now is None:
                    continue

                if (
                    candle["high"] >= ut_high - candidate["median_atr"] * 0.5
                    and candle["close"] < ut_high
                    and volume_now < volume_ratio
                ):
                    test_index = i
                    break

        lpsy_index = None

        if sow_index is not None:
            for i in range(sow_index + 1, end + 1):
                candle = data.iloc[i]

                if (
                    candle["high"] >= data.loc[sow_index, "close"]
                    and candle["close"] < data.loc[ar_index, "low"]
                ):
                    lpsy_index = i
                    break

        phase_e_index = None

        # A fase E só começa após o LPSY quando o preço rompe
        # o limite inferior do range e confirma continuidade.
        if lpsy_index is not None and sow_index is not None:
            for i in range(lpsy_index + 1, end):
                if (
                    data.loc[i, "close"] < range_low
                    and data.loc[i + 1, "close"] < range_low
                ):
                    phase_e_index = i + 1
                    break

        distribution = {
            "bc_index": bc_index,
            "ar_index": ar_index,
            "st_index": st_index,
            "ut_index": ut_index,
            "test_index": test_index,
            "sow_index": sow_index,
            "lpsy_index": lpsy_index,
            "phase_e_index": phase_e_index,
            "climax_volume": volume_ratio,
            "st_volume": st_volume
        }

        break

    # ---------------------------------------------------------
    # ESCOLHE A SEQUÊNCIA MAIS CONSISTENTE
    # ---------------------------------------------------------

    if accumulation is None and distribution is None:
        result["reason"] = (
            "Range identificado, mas não existe sequência completa "
            "de clímax, reação automática e teste com confirmação "
            "suficiente para classificar acumulação ou distribuição."
        )
        return result

    def sequence_score(item, kind):
        score = 0

        if item is None:
            return score

        score += 2  # clímax + reação automática
        score += 1  # teste secundário

        if kind == "ACCUMULATION":
            if item["spring_index"] is not None:
                score += 2
            if item["test_index"] is not None:
                score += 1
            if item["sos_index"] is not None:
                score += 3
            if item["lps_index"] is not None:
                score += 1
        else:
            if item["ut_index"] is not None:
                score += 2
            if item["test_index"] is not None:
                score += 1
            if item["sow_index"] is not None:
                score += 3
            if item["lpsy_index"] is not None:
                score += 1

        return score

    accumulation_score = sequence_score(accumulation, "ACCUMULATION")
    distribution_score = sequence_score(distribution, "DISTRIBUTION")

    if accumulation_score == 0 and distribution_score == 0:
        result["reason"] = "Não foi possível confirmar uma sequência Wyckoff."
        return result

    if accumulation_score >= distribution_score:
        chosen = accumulation
        kind = "ACUMULAÇÃO"

        add_event(
            chosen["sc_index"], "SC", "BULLISH",
            "Selling Climax: pressão vendedora com volume e amplitude elevados."
        )
        add_event(
            chosen["ar_index"], "AR", "BULLISH",
            "Automatic Rally após o clímax vendedor."
        )
        add_event(
            chosen["st_index"], "ST", "BULLISH",
            "Secondary Test com volume inferior ao clímax."
        )

        if chosen["spring_index"] is not None:
            add_event(
                chosen["spring_index"], "SPRING", "BULLISH",
                "Varredura abaixo do range com fechamento de volta dentro."
            )

        if chosen["test_index"] is not None:
            add_event(
                chosen["test_index"], "TEST", "BULLISH",
                "Reteste posterior ao Spring com menor esforço vendedor."
            )

        if chosen["sos_index"] is not None:
            add_event(
                chosen["sos_index"], "SOS", "BULLISH",
                "Sign of Strength: rompimento da resistência do AR "
                "com deslocamento e volume confirmados.",
                confirmed=True
            )

        if chosen["lps_index"] is not None:
            add_event(
                chosen["lps_index"], "LPS", "BULLISH",
                "Last Point of Support após o SOS.",
                confirmed=True
            )

        if chosen["sos_index"] is not None:
            phase = "E" if chosen["phase_e_index"] is not None else "D"
            status = (
                "MARKUP CONFIRMADO"
                if phase == "E"
                else "ACUMULAÇÃO CONFIRMADA"
            )
            confidence = min(
                95,
                60 + accumulation_score * 4 + (5 if phase == "E" else 0)
            )
        elif chosen["spring_index"] is not None:
            phase = "C"
            status = "ACUMULAÇÃO EM DESENVOLVIMENTO"
            confidence = min(70, 45 + accumulation_score * 3)
        else:
            phase = "B"
            status = "POSSÍVEL ACUMULAÇÃO"
            confidence = min(55, 35 + accumulation_score * 3)

    else:
        chosen = distribution
        kind = "DISTRIBUIÇÃO"

        add_event(
            chosen["bc_index"], "BC", "BEARISH",
            "Buying Climax: pressão compradora com volume e amplitude elevados."
        )
        add_event(
            chosen["ar_index"], "AR", "BEARISH",
            "Automatic Reaction após o clímax comprador."
        )
        add_event(
            chosen["st_index"], "ST", "BEARISH",
            "Secondary Test com volume inferior ao clímax."
        )

        if chosen["ut_index"] is not None:
            add_event(
                chosen["ut_index"], "UT/UTAD", "BEARISH",
                "Varredura acima do range com fechamento de volta dentro."
            )

        if chosen["test_index"] is not None:
            add_event(
                chosen["test_index"], "TEST", "BEARISH",
                "Reteste posterior ao UT/UTAD com menor esforço comprador."
            )

        if chosen["sow_index"] is not None:
            add_event(
                chosen["sow_index"], "SOW", "BEARISH",
                "Sign of Weakness: rompimento do suporte do AR "
                "com deslocamento e volume confirmados.",
                confirmed=True
            )

        if chosen["lpsy_index"] is not None:
            add_event(
                chosen["lpsy_index"], "LPSY", "BEARISH",
                "Last Point of Supply após o SOW.",
                confirmed=True
            )

        if chosen["sow_index"] is not None:
            phase = "E" if chosen["phase_e_index"] is not None else "D"
            status = (
                "MARKDOWN CONFIRMADO"
                if phase == "E"
                else "DISTRIBUIÇÃO CONFIRMADA"
            )
            confidence = min(
                95,
                60 + distribution_score * 4 + (5 if phase == "E" else 0)
            )
        elif chosen["ut_index"] is not None:
            phase = "C"
            status = "DISTRIBUIÇÃO EM DESENVOLVIMENTO"
            confidence = min(70, 45 + distribution_score * 3)
        else:
            phase = "B"
            status = "POSSÍVEL DISTRIBUIÇÃO"
            confidence = min(55, 35 + distribution_score * 3)

    # Eventos preliminares de PS/PSY só são apresentados quando
    # há uma sequência posterior que sustenta o contexto.
    if kind == "ACUMULAÇÃO":
        climax_index = chosen["sc_index"]
        result["events"].insert(0, {
            "index": climax_index,
            "timestamp": data.loc[climax_index, "timestamp"],
            "price": data.loc[climax_index, "low"],
            "type": "PS",
            "direction": "BULLISH",
            "detail": "Possível Preliminary Support anterior/associado ao SC.",
            "confirmed": False
        })
    else:
        climax_index = chosen["bc_index"]
        result["events"].insert(0, {
            "index": climax_index,
            "timestamp": data.loc[climax_index, "timestamp"],
            "price": data.loc[climax_index, "high"],
            "type": "PSY",
            "direction": "BEARISH",
            "detail": "Possível Preliminary Supply anterior/associado ao BC.",
            "confirmed": False
        })

    result["events"].sort(key=lambda item: item["index"])

    result.update({
        "status": status,
        "phase": phase,
        "type": kind,
        "confidence": confidence,
        "reason": (
            f"Range de {candidate['window']} candles; "
            f"amplitude de {candidate['width_atr']:.2f} ATR; "
            f"rejeições confirmadas: {candidate['top_touches']} no topo "
            f"e {candidate['bottom_touches']} no fundo; "
            f"volume válido; sequência identificada: {kind}."
        )
    })

    return result


# =============================================================
# ANÁLISE DE CONTEXTO E HIERARQUIA
# =============================================================

def analyze_market_context(
    df,
    market_context,
    events,
    liquidity_pools,
    liquidity_events,
    confluences,
    pois,
    premium_discount
):
    current_index = len(df) - 1
    current_price = df.iloc[-1]["close"]
    structural_bias = market_context["bias"]

    latest_event = None
    event_age = None
    event_alignment = "SEM EVENTO"

    if events:
        latest_event = max(events, key=lambda item: item["index"])
        event_age = current_index - latest_event["index"]

        if event_age <= CONTEXT_RECENCY_CANDLES:
            if structural_bias == "NEUTRAL":
                event_alignment = "ESTRUTURA SEM DIREÇÃO DEFINIDA"
            elif latest_event["direction"] == structural_bias:
                event_alignment = "ALINHADO À ESTRUTURA"
            else:
                event_alignment = "CONTRÁRIO À ESTRUTURA"
        else:
            event_alignment = "EVENTO ANTIGO"

    bullish_pois = []
    bearish_pois = []
    bullish_poi_score = 0
    bearish_poi_score = 0

    for poi in pois:
        if poi["type"] == "LIQUIDEZ":
            continue

        if poi["status"] not in [
            "ATIVO", "MITIGADO", "ABERTO", "FORTE", "MODERADA"
        ]:
            continue

        if poi["direction"] not in ["BULLISH", "BEARISH"]:
            continue

        relevance_weight = {
            "ALTA": 3,
            "MODERADA": 2,
            "BAIXA": 1
        }.get(poi["relevance"], 0)

        distance_bonus = 0
        distance_atr = poi["distance_atr"]

        if distance_atr is not None:
            if distance_atr <= POI_NEAR_ATR:
                distance_bonus = 2
            elif distance_atr <= POI_RELEVANT_ATR:
                distance_bonus = 1

        poi_weight = relevance_weight + distance_bonus

        if poi["direction"] == "BULLISH":
            bullish_pois.append(poi)
            bullish_poi_score += poi_weight
        else:
            bearish_pois.append(poi)
            bearish_poi_score += poi_weight

    nearby_bullish_pois = [
        poi for poi in bullish_pois
        if poi["distance_atr"] is not None
        and poi["distance_atr"] <= POI_RELEVANT_ATR
    ]

    nearby_bearish_pois = [
        poi for poi in bearish_pois
        if poi["distance_atr"] is not None
        and poi["distance_atr"] <= POI_RELEVANT_ATR
    ]

    confluence_counts = {
        "FORTE": 0,
        "MODERADA": 0,
        "HISTORICA": 0,
        "CONFLITO": 0,
        "DESCARTADA": 0,
        "BULLISH": 0,
        "BEARISH": 0
    }

    bullish_confluence_score = 0
    bearish_confluence_score = 0

    for item in confluences:
        quality = item["quality"]

        if quality in confluence_counts:
            confluence_counts[quality] += 1

        if quality in ["DESCARTADA", "HISTORICA", "CONFLITO"]:
            if quality == "CONFLITO":
                if item["ob_type"] == "BULLISH":
                    confluence_counts["BULLISH"] += 1
                else:
                    confluence_counts["BEARISH"] += 1
            continue

        if item["ob_type"] != item["fvg_type"]:
            continue

        if quality not in ["FORTE", "MODERADA"]:
            continue

        if item["ob_type"] == "BULLISH":
            confluence_counts["BULLISH"] += 1
            bullish_confluence_score += 2 if quality == "FORTE" else 1
        else:
            confluence_counts["BEARISH"] += 1
            bearish_confluence_score += 2 if quality == "FORTE" else 1

    active_targets_above = []
    active_targets_below = []
    swept_pools = []
    broken_pools = []

    for pool in liquidity_pools:
        if pool["status"] == "ACTIVE":
            if pool["type"] == "EQH":
                active_targets_above.append(pool)
            else:
                active_targets_below.append(pool)

        if pool["status"] in ["VARREDO", "ROMPIDO APÓS SWEEP"]:
            swept_pools.append(pool)

        if pool["status"] in [
            "ROMPIDO", "ROMPIDO APÓS SWEEP", "ROMPIDO NA CONFIRMAÇÃO"
        ]:
            broken_pools.append(pool)

    recent_liquidity_events = [
        event for event in liquidity_events
        if current_index - event["index"] <= CONTEXT_RECENCY_CANDLES
    ]

    recent_sweeps_bullish = [
        event for event in recent_liquidity_events
        if event["type"] == "SWEEP DE LIQUIDEZ ABAIXO"
    ]

    recent_sweeps_bearish = [
        event for event in recent_liquidity_events
        if event["type"] == "SWEEP DE LIQUIDEZ ACIMA"
    ]

    recent_breakouts_bullish = [
        event for event in recent_liquidity_events
        if event["type"] == "ROMPIMENTO DE EQH"
    ]

    recent_breakouts_bearish = [
        event for event in recent_liquidity_events
        if event["type"] == "ROMPIMENTO DE EQL"
    ]

    premium_discount_context = "NÃO DISPONÍVEL"

    if (
        premium_discount is not None
        and premium_discount["range_status"] == "ATIVO"
    ):
        premium_discount_context = premium_discount["position"]

    score = 0

    if structural_bias == "BULLISH":
        score += 3
    elif structural_bias == "BEARISH":
        score -= 3

    if latest_event is not None and event_age <= CONTEXT_RECENCY_CANDLES:
        score += 2 if latest_event["direction"] == "BULLISH" else -2

    poi_difference = bullish_poi_score - bearish_poi_score

    if poi_difference != 0:
        poi_points = min(2, max(1, abs(poi_difference) // 3))
        score += poi_points if poi_difference > 0 else -poi_points

    confluence_difference = (
        bullish_confluence_score - bearish_confluence_score
    )

    if confluence_difference != 0:
        confluence_points = min(2, abs(confluence_difference))
        score += (
            confluence_points
            if confluence_difference > 0
            else -confluence_points
        )

    if structural_bias == "BULLISH":
        if (
            latest_event is not None
            and latest_event["direction"] == "BEARISH"
            and event_age <= CONTEXT_RECENCY_CANDLES
        ):
            classification = "MISTO"
        elif score >= 2:
            classification = "BULLISH"
        else:
            classification = "MISTO"

    elif structural_bias == "BEARISH":
        if (
            latest_event is not None
            and latest_event["direction"] == "BULLISH"
            and event_age <= CONTEXT_RECENCY_CANDLES
        ):
            classification = "MISTO"
        elif score <= -2:
            classification = "BEARISH"
        else:
            classification = "MISTO"

    else:
        if bullish_poi_score > 0 and bearish_poi_score > 0:
            classification = "MISTO"
        else:
            classification = "NEUTRO"

    evidence = [f"Direção estrutural: {structural_bias}"]

    if latest_event is not None:
        evidence.append(
            f"Último evento: {latest_event['type']} há {event_age} candle(s)"
        )

    if nearby_bullish_pois:
        evidence.append(f"{len(nearby_bullish_pois)} POI(s) bullish próximo(s)")

    if nearby_bearish_pois:
        evidence.append(f"{len(nearby_bearish_pois)} POI(s) bearish próximo(s)")

    if bullish_confluence_score:
        evidence.append(
            f"Confluências bullish: {bullish_confluence_score} ponto(s)"
        )

    if bearish_confluence_score:
        evidence.append(
            f"Confluências bearish: {bearish_confluence_score} ponto(s)"
        )

    if recent_sweeps_bullish:
        evidence.append(f"{len(recent_sweeps_bullish)} sweep(s) recente(s) abaixo")

    if recent_sweeps_bearish:
        evidence.append(f"{len(recent_sweeps_bearish)} sweep(s) recente(s) acima")

    if recent_breakouts_bullish:
        evidence.append(
            f"{len(recent_breakouts_bullish)} rompimento(s) recente(s) de EQH"
        )

    if recent_breakouts_bearish:
        evidence.append(
            f"{len(recent_breakouts_bearish)} rompimento(s) recente(s) de EQL"
        )

    if active_targets_above:
        evidence.append(f"{len(active_targets_above)} alvo(s) de liquidez acima")

    if active_targets_below:
        evidence.append(f"{len(active_targets_below)} alvo(s) de liquidez abaixo")

    if premium_discount_context != "NÃO DISPONÍVEL":
        evidence.append(
            f"Posição no Dealing Range: {premium_discount_context}"
        )

    return {
        "classification": classification,
        "score": score,
        "current_price": current_price,
        "structural_bias": structural_bias,
        "latest_structure_event": latest_event,
        "event_age": event_age,
        "event_alignment": event_alignment,
        "bullish_poi_score": bullish_poi_score,
        "bearish_poi_score": bearish_poi_score,
        "bullish_poi_count": len(bullish_pois),
        "bearish_poi_count": len(bearish_pois),
        "nearby_bullish_pois": nearby_bullish_pois,
        "nearby_bearish_pois": nearby_bearish_pois,
        "confluence_counts": confluence_counts,
        "bullish_confluence_score": bullish_confluence_score,
        "bearish_confluence_score": bearish_confluence_score,
        "active_targets_above": active_targets_above,
        "active_targets_below": active_targets_below,
        "swept_pools": swept_pools,
        "broken_pools": broken_pools,
        "recent_sweeps_bullish": recent_sweeps_bullish,
        "recent_sweeps_bearish": recent_sweeps_bearish,
        "recent_breakouts_bullish": recent_breakouts_bullish,
        "recent_breakouts_bearish": recent_breakouts_bearish,
        "premium_discount_context": premium_discount_context,
        "evidence": evidence
    }


# =============================================================
# GRÁFICO
# =============================================================

def plot_structure(
    df,
    raw_swings,
    swings,
    raw_internal_swings,
    internal_swings,
    internal_events,
    market_context,
    premium_discount,
    events,
    liquidity_pools,
    liquidity_events,
    fvgs,
    order_blocks,
    confluences,
    pois,
    context_analysis,
    wyckoff,
    symbol,
    timeframe
):
    fig = go.Figure()

    fig.add_trace(
        go.Candlestick(
            x=df["timestamp"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name="Candles"
        )
    )

    # PREMIUM, DISCOUNT E DEALING RANGE

    if premium_discount is not None:
        pd_start = df.loc[
            premium_discount["range_start_index"], "timestamp"
        ]
        pd_end = df.loc[
            premium_discount["range_end_index"], "timestamp"
        ]

        range_low = premium_discount["range_low"]
        range_high = premium_discount["range_high"]
        equilibrium = premium_discount["equilibrium"]

        fig.add_shape(
            type="rect", x0=pd_start, x1=pd_end,
            y0=range_low, y1=equilibrium,
            fillcolor="rgba(0, 180, 255, 0.10)",
            line={"color": "rgba(0, 180, 255, 0.55)", "width": 1, "dash": "dot"},
            layer="below"
        )

        fig.add_shape(
            type="rect", x0=pd_start, x1=pd_end,
            y0=equilibrium, y1=range_high,
            fillcolor="rgba(255, 70, 70, 0.10)",
            line={"color": "rgba(255, 90, 90, 0.55)", "width": 1, "dash": "dot"},
            layer="below"
        )

        fig.add_shape(
            type="line", x0=pd_start, x1=pd_end,
            y0=equilibrium, y1=equilibrium,
            line={"color": "yellow", "width": 2, "dash": "dash"}
        )

        fig.add_annotation(
            x=pd_end, y=(range_low + equilibrium) / 2,
            text="DISCOUNT", showarrow=False,
            font={"size": 13, "color": "deepskyblue"},
            xanchor="right"
        )

        fig.add_annotation(
            x=pd_end, y=(equilibrium + range_high) / 2,
            text="PREMIUM", showarrow=False,
            font={"size": 13, "color": "salmon"},
            xanchor="right"
        )

        fig.add_annotation(
            x=pd_start, y=equilibrium,
            text=f"EQUILIBRIUM 50% | {equilibrium:.2f}",
            showarrow=False,
            font={"size": 10, "color": "yellow"},
            xanchor="left", yshift=12
        )

        fig.add_annotation(
            x=pd_start, y=range_high,
            text=f"RANGE HIGH | {range_high:.2f}",
            showarrow=False,
            font={"size": 9, "color": "salmon"},
            xanchor="left", yshift=10
        )

        fig.add_annotation(
            x=pd_start, y=range_low,
            text=f"RANGE LOW | {range_low:.2f}",
            showarrow=False,
            font={"size": 9, "color": "deepskyblue"},
            xanchor="left", yshift=-10
        )

        breakout = premium_discount["breakout"]

        if breakout is not None:
            fig.add_shape(
                type="line",
                x0=breakout["timestamp"],
                x1=breakout["timestamp"],
                y0=range_low,
                y1=range_high,
                line={"color": "red", "width": 2, "dash": "dash"}
            )

            fig.add_annotation(
                x=breakout["timestamp"],
                y=breakout["boundary"],
                text=(
                    f"{breakout['type']}<br>"
                    f"Fechamento: {breakout['price']:.2f}"
                ),
                showarrow=True,
                arrowhead=2,
                arrowcolor="red",
                font={"size": 10, "color": "red"},
                xanchor="left", yshift=25
            )

        status_color = (
            "lime"
            if premium_discount["range_status"] == "ATIVO"
            else "red"
        )

        fig.add_annotation(
            x=0.01, y=0.98, xref="paper", yref="paper",
            text=f"DEALING RANGE: {premium_discount['range_status']}",
            showarrow=False,
            font={"size": 12, "color": status_color},
            bgcolor="rgba(0,0,0,0.65)",
            bordercolor=status_color,
            borderwidth=1,
            borderpad=5,
            xanchor="left"
        )

    # WYCKOFF — RANGE E EVENTOS

    if wyckoff["candidate"]:
        wyckoff_color = (
            "rgba(0, 220, 120, 0.10)"
            if wyckoff["type"] == "ACUMULAÇÃO"
            else "rgba(255, 90, 90, 0.10)"
        )

        wyckoff_line = (
            "rgba(0, 255, 150, 0.85)"
            if wyckoff["type"] == "ACUMULAÇÃO"
            else "rgba(255, 100, 100, 0.85)"
        )

        x0 = df.loc[wyckoff["start_index"], "timestamp"]
        x1 = df.loc[wyckoff["end_index"], "timestamp"]

        fig.add_shape(
            type="rect",
            x0=x0,
            x1=x1,
            y0=wyckoff["range_low"],
            y1=wyckoff["range_high"],
            fillcolor=wyckoff_color,
            line={
                "color": wyckoff_line,
                "width": 2,
                "dash": "dash"
            },
            layer="below"
        )

        fig.add_annotation(
            x=x0,
            y=wyckoff["range_high"],
            text=(
                f"WYCKOFF | {wyckoff['type']} | "
                f"FASE {wyckoff['phase']} | "
                f"{wyckoff['confidence']}%"
            ),
            showarrow=False,
            font={"size": 11, "color": wyckoff_line},
            xanchor="left",
            yshift=18
        )

        wyckoff_event_colors = {
            "PS": "lightgreen",
            "SC": "lime",
            "AR": "cyan",
            "ST": "deepskyblue",
            "SPRING": "yellow",
            "TEST": "white",
            "SOS": "green",
            "LPS": "aquamarine",
            "PSY": "salmon",
            "BC": "red",
            "UT/UTAD": "orange",
            "SOW": "magenta",
            "LPSY": "pink"
        }

        for event in wyckoff["events"]:
            color = wyckoff_event_colors.get(event["type"], "white")

            fig.add_trace(
                go.Scatter(
                    x=[event["timestamp"]],
                    y=[event["price"]],
                    mode="markers+text",
                    text=[event["type"]],
                    textposition=(
                        "bottom center"
                        if event["direction"] == "BULLISH"
                        else "top center"
                    ),
                    marker={
                        "symbol": (
                            "triangle-up"
                            if event["direction"] == "BULLISH"
                            else "triangle-down"
                        ),
                        "size": 13 if event["confirmed"] else 10,
                        "color": color
                    },
                    textfont={"size": 9, "color": color},
                    name=f"WYCKOFF {event['type']}",
                    showlegend=False
                )
            )

    # CONTEXTO GERAL

    classification = context_analysis["classification"]

    context_colors = {
        "BULLISH": "lime",
        "BEARISH": "red",
        "MISTO": "orange",
        "NEUTRO": "gray"
    }

    context_color = context_colors[classification]

    fig.add_annotation(
        x=0.99, y=0.98, xref="paper", yref="paper",
        text=(
            f"CONTEXTO GERAL: {classification} | "
            f"SCORE: {context_analysis['score']:+d}"
        ),
        showarrow=False,
        font={"size": 12, "color": context_color},
        bgcolor="rgba(0,0,0,0.75)",
        bordercolor=context_color,
        borderwidth=1,
        borderpad=6,
        xanchor="right"
    )

    # POIs

    poi_styles = {
        "BULLISH": {
            "line": "rgba(0, 255, 150, 1.0)",
            "fill": "rgba(0, 255, 150, 0.07)"
        },
        "BEARISH": {
            "line": "rgba(255, 80, 80, 1.0)",
            "fill": "rgba(255, 80, 80, 0.07)"
        },
        "ALVO ACIMA": {
            "line": "rgba(255, 190, 0, 1.0)",
            "fill": "rgba(255, 190, 0, 0.06)"
        },
        "ALVO ABAIXO": {
            "line": "rgba(0, 190, 255, 1.0)",
            "fill": "rgba(0, 190, 255, 0.06)"
        }
    }

    for poi in pois:
        style = poi_styles[poi["direction"]]

        fig.add_shape(
            type="rect",
            x0=poi["start_timestamp"],
            x1=df["timestamp"].iloc[-1],
            y0=poi["bottom"],
            y1=poi["top"],
            fillcolor=style["fill"],
            line={
                "color": style["line"],
                "width": 2 if poi["relevance"] == "ALTA" else 1.5,
                "dash": "solid" if poi["relevance"] == "ALTA" else "dot"
            },
            layer="below"
        )

        fig.add_annotation(
            x=poi["start_timestamp"],
            y=poi["top"],
            text=(
                f"{poi['id']} | {poi['type']} | "
                f"{poi['relevance']} ({poi['score']} pts)"
            ),
            showarrow=False,
            font={"size": 9, "color": style["line"]},
            xanchor="left",
            yshift=12
        )

    # CONFLUÊNCIAS OB + FVG

    confluence_styles = {
        "FORTE": {
            "color": "rgba(0, 220, 100, 0.24)",
            "line": "rgba(0, 255, 130, 1.0)"
        },
        "MODERADA": {
            "color": "rgba(255, 210, 0, 0.22)",
            "line": "rgba(255, 220, 0, 0.95)"
        },
        "CONFLITO": {
            "color": "rgba(255, 50, 50, 0.22)",
            "line": "rgba(255, 70, 70, 0.95)"
        },
        "HISTORICA": {
            "color": "rgba(160, 160, 160, 0.18)",
            "line": "rgba(180, 180, 180, 0.85)"
        }
    }

    for confluence in confluences:
        quality = confluence["quality"]

        if quality == "DESCARTADA":
            continue

        style = confluence_styles[quality]
        start_timestamp = confluence["start_timestamp"]
        end_timestamp = confluence["end_timestamp"]

        if (
            confluence["start_index"] == confluence["end_index"]
            and confluence["end_index"] + 1 < len(df)
        ):
            end_timestamp = df.loc[
                confluence["end_index"] + 1, "timestamp"
            ]

        fig.add_shape(
            type="rect",
            x0=start_timestamp,
            x1=end_timestamp,
            y0=confluence["bottom"],
            y1=confluence["top"],
            fillcolor=style["color"],
            line={"color": style["line"], "width": 2, "dash": "solid"},
            layer="below"
        )

        fig.add_annotation(
            x=start_timestamp,
            y=confluence["top"],
            text=(
                f"{quality} | {confluence['ob_id']} + "
                f"{confluence['fvg_id']} | {confluence['intensity']}"
            ),
            showarrow=False,
            font={"size": 9, "color": style["line"]},
            xanchor="left",
            yshift=15
        )

    # FVGs

    fvg_styles = {
        "BULLISH": {
            "color": "rgba(0, 200, 100, 0.14)",
            "line": "rgba(0, 255, 130, 0.65)",
            "label": "FVG DE ALTA"
        },
        "BEARISH": {
            "color": "rgba(255, 60, 60, 0.14)",
            "line": "rgba(255, 80, 80, 0.65)",
            "label": "FVG DE BAIXA"
        }
    }

    for gap in fvgs:
        style = fvg_styles[gap["type"]]

        end_index = (
            gap["fill_index"]
            if gap["fill_index"] is not None
            else len(df) - 1
        )

        end_index = max(gap["index"], end_index)

        fig.add_shape(
            type="rect",
            x0=df.loc[gap["index"], "timestamp"],
            x1=df.loc[end_index, "timestamp"],
            y0=gap["bottom"],
            y1=gap["top"],
            fillcolor=style["color"],
            line={"color": style["line"], "width": 1},
            layer="below"
        )

        fig.add_annotation(
            x=df.loc[gap["index"], "timestamp"],
            y=gap["top"] if gap["type"] == "BULLISH" else gap["bottom"],
            text=f"{style['label']} | {gap['status']}",
            showarrow=False,
            font={"size": 9, "color": style["line"]},
            xanchor="left",
            yshift=8
        )

    # ORDER BLOCKS

    ob_styles = {
        "BULLISH": {
            "color": "rgba(0, 180, 255, 0.20)",
            "line": "rgba(0, 200, 255, 0.95)",
            "label": "OB DE ALTA"
        },
        "BEARISH": {
            "color": "rgba(255, 140, 0, 0.20)",
            "line": "rgba(255, 165, 0, 0.95)",
            "label": "OB DE BAIXA"
        }
    }

    for ob in order_blocks:
        style = ob_styles[ob["type"]]
        end_index = (
            ob["invalidation_index"]
            if ob["invalidation_index"] is not None
            else len(df) - 1
        )

        end_index = max(ob["index"], end_index)

        fig.add_shape(
            type="rect",
            x0=df.loc[ob["index"], "timestamp"],
            x1=df.loc[end_index, "timestamp"],
            y0=ob["bottom"],
            y1=ob["top"],
            fillcolor=style["color"],
            line={"color": style["line"], "width": 2},
            layer="below"
        )

        sweep_label = (
            "COM SWEEP"
            if ob["liquidity_sweep"]
            else "SEM SWEEP"
        )

        fig.add_annotation(
            x=df.loc[ob["index"], "timestamp"],
            y=ob["top"] if ob["type"] == "BULLISH" else ob["bottom"],
            text=(
                f"{style['label']} | {ob['status']} | "
                f"{ob['displacement_atr']:.1f} ATR | {sweep_label}"
            ),
            showarrow=False,
            font={"size": 10, "color": style["line"]},
            xanchor="left",
            yshift=12
        )

    # PIVÔS EXTERNOS

    for swing_type, marker_symbol, color in [
        ("HIGH", "triangle-down", "orange"),
        ("LOW", "triangle-up", "deepskyblue")
    ]:
        selected = [s for s in swings if s["type"] == swing_type]

        if selected:
            fig.add_trace(
                go.Scatter(
                    x=[s["timestamp"] for s in selected],
                    y=[s["price"] for s in selected],
                    mode="markers+text",
                    text=[s["classification"] for s in selected],
                    textposition=(
                        "top center" if swing_type == "HIGH"
                        else "bottom center"
                    ),
                    marker={
                        "symbol": marker_symbol,
                        "size": 12,
                        "color": color
                    },
                    name=(
                        "Topos externos"
                        if swing_type == "HIGH"
                        else "Fundos externos"
                    )
                )
            )

    # PIVÔS INTERNOS

    internal_styles = {
        "HIGH": {
            "color": "magenta",
            "name": "Microtopos internos",
            "textposition": "top center"
        },
        "LOW": {
            "color": "cyan",
            "name": "Microfundos internos",
            "textposition": "bottom center"
        }
    }

    for swing_type, style in internal_styles.items():
        selected = [
            swing for swing in internal_swings
            if swing["type"] == swing_type
        ]

        if selected:
            fig.add_trace(
                go.Scatter(
                    x=[s["timestamp"] for s in selected],
                    y=[s["price"] for s in selected],
                    mode="markers+text",
                    text=[s["classification"] for s in selected],
                    textposition=style["textposition"],
                    marker={
                        "symbol": "circle-open",
                        "size": 8,
                        "color": style["color"],
                        "line": {
                            "width": 1.5,
                            "color": style["color"]
                        }
                    },
                    textfont={"size": 8, "color": style["color"]},
                    name=style["name"]
                )
            )

    # LIQUIDEZ

    liquidity_styles = {
        "EQH": {
            "color": "rgba(255, 165, 0, 0.85)",
            "fill": "rgba(255, 165, 0, 0.10)"
        },
        "EQL": {
            "color": "rgba(0, 191, 255, 0.85)",
            "fill": "rgba(0, 191, 255, 0.10)"
        }
    }

    for pool in liquidity_pools:
        style = liquidity_styles[pool["type"]]
        start_timestamp = df.loc[pool["first_index"], "timestamp"]

        if pool["breakout_index"] is not None:
            end_timestamp = df.loc[pool["breakout_index"], "timestamp"]
        else:
            end_timestamp = df["timestamp"].iloc[-1]

        fig.add_shape(
            type="rect",
            x0=start_timestamp,
            x1=end_timestamp,
            y0=pool["zone_bottom"],
            y1=pool["zone_top"],
            fillcolor=style["fill"],
            line={
                "color": style["color"],
                "width": 1,
                "dash": "dot"
            },
            layer="below"
        )

        fig.add_shape(
            type="line",
            x0=start_timestamp,
            x1=end_timestamp,
            y0=pool["level"],
            y1=pool["level"],
            line={
                "color": style["color"],
                "width": 1.5,
                "dash": "dash"
            }
        )

        fig.add_annotation(
            x=start_timestamp,
            y=(
                pool["zone_top"]
                if pool["type"] == "EQH"
                else pool["zone_bottom"]
            ),
            text=(
                f"{pool['id']} | {pool['type']} "
                f"({pool['touches']} toques) | "
                f"{pool['status']} | Sweeps: {pool['sweep_count']}"
            ),
            showarrow=False,
            font={"size": 10, "color": style["color"]},
            xanchor="left",
            yshift=12 if pool["type"] == "EQH" else -12
        )

    # EVENTOS DE ESTRUTURA EXTERNA

    event_styles = {
        "BOS DE ALTA": {"color": "lime", "symbol": "triangle-up"},
        "BOS DE BAIXA": {"color": "red", "symbol": "triangle-down"},
        "CHoCH DE ALTA": {"color": "cyan", "symbol": "diamond"},
        "CHoCH DE BAIXA": {"color": "magenta", "symbol": "diamond"}
    }

    for event_type, style in event_styles.items():
        selected = [event for event in events if event["type"] == event_type]

        if not selected:
            continue

        fig.add_trace(
            go.Scatter(
                x=[event["timestamp"] for event in selected],
                y=[event["price"] for event in selected],
                mode="markers+text",
                text=[event_type for event in selected],
                textposition="top center",
                marker={
                    "symbol": style["symbol"],
                    "size": 13,
                    "color": style["color"]
                },
                name=event_type
            )
        )

        for event in selected:
            fig.add_shape(
                type="line",
                x0=df.loc[event["index"], "timestamp"],
                x1=event["timestamp"],
                y0=event["level"],
                y1=event["level"],
                line={
                    "color": style["color"],
                    "width": 1,
                    "dash": "dash"
                }
            )

    # EVENTOS DA MICROESTRUTURA INTERNA

    internal_event_styles = {
        "BOS INTERNO DE ALTA": {
            "color": "deepskyblue",
            "symbol": "triangle-up"
        },
        "BOS INTERNO DE BAIXA": {
            "color": "orange",
            "symbol": "triangle-down"
        },
        "CHoCH INTERNO DE ALTA": {
            "color": "violet",
            "symbol": "diamond"
        },
        "CHoCH INTERNO DE BAIXA": {
            "color": "hotpink",
            "symbol": "diamond"
        }
    }

    for event_type, style in internal_event_styles.items():
        selected = [
            event for event in internal_events
            if event["type"] == event_type
        ]

        if not selected:
            continue

        fig.add_trace(
            go.Scatter(
                x=[event["timestamp"] for event in selected],
                y=[event["price"] for event in selected],
                mode="markers+text",
                text=[event_type for event in selected],
                textposition="bottom center",
                marker={
                    "symbol": style["symbol"],
                    "size": 9,
                    "color": style["color"]
                },
                textfont={"size": 8, "color": style["color"]},
                name=event_type
            )
        )

        for event in selected:
            fig.add_shape(
                type="line",
                x0=event["level_timestamp"],
                x1=event["timestamp"],
                y0=event["level"],
                y1=event["level"],
                line={
                    "color": style["color"],
                    "width": 1,
                    "dash": "dot"
                }
            )

    # EVENTOS DE LIQUIDEZ

    liquidity_event_styles = {
        "SWEEP DE LIQUIDEZ ACIMA": {
            "color": "orange",
            "symbol": "triangle-down"
        },
        "SWEEP DE LIQUIDEZ ABAIXO": {
            "color": "deepskyblue",
            "symbol": "triangle-up"
        },
        "ROMPIMENTO DE EQH": {
            "color": "yellow",
            "symbol": "star"
        },
        "ROMPIMENTO DE EQL": {
            "color": "red",
            "symbol": "star"
        }
    }

    for event_type, style in liquidity_event_styles.items():
        selected = [
            event for event in liquidity_events
            if event["type"] == event_type
        ]

        if not selected:
            continue

        labels = [
            (
                f"{event_type} APÓS SWEEP"
                if event.get("after_sweep", False)
                and event["type"].startswith("ROMPIMENTO")
                else event_type
            )
            for event in selected
        ]

        fig.add_trace(
            go.Scatter(
                x=[event["timestamp"] for event in selected],
                y=[event["price"] for event in selected],
                mode="markers+text",
                text=labels,
                textposition="top center",
                marker={
                    "symbol": style["symbol"],
                    "size": 14,
                    "color": style["color"]
                },
                name=event_type
            )
        )

    # LAYOUT

    fig.update_layout(
        title=(
            f"AI-TRADER | Estrutura Externa + Microestrutura + "
            f"Liquidez + FVG + OB + CONFLUÊNCIAS + "
            f"PREMIUM/DISCOUNT + POIs + CONTEXTO + WYCKOFF | "
            f"{symbol} | {timeframe}<br>"
            f"Contexto: {market_context['trend']} | "
            f"Classificação: {classification} | "
            f"Wyckoff: {wyckoff['status']} | Fase {wyckoff['phase']}"
        ),
        template="plotly_dark",
        height=950,
        xaxis_rangeslider_visible=False,
        hovermode="x unified"
    )

    output = BASE_DIR / f"estrutura_{symbol}_{timeframe}.html"
    fig.write_html(str(output), include_plotlyjs=True)
    webbrowser.open(output.as_uri())

    # =========================================================
    # RELATÓRIO NO TERMINAL
    # =========================================================

    print(
        "\nLEITURA DE ESTRUTURA, MICROESTRUTURA, LIQUIDEZ, FVG, "
        "ORDER BLOCKS, CONFLUÊNCIAS, PREMIUM/DISCOUNT, "
        "POIs, CONTEXTO E WYCKOFF CONCLUÍDA"
    )

    print(f"Ativo: {symbol}")
    print(f"Timeframe: {timeframe}")
    print(f"Candles analisados: {len(df)}")
    print(f"Pivôs externos brutos: {len(raw_swings)}")
    print(f"Pivôs externos filtrados: {len(swings)}")
    print(f"CONTEXTO ESTRUTURAL: {market_context['trend']}")

    if market_context["last_high"]:
        print(
            f"Último topo externo: "
            f"{market_context['last_high']['classification']} | "
            f"{market_context['last_high']['price']}"
        )

    if market_context["last_low"]:
        print(
            f"Último fundo externo: "
            f"{market_context['last_low']['classification']} | "
            f"{market_context['last_low']['price']}"
        )

    # MICROESTRUTURA

    internal_highs = [
        swing for swing in internal_swings
        if swing["type"] == "HIGH"
    ]
    internal_lows = [
        swing for swing in internal_swings
        if swing["type"] == "LOW"
    ]

    print("\n" + "=" * 65)
    print("MICROESTRUTURA INTERNA")
    print("=" * 65)

    print(f"Janela de confirmação interna: {INTERNAL_SWING_WINDOW} candles")
    print(f"Micro pivôs brutos: {len(raw_internal_swings)}")
    print(f"Micro pivôs comprimidos: {len(internal_swings)}")
    print(f"Microtopos: {len(internal_highs)}")
    print(f"Microfundos: {len(internal_lows)}")

    if internal_swings:
        print("\nSEQUÊNCIA DA MICROESTRUTURA:")

        for swing in internal_swings:
            print(
                f"{swing['timestamp']} | {swing['classification']} | "
                f"{swing['type']} | Preço: {swing['price']:.2f}"
            )
    else:
        print("Nenhum pivô interno identificado.")

    print("\nEVENTOS DA MICROESTRUTURA INTERNA:")
    print(f"Total de eventos internos: {len(internal_events)}")

    if internal_events:
        for event in internal_events:
            print(
                f"{event['timestamp']} | {event['type']} | "
                f"Fechamento: {event['price']:.2f} | "
                f"Nível rompido: {event['level']:.2f}"
            )
    else:
        print("Nenhum BOS ou CHoCH interno confirmado.")

    print(
        "\nOs eventos internos possuem viés independente "
        "e não alteram a estrutura externa."
    )

    # PREMIUM / DISCOUNT

    print("\nPREMIUM, DISCOUNT E DEALING RANGE:")

    if premium_discount is not None:
        print(
            f"Dealing Range: "
            f"{premium_discount['range_low']:.2f} - "
            f"{premium_discount['range_high']:.2f}"
        )
        print(f"Largura da faixa: {premium_discount['range_width']:.2f}")

        print(
            f"Range High: {premium_discount['range_high']:.2f} | "
            f"Topo de referência: {premium_discount['high_swing']['timestamp']}"
        )
        print(
            f"Range Low: {premium_discount['range_low']:.2f} | "
            f"Fundo de referência: {premium_discount['low_swing']['timestamp']}"
        )

        print(f"Equilibrium (50%): {premium_discount['equilibrium']:.2f}")
        print(
            f"Confirmação do range: "
            f"{df.loc[premium_discount['confirmation_index'], 'timestamp']}"
        )
        print(f"Preço atual: {premium_discount['current_price']:.2f}")
        print(
            f"Posição percentual na faixa: "
            f"{premium_discount['position_percentage']:.2f}%"
        )
        print(f"STATUS DO DEALING RANGE: {premium_discount['range_status']}")
        print(f"REGIÃO ATUAL: {premium_discount['position']}")

        if premium_discount["breakout"] is not None:
            breakout = premium_discount["breakout"]

            print("\nROMPIMENTO DO DEALING RANGE:")
            print(f"Evento: {breakout['type']}")
            print(f"Data: {breakout['timestamp']}")
            print(f"Fechamento: {breakout['price']:.2f}")
            print(f"Limite rompido: {breakout['boundary']:.2f}")
            print(
                "A faixa anterior foi invalidada como referência "
                "ativa de Premium/Discount."
            )
            print(
                "Aguardando novos pivôs estruturais confirmados "
                "para estabelecer uma nova faixa."
            )
        else:
            print(
                "O range permanece ativo. "
                "Premium/Discount pode ser utilizado como contexto."
            )
    else:
        print(
            "Não foi possível calcular o Dealing Range: "
            "pivôs estruturais insuficientes."
        )

    # WYCKOFF

    print("\n" + "=" * 65)
    print("ANÁLISE WYCKOFF")
    print("=" * 65)

    print(f"Classificação: {wyckoff['status']}")
    print(f"Tipo: {wyckoff['type']}")
    print(f"Fase: {wyckoff['phase']}")
    print(f"Confiança heurística: {wyckoff['confidence']}%")
    print(f"Volume disponível: {'SIM' if wyckoff['volume_available'] else 'NÃO'}")
    print(f"Justificativa: {wyckoff['reason']}")

    if wyckoff["candidate"]:
        print(
            f"Range Wyckoff: {wyckoff['range_low']:.2f} - "
            f"{wyckoff['range_high']:.2f}"
        )
        print(
            f"Período: {df.loc[wyckoff['start_index'], 'timestamp']} "
            f"até {df.loc[wyckoff['end_index'], 'timestamp']}"
        )

    print("\nEVENTOS WYCKOFF:")

    if wyckoff["events"]:
        for event in wyckoff["events"]:
            confirmation = (
                "CONFIRMADO"
                if event["confirmed"]
                else "PRELIMINAR"
            )

            print(
                f"{event['timestamp']} | {event['type']} | "
                f"Preço: {event['price']:.2f} | "
                f"{confirmation} | {event['detail']}"
            )
    else:
        print("Nenhum evento Wyckoff confirmado.")

    print(
        "\nWyckoff é uma leitura contextual independente. "
        "Não altera o viés estrutural principal e não gera "
        "autorização ou sinal automático de entrada."
    )

    # EVENTOS DE ESTRUTURA

    print("\nEVENTOS DE ESTRUTURA:")

    if events:
        for event in events:
            print(
                f"{event['timestamp']} | {event['type']} | "
                f"Fechamento: {event['price']} | "
                f"Nível rompido: {event['level']}"
            )
    else:
        print("Nenhum BOS ou CHoCH confirmado.")

    # LIQUIDEZ

    print("\nZONAS DE LIQUIDEZ:")

    if liquidity_pools:
        for pool in liquidity_pools:
            print(
                f"{pool['id']} | {pool['type']} | "
                f"Centro: {pool['level']:.2f} | "
                f"Faixa: {pool['zone_bottom']:.2f} - "
                f"{pool['zone_top']:.2f} | "
                f"Toques: {pool['touches']} | "
                f"Sweeps: {pool['sweep_count']} | "
                f"Estado: {pool['status']}"
            )
    else:
        print("Nenhuma zona EQH ou EQL identificada.")

    print("\nEVENTOS DE LIQUIDEZ:")

    if liquidity_events:
        for event in liquidity_events:
            sequence = (
                " | ROMPIMENTO APÓS SWEEP"
                if event.get("after_sweep", False)
                and event["type"].startswith("ROMPIMENTO")
                else ""
            )

            print(
                f"{event['timestamp']} | {event['type']} | "
                f"Zona: {event['zone_bottom']:.2f} - "
                f"{event['zone_top']:.2f} | "
                f"Limite: {event['level']:.2f} | "
                f"Preço: {event['price']:.2f} | "
                f"Pool: {event['pool_id']}{sequence}"
            )
    else:
        print("Nenhum evento de liquidez detectado.")

    # FVG

    print("\nFAIR VALUE GAPS:")

    if fvgs:
        for gap in fvgs:
            print(
                f"{gap['timestamp']} | {gap['type']} | "
                f"Zona: {gap['bottom']:.2f} - {gap['top']:.2f} | "
                f"Tamanho: {gap['size']:.2f} | "
                f"Estado: {gap['status']}"
            )
    else:
        print("Nenhum FVG identificado.")

    print("\nRESUMO DOS FVGs:")

    for status in ["ABERTO", "MITIGADO", "PREENCHIDO"]:
        count = sum(1 for gap in fvgs if gap["status"] == status)
        print(f"{status}: {count}")

    # ORDER BLOCKS

    print("\nORDER BLOCKS:")

    if order_blocks:
        for ob in order_blocks:
            sweep_text = (
                f"{ob['liquidity_sweep']['type']} "
                f"({ob['liquidity_sweep']['timestamp']})"
                if ob["liquidity_sweep"]
                else "Nenhum sweep associado"
            )

            print(
                f"{ob['id']} | {ob['type']} | "
                f"Formação: {ob['timestamp']} | "
                f"Confirmação: {ob['confirmation_type']} em "
                f"{ob['confirmation_timestamp']} | "
                f"Zona: {ob['bottom']:.2f} - {ob['top']:.2f} | "
                f"Deslocamento: {ob['displacement_atr']:.2f} ATR | "
                f"Liquidez: {sweep_text} | "
                f"Estado: {ob['status']}"
            )
    else:
        print("Nenhum Order Block identificado com os critérios atuais.")

    print("\nRESUMO DOS ORDER BLOCKS:")

    for status in ["ATIVO", "MITIGADO", "INVALIDADO"]:
        count = sum(1 for ob in order_blocks if ob["status"] == status)
        print(f"{status}: {count}")

    # CONFLUÊNCIAS

    print("\nCONFLUÊNCIAS REAIS ENTRE OBs E FVGs:")

    if confluences:
        for item in confluences:
            print(
                f"\n{item['ob_id']} + {item['fvg_id']} | "
                f"{item['quality']} | {item['intensity']}"
            )
            print(
                f"  Direções: OB {item['ob_type']} / "
                f"FVG {item['fvg_type']}"
            )
            print(
                f"  Estados: OB {item['ob_status']} / "
                f"FVG {item['fvg_status']}"
            )
            print(
                f"  Sobreposição: {item['bottom']:.2f} - "
                f"{item['top']:.2f} | "
                f"Largura: {item['overlap_width']:.2f}"
            )
            print(
                f"  Cobertura do OB: {item['ob_coverage']:.2f}% | "
                f"Cobertura do FVG: {item['fvg_coverage']:.2f}% | "
                f"Sobreposição relativa: {item['relative_overlap']:.2f}%"
            )
            print(
                f"  Convivência temporal: "
                f"{item['start_timestamp']} até "
                f"{item['end_timestamp']} | "
                f"{item['duration_candles']} candle(s)"
            )
    else:
        print("Nenhuma confluência com sobreposição de preço e tempo.")

    print("\nRESUMO DAS CONFLUÊNCIAS:")

    for quality in [
        "FORTE", "MODERADA", "HISTORICA", "CONFLITO", "DESCARTADA"
    ]:
        count = sum(
            1 for item in confluences
            if item["quality"] == quality
        )
        print(f"{quality}: {count}")

    print("\nINTENSIDADE DAS SOBREPOSIÇÕES:")

    for intensity in ["BAIXA", "MEDIA", "ALTA", "MUITO ALTA"]:
        count = sum(
            1 for item in confluences
            if item["intensity"] == intensity
        )
        print(f"{intensity}: {count}")

    # POIs

    print("\nPOINTS OF INTEREST (POIs):")

    if pois:
        for poi in pois:
            distance_text = (
                f"{poi['distance_atr']:.2f} ATR"
                if poi["distance_atr"] is not None
                else "ATR indisponível"
            )

            print(f"\n{poi['id']} | {poi['type']} | {poi['direction']}")
            print(f"  Zona: {poi['bottom']:.2f} - {poi['top']:.2f}")
            print(
                f"  Centro: {poi['midpoint']:.2f} | "
                f"Largura: {poi['width']:.2f}"
            )
            print(
                f"  Relevância: {poi['relevance']} | "
                f"Pontuação: {poi['score']}"
            )
            print(
                f"  Estado: {poi['status']} | "
                f"Fontes: {', '.join(poi['sources'])}"
            )
            print(
                f"  Distância do preço: {poi['distance']:.2f} | "
                f"{distance_text} | {poi['proximity']}"
            )
            print(
                f"  Contexto Premium/Discount: "
                f"{poi['location_context']}"
            )
            print(f"  Detalhes: {poi['details']}")
    else:
        print("Nenhum POI válido identificado.")

    print("\nRESUMO DOS POIs:")
    print(f"Total: {len(pois)}")

    for relevance in ["ALTA", "MODERADA", "BAIXA"]:
        count = sum(
            1 for poi in pois
            if poi["relevance"] == relevance
        )
        print(f"{relevance}: {count}")

    print("\nTIPOS DE POI:")

    for poi_type in [
        "CONFLUÊNCIA OB + FVG",
        "ORDER BLOCK",
        "FAIR VALUE GAP",
        "LIQUIDEZ"
    ]:
        count = sum(1 for poi in pois if poi["type"] == poi_type)
        print(f"{poi_type}: {count}")

    # CONTEXTO E HIERARQUIA

    print("\n" + "=" * 65)
    print("ANÁLISE DE CONTEXTO E HIERARQUIA")
    print("=" * 65)

    print(f"CLASSIFICAÇÃO GERAL: {context_analysis['classification']}")
    print(f"SCORE HIERÁRQUICO: {context_analysis['score']:+d}")
    print(f"PREÇO ATUAL: {context_analysis['current_price']:.2f}")

    print("\nDIREÇÃO ESTRUTURAL:")
    print(f"Viés estrutural: {context_analysis['structural_bias']}")

    latest_event = context_analysis["latest_structure_event"]

    if latest_event is not None:
        print(
            f"Último evento: {latest_event['type']} | "
            f"{latest_event['timestamp']}"
        )
        print(
            f"Idade do evento: "
            f"{context_analysis['event_age']} candle(s)"
        )
        print(f"Alinhamento: {context_analysis['event_alignment']}")
    else:
        print("Nenhum evento estrutural identificado.")

    print("\nPOIs DIRECIONAIS:")
    print(
        f"BULLISH: {context_analysis['bullish_poi_count']} | "
        f"Pontuação: {context_analysis['bullish_poi_score']}"
    )
    print(
        f"BEARISH: {context_analysis['bearish_poi_count']} | "
        f"Pontuação: {context_analysis['bearish_poi_score']}"
    )

    print("\nPOIs BULLISH PRÓXIMOS:")

    if context_analysis["nearby_bullish_pois"]:
        for poi in context_analysis["nearby_bullish_pois"]:
            print(
                f"{poi['id']} | {poi['type']} | "
                f"{poi['distance_atr']:.2f} ATR | "
                f"{poi['relevance']} | {poi['status']}"
            )
    else:
        print("Nenhum POI bullish dentro da distância relevante.")

    print("\nPOIs BEARISH PRÓXIMOS:")

    if context_analysis["nearby_bearish_pois"]:
        for poi in context_analysis["nearby_bearish_pois"]:
            print(
                f"{poi['id']} | {poi['type']} | "
                f"{poi['distance_atr']:.2f} ATR | "
                f"{poi['relevance']} | {poi['status']}"
            )
    else:
        print("Nenhum POI bearish dentro da distância relevante.")

    print("\nCONFLUÊNCIAS E CONFLITOS:")

    for key, value in context_analysis["confluence_counts"].items():
        print(f"{key}: {value}")

    print(
        f"Pontuação de confluências bullish: "
        f"{context_analysis['bullish_confluence_score']}"
    )
    print(
        f"Pontuação de confluências bearish: "
        f"{context_analysis['bearish_confluence_score']}"
    )

    print("\nLIQUIDEZ:")
    print(
        f"Alvos ativos acima: "
        f"{len(context_analysis['active_targets_above'])}"
    )
    print(
        f"Alvos ativos abaixo: "
        f"{len(context_analysis['active_targets_below'])}"
    )
    print(f"Pools varridos: {len(context_analysis['swept_pools'])}")
    print(f"Pools rompidos: {len(context_analysis['broken_pools'])}")
    print(
        f"Sweeps recentes abaixo: "
        f"{len(context_analysis['recent_sweeps_bullish'])}"
    )
    print(
        f"Sweeps recentes acima: "
        f"{len(context_analysis['recent_sweeps_bearish'])}"
    )
    print(
        f"Rompimentos recentes de EQH: "
        f"{len(context_analysis['recent_breakouts_bullish'])}"
    )
    print(
        f"Rompimentos recentes de EQL: "
        f"{len(context_analysis['recent_breakouts_bearish'])}"
    )

    print("\nPREMIUM / DISCOUNT NO CONTEXTO:")
    print(context_analysis["premium_discount_context"])

    print("\nEVIDÊNCIAS UTILIZADAS:")

    for item in context_analysis["evidence"]:
        print(f"- {item}")

    print("\nIMPORTANTE:")
    print("Esta classificação representa o contexto geral do mercado.")
    print(
        "Ela NÃO representa um sinal de entrada ou autorização "
        "para abrir uma operação."
    )
    print(
        "Uma futura análise de entrada deverá avaliar confirmação, "
        "risco, invalidação e demais critérios separadamente."
    )

    # SEQUÊNCIA ESTRUTURAL EXTERNA

    print("\nSEQUÊNCIA ESTRUTURAL EXTERNA:")

    for swing in swings:
        print(
            f"{swing['timestamp']} | "
            f"{swing['classification']} | "
            f"{swing['type']} | "
            f"Preço: {swing['price']}"
        )

    print(f"\nGráfico marcado: {output}")


# =============================================================
# EXECUÇÃO PRINCIPAL
# =============================================================

def main():
    df = load_candles()
    df = calculate_atr(df)

    # ESTRUTURA EXTERNA
    raw_swings = identify_swings(df)
    swings = filter_significant_swings(raw_swings)
    swings = classify_structure(swings)

    market_context = identify_market_trend(swings)

    # MICROESTRUTURA INTERNA
    raw_internal_swings, internal_swings = identify_internal_structure(df)

    internal_events = detect_internal_structure_events(
        df,
        internal_swings
    )

    # MÓDULOS EXISTENTES
    premium_discount = calculate_premium_discount(df, swings)
    events = detect_structure_events(df, swings)

    liquidity_pools = detect_liquidity_pools(swings)
    liquidity_events = detect_liquidity_events(df, liquidity_pools)

    fvgs = detect_fair_value_gaps(df)
    fvgs = evaluate_fvg_status(df, fvgs)

    order_blocks = detect_order_blocks(
        df,
        events,
        liquidity_events
    )
    order_blocks = evaluate_order_block_status(df, order_blocks)

    confluences = detect_ob_fvg_confluences(
        df,
        order_blocks,
        fvgs
    )

    pois = detect_points_of_interest(
        df,
        order_blocks,
        fvgs,
        liquidity_pools,
        confluences,
        premium_discount
    )

    context_analysis = analyze_market_context(
        df,
        market_context,
        events,
        liquidity_pools,
        liquidity_events,
        confluences,
        pois,
        premium_discount
    )

    # WYCKOFF — MÓDULO INDEPENDENTE
    wyckoff = detect_wyckoff(
        df,
        liquidity_events,
        events
    )

    plot_structure(
        df,
        raw_swings,
        swings,
        raw_internal_swings,
        internal_swings,
        internal_events,
        market_context,
        premium_discount,
        events,
        liquidity_pools,
        liquidity_events,
        fvgs,
        order_blocks,
        confluences,
        pois,
        context_analysis,
        wyckoff,
        SYMBOL,
        TIMEFRAME
    )


if __name__ == "__main__":
    main()