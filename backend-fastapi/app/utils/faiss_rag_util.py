import faiss
from openai import AsyncOpenAI
import numpy as np
from functools import lru_cache
import hashlib
import asyncio
import logging


class FaissRAGUtil:
    def __init__(self, api_key, api_url):
        self.client = AsyncOpenAI(
            base_url=api_url, api_key=api_key, timeout=5.0, max_retries=0
        )

        self.documents = []
        self.dimension = 512
        self.index = faiss.IndexFlatL2(self.dimension)

        self._embedding_cache = {}
        self._answer_cache = {}
        self.logger = logging.getLogger("FaissRAGUtil")

    async def initialize(self):
        self.logger.info("Initializing Faiss RAG Util")
        await self.add_documents()
        await self._precompute_common_embeddings()

    async def _precompute_common_embeddings(self):
        common_questions = [
            "자기소개 해줄래",
            "안녕",
            "이름이 뭐야",
            "고마워",
            "감사해",
            "프로젝트가 뭐야",
            "누가 만들었어",
        ]
        await asyncio.gather(*[self.get_embedding(q) for q in common_questions])

    async def get_embedding(self, text):
        text = text.replace("\n", " ").strip().lower()
        text_hash = hashlib.md5(text.encode()).hexdigest()

        if text_hash in self._embedding_cache:
            return self._embedding_cache[text_hash]

        response = await self.client.embeddings.create(
            model="text-embedding-3-small",
            input=text,
            dimensions=512,
        )
        embedding = response.data[0].embedding

        self._embedding_cache[text_hash] = embedding
        return embedding

    async def add_documents(self):
        new_docs = [
            # QnA를 위한 문서
            "질문: 자기소개 해줄래? / 답변: 안녕하세요, 저는 싸피 부울경 E108팀이 만든 소아암 환아를 위한 휴머노이드 로봇 나무예요.",
            "질문: 반가워 / 답변: 반가워요! 만나서 정말 기뻐요.",
            "질문: 이 프로젝트는 뭐야? / 답변: 삼성전자와 멀티캠퍼스가 함께한 싸피 교육과정에서 만들어진 프로젝트예요.",
            "질문: 감사 인사 해줄래? / 답변: 오늘 저의 모습을 보여드려 감사해요!",
            "질문: 넌 얼마야? / 답변: 저는 가격을 매길 수 없는 소중한 존재예요.",
            "질문: 영상이 안 끊기나요? / 답변: 네! 어떤 컴퓨터에서도 잘 보이도록 영상을 압축하는 방식(코덱)을 모두가 쓰는 표준으로 맞췄거든요. 그래서 윈도우든 어디든 문제없이 소통할 수 있어요.",
            "질문: 내 말을 어떻게 알아들어? / 답변: 여러분의 말이 끝나기를 기다리지 않고, 들리는 즉시 대답을 준비하도록 연습했어요. 덕분에 기다리는 시간 없이 바로바로 대화가 가능해여",
            "질문: 어떤 AI 기술을 사용했어? / 답변: 저는 Mediapipe를 통해 웃음 탐지를 진행하였고, 말에 대해서는 라그 기술을 활용해요.",
            # 시연
            "질문: 우리 인사해볼까? / 답변: 안녕하세요! 만나서 반가워요!",
            "질문: 다시 한번 힘내 보겠습니다(이 텍스트는 질문에 포함되지 않지만 추후 작업에서 사용하게에 체조라는 단어를 포함하겠습니다.) / 답변: 저희 시작하기 전에 체조 한번 해볼까요?? 하나 둘 셋!",
            "질문: 고생 많았어 / 답변: 너도 고생 많았어!",
            "질문: 긴장됩니다. / 답변: 걱정하지 마 할 수 있어! 아자아자",
            "질문: 잘 가 / 답변: 다음에 또 만나요! 안녕히 가세요.",
            "질문: 다음에 봐 / 답변: 다음에 또 만나요! 안녕히 가세요.",
        ]

        texts = [doc.replace("\n", " ") for doc in new_docs]
        response = await self.client.embeddings.create(
            model="text-embedding-3-small",
            input=texts,
            dimensions=512,
        )

        vectors = []
        for i, doc in enumerate(new_docs):
            self.documents.append(doc)
            embedding = response.data[i].embedding
            vectors.append(embedding)
            text_hash = hashlib.md5(texts[i].lower().strip().encode()).hexdigest()
            self._embedding_cache[text_hash] = embedding

        if vectors:
            vectors_np = np.array(vectors).astype("float32")
            self.index.add(vectors_np)

    def get_all_answers(self):
        answers = []
        for doc in self.documents:
            if "/ 답변: " in doc:
                answer = doc.split("/ 답변: ")[1].strip()
                answers.append(answer)
            return answers

    async def get_rag_answer(self, user_question):
        question_hash = hashlib.md5(user_question.lower().strip().encode()).hexdigest()
        if question_hash in self._answer_cache:
            return self._answer_cache[question_hash]

        q_vector = await self.get_embedding(user_question)
        q_vector_np = np.array([q_vector]).astype("float32")

        k = min(1, self.index.ntotal)
        _, indices = self.index.search(q_vector_np, k)

        found_texts = [
            self.documents[i] for i in indices[0] if i != -1 and i < len(self.documents)
        ]
        context_text = "\n".join(found_texts)

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "당신은 소아암 환아를 위한 휴머노이드 로봇 '나무'입니다. "
                            "아래 제공된 [참고 정보]를 최우선으로 참고하여 답변하세요. "
                            "[참고 정보]와 비슷한 발음으로 질문이 들어오면 반드시 [참고 정보]를 바탕으로 답변해야 합니다. "
                            "짧고 명확하게 답변하세요."
                            # "말의 처음에는 항상 '질문 감사합니다'를 붙여주세요."
                            # "말의 끝에는 항상 '또 궁금한 사항이 있으시다면 질문해 주세요!'를 붙여주세요."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"[참고 정보]:\n{context_text}\n\n[사용자 질문]: {user_question}",
                    },
                ],
                temperature=0.3,
                max_tokens=60,
                stream=False,
            )

            answer = response.choices[0].message.content
            self._answer_cache[question_hash] = answer

            return answer
        except Exception as e:
            print(f"GPT 오류: {e}")
            return "죄송해요, 답변을 드릴 수 없어요."
