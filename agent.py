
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

        print(
            f"\n{self.name} analisando a situação..."
        )

        concepts = self.find_relevant_concepts(
            situation,
            limit=6
        )

        if not concepts:

            print(
                f"{self.name}: não encontrei conceitos "
                "suficientes para analisar essa situação."
            )

            practice = {

                "agent": self.name,
                "timestamp": datetime.now().astimezone().isoformat(
                    timespec="seconds"
                ),
                "situation": situation,
                "conclusion": "Conhecimento insuficiente",
                "concepts": [],
                "analysis": {

                    "contexto": [],
                    "evidencias": [],
                    "cuidados": [],
                    "confirmacoes": []

                }

            }

            self.practice_history.append(practice)

            return practice

        print(
            f"{self.name} encontrou os conceitos:"
        )

        for concept in concepts:
            print(f"- {concept['titulo']}")

        text = self.normalize(situation)

        concept_text = " ".join(

            self.normalize(
                f"{concept['titulo']} {concept['conteudo']}"
            )

            for concept in concepts

        )

        contexto = []
        evidencias = []
        cuidados = []
        confirmacoes = []

        alta = bool(
            re.search(
                r"tendencia de alta|tendencia altista|mercado altista",
                text
            )
        )

        baixa = bool(
            re.search(
                r"tendencia de baixa|tendencia baixista|mercado baixista",
                text
            )
        )

        suporte = "suporte" in text
        resistencia = "resistencia" in text
        rejeicao = "rejeicao" in text

        volume_comprador = bool(
            re.search(
                r"volume comprador aumentou|aumento do volume comprador|pressao compradora|forca compradora",
                text
            )
        )

        volume_vendedor = bool(
            re.search(
                r"volume vendedor aumentou|aumento do volume vendedor|pressao vendedora|forca vendedora",
                text
            )
        )

        volume_generico = bool(
            re.search(
                r"aumento de volume|volume aumentou|volume crescente",
                text
            )
        )

        volume_fraco = bool(
            re.search(
                r"volume fraco|volume baixo|pouco volume|volume reduzido",
                text
            )
        )

        volume_forte = (
            volume_comprador
            or volume_vendedor
            or volume_generico
        )

        sem_confirmacao = bool(
            re.search(
                r"ainda nao rompeu|nao rompeu|sem confirmacao|nao confirmou|nao ha confirmacao",
                text
            )
        )

        rompeu_maxima = bool(
            re.search(
                r"rompeu a maxima|rompeu maxima|superou a maxima|fechou acima da maxima",
                text
            )
        )

        perdeu_minima = bool(
            re.search(
                r"perdeu a minima|perdeu minima|rompeu para baixo|fechou abaixo da minima",
                text
            )
        )

        conflito_alta = (
            alta
            and resistencia
            and rejeicao
            and volume_vendedor
        )

        conflito_baixa = (
            baixa
            and suporte
            and rejeicao
            and volume_comprador
        )

        contraditorio = (
            (alta and baixa)
            or conflito_alta
            or conflito_baixa
        )

        if alta:

            contexto.append(
                "O contexto apresentado indica tendência de alta."
            )

        if baixa:

            contexto.append(
                "O contexto apresentado indica tendência de baixa."
            )

        if suporte:

            evidencias.append(
                "Existe uma região de suporte mencionada."
            )

        if resistencia:

            evidencias.append(
                "Existe uma região de resistência mencionada."
            )

        if rejeicao:

            evidencias.append(
                "Foi identificado um candle ou sinal de rejeição."
            )

        if volume_comprador:

            evidencias.append(
                "Foi mencionada pressão ou aumento de volume comprador."
            )

        if volume_vendedor:

            evidencias.append(
                "Foi mencionada pressão ou aumento de volume vendedor."
            )

        if volume_generico and not (
            volume_comprador or volume_vendedor
        ):

            evidencias.append(
                "Foi mencionado aumento de volume, sem especificação do lado dominante."
            )

        if volume_fraco:

            cuidados.append(
                "O volume está fraco, reduzindo a força da confirmação."
            )

        if "liquidez" in text:

            cuidados.append(
                "É necessário verificar se houve captura ou reação em uma região de liquidez."
            )

        if "estrutura" in concept_text or "estrutura" in text:

            confirmacoes.append(
                "Verificar a estrutura dos topos e fundos antes de tomar uma decisão."
            )

        if "stop" in concept_text or "risco" in concept_text:

            cuidados.append(
                "Avaliar o risco e definir o ponto de invalidação antes de operar."
            )

        if contraditorio:

            conclusion = (
                "Cenário contraditório: o contexto e as evidências "
                "apresentam sinais opostos. Aguardar confirmação "
                "antes de considerar uma operação."
            )

            if conflito_alta:

                cuidados.append(
                    "A tendência é de alta, mas a resistência, a rejeição "
                    "e a pressão vendedora representam sinais contrários."
                )

            elif conflito_baixa:

                cuidados.append(
                    "A tendência é de baixa, mas o suporte, a rejeição "
                    "e a pressão compradora representam sinais contrários."
                )

            else:

                cuidados.append(
                    "Foram identificadas indicações simultâneas de alta e baixa."
                )

            confirmacoes.append(
                "Aguardar resolução do conflito e confirmação da estrutura."
            )

        elif sem_confirmacao or volume_fraco:

            conclusion = (
                "Aguardar: existe uma possibilidade, mas não há "
                "confirmação suficiente para entrar."
            )

            confirmacoes.append(
                "Aguardar rompimento válido e confirmação do volume."
            )

        elif (
            alta
            and suporte
            and rejeicao
            and rompeu_maxima
            and volume_forte
            and not volume_vendedor
        ):

            conclusion = (
                "Hipótese de compra confirmada pelo rompimento "
                "da máxima com aumento de volume."
            )

            confirmacoes.append(
                "Verificar se o fechamento confirmou o rompimento "
                "e se o stop está em um nível técnico válido."
            )

        elif (
            baixa
            and resistencia
            and rejeicao
            and perdeu_minima
            and volume_forte
            and not volume_comprador
        ):

            conclusion = (
                "Hipótese de venda confirmada pela perda "
                "da mínima com aumento de volume."
            )

            confirmacoes.append(
                "Verificar se o fechamento confirmou o rompimento "
                "e se o stop está em um nível técnico válido."
            )

        elif (
            "liquidez" in text
            and "choch" in text
        ):

            conclusion = (
                "Possível mudança de estrutura após liquidez e CHoCH, "
                "ainda dependente de confirmação."
            )

            confirmacoes.append(
                "Aguardar confirmação da mudança de estrutura."
            )

        elif (
            "order block" in concept_text
            and "fvg" in concept_text
        ):

            conclusion = (
                "Existe conhecimento sobre uma possível confluência "
                "entre Order Block e FVG. É necessário confirmar "
                "se essa confluência está presente na situação."
            )

        elif (
            "premium" in text
            or "discount" in text
        ):

            conclusion = (
                "A região do preço deve ser analisada em relação "
                "a Premium e Discount."
            )

        elif (
            "risco" in concept_text
            and (
                "1:2" in concept_text
                or "1:3" in concept_text
                or "retorno" in concept_text
            )
        ):

            conclusion = (
                "É necessário avaliar risco, retorno "
                "e proporção da operação."
            )

        else:

            conclusion = (
                "A situação exige mais contexto antes "
                "de definir uma hipótese operacional."
            )

        for title, items in (

            ("CONTEXTO", contexto),
            ("EVIDÊNCIAS", evidencias),
            ("CUIDADOS", cuidados),
            ("CONFIRMAÇÕES NECESSÁRIAS", confirmacoes)

        ):

            print(f"{self.name} - {title}:")

            for item in items or [
                "Nenhum item específico identificado."
            ]:

                print(f"- {item}")

        print(f"{self.name} - CONCLUSÃO:")
        print(f"- {conclusion}")

        practice = {

            "agent": self.name,
            "timestamp": datetime.now().astimezone().isoformat(
                timespec="seconds"
            ),
            "situation": situation,
            "concepts": concepts,
            "conclusion": conclusion,
            "analysis": {

                "contexto": contexto,
                "evidencias": evidencias,
                "cuidados": cuidados,
                "confirmacoes": confirmacoes

            }

        }

        self.practice_history.append(practice)

        return practice


if __name__ == "__main__":

    agent = Agent("Teste")

    print("\nAI-Trader - teste de execução do agent.py")
    print(f"Agente criado: {agent.name}")
    print("Classe Agent carregada corretamente.")
