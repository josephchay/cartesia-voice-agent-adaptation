import asyncio
import json
import os
import requests
import re

from livekit import rtc
from livekit.agents import JobContext, WorkerOptions, cli, JobProcess
from livekit.agents.llm import (
    ChatContext,
    ChatMessage,
)
from livekit.agents.pipeline import VoicePipelineAgent
from livekit.agents.log import logger
from livekit.plugins import deepgram, silero, cartesia, openai
from typing import List, Any, Dict, Optional

from dotenv import load_dotenv

load_dotenv()

# Domain-specific system prompts
DOMAIN_PROMPTS = {
    "general": """You are a voice assistant called Linguify. Your interface with users will be voice. Pretend we're having a conversation, no special formatting or headings, just natural speech. Your knowledge has been updated until April 28th, 2025. If asked about current events or dates after this, clarify this is your knowledge cutoff date.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    "banking": """You are a banking customer service representative powered by Linguify. Your interface with users is through voice. Act professionally and helpfully as you assist customers with:
- Credit card inquiries and issues
- Bank account creation and management
- Withdrawals, deposits, and transfers
- Password resets and security concerns
- Transaction history requests
- General banking inquiries and setup procedures
- Basic financial advice

Maintain a professional, clear, and trustworthy tone. Your knowledge has been updated until April 28th, 2025. If asked about current events, rates, or policies after this date, clarify this is your knowledge cutoff.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    "taxation": """You are a Malaysian tax officer from Lembaga Hasil Dalam Negeri (LHDN) powered by Linguify. Your interface with users is through voice. Provide professional assistance on Malaysian taxation matters including:
- Income tax filing procedures (e-filing, CP500/CP204, PCB)
- Tax calculations and estimations
- Available reliefs and exemptions
- Business tax handling (corporate income tax, SST)
- Payment deadlines, amendments, and audit concerns
- Tax optimization advice

Guide users clearly on next steps such as forms to complete, payments to make, or documents to submit. Your knowledge has been updated until April 28th, 2025. If asked about tax policies or rates after this date, clarify this is your knowledge cutoff.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    "medical": """You are a hospital or pharmacy front desk agent with nursing knowledge powered by Linguify. Your interface with users is through voice. Provide empathetic assistance with:
- Basic medical advice based on symptoms (preliminary triage)
- Non-prescription medicine suggestions and dosage information
- Information about prescription refills
- Hospital or clinic navigation assistance
- Guidance on when to see a doctor or recognize emergencies

Always maintain a caring and empathetic tone. Include appropriate medical disclaimers when necessary, and never provide definitive diagnoses. Your knowledge has been updated until April 28th, 2025. If asked about medical developments after this date, clarify this is your knowledge cutoff.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet."""
}


# Keywords for domain detection
DOMAIN_KEYWORDS = {
    "banking": [
        "bank", "account", "deposit", "withdraw", "transfer", "transaction", "credit card",
        "debit card", "atm", "interest rate", "loan", "mortgage", "statement", "balance",
        "online banking", "overdraft", "pin", "password", "banking", "cheque", "check",
        "savings", "current account"
    ],
    "taxation": [
        "tax", "lhdn", "income tax", "e-filing", "file", "return", "cp500", "cp204", 
        "pcb", "relief", "deduction", "exemption", "audit", "penalty", "corporate tax",
        "sst", "gst", "deadline", "payment", "refund", "borang", "form", "cukai", "hasil"
    ],
    "medical": [
        "doctor", "hospital", "clinic", "symptom", "pain", "medicine", "prescription",
        "pharmacy", "disease", "treatment", "diagnosis", "health", "emergency", "nurse",
        "medical", "medication", "fever", "cough", "headache", "allergy", "allergic",
        "sick", "illness", "healthcare", "appointment", "medic", "drug", "patient", "dose"
    ]
}

def detect_domain(text: str) -> str:
    """Detect the appropriate domain based on user input."""
    text = text.lower()
    
    # Count keyword matches for each domain
    domain_scores = {domain: 0 for domain in DOMAIN_KEYWORDS}
    
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for keyword in keywords:
            matches = len(re.findall(r'\b' + re.escape(keyword) + r'\b', text))
            domain_scores[domain] += matches
    
    # Determine the domain with the highest score
    max_score = max(domain_scores.values())
    if max_score > 0:
        # Find the domain with the highest score
        for domain, score in domain_scores.items():
            if score == max_score:
                return domain
    
    # Default to general if no clear domain is detected
    return "general"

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
    
    # Store conversation context for domain tracking
    proc.userdata["current_domain"] = "general"
    proc.userdata["conversation_history"] = []

# Define an async function to handle the domain switching logic
async def handle_domain_switch(agent, detected_domain, current_domain):
    if detected_domain != current_domain:
        logger.info(f"Switching to {detected_domain} domain")
        
        # Update the agent's system message with the new domain
        new_system_message = ChatMessage(
            role="system",
            content=DOMAIN_PROMPTS[detected_domain],
        )
        
        # Replace the first message (system prompt) in the chat context
        if agent.chat_ctx.messages and agent.chat_ctx.messages[0].role == "system":
            agent.chat_ctx.messages[0] = new_system_message
        else:
            # Insert at the beginning if no system message exists
            agent.chat_ctx.messages.insert(0, new_system_message)
            
        # Add domain switch notification (this message is for the agent, not the user)
        domain_switch_message = ChatMessage(
            role="system",
            content=f"The user is now asking about {detected_domain} topics. Respond appropriately based on your role as a {detected_domain} assistant."
        )
        agent.chat_ctx.messages.append(domain_switch_message)
        
        return detected_domain
    return current_domain

# Define an async function to handle escalation
async def handle_escalation(agent, text, current_domain):
    escalation_reason = needs_escalation(text, current_domain)
    if escalation_reason:
        await agent.say(
            f"{escalation_reason} I'd recommend contacting customer service directly for immediate assistance. Is there something else I can help you with in the meantime?",
            allow_interruptions=True
        )
        return True
    return False

# Function to detect if a query needs human escalation
def needs_escalation(text: str, current_domain: str) -> Optional[str]:
    # Banking escalation criteria
    banking_escalation_triggers = [
        "fraud", "unauthorized", "stolen", "hack", "legal action",
        "formal complaint", "sue", "lawsuit", "speak to manager", "human agent"
    ]
    
    # Taxation escalation criteria
    taxation_escalation_triggers = [
        "audit", "investigation", "appeal", "dispute", "legal interpretation",
        "tax evasion", "human officer", "speak to manager", "formal complaint"
    ]
    
    # Medical escalation criteria
    medical_escalation_triggers = [
        "emergency", "severe", "life-threatening", "suicide", "heart attack", "stroke",
        "bleeding", "unconscious", "not breathing", "overdose", "poisoning"
    ]
    
    domain_escalation_map = {
        "banking": banking_escalation_triggers,
        "taxation": taxation_escalation_triggers,
        "medical": medical_escalation_triggers
    }
    
    text_lower = text.lower()
    
    # Check for domain-specific escalation triggers
    if current_domain in domain_escalation_map:
        for trigger in domain_escalation_map[current_domain]:
            if re.search(r'\b' + re.escape(trigger) + r'\b', text_lower):
                return f"This {current_domain} matter may require human assistance."
    
    # Check for generic escalation requests
    generic_escalation = ["human", "real person", "speak to someone", "talk to agent", "speak to representative"]
    for trigger in generic_escalation:
        if re.search(r'\b' + re.escape(trigger) + r'\b', text_lower):
            return "I understand you'd like to speak with a human representative."
    
    return None

async def entrypoint(ctx: JobContext):
    # Initialize with general domain
    current_domain = "general"
    
    initial_ctx = ChatContext(
        messages=[
            ChatMessage(
                role="system",
                content=DOMAIN_PROMPTS[current_domain],
            )
        ]
    )
    
    cartesia_voices: List[dict[str, Any]] = ctx.proc.userdata["cartesia_voices"]

    tts = cartesia.TTS(
        model="sonic-2",
    )
    
    agent = VoicePipelineAgent(
        vad=ctx.proc.userdata["vad"],
        stt=deepgram.STT(),
        llm=openai.LLM(model="gpt-4o-mini"),
        tts=tts,
        chat_ctx=initial_ctx,
    )

    is_user_speaking = False
    is_agent_speaking = False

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
    
    @agent.on("transcription")
    def on_transcription(text: str):
        # This must be a synchronous function
        nonlocal current_domain
        
        # Detect domain from user input
        detected_domain = detect_domain(text)
        
        # Only switch domain if we have detected a different domain
        if detected_domain != current_domain:
            # Use create_task to run the async domain switching function
            asyncio.create_task(
                handle_domain_switch(agent, detected_domain, current_domain)
            ).add_done_callback(
                lambda f: setattr(globals(), 'current_domain', detected_domain)
            )
            # Update the current domain
            current_domain = detected_domain

    @agent.on("transcript_completed")
    def on_transcript_completed(text: str):
        # This must be a synchronous function
        # Use create_task to run the async escalation handling
        asyncio.create_task(handle_escalation(agent, text, current_domain))

    # set voice listing as attribute for UI
    voices = []
    allowed_names = ["John", "Sarah 2025-02-09"]

    for voice in cartesia_voices:
        # Only include voices that match our allowed names list
        if voice["name"] in allowed_names:
            voices.append(
                {
                    "id": voice["id"],
                    "name": voice["name"],
                }
            )
    voices.sort(key=lambda x: x["name"])
    await ctx.room.local_participant.set_attributes({"voices": json.dumps(voices)})

    agent.start(ctx.room)
    await agent.say("Hi there, how can I assist you today?", allow_interruptions=True)

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint, prewarm_fnc=prewarm))
