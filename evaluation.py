from agents import agents

from pathlib import Path


# =========================================================
# CARREGAR MATERIAL DE TRADING
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
TRADING_FILE = BASE_DIR / "knowledge" / "trading.txt"

with open(TRADING_FILE, "r", encoding="utf-8") as file:
    trading_material = file.read()


# =========================================================
# AVALIAÇÃO DE COMPREENSÃO — TRADING
# Baseada diretamente no material de estudo
# =========================================================

questions = [

    # -----------------------------------------------------
    # BLOCO 1 — CANDLES
    # -----------------------------------------------------

    (
        "Candles",
        "O que representa um candle?",
        ["período de tempo"]
    ),

    (
        "Candles",
        "O que representa uma sombra superior longa?",
        ["tentou subir", "vendedores"]
    ),

    (
        "Candles",
        "O que representa uma sombra inferior longa?",
        ["tentou cair", "compradores"]
    ),

    (
        "Candles",
        "O que significa um Doji?",
        ["indecisão"]
    ),

    # -----------------------------------------------------
    # BLOCO 2 — TENDÊNCIA
    # -----------------------------------------------------

    (
        "Tendência",
        "Como identificamos uma tendência de alta?",
        ["fundos", "topos", "cada vez mais altos"]
    ),

    (
        "Tendência",
        "Como identificamos uma tendência de baixa?",
        ["fundos", "topos", "cada vez mais baixos"]
    ),

    (
        "Tendência",
        "O que é uma quebra de estrutura?",
        ["rompe", "topo", "fundo"]
    ),

    # -----------------------------------------------------
    # BLOCO 3 — SUPORTE E RESISTÊNCIA
    # -----------------------------------------------------

    (
        "Suporte e Resistência",
        "O que é uma região de suporte?",
        ["preço", "parar de cair", "compradores"]
    ),

    (
        "Suporte e Resistência",
        "O que acontece normalmente com um suporte depois de ser rompido?",
        ["resistência"]
    ),

    (
        "Suporte e Resistência",
        "O que é um falso rompimento?",
        ["rompe", "volta rápido"]
    ),

    (
        "Suporte e Resistência",
        "O que é um reteste?",
        ["volta", "testar"]
    ),

    # -----------------------------------------------------
    # BLOCO 4 — PADRÕES GRÁFICOS
    # -----------------------------------------------------

    (
        "Padrões Gráficos",
        "O que caracteriza um triângulo?",
        ["topos mais baixos", "fundos mais altos"]
    ),

    (
        "Padrões Gráficos",
        "O que caracteriza uma bandeira?",
        ["continuação", "movimento forte"]
    ),

    (
        "Padrões Gráficos",
        "O que indica um Ombro-Cabeça-Ombro?",
        ["reversão", "alta", "baixa"]
    ),

    # -----------------------------------------------------
    # BLOCO 5 — PRICE ACTION
    # -----------------------------------------------------

    (
        "Price Action",
        "O que é confluência?",
        ["vários sinais", "mesma direção"]
    ),

    (
        "Price Action",
        "Por que devemos analisar o timeframe maior?",
        ["entender o contexto"]
    ),

    (
        "Price Action",
        "O que significa rejeição em uma resistência?",
        ["venda"]
    ),

    # -----------------------------------------------------
    # BLOCO 6 — RISCO
    # -----------------------------------------------------

    (
        "Gerenciamento de Risco",
        "O que é Stop Loss?",
        ["aceita que errou", "sai da operação"]
    ),

    (
        "Gerenciamento de Risco",
        "Qual o risco/retorno mínimo aceitável indicado no material?",
        ["1:2"]
    ),

    (
        "Gerenciamento de Risco",
        "Quanto do capital é indicado arriscar por operação?",
        ["1%", "2%"]
    ),

    # -----------------------------------------------------
    # BLOCO 7 — CONTEXTO
    # -----------------------------------------------------

    (
        "Contexto de Mercado",
        "O que é liquidez?",
        ["comprar", "vender", "sem mexer no preço"]
    ),

    (
        "Contexto de Mercado",
        "Quais são as principais sessões do Forex?",
        ["Ásia", "Londres", "Nova York"]
    ),

    # -----------------------------------------------------
    # BLOCO 8 — ELLIOTT
    # -----------------------------------------------------

    (
        "Elliott",
        "Qual é o padrão básico de Elliott?",
        ["5", "3"]
    ),

    (
        "Elliott",
        "Quais ondas são impulsivas?",
        ["1", "3", "5"]
    ),

    (
        "Elliott",
        "Quais são as ondas corretivas?",
        ["A", "B", "C"]
    ),

    # -----------------------------------------------------
    # BLOCO 9 — SMC
    # -----------------------------------------------------

    (
        "SMC",
        "Quais são alguns dos principais conceitos do SMC?",
        ["Order Block", "Liquidity", "Fair Value Gap"]
    ),

    (
        "SMC",
        "O que é um Liquidity Grab?",
        ["rompe", "topo", "fundo", "stops", "volta"]
    ),

    (
        "SMC",
        "O que significa BOS?",
        ["Break of Structure", "continuação"]
    ),

    (
        "SMC",
        "O que significa CHoCH?",
        ["Change of Character", "reversão"]
    ),

    (
        "SMC",
        "O que é um Fair Value Gap?",
        ["espaço vazio", "preço", "movimento rápido"]
    ),

    # -----------------------------------------------------
    # BLOCO 10 — SILVEIRA
    # -----------------------------------------------------

    (
        "Silveira",
        "O que significa Pavio Não Rompe, Só Viola?",
        ["corpo fechar", "nível"]
    ),

    (
        "Silveira",
        "Como deve ser definido o stop?",
        ["estrutura"]
    ),

    (
        "Silveira",
        "Quais são os três requisitos indicados para um Order Block válido?",
        ["movimento forte", "quebrar estrutura", "captura de liquidez"]
    ),

    (
        "Silveira",
        "Qual é o risco máximo indicado por trade?",
        ["1%", "2%"]
    ),

    # -----------------------------------------------------
    # BLOCO 11 — OPERACIONAL SILVEIRA
    # -----------------------------------------------------

    (
        "Operacional Silveira",
        "Quais são os três pilares da operação?",
        ["contexto", "gatilho", "stop"]
    ),

    (
        "Operacional Silveira",
        "Onde a Silveira busca compra na Fibonacci?",
        ["50%", "61.8%"]
    ),

    (
        "Operacional Silveira",
        "Onde a Silveira busca venda na Fibonacci?",
        ["acima dos 50%", "premium"]
    ),

    (
        "Operacional Silveira",
        "Qual é a região de entrada indicada na retração?",
        ["50%", "61.8%"]
    ),

    # -----------------------------------------------------
    # BLOCO 12 — PEDRO
    # -----------------------------------------------------

    (
        "Pedro Peixe Grande",
        "O que Pedro observa primeiro antes de uma entrada?",
        ["liquidez"]
    ),

    (
        "Pedro Peixe Grande",
        "O que é uma pernada?",
        ["movimento forte", "impulso"]
    ),

    (
        "Pedro Peixe Grande",
        "O que é refinamento micro?",
        ["5m", "2m", "1m"]
    ),

    (
        "Pedro Peixe Grande",
        "O que compõe um POI estruturado?",
        ["Order Block", "FVG", "Fibonacci", "BOS", "CHoCH"]
    ),

    # -----------------------------------------------------
    # BLOCO 13 — FVG + BREAKER
    # -----------------------------------------------------

    (
        "FVG e Breaker",
        "O que é uma ineficiência?",
        ["movimento rápido", "GAP"]
    ),

    (
        "FVG e Breaker",
        "O que é um Breaker Block?",
        ["Order Block", "rompido"]
    ),

    # -----------------------------------------------------
    # BLOCO 14 — PEDRO COMPLETO
    # -----------------------------------------------------

    (
        "Pedro Completo",
        "Quais são as três fases do ciclo de oportunidade?",
        ["Indução", "Manipulação", "Oportunidade"]
    ),

    (
        "Pedro Completo",
        "O que significa 'Se você não identifica a liquidez, você é a liquidez'?",
        ["liquidez"]
    ),

    (
        "Pedro Completo",
        "Qual é o alvo mínimo indicado pelo Pedro?",
        ["3x1"]
    ),

    (
        "Pedro Completo",
        "Qual é a diferença entre CHoCH e POI?",
        ["CHoCH", "gatilho", "POI", "continuidade"]
    ),

    # -----------------------------------------------------
    # BLOCO 15 — ANÁLISE SILVEIRA
    # -----------------------------------------------------

    (
        "Análise Silveira",
        "O que é o ponto central da análise da Silveira?",
        ["captura de liquidez"]
    ),

    (
        "Análise Silveira",
        "O que confirma a direção na análise da Silveira?",
        ["CHoCH"]
    ),

    (
        "Análise Silveira",
        "Quais níveis de Fibonacci são utilizados na análise da Silveira?",
        ["0", "0.5", "0.62", "0.705", "0.79", "1"]
    ),

    (
        "Análise Silveira",
        "Como é o gráfico analisado pela Silveira?",
        ["gráfico limpo", "sem indicador"]
    )
]


# =========================================================
# PREPARAR MEMÓRIA DOS AGENTES
# =========================================================

def load_trading_knowledge():

    print("\n===================================")
    print("     CARREGANDO CONHECIMENTO")
    print("            TRADING")
    print("===================================\n")

    for agent in agents:

        agent.study(
            "Trading",
            trading_material
        )

        print(
            f"{agent.name}: "
            f"{len(agent.get_knowledge('Trading'))} "
            f"caracteres de conhecimento carregados"
        )


# =========================================================
# AVALIAÇÃO
# =========================================================

def evaluate_agents():

    load_trading_knowledge()

    print("\n===================================")
    print("       PRIMEIRA AVALIAÇÃO")
    print("           TRADING")
    print("===================================\n")

    results = {}

    for agent in agents:

        print("\n-----------------------------------")
        print(agent.name)
        print("-----------------------------------")

        correct = 0
        total = len(questions)
        wrong_questions = []

        for topic, question, expected_answer in questions:

            result = agent.test(
                topic,
                question,
                expected_answer
            )

            if result["result"] == "ACERTOU":

                correct += 1

            else:

                wrong_questions.append({
                    "topic": topic,
                    "question": question,
                    "expected": expected_answer,
                    "answer": result.get("answer", "")
                })

        accuracy = (correct / total) * 100

        results[agent.name] = {
            "correct": correct,
            "total": total,
            "accuracy": accuracy,
            "wrong_questions": wrong_questions
        }

        print(
            f"\nResultado final: "
            f"{correct}/{total} "
            f"({accuracy:.1f}%)"
        )

        print(
            f"Questões erradas: "
            f"{len(wrong_questions)}"
        )

        if wrong_questions:

            print("\nERROS:")

            for number, error in enumerate(
                wrong_questions,
                start=1
            ):

                print(
                    f"\n{number}. "
                    f"[{error['topic']}]"
                )

                print(
                    f"Pergunta: "
                    f"{error['question']}"
                )

                print(
                    f"Esperado: "
                    f"{', '.join(error['expected'])}"
                )

                print(
                    f"Resposta do agente: "
                    f"{error['answer']}"
                )

    return results


# =========================================================
# EXECUTAR A AVALIAÇÃO
# =========================================================

if __name__ == "__main__":
    evaluate_agents()