
import io
from contextlib import redirect_stdout

from agents import agents
from evaluation import evaluate_agents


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
# ENCERRAMENTO
# =========================================================

show_section("EXECUÇÃO CONCLUÍDA")

print(f"\nAgentes executados: {len(agents)}")
print(f"Cenários analisados: {len(situations)}")
print("AI-Trader finalizado sem interrupções.\n")
