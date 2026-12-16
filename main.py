import io
from contextlib import redirect_stdout

from agents import agents
from evaluation import evaluate_agents
from chart_reader import main as analyze_market
from market_history import SYMBOLS


BTC_TIMEFRAMES = ["1D", "4H", "1H", "30m", "15m", "5m"]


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
        ])

    return "\n".join(lines)


# ============================================================
# INICIALIZAÇÃO
# ============================================================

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

        for agent in agents:
            with redirect_stdout(io.StringIO()):
                if symbol == "BTCUSDT":
                    decision = agent.reason_hierarchical(agent_context)
                else:
                    decision = agent.reason(agent_context)

            print(f"{agent.name}: {decision['conclusion']}")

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
