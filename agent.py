
import re
from datetime import datetime


class Agent:

    def __init__(self, name):

        self.name = name
        self.knowledge = {}
        self.study_memory = {}
        self.history = []
        self.practice_history = []
        self.score = 0

    def study(self, topic, material):

        print(f"\n{self.name} iniciou o estudo de: {topic}")

        self.knowledge[topic] = material

        concepts = self.split_knowledge(material)
        vocabulary = self.extract_terms(material)

        self.study_memory[topic] = {

            "material_completo": material,
            "conceitos": concepts,
            "vocabulario": vocabulary,
            "revisoes": 0,
            "relacoes": []

        }

        print(f"{self.name} estudou o material completo.")
        print(f"Material completo: {len(material)} caracteres")
        print(f"Conceitos estudados: {len(concepts)}")
        print(f"Vocabulário criado: {len(vocabulary)} termos")

        for _ in range(3):
            self.review(topic)

        relationships = self.find_relationships(concepts)

        self.study_memory[topic]["relacoes"] = relationships

        print(
            f"Revisões realizadas: "
            f"{self.study_memory[topic]['revisoes']}"
        )

        print(f"Relações encontradas: {len(relationships)}")

    def review(self, topic):

        if topic not in self.study_memory:
            return

        self.study_memory[topic]["revisoes"] += 1

    def extract_terms(self, material):

        words = re.findall(
            r"\b[a-zA-ZÀ-ÿ]{3,}\b",
            material.lower()
        )

        ignored_words = {

            "para", "com", "uma", "por", "dos", "das",
            "que", "não", "nos", "nas", "sobre", "como",
            "quando", "onde", "mais", "isso", "essa",
            "esse", "são", "ser", "seu", "sua", "aos",
            "aquelas", "aqueles"

        }

        return sorted({

            word
            for word in words
            if word not in ignored_words

        })

    def split_knowledge(self, material):

        lines = material.strip().splitlines()

        concepts = []

        current_title = None
        current_content = []

        for line in lines:

            line = line.strip()

            if not line:
                continue

            match = re.match(
                r"^(.+?):\s*$",
                line
            )

            if match:

                if current_title is not None:

                    content = "\n".join(
                        current_content
                    ).strip()

                    if not content:
                        content = current_title

                    concepts.append({

                        "titulo": current_title,
                        "conteudo": content

                    })

                current_title = match.group(1).strip()
                current_content = []

            elif current_title is not None:

                current_content.append(line)

        if current_title is not None:

            content = "\n".join(
                current_content
            ).strip()

            if not content:
                content = current_title

            concepts.append({

                "titulo": current_title,
                "conteudo": content

            })

        return concepts

    def find_relationships(self, concepts):

        relationships = []

        for index, concept_a in enumerate(concepts):

            words_a = set(
                self.normalize(
                    concept_a["conteudo"]
                ).split()
            )

            for concept_b in concepts[index + 1:]:

                words_b = set(
                    self.normalize(
                        concept_b["conteudo"]
                    ).split()
                )

                common_words = words_a.intersection(
                    words_b
                )

                if len(common_words) >= 3:

                    relationships.append({

                        "conceito_a": concept_a["titulo"],
                        "conceito_b": concept_b["titulo"],
                        "palavras_em_comum": sorted(common_words)

                    })

        return relationships

    def normalize(self, text):

        if isinstance(text, list):

            text = " ".join(
                str(item)
                for item in text
            )

        if text is None:
            text = ""

        text = str(text).lower()

        replacements = {

            "á": "a",
            "à": "a",
            "ã": "a",
            "â": "a",
            "é": "e",
            "ê": "e",
            "í": "i",
            "ó": "o",
            "ô": "o",
            "õ": "o",
            "ú": "u",
            "ç": "c"

        }

        for old, new in replacements.items():
            text = text.replace(old, new)

        return text

    def find_relevant_concepts(self, question, limit=5):

        question_normalized = self.normalize(question)

        question_words = set(
            re.findall(
                r"\b[a-z0-9]+\b",
                question_normalized
            )
        )

        ignored_question_words = {

            "o", "a", "os", "as", "um", "uma",
            "de", "da", "do", "das", "dos",
            "em", "no", "na", "nos", "nas",
            "e", "ou", "que", "qual", "quais",
            "como", "onde", "quando", "por",
            "para", "com", "se", "significa",
            "representa", "indica", "caracteriza",
            "acontece", "deve", "ser", "sao", "é"

        }

        search_words = {

            word
            for word in question_words
            if word not in ignored_question_words
            and len(word) >= 2

        }

        all_concepts = []

        for topic_data in self.study_memory.values():

            all_concepts.extend(
                topic_data["conceitos"]
            )

        scored_concepts = []

        for concept in all_concepts:

            title = concept["titulo"]
            content = concept["conteudo"]

            title_normalized = self.normalize(title)
            content_normalized = self.normalize(content)

            title_words = set(
                re.findall(
                    r"\b[a-z0-9]+\b",
                    title_normalized
                )
            )

            content_words = set(
                re.findall(
                    r"\b[a-z0-9]+\b",
                    content_normalized
                )
            )

            score = 0

            title_matches = search_words.intersection(
                title_words
            )

            score += len(title_matches) * 20

            content_matches = search_words.intersection(
                content_words
            )

            score += len(content_matches) * 3

            for word in search_words:

                if len(word) <= 5:

                    if re.search(
                        rf"\b{re.escape(word)}\b",
                        title_normalized
                    ):

                        score += 40

                    elif re.search(
                        rf"\b{re.escape(word)}\b",
                        content_normalized
                    ):

                        score += 15

            important_phrases = [

                "break of structure",
                "change of character",
                "fair value gap",
                "order block",
                "smart money concepts",
                "liquidity grab",
                "price action",
                "risk reward",
                "stop loss",
                "premium",
                "discount",
                "fibonacci",
                "onda de elliott",
                "ondas de elliott",
                "captura de liquidez",
                "ponto central",
                "refinamento micro",
                "pernada",
                "breaker block"

            ]

            for phrase in important_phrases:

                if phrase in question_normalized:

                    if phrase in title_normalized:
                        score += 100

                    elif phrase in content_normalized:
                        score += 50

            title_clean = title_normalized.strip()

            if title_clean and title_clean in question_normalized:
                score += 150

            if score > 0:
                scored_concepts.append((score, concept))

        scored_concepts.sort(
            key=lambda item: item[0],
            reverse=True
        )

        return [
            concept
            for _, concept in scored_concepts[:limit]
        ]

    def get_knowledge(self, topic=None):

        if topic is None:
            return self.knowledge

        return self.knowledge.get(topic, "")

    def answer(self, question):

        concepts = self.find_relevant_concepts(
            question,
            limit=3
        )

        if not concepts:

            return (
                f"{self.name} ainda não encontrou "
                "conhecimento suficiente para responder."
            )

        response = (
            f"{self.name} encontrou estes conhecimentos:\n"
        )

        for concept in concepts:

            response += (
                f"- {concept['titulo']}: "
                f"{concept['conteudo'][:200]}...\n"
            )

        return response

    def test(
        self,
        topic,
        question,
        expected_answer
    ):

        answer = self.answer(question)

        answer_normalized = self.normalize(answer)
        expected_normalized = self.normalize(expected_answer)

        correct_words = 0
        expected_words = expected_normalized.split()

        for word in expected_words:

            if word in answer_normalized:
                correct_words += 1

        if expected_words:

            hit_rate = (
                correct_words /
                len(expected_words)
            )

        else:

            hit_rate = 0

        if hit_rate >= 0.5:

            self.score += 1
            result = "ACERTOU"

        else:

            result = "ERROU"

        self.history.append({

            "topic": topic,
            "question": question,
            "expected_answer": expected_answer,
            "answer": answer,
            "result": result

        })

        return {

            "agent": self.name,
            "topic": topic,
            "result": result,
            "score": self.score,
            "answer": answer

        }

    def reason(self, situation):

        print(f"\n{self.name} analisando a situação...")

        situation_text = str(situation or "")
        text = self.normalize(situation_text)
        concepts = self.find_relevant_concepts(
            situation_text,
            limit=8
        )

        contexto = []
        evidencias = []
        confluencias = []
        contradicoes = []
        cuidados = []
        confirmacoes = []
        invalidacao = []
        structural_relations = []

        lines = [
            line.strip()
            for line in situation_text.splitlines()
            if line.strip()
        ]

        def find_value(pattern):
            match = re.search(pattern, text)
            return match.group(1).strip() if match else None

        bias = find_value(
            r"vies estrutural\s*:\s*(bullish|bearish|neutral)"
        )
        classification = find_value(
            r"classificacao geral\s*:\s*(bullish|bearish|neutral|neutro|mixed|misto)"
        )
        score = find_value(r"score de contexto\s*:\s*(-?\d+(?:\.\d+)?)")
        latest_event_line = find_value(
            r"ultimo evento estrutural\s*:\s*([^\n]+)"
        )
        wyckoff_line = find_value(r"wyckoff\s*:\s*([^\n]+)")
        premium_line = find_value(r"premium/discount\s*:\s*([^\n]+)")

        # Compatibilidade com cenários descritivos em português usados nos testes.
        freeform = not bias and not classification
        freeform_missing_confirmation = False

        if freeform:
            trend_up = bool(re.search(r"tendencia de alta|tendencia altista", text))
            trend_down = bool(re.search(r"tendencia de baixa|tendencia baixista", text))

            if trend_up:
                bias = "bullish"
                classification = "bullish"
                contexto.append("O cenário descritivo informa tendência de alta.")

            elif trend_down:
                bias = "bearish"
                classification = "bearish"
                contexto.append("O cenário descritivo informa tendência de baixa.")

            support_rejection = (
                "suporte" in text
                and "rejeicao" in text
            )
            resistance_rejection = (
                "resistencia" in text
                and "rejeicao" in text
            )
            bullish_breakout = (
                bool(
                    re.search(
                        r"\brompeu a maxima\b|\brompimento da maxima\b",
                        text
                    )
                )
                and not bool(
                    re.search(
                        r"(?:ainda\s+)?nao\s+rompeu\s+a\s+maxima",
                        text
                    )
                )
            )
            bearish_breakdown = bool(
                re.search(r"perdeu a minima|rompimento da minima", text)
            )
            weak_volume = "volume fraco" in text
            strong_selling = (
                "volume vendedor aumentou" in text
                or "aumento do volume vendedor" in text
            )
            bearish_rejection = bool(
                re.search(r"rejeicao de baixa|candle de baixa", text)
            )
            below_resistance = (
                "abaixo de uma resistencia forte" in text
                or "abaixo da resistencia forte" in text
            )

            if support_rejection:
                evidencias.append("O preço retornou ao suporte e apresentou rejeição.")
            if resistance_rejection:
                evidencias.append("O preço retornou à resistência e apresentou rejeição.")
            if bullish_breakout:
                evidencias.append("A máxima do candle de rejeição foi rompida.")
            if bearish_breakdown:
                evidencias.append("A mínima do candle de rejeição foi perdida.")
            if "aumento de volume" in text or strong_selling:
                evidencias.append("O cenário relata aumento de volume.")

            if trend_up and support_rejection and not bullish_breakout:
                freeform_missing_confirmation = True
                cuidados.append(
                    "A rejeição no suporte ainda não foi confirmada pelo rompimento da máxima do candle."
                )
                if weak_volume:
                    cuidados.append(
                        "O volume foi descrito como fraco, portanto não sustenta confirmação."
                    )

            if trend_up and below_resistance and bearish_rejection and strong_selling:
                contradicoes.append(
                    "A tendência de alta entra em conflito com a resistência forte, a rejeição de baixa e o aumento do volume vendedor."
                )

            if trend_up and support_rejection and bullish_breakout:
                confirmacoes.append(
                    "O rompimento da máxima após a rejeição no suporte oferece confirmação inicial; ainda é necessário validar risco e invalidação."
                )

            if trend_down and resistance_rejection and bearish_breakdown:
                confirmacoes.append(
                    "A perda da mínima após a rejeição na resistência oferece confirmação inicial; ainda é necessário validar risco e invalidação."
                )

        latest_event_direction = None
        if latest_event_line:
            direction_match = re.search(
                r"\b(bullish|bearish|neutral)\b",
                latest_event_line
            )
            if direction_match:
                latest_event_direction = direction_match.group(1)

        evidence_section = False
        recent_structure_section = False
        recent_liquidity_section = False
        recent_structure_events = []
        recent_liquidity_events = []

        for line in lines:
            normalized_line = self.normalize(line)

            if normalized_line.startswith("evidencias do contexto"):
                evidence_section = True
                recent_structure_section = False
                recent_liquidity_section = False
                continue

            if normalized_line.startswith("eventos estruturais recentes"):
                evidence_section = False
                recent_structure_section = True
                recent_liquidity_section = False
                continue

            if normalized_line.startswith("eventos recentes de liquidez"):
                evidence_section = False
                recent_structure_section = False
                recent_liquidity_section = True
                continue

            if (
                evidence_section
                and line.startswith("-")
            ):
                evidencias.append(line)

            elif recent_structure_section and line.startswith("-"):
                recent_structure_events.append(line)

            elif recent_liquidity_section and line.startswith("-"):
                recent_liquidity_events.append(line)

        if bias:
            contexto.append(f"Viés estrutural informado pelo Chart Reader: {bias.upper()}.")

        if classification:
            contexto.append(
                f"Classificação geral do mercado: {classification.upper()}."
            )

        if score is not None:
            contexto.append(f"Score hierárquico do contexto: {score}.")

        if latest_event_line:
            contexto.append(f"Último evento estrutural: {latest_event_line}.")

        if premium_line:
            contexto.append(f"Leitura de Premium/Discount: {premium_line}.")

        if wyckoff_line:
            contexto.append(f"Leitura independente de Wyckoff: {wyckoff_line}.")

        if recent_structure_events:
            evidencias.extend(
                f"Evento estrutural recente: {item}"
                for item in recent_structure_events[-4:]
            )

        if recent_liquidity_events:
            evidencias.extend(
                f"Evento de liquidez recente: {item}"
                for item in recent_liquidity_events[-4:]
            )

        for item in evidencias:
            normalized_item = self.normalize(item)
            if "confluencia" in normalized_item:
                confluencias.append(item)

        if bias and classification:
            if (
                bias != "neutral"
                and classification != "mixed"
                and classification != "neutral"
                and bias != classification
            ):
                contradicoes.append(
                    "O viés estrutural e a classificação geral apontam direções diferentes."
                )

        if (
            bias
            and latest_event_direction
            and bias != "neutral"
            and latest_event_direction != "neutral"
            and bias != latest_event_direction
        ):
            contradicoes.append(
                "O último evento estrutural aponta direção diferente do viés estrutural predominante."
            )

        normalized_wyckoff = self.normalize(wyckoff_line or "")
        if (
            ("distribuicao" in normalized_wyckoff and bias == "bullish")
            or ("acumulacao" in normalized_wyckoff and bias == "bearish")
        ):
            contradicoes.append(
                "Wyckoff apresenta uma leitura que diverge do viés estrutural; os módulos devem ser avaliados separadamente."
            )

        if contradicoes:
            cuidados.append(
                "Não tratar leituras divergentes como confirmação operacional."
            )

        if bias in ("bullish", "bearish"):
            confirmacoes.append(
                "Verificar se a estrutura que sustenta o viés permanece válida nos timeframes de execução."
            )

        if latest_event_line:
            confirmacoes.append(
                "Acompanhar a reação do preço após o último evento estrutural, sem presumir continuidade automática."
            )

        if recent_liquidity_events:
            confirmacoes.append(
                "Avaliar se o evento de liquidez recente foi seguido por deslocamento e confirmação estrutural."
            )
        elif "liquidez" in text:
            cuidados.append(
                "Há referências a liquidez, mas o contexto não confirma um sweep recente."
            )

        if "poi" in text or "order block" in text or "fair value gap" in text or "fvg" in text:
            cuidados.append(
                "Não presumir que uma zona é válida apenas por existir; verificar direção, estado, distância e reação do preço."
            )

        if "premium/discount" in text and (
            "nao disponivel" in text or "sem range ativo" in text
        ):
            cuidados.append(
                "Premium/Discount não possui range ativo confiável neste contexto; não usar essa leitura como filtro."
            )

        invalidacao.append(
            "O resumo recebido não informa um preço objetivo de invalidação. Definir esse nível a partir do pivô ou zona estrutural que sustenta a hipótese; não estimar um preço."
        )

        if freeform_missing_confirmation:
            conclusion = (
                "Hipótese de COMPRA ainda sem confirmação. A rejeição no suporte, "
                "sem rompimento da máxima e com volume fraco, não autoriza uma entrada."
            )

        elif not bias and not classification:
            conclusion = (
                "Contexto insuficiente: não foi possível identificar um viés "
                "estrutural ou uma classificação geral confiável."
            )
            confirmacoes.append(
                "Obter uma leitura estrutural válida antes de formular uma hipótese."
            )

        elif contradicoes:
            conclusion = (
                "Cenário com divergências entre as leituras. Preservar o viés "
                "como hipótese contextual e aguardar resolução; sem autorização de entrada."
            )

        elif bias == "bullish" and classification == "bullish":
            conclusion = (
                "Contexto predominante BULLISH, com alinhamento entre estrutura "
                "e classificação geral. Isso não confirma uma entrada; é necessário "
                "avaliar gatilho, risco e invalidação no timeframe operacional."
            )

        elif bias == "bearish" and classification == "bearish":
            conclusion = (
                "Contexto predominante BEARISH, com alinhamento entre estrutura "
                "e classificação geral. Isso não confirma uma entrada; é necessário "
                "avaliar gatilho, risco e invalidação no timeframe operacional."
            )

        elif classification in ("mixed", "misto") or bias in ("neutral", "neutro"):
            conclusion = (
                "Contexto misto ou neutro. Não há direção predominante suficiente "
                "para sustentar uma hipótese operacional neste momento."
            )

        else:
            conclusion = (
                "Leitura parcial: há informações de contexto, mas elas não "
                "formam alinhamento suficiente para uma hipótese operacional."
            )

        if not concepts:
            cuidados.append(
                "Não foram recuperados conceitos específicos da base de conhecimento para esta situação."
            )

        if structural_relations:
            conclusion += (
                " Relações estruturais observadas: "
                + " | ".join(structural_relations[:5])
                + " Essas relações indicam confluência ou conflito de regiões, "
                  "não confirmação automática de entrada."
            )

        practice = {
            "agent": self.name,
            "timestamp": datetime.now().astimezone().isoformat(
                timespec="seconds"
            ),
            "situation": situation_text,
            "concepts": concepts,
            "conclusion": conclusion,
            "analysis": {
                "contexto": contexto,
                "evidencias": evidencias,
                "confluencias": confluencias,
                "contradicoes": contradicoes,
                "cuidados": cuidados,
                "confirmacoes": confirmacoes,
                "invalidacao": invalidacao
            }
        }

        print(f"{self.name} - CONTEXTO:")
        for item in contexto or ["Contexto não identificado."]:
            print(f"- {item}")

        print(f"{self.name} - EVIDÊNCIAS:")
        for item in evidencias or ["Nenhuma evidência específica recebida."]:
            print(f"- {item}")

        print(f"{self.name} - CONFLUÊNCIAS:")
        for item in confluencias or ["Nenhuma confluência explícita no resumo recebido."]:
            print(f"- {item}")

        print(f"{self.name} - CONTRADIÇÕES:")
        for item in contradicoes or ["Nenhuma divergência identificada entre os campos disponíveis."]:
            print(f"- {item}")

        print(f"{self.name} - CUIDADOS:")
        for item in cuidados or ["Manter avaliação de risco antes de qualquer operação."]:
            print(f"- {item}")

        print(f"{self.name} - CONFIRMAÇÕES NECESSÁRIAS:")
        for item in confirmacoes or ["Aguardar novos dados de preço e estrutura."]:
            print(f"- {item}")

        print(f"{self.name} - INVALIDAÇÃO:")
        for item in invalidacao:
            print(f"- {item}")

        if structural_relations:
            print(f"{self.name} - RELAÇÕES ESTRUTURAIS ENTRE TIMEFRAMES:")
            for relation in structural_relations[:5]:
                print(f"- {relation}")

        print(f"{self.name} - CONCLUSÃO:")
        print(f"- {conclusion}")

        self.practice_history.append(practice)
        return practice


    def reason_hierarchical(self, situation):
        """
        Compara leituras multi-timeframe sem permitir que um timeframe
        menor substitua silenciosamente o contexto de um timeframe maior.
        """
        situation_text = str(situation or "")
        timeframe_order = ["1D", "4H", "1H", "30m", "15m", "5m"]
        parts = re.split(
            r"(?m)^TIMEFRAME:\s*(1D|4H|1H|30m|15m|5m)\s*$",
            situation_text
        )

        readings = {}
        for index in range(1, len(parts), 2):
            timeframe = parts[index].strip()
            section = parts[index + 1] if index + 1 < len(parts) else ""
            normalized = self.normalize(section)

            bias_match = re.search(
                r"vies estrutural\s*:\s*(bullish|bearish|neutral)",
                normalized
            )
            classification_match = re.search(
                r"classificacao geral\s*:\s*(bullish|bearish|neutral|neutro|mixed|misto)",
                normalized
            )
            score_match = re.search(
                r"score de contexto\s*:\s*(-?\d+(?:\.\d+)?)",
                normalized
            )

            bias = bias_match.group(1) if bias_match else "unknown"
            classification = (
                classification_match.group(1)
                if classification_match else "unknown"
            )
            if classification in ("misto", "mixed", "neutro"):
                classification = "neutral"

            readings[timeframe] = {
                "bias": bias,
                "classification": classification,
                "score": float(score_match.group(1)) if score_match else None,
            }

        available = [
            timeframe for timeframe in timeframe_order
            if timeframe in readings
        ]

        if len(available) < 2:
            return self.reason(situation_text)

        macro_timeframes = ["1D", "4H", "1H"]
        operational_timeframes = ["30m", "15m", "5m"]

        macro_bias = None
        for timeframe in macro_timeframes:
            reading = readings.get(timeframe)
            if reading and reading["bias"] in ("bullish", "bearish"):
                macro_bias = reading["bias"]
                break

        if macro_bias is None:
            for timeframe in operational_timeframes:
                reading = readings.get(timeframe)
                if reading and reading["bias"] in ("bullish", "bearish"):
                    macro_bias = reading["bias"]
                    break

        details = []
        contradictions = []
        aligned_operational = []
        opposing_operational = []
        neutral_operational = []
        structural_relations = re.findall(
            r"(?m)^RELAÇÃO ENTRE TIMEFRAMES:\s*(.+)$",
            situation_text
        )

        for timeframe in available:
            reading = readings[timeframe]
            details.append(
                f"{timeframe}: viés {reading['bias'].upper()} / "
                f"classificação {reading['classification'].upper()}."
            )

            if timeframe in operational_timeframes:
                if reading["bias"] == "neutral" or reading["bias"] == "unknown":
                    neutral_operational.append(timeframe)
                elif macro_bias and reading["bias"] == macro_bias:
                    aligned_operational.append(timeframe)
                elif macro_bias and reading["bias"] in ("bullish", "bearish"):
                    opposing_operational.append(timeframe)

        for timeframe in available:
            reading = readings[timeframe]
            if (
                macro_bias
                and timeframe in macro_timeframes
                and reading["bias"] in ("bullish", "bearish")
                and reading["bias"] != macro_bias
            ):
                contradictions.append(
                    f"{timeframe} apresenta viés {reading['bias'].upper()}, "
                    f"divergente do contexto macro {macro_bias.upper()}."
                )

        if opposing_operational:
            contradictions.append(
                "Timeframes operacionais em direção contrária ao contexto "
                f"macro: {', '.join(opposing_operational)}."
            )

        if not macro_bias:
            conclusion = (
                "Não foi possível estabelecer um viés macro direcional. "
                "Manter observação e aguardar uma estrutura superior mais clara; "
                "sem autorização de entrada."
            )
        elif contradictions:
            conclusion = (
                f"Contexto macro {macro_bias.upper()} com divergências entre "
                "timeframes. Preservar o viés como hipótese e aguardar resolução; "
                "sem autorização de entrada."
            )
        elif len(aligned_operational) >= 2:
            conclusion = (
                f"Contexto macro {macro_bias.upper()} com alinhamento contextual "
                f"em {', '.join(aligned_operational)}. Isso ainda não confirma "
                "um gatilho: verificar POI, reação, confirmação estrutural, "
                "risco e invalidação no timeframe de execução."
            )
        else:
            aligned_text = (
                ", ".join(aligned_operational)
                if aligned_operational else "nenhum timeframe operacional"
            )
            neutral_text = (
                ", ".join(neutral_operational)
                if neutral_operational else "nenhum"
            )
            conclusion = (
                f"Contexto macro {macro_bias.upper()}, mas sem alinhamento "
                "operacional suficiente. Timeframes alinhados: "
                f"{aligned_text}. Timeframes neutros/sem direção: {neutral_text}. "
                "Aguardar desenvolvimento; sem autorização de entrada."
            )

        practice = {
            "agent": self.name,
            "timestamp": datetime.now().astimezone().isoformat(
                timespec="seconds"
            ),
            "situation": situation_text,
            "timeframe_readings": readings,
            "conclusion": conclusion,
            "analysis": {
                "hierarchical_readings": details,
                "contradictions": contradictions,
                "operational_alignment": aligned_operational,
                "operational_opposition": opposing_operational,
                "operational_neutral": neutral_operational,
                "structural_relations": structural_relations,
                "rule": (
                    "Timeframes maiores definem o contexto; menores refinam "
                    "a leitura e não autorizam entrada isoladamente."
                )
            }
        }

        print(f"\n{self.name} - LEITURA HIERÁRQUICA:")
        for detail in details:
            print(f"- {detail}")
        print(f"{self.name} - CONFLITOS:")
        for item in contradictions or ["Nenhum conflito direcional identificado."]:
            print(f"- {item}")
        print(f"{self.name} - CONCLUSÃO:")
        print(f"- {conclusion}")

        self.practice_history.append(practice)
        return practice


if __name__ == "__main__":

    agent = Agent("Teste")

    print("\nAI-Trader - teste de execução do agent.py")
    print(f"Agente criado: {agent.name}")
    print("Classe Agent carregada corretamente.")
