
import asyncio
import os

from google import genai
from google.genai import types


async def main():
    model = os.environ["SWASTHYA_MODEL"]

    client = genai.Client(
        http_options=types.HttpOptions(api_version="v1beta1")
    )

    print(f"Connecting to Gemini Live: {model}")

    async with client.aio.live.connect(
        model=model,
        config=types.LiveConnectConfig(
            response_modalities=[types.Modality.AUDIO],
            output_audio_transcription=types.AudioTranscriptionConfig(),
        ),
    ) as session:

        print("Live session established!")

        await session.send_client_content(
            turns=types.Content(
                role="user",
                parts=[
                    types.Part(
                        text="Say hello. This is a connection test for Swasthya Vani."
                    )
                ],
            )
        )

        async for message in session.receive():
            server_content = message.server_content

            if (
                server_content
                and server_content.output_transcription
                and server_content.output_transcription.text
            ):
                print("Gemini:", server_content.output_transcription.text)

            if server_content and server_content.turn_complete:
                break

    print("Live API test completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())
