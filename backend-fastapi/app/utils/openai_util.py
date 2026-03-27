import base64
import io
from typing import Union
from openai import AsyncOpenAI


class OpenAIUtil:
    def __init__(self, api_url: str, api_key: str):
        self.client = AsyncOpenAI(base_url=api_url, api_key=api_key)

    async def stt(
        self, audio_data: Union[bytes, io.BytesIO], model: str = "whisper-1"
    ) -> str:
        if isinstance(audio_data, bytes):
            audio_file = io.BytesIO(audio_data)
            audio_file.name = "audio.webm"
        else:
            audio_file = audio_data

        response = await self.client.audio.transcriptions.create(
            file=audio_file, model=model
        )
        return response.text

    async def tts(
        self, text: str, model: str = "gpt-4o-mini-tts", voice: str = "sage"
    ) -> bytes:
        response = await self.client.audio.speech.create(
            model=model, voice=voice, input=text
        )

        return response.content
