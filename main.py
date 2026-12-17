import io
from contextlib import redirect_stdout

from agents import agents
from evaluation import evaluate_agents
from chart_reader import main as analyze_market
from market_history import SYMBOLS


BTC_TIMEFRAMES = ["1D", "4H", "1H", "30m", "15m", "5m"]



# ============================================================
# PRÉ--VALIDAÇÃO DOS DADOS DE MERCADO
# ============================================================

REQUIRED_TIMEFRAMES = {
    "BTCUSDT": BTC_TIMEFRAMES,
    "ETHUSDT": ["1D"],
    "SOLUSDT": ["1D"],
}


def validate_market_data():
    """
    Confirma que todos os históricos necessários existem e estão válidos
    antes de iniciar avaliação, cenários ou análises dos agentes.
    A coleta permanece uma etapa explícita e separada.
    """
    from chart_reader import load_candles

    show_section("VALIDAÇÃO DOS DADOS DE MERCADO")
    print(
        "A coleta histórica é executada separadamente por "
        "'python market_history.py'."
    )
    print("Conferindo os arquivos necessários para todos os ativos...\\n")

    failures = []

    for symbol, timeframes in REQUIRED_TIMEFRAMES.items():
        for timeframe in timeframes:
            try:
                df = load_candles(symbol, timeframe)
                quality = df.attrs.get("data_quality", {})
                print(
                    f"{symbol} | {timeframe}: "
                    f"{quality.get('status', 'VALIDADO')} | "
                    f"{quality.get('candles_validated', len(df))} candles"
                )
                for warning in quality.get("warnings", []):
                    print(f"AVISO: {warning}")
            except Exception as error:
                failures.append(
                    f"{symbol} {timeframe}: {error}"
                )
                print(f"FALHA: {symbol} | {timeframe} | {error}")

    if failures:
        details = "\\n".join(f"- {item}" for item in failures)
        raise SystemExit(
            "\\nDADOS DE MERCADO NÃO LIBERADOS. "
            "Nenhuma avaliação ou análise dos agentes foi iniciada.\\n"
            f"{details}\\n\\n"
            "Próximo passo: execute 'python market_history.py' "
            "para coletar e validar os históricos; depois execute "
            "'python main.py' novamente."
        )

    print("\\nTodos os arquivos necessários foram validados.")
    print("Liberando a inicialização dos agentes.\\n")

def show_section(title):
    print("\n" + "=" * 55)
    print(f"{title:^55}")
    print("=" * 55)


def analyze_symbol(symbol, timeframes):
    analyses = []

    for timeframe in timeframes:
        print(f"\nATIVO: {symbol} | TIMEFRAME: {timeframe}")
        print("-" * 55)

        with redirect_stdout(io.StringIO()):
            market_analysis = analyze_market(
                symbol=symbol,
                timeframe=timeframe,
                show_chart=False
            )

        analyses.append(market_analysis)

        print(
            f"Preço: {market_analysis['current_price']:.4f} | "
            f"Contexto: {market_analysis['context_analysis']['classification']} | "
            f"Viés: {market_analysis['external_structure']['market_context']['bias']}"
        )

    return analyses


def format_price_zone(item):
    try:
        return f"{float(item['bottom']):.4f}-{float(item['top']):.4f}"
    except (KeyError, TypeError, ValueError):
        return "zona não informada"


def build_structural_summary(analysis):
    timeframe = analysis["timeframe"]
    lines = [f"EVIDÊNCIAS ESTRUTURAIS | {timeframe}"]

    external_events = analysis.get("external_structure", {}).get("events", [])
    internal_events = analysis.get("internal_structure", {}).get("events", [])
    liquidity_events = analysis.get("liquidity", {}).get("events", [])
    pois = analysis.get("points_of_interest", [])
    order_blocks = analysis.get("order_blocks", [])
    fvgs = analysis.get("fair_value_gaps", [])
    confluences = analysis.get("confluences", [])

    lines.append("Estrutura externa recente:")
    for event in external_events[-4:]:
        lines.append(
            f"- {event.get('type', 'EVENTO')} | "
            f"{event.get('direction', 'SEM DIREÇÃO')} | "
            f"nível {event.get('level', 'N/D')} | preço {event.get('price', 'N/D')}"
        )
    if not external_events:
        lines.append("- Sem eventos externos recentes detectados.")

    lines.append("Microestrutura interna recente:")
    for event in internal_events[-4:]:
        lines.append(
            f"- {event.get('type', 'EVENTO')} | "
            f"{event.get('direction', 'SEM DIREÇÃO')} | "
            f"nível {event.get('level', 'N/D')} | preço {event.get('price', 'N/D')}"
        )
    if not internal_events:
        lines.append("- Sem eventos internos recentes detectados.")

    lines.append("POIs relevantes:")
    relevant_pois = [
        poi for poi in pois
        if poi.get("status") not in ("INVALIDADO", "PREENCHIDO", "DESCARTADA")
        and poi.get("proximity") in ("MUITO PRÓXIMO", "PRÓXIMO")
    ][:6]
    for poi in relevant_pois:
        lines.append(
            f"- {poi.get('type')} | direção {poi.get('direction')} | "
            f"zona {format_price_zone(poi)} | status {poi.get('status')} | "
            f"relevância {poi.get('relevance')} | proximidade {poi.get('proximity')} | "
            f"localização {poi.get('location_context')}"
        )
    if not relevant_pois:
        lines.append("- Nenhum POI próximo classificado como relevante.")

    lines.append("Order Blocks ativos ou mitigados:")
    active_obs = [
        ob for ob in order_blocks
        if ob.get("status") in ("ATIVO", "MITIGADO")
    ][-5:]
    for ob in active_obs:
        lines.append(
            f"- {ob.get('type')} | zona {format_price_zone(ob)} | "
            f"status {ob.get('status')} | confirmação {ob.get('confirmation_type')}"
        )
    if not active_obs:
        lines.append("- Nenhum Order Block ativo ou mitigado.")

    lines.append("FVGs abertos ou mitigados:")
    active_fvgs = [
        gap for gap in fvgs
        if gap.get("status") in ("ABERTO", "MITIGADO")
    ][-5:]
    for gap in active_fvgs:
        lines.append(
            f"- {gap.get('type')} | zona {format_price_zone(gap)} | "
            f"status {gap.get('status')}"
        )
    if not active_fvgs:
        lines.append("- Nenhum FVG aberto ou mitigado.")

    lines.append("Eventos recentes de liquidez:")
    for event in liquidity_events[-4:]:
        lines.append(
            f"- {event.get('type')} | direção {event.get('direction')} | "
            f"zona {event.get('zone_bottom')}-{event.get('zone_top')} | "
            f"preço {event.get('price')}"
        )
    if not liquidity_events:
        lines.append("- Nenhum evento recente de liquidez.")

    lines.append("Confluências OB + FVG:")
    valid_confluences = [
        item for item in confluences
        if item.get("quality") in ("FORTE", "MODERADA")
    ][-4:]
    for item in valid_confluences:
        lines.append(
            f"- {item.get('quality')} | {item.get('ob_type')} | "
            f"zona {format_price_zone(item)} | sobreposição "
            f"{item.get('relative_overlap', 0):.1f}%"
        )
    if not valid_confluences:
        lines.append("- Nenhuma confluência OB + FVG forte ou moderada.")

    wyckoff = analysis.get("wyckoff", {})
    lines.append(
        f"Wyckoff: {wyckoff.get('status', 'N/D')} | "
        f"tipo {wyckoff.get('type', 'N/D')} | fase {wyckoff.get('phase', 'N/D')} | "
        f"confiança heurística {wyckoff.get('confidence', 0)}%"
    )
    return lines


def find_cross_timeframe_poi_overlaps(analyses):
    candidates = []
    for analysis in analyses:
        timeframe = analysis["timeframe"]
        for poi in analysis.get("points_of_interest", []):
            if poi.get("status") in ("INVALIDADO", "PREENCHIDO", "DESCARTADA"):
                continue
            if poi.get("direction") not in ("BULLISH", "BEARISH"):
                continue
            if poi.get("proximity") not in ("MUITO PRÓXIMO", "PRÓXIMO"):
                continue
            try:
                bottom = float(poi["bottom"])
                top = float(poi["top"])
            except (KeyError, TypeError, ValueError):
                continue
            candidates.append({
                "timeframe": timeframe,
                "direction": poi["direction"],
                "bottom": bottom,
                "top": top,
                "type": poi.get("type", "POI"),
                "status": poi.get("status", "N/D"),
            })

    relations = []
    for i, first in enumerate(candidates):
        for second in candidates[i + 1:]:
            if first["timeframe"] == second["timeframe"]:
                continue
            if first["direction"] != second["direction"]:
                continue
            overlap_bottom = max(first["bottom"], second["bottom"])
            overlap_top = min(first["top"], second["top"])
            if overlap_bottom > overlap_top:
                continue
            relations.append(
                f"{first['timeframe']} e {second['timeframe']} apresentam "
                f"POIs {first['direction']} sobrepostos entre "
                f"{overlap_bottom:.4f} e {overlap_top:.4f} "
                f"({first['type']} / {second['type']}); tratar como região "
                "de confluência potencial, não como gatilho."
            )
            if len(relations) >= 8:
                return relations
    return relations


def build_hierarchical_context(symbol, analyses):
    lines = [
        f"ATIVO: {symbol}",
        "ANÁLISE MULTI-TIMEFRAME — LEITURA HIERÁRQUICA",
        "ORDEM DE LEITURA: do timeframe maior para o menor.",
        (
            "REGRA: o timeframe maior estabelece o contexto. "
            "Os timeframes menores detalham a estrutura e possíveis "
            "confirmações, sem apagar ou contradizer silenciosamente "
            "o contexto superior."
        ),
        (
            "Não tratar cada timeframe como uma análise isolada. "
            "Relacionar as evidências entre eles e apontar divergências "
            "quando existirem."
        ),
    ]

    for analysis in analyses:
        lines.extend([
            "",
            "=" * 55,
            f"TIMEFRAME: {analysis['timeframe']}",
            "=" * 55,
            analysis["agent_context"],
            "",
            *build_structural_summary(analysis),
        ])

    lines.append("")
    lines.append("RELAÇÕES ENTRE TIMEFRAMES:")
    structural_relations = find_cross_timeframe_poi_overlaps(analyses)
    if structural_relations:
        lines.extend(
            f"RELAÇÃO ENTRE TIMEFRAMES: {relation}"
            for relation in structural_relations
        )
    else:
        lines.append(
            "Nenhuma sobreposição direcional de POIs próximos foi detectada "
            "entre os timeframes analisados."
        )

    return "\n".join(lines)


# ============================================================
# INICIALIZAÇÃO
# ============================================================

validate_market_data()

show_section("AI-TRADER")

print(f"\nSistema iniciado com {len(agents)} agentes.")
print("Carregando conhecimento e realizando avaliação...")


# ============================================================
# AVALIAÇÃO
# ============================================================

results = evaluate_agents()


# ============================================================
# CONHECIMENTO
# ============================================================

show_section("CONHECIMENTO DOS AGENTES")

for agent in agents:
    knowledge = agent.get_knowledge("Trading")
    memory = agent.study_memory.get("Trading", {})

    print(
        f"{agent.name} | "
        f"{len(knowledge):,} caracteres | "
        f"{len(memory.get('conceitos', []))} conceitos"
    )


# ============================================================
# RESULTADOS
# ============================================================

show_section("RESULTADO DA AVALIAÇÃO")

for agent_name, result in results.items():
    print(
        f"{agent_name}: "
        f"{result['correct']}/{result['total']} questões | "
        f"{result['accuracy']:.1f}%"
    )


# ============================================================
# CENÁRIOS DE RACIOCÍNIO
# ============================================================

situations = [
    {
        "name": "COMPRA COM CONFIRMAÇÃO",
        "text": (
            "O mercado está em tendência de alta. "
            "O preço voltou para uma região de suporte, "
            "formou um candle de rejeição e depois rompeu "
            "a máxima desse candle com aumento de volume."
        )
    },
    {
        "name": "VENDA COM CONFIRMAÇÃO",
        "text": (
            "O mercado está em tendência de baixa. "
            "O preço voltou para uma região de resistência, "
            "formou um candle de rejeição e depois perdeu "
            "a mínima desse candle com aumento de volume."
        )
    },
    {
        "name": "FALTA DE CONFIRMAÇÃO",
        "text": (
            "O mercado está em tendência de alta. "
            "O preço chegou ao suporte e formou um candle "
            "de rejeição, mas ainda não rompeu a máxima "
            "do candle e o volume está fraco."
        )
    },
    {
        "name": "CONTRADIÇÃO NO MERCADO",
        "text": (
            "O mercado aparenta estar em tendência de alta, "
            "mas o preço está abaixo de uma resistência forte. "
            "Ao mesmo tempo, surgiu um candle de rejeição "
            "de baixa e o volume vendedor aumentou."
        )
    }
]


show_section("CENÁRIOS DE RACIOCÍNIO")

for situation in situations:
    print(f"\nCENÁRIO: {situation['name']}")
    print("-" * 55)

    for agent in agents:
        with redirect_stdout(io.StringIO()):
            decision = agent.reason(situation["text"])

        print(f"{agent.name}: {decision['conclusion']}")


# ============================================================
# ANÁLISE DOS ATIVOS COM DADOS REAIS
# ============================================================

show_section("ANÁLISE DE MERCADO | BTC, ETH E SOL")

for symbol in SYMBOLS:
    try:
        if symbol == "BTCUSDT":
            timeframes = BTC_TIMEFRAMES
            print(
                "\nBTCUSDT será analisado hierarquicamente: "
                + " > ".join(timeframes)
            )
        else:
            timeframes = ["1D"]
            print(f"\n{symbol} permanece na análise diária (1D).")

        analyses = analyze_symbol(symbol, timeframes)

        if symbol == "BTCUSDT":
            agent_context = build_hierarchical_context(symbol, analyses)
        else:
            agent_context = analyses[0]["agent_context"]

        print("\nDECISÕES DOS AGENTES:")
        structural_relations = []

        for index, agent in enumerate(agents):
            with redirect_stdout(io.StringIO()):
                if symbol == "BTCUSDT":
                    decision = agent.reason_hierarchical(agent_context)
                else:
                    decision = agent.reason(agent_context)

            print(f"{agent.name}: {decision['conclusion']}")

            if symbol == "BTCUSDT" and index == 0:
                structural_relations = decision.get("analysis", {}).get(
                    "structural_relations", []
                )

        if symbol == "BTCUSDT":
            print("\nRELAÇÕES ESTRUTURAIS ENTRE TIMEFRAMES:")
            if structural_relations:
                for relation in structural_relations:
                    print(f"- {relation}")
            else:
                print(
                    "- Nenhuma sobreposição direcional de POIs próximos "
                    "foi detectada entre os timeframes analisados."
                )

    except FileNotFoundError as error:
        print(f"Dados históricos ausentes para {symbol}: {error}")
    except Exception as error:
        print(f"Falha ao analisar {symbol}: {error}")


# ============================================================
# ENCERRAMENTO
# ============================================================

show_section("EXECUÇÃO CONCLUÍDA")

print(f"\nAgentes executados: {len(agents)}")
print(f"Cenários analisados: {len(situations)}")
print("AI-Trader finalizado sem interrupções.\n")
