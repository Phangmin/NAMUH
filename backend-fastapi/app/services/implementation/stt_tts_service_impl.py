import asyncio
import base64
import json
from random import random
import re

from fastapi import File, UploadFile
from ..stt_tts_service import SttTtsService
from ...utils.openai_util import OpenAIUtil
from ...utils.faiss_rag_util import FaissRAGUtil
from ...utils.rsp_util import ExerciseGameHandler
from ...schemas.tts_enum import match_stt_to_tts_response, STT_TTS_MAPPING
from typing import Optional


class SttTtsServiceImpl(SttTtsService):
    def __init__(self, settings, logger, mqtt_client, faiss_rag_util: FaissRAGUtil):
        self.settings = settings
        self.logger = logger
        self.openai_util = OpenAIUtil(
            api_url=getattr(settings, "gms_api_url", None),
            api_key=getattr(settings, "gms_api_key", None),
        )
        self.faiss_rag_util = faiss_rag_util
        self.mqtt_client = mqtt_client
        self.exercise_handler = ExerciseGameHandler(mqtt_client, logger)

        self._tts_cache = {}

        self.mqtt_client.subscriptions["rsp_res"] = self._handle_rsp_response

    async def _pre_generate_tts_cache(self):
        self.logger.info("Pre-generating TTS cache...")
        texts_to_cache = set()

        # 1. RAG 답변 수집
        rag_answers = self.faiss_rag_util.get_all_answers()
        for answer in rag_answers:
            texts_to_cache.add(answer)

        # 2. STT_TTS_MAPPING 응답 수집
        for key in STT_TTS_MAPPING:
            tts_response, _ = STT_TTS_MAPPING[key]
            if tts_response:
                texts_to_cache.add(tts_response)

        # 3. 하드코딩된 응답 수집
        hardcoded_texts = [
            "다시 한 번 말해줄래?",
            "죄송해요, 잘 이해하지 못했어요.",
            "우리 함께 체조를 해봐요!",
            "제가 먼저 가위, 바위, 보 중 하나를 낼게요.",
            "저를 이겨보세요!",
            "그럼 시작합니다!",
            "가위, 바위, 보!",
            "다시 한 번 해볼까요?",
            "체조가 끝났어요! 참 잘했어요!",
            "충!!!성!",
            "걱정하지마 아자!    아자!     아자!",
            "바이바이",
            "충!!!!성!",
        ]
        for text in hardcoded_texts:
            texts_to_cache.add(text)

        tasks = [self._cache_tts_audio(text) for text in texts_to_cache]
        await asyncio.gather(*tasks)
        self.logger.info(
            f"TTS cache pre-generation complete. {len(self._tts_cache)} items cached."
        )

    async def _cache_tts_audio(self, text: str):
        if text not in self._tts_cache:
            try:
                audio_data = await self.openai_util.tts(text)
                self._tts_cache[text] = audio_data
                self.logger.debug(f"Cached TTS for: {text[:30]}")
            except Exception as e:
                self.logger.error(f"Failed to pre-generate TTS for '{text}': {e}")

    async def _handle_rsp_response(self, topic: str, payload: str):
        self.logger.info(f"Received RSP response on {topic}: {payload}")
        self.handle_worker_response(payload)

    async def _process_text(self, text: str) -> None:
        if "체조" in text:
            self.logger.info("Detected command to start exercise")
            await self.exercise_handler.start_excercise_game(self.text_to_speech)
            return

        tts_response, command = match_stt_to_tts_response(text)

        if tts_response:
            self.logger.info(
                f"Matched text to TTS response: {tts_response} for command: {command}"
            )
            await self.text_to_speech(tts_response)

            if command:
                await self._publish_command(command)
        else:
            self.logger.info("No matching TTS response found for input text")
            await self.text_to_speech(text)

    async def _publish_command(self, command: str) -> None:
        try:
            command_payload = json.dumps(
                {
                    "type": "command",
                    "command": command,
                    "who": "backend",
                    "robot_id": "all",
                }
            )
            await self.mqtt_client.publish(
                payload=command_payload, topic="buriburi/robot/all/command"
            )
            self.logger.info(f"Published command {command} to MQTT")
        except Exception as e:
            self.logger.error(f"Failed to publish command {command} to MQTT: {e}")
        finally:
            await asyncio.sleep(1)
            await self.mqtt_client.publish(
                payload=json.dumps(
                    {
                        "type": "command",
                        "command": "init_pose",
                        "who": "backend",
                        "robot_id": "all",
                    }
                ),
                topic="buriburi/robot/all/command",
            )

    async def text_to_text(self, text: str) -> str:
        self.logger.info("Text-to-Text requested")

        if "체조" in text:
            self.logger.info("Detected command to start exercise")
            await self.exercise_handler.start_excercise_game(self.text_to_speech)
            return text
        tts_response, command = match_stt_to_tts_response(text)

        if tts_response:
            self.logger.info(
                f"Matched text to TTS response: {tts_response} for command: {command}"
            )
            await self.text_to_speech(tts_response)

            if command:
                command_payload = json.dumps(
                    {
                        "type": "command",
                        "command": command,
                        "who": "backend",
                        "robot_id": "all",
                    }
                )
                await self.mqtt_client.publish(
                    payload=command_payload, topic="buriburi/robot/all/command"
                )
                self.logger.info(f"Published command {command} to MQTT")
        else:
            self.logger.info("No matching TTS response found for input text")
            await self.text_to_speech(text)

        return text

    def check_kor(self, text: str) -> bool:
        p = re.compile("[가-힣]")
        r = p.search(text)
        return bool(r)

    async def speech_to_text(
        self, audio_data: bytes, filename: str = "audio.webm"
    ) -> str:
        self.logger.info("Speech-to-Text requested")
        result = await self.openai_util.stt(audio_data)

        if not self.check_kor(result):
            self.logger.info("STT result does not contain Korean characters")
            await self.text_to_speech("다시 한 번 말해줄래?")
            return result

        exercise_keywords = ("체조", "세수", "제조", "세조")

        if any(keyword in result for keyword in exercise_keywords):
            self.logger.info("Detected command to start exercise")
            await self.exercise_handler.start_excercise_game(self.text_to_speech)
            return result

        tts_response, command = match_stt_to_tts_response(result)
        if tts_response:
            self.logger.info(
                f"Matched STT result to TTS response: {tts_response} for command: {command}"
            )
            await self.text_to_speech(tts_response)

            if command:
                command_payload = json.dumps(
                    {
                        "type": "command",
                        "command": command,
                        "who": "backend",
                        "robot_id": "all",
                    }
                )
                await self.mqtt_client.publish(
                    payload=command_payload, topic="buriburi/robot/all/command"
                )
                self.logger.info(f"Published command {command} to MQTT")
        else:
            self.logger.info("No matching TTS response found for STT result")
            await self.text_to_speech(result)

        return result

    async def text_to_speech(self, text: str) -> bytes:
        self.logger.info("Text-to-Speech requested")
        try:
            if text in self._tts_cache:
                self.logger.info("Using cached TTS audio data")
                audio_data = self._tts_cache[text]
            else:
                audio_data = await self.openai_util.tts(text)
                self._tts_cache[text] = audio_data

            payload = json.dumps(
                {
                    "audio_base64": base64.b64encode(audio_data).decode("utf-8"),
                    "mime_type": "audio/mpeg",
                }
            )
            self.logger.info("Publishing TTS audio to MQTT")

            await self.mqtt_client.publish(
                payload=payload, topic="buriburi/robot/all/tts"
            )
            return audio_data
        except Exception as e:
            self.logger.error(f"Text-to-Speech failed: {e}")
            raise

    def handle_worker_response(self, payload):
        self.exercise_handler.handle_worker_response(payload)

    async def process_stt_only(self, file: UploadFile) -> str:
        self.logger.info("Speech-to-Text requested")
        audio_data = await file.read()
        result = await self.openai_util.stt(audio_data)
        self.logger.info(f"STT result: {result}")
        return result

    async def process_rag_and_tts_background(self, stt_text: str):
        self.logger.info(f"Starting Background Task for: {stt_text}")

        answer = await self.faiss_rag_util.get_rag_answer(stt_text)

        if self.check_kor(answer) is False:
            self.logger.info("RAG answer does not rscontain Korean characters")
            await self.text_to_speech("죄송해요, 잘 이해하지 못했어요.")
            return

        if "체조" in answer:
            self.logger.info("Detected command to start exercise in RAG task")
            await self.exercise_handler.start_excercise_game(self.text_to_speech)
            return

        self.logger.info(f"RAG answer: {answer}")

        if answer in self._tts_cache:
            self.logger.info("Using cached TTS audio data")
            audio_data = self._tts_cache[answer]
        else:
            self.logger.warning(
                f"TTS audio not in cache for: {answer}. Generating on-the-fly."
            )
            audio_data = await self.openai_util.tts(answer)
            self._tts_cache[answer] = audio_data

        # audio_data = await self.openai_util.tts(answer)

        payload = {
            "audio_base64": base64.b64encode(audio_data).decode("utf-8"),
            "mime_type": "audio/mpeg",
            "trigger": "123" if "그럼 이거 무슨 소리일까?" in answer else None,
        }
        await self.mqtt_client.publish(
            payload=json.dumps(payload), topic="buriburi/robot/all/tts"
        )
        self.logger.info("Background Task Completed: MQTT Published")

    async def _process_command(self, stt_text: str) -> None:
        _, command = match_stt_to_tts_response(stt_text)

        if command:
            await self._publish_command(command)
