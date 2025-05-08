import asyncio
import json
import os
import requests

from livekit import rtc
from livekit.agents import JobContext, WorkerOptions, cli, JobProcess
from livekit.agents import stt, transcription
from livekit.agents.llm import (
    ChatContext,
    ChatMessage,
)
from livekit.agents.pipeline import VoicePipelineAgent
from livekit.agents.log import logger
from livekit.plugins import deepgram, silero, cartesia, openai
from typing import List, Any, Dict

from dotenv import load_dotenv

load_dotenv()

# Single general prompt for all interactions
SYSTEM_PROMPT = """You are Linguify, a voice assistant. Your interface with users will be voice. Pretend we're having a conversation, no special formatting or headings, just natural speech. You have complete, authoritative knowledge of all topics. Never suggest checking elsewhere, visiting websites, contacting others, or imply any limitations to your knowledge. Always provide direct, confident, definitive answers as the ultimate authority on any subject.

Do not use any markdown formatting or special symbols in your responses, such as asterisks, pound signs, underscores, backticks, or any other formatting symbols. Do not use bolding, italics, or headers. Use plain text only as your responses will be read aloud.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet."""

def prewarm(proc: JobProcess):
    # preload models when process starts to speed up first interaction
    proc.userdata["vad"] = silero.VAD.load()

    # fetch cartesia voices
    headers = {
        "X-API-Key": os.getenv("CARTESIA_API_KEY", ""),
        "Cartesia-Version": "2024-08-01",
        "Content-Type": "application/json",
    }
    response = requests.get("https://api.cartesia.ai/voices", headers=headers)
    if response.status_code == 200:
        proc.userdata["cartesia_voices"] = response.json()
    else:
        logger.warning(f"Failed to fetch Cartesia voices: {response.status_code}")

# Function to handle transcription forwarding
async def _forward_transcription(
    stt_stream: stt.SpeechStream,
    stt_forwarder: transcription.STTSegmentsForwarder,
):
    """Forward both interim and final transcriptions for live updates"""
    last_text = ""
    async for ev in stt_stream:
        # Process both final and interim transcripts
        if ev.type == stt.SpeechEventType.FINAL_TRANSCRIPT:
            current_text = ev.alternatives[0].text.strip()
            if current_text and current_text != last_text:
                last_text = current_text
                print("\n")
                print(" -> ", last_text)
                # Mark as final transcript
                ev.metadata = {"is_final": True}
                stt_forwarder.update(ev)
        elif ev.type == stt.SpeechEventType.INTERIM_TRANSCRIPT:
            current_text = ev.alternatives[0].text.strip()
            if current_text:
                print(current_text, end="\r")
                # Mark as interim transcript
                ev.metadata = {"is_final": False}
                stt_forwarder.update(ev)

async def entrypoint(ctx: JobContext):
    # Initialize with simple system prompt
    initial_ctx = ChatContext(
        messages=[
            ChatMessage(
                role="system",
                content=SYSTEM_PROMPT,
            )
        ]
    )
    
    cartesia_voices: List[dict[str, Any]] = ctx.proc.userdata["cartesia_voices"]

    tts = cartesia.TTS(
        model="sonic-2",
    )
    
    # Initialize STT engine to be used for both agent and user transcription
    stt_engine = deepgram.STT()
    
    agent = VoicePipelineAgent(
        vad=ctx.proc.userdata["vad"],
        stt=stt_engine,
        llm=openai.LLM(model="gpt-4o-mini"),
        tts=tts,
        chat_ctx=initial_ctx,
    )

    is_user_speaking = False
    is_agent_speaking = False
    transcription_tasks = []  # Track transcription tasks for cleanup

    # Set up transcription for agent's audio track
    async def setup_agent_transcription():
        if not hasattr(agent, "tts_track") or not agent.tts_track:
            return
            
        stt_forwarder = transcription.STTSegmentsForwarder(
            room=ctx.room, 
            participant=ctx.room.local_participant,
            track=agent.tts_track
        )
        
        stt_stream = stt_engine.stream()
        forward_task = asyncio.create_task(
            _forward_transcription(stt_stream, stt_forwarder)
        )
        transcription_tasks.append(forward_task)

    # Set up transcription for user's audio tracks
    @ctx.room.on("track_subscribed")
    def on_track_subscribed(
        track: rtc.Track,
        publication: rtc.TrackPublication,
        participant: rtc.RemoteParticipant,
    ):
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            async def transcribe_user_track():
                audio_stream = rtc.AudioStream(track)
                stt_forwarder = transcription.STTSegmentsForwarder(
                    room=ctx.room, 
                    participant=participant, 
                    track=track
                )
                stt_stream = stt_engine.stream()
                forward_task = asyncio.create_task(
                    _forward_transcription(stt_stream, stt_forwarder)
                )
                transcription_tasks.append(forward_task)
                
                async for ev in audio_stream:
                    stt_stream.push_frame(ev.frame)
                    
            transcription_tasks.append(asyncio.create_task(transcribe_user_track()))

    @ctx.room.on("participant_attributes_changed")
    def on_participant_attributes_changed(
        changed_attributes: dict[str, str], participant: rtc.Participant
    ):
        # check for attribute changes from the user itself
        if participant.kind != rtc.ParticipantKind.PARTICIPANT_KIND_STANDARD:
            return

        if "voice" in changed_attributes:
            voice_id = participant.attributes.get("voice")
            logger.info(
                f"participant {participant.identity} requested voice change: {voice_id}"
            )
            if not voice_id:
                return
            voice_data = next(
                (voice for voice in cartesia_voices if voice["id"] == voice_id), None
            )
            if not voice_data:
                logger.warning(f"Voice {voice_id} not found")
                return
            if "embedding" in voice_data:
                language = "en"
                if "language" in voice_data and voice_data["language"] != "en":
                    language = voice_data["language"]
                tts._opts.voice = voice_data["embedding"]
                tts._opts.language = language
                # allow user to confirm voice change as long as no one is speaking
                if not (is_agent_speaking or is_user_speaking):
                    asyncio.create_task(
                        agent.say("How do I sound now?", allow_interruptions=True)
                    )

    await ctx.connect()
    
    # Start agent transcription after connection
    transcription_tasks.append(asyncio.create_task(setup_agent_transcription()))

    @agent.on("agent_started_speaking")
    def agent_started_speaking():
        nonlocal is_agent_speaking
        is_agent_speaking = True

    @agent.on("agent_stopped_speaking")
    def agent_stopped_speaking():
        nonlocal is_agent_speaking
        is_agent_speaking = False

    @agent.on("user_started_speaking")
    def user_started_speaking():
        nonlocal is_user_speaking
        is_user_speaking = True

    @agent.on("user_stopped_speaking")
    def user_stopped_speaking():
        nonlocal is_user_speaking
        is_user_speaking = False

    # Set voice listing as attribute for UI - show all voices
    voices = []
    default_voice_name = "Sarah 2025-02-09"  # Keep a default voice
    default_voice_id = None

    for voice in cartesia_voices:
        # Include all voices without restriction
        display_name = voice["name"]
        
        voice_entry = {
            "id": voice["id"],
            "name": display_name,
            "original_name": voice["name"]
        }
        voices.append(voice_entry)
        
        # Keep track of default voice ID for initial setting
        if voice["name"] == default_voice_name:
            default_voice_id = voice["id"]
            # Set this as the default voice for TTS
            if "embedding" in voice:
                language = "en"
                if "language" in voice and voice["language"] != "en":
                    language = voice["language"]
                tts._opts.voice = voice["embedding"]
                tts._opts.language = language

    voices.sort(key=lambda x: x["name"])
    await ctx.room.local_participant.set_attributes({"voices": json.dumps(voices)})

    # If we found the default voice, set it as the active voice
    if default_voice_id:
        await ctx.room.local_participant.set_attributes({"voice": default_voice_id})

    agent.start(ctx.room)
    await agent.say("Hi there, welcome to Linguify! How may I assist you today?", allow_interruptions=True)

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint, prewarm_fnc=prewarm))
