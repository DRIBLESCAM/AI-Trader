
import io
from contextlib import redirect_stdout

from agents import agents
from evaluation import evaluate_agents
from chart_reader import main as analyze_market
from market_history import SYMBOLS


def show_section(title):
    print("\n" + "=" * 55)
    print(f"{title:^55}")
    print("=" * 55)


# =========================================================
# INICIALIZAÇÃO
# =========================================================

show_section("AI-TRADER")

print(f"\nSistema iniciado com {len(agents)} agentes.")
print("Carregando conhecimento e realizando avaliação...")


# =========================================================
# AVALIAÇÃO
# =========================================================

results = evaluate_agents()


# =========================================================
# CONHECIMENTO
# =========================================================

show_section("CONHECIMENTO DOS AGENTES")

for agent in agents:
    knowledge = agent.get_knowledge("Trading")
    memory = agent.study_memory.get("Trading", {})

    print(
        f"{agent.name} | "
        f"{len(knowledge):,} caracteres | "
        f"{len(memory.get('conceitos', []))} conceitos"
    )


# =========================================================
# RESULTADOS
# =========================================================

show_section("RESULTADO DA AVALIAÇÃO")

for agent_name, result in results.items():
    print(
        f"{agent_name}: "
        f"{result['correct']}/{result['total']} questões | "
        f"{result['accuracy']:.1f}%"
    )


# =========================================================
# CENÁRIOS DE RACIOCÍNIO
# =========================================================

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


# =========================================================
# ANÁLISES
# =========================================================

show_section("ANÁLISES DOS AGENTES")

for situation in situations:

    print(f"\nCENÁRIO: {situation['name']}")
    print("-" * 55)

    for agent in agents:

        with redirect_stdout(io.StringIO()):
            decision = agent.reason(situation["text"])

        print(
            f"{agent.name}: {decision['conclusion']}"
        )


# =========================================================
# ANÁLISE DOS ATIVOS COM DADOS REAIS
# =========================================================

show_section("ANÁLISE DE MERCADO | BTC, ETH E SOL")

for symbol in SYMBOLS:
    print(f"\nATIVO: {symbol} | TIMEFRAME: 1D")
    print("-" * 55)

    try:
        # Analisa sem abrir três gráficos no navegador nem
        # repetir o relatório técnico completo no terminal.
        with redirect_stdout(io.StringIO()):
            market_analysis = analyze_market(
                symbol=symbol,
                timeframe="1D",
                show_chart=False
            )

        print(
            f"Preço: {market_analysis['current_price']:.4f} | "
            f"Contexto: {market_analysis['context_analysis']['classification']} | "
            f"Viés: {market_analysis['external_structure']['market_context']['bias']}"
        )

        for agent in agents:
            with redirect_stdout(io.StringIO()):
                decision = agent.reason(market_analysis["agent_context"])
            print(f"{agent.name}: {decision['conclusion']}")

    except FileNotFoundError as error:
        print(f"Dados históricos ausentes para {symbol}: {error}")
    except Exception as error:
        print(f"Falha ao analisar {symbol}: {error}")

# =========================================================
# ENCERRAMENTO
# =========================================================

show_section("EXECUÇÃO CONCLUÍDA")

print(f"\nAgentes executados: {len(agents)}")
print(f"Cenários analisados: {len(situations)}")
print("AI-Trader finalizado sem interrupções.\n")
