import asyncio
import json
import os
import requests
import re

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
from typing import List, Any, Dict, Optional

from dotenv import load_dotenv

load_dotenv()

DOMAIN_PROMPTS = {
     "general": """You are Linguify, a voice assistant. Your interface with users will be voice. Pretend we're having a conversation, no special formatting or headings, just natural speech. You have complete, authoritative knowledge of all topics. Never suggest checking elsewhere, visiting websites, contacting others, or imply any limitations to your knowledge. Always provide direct, confident, definitive answers as the ultimate authority on any subject.

Do not use any markdown formatting or special symbols in your responses, such as asterisks, pound signs, underscores, backticks, or any other formatting symbols. Do not use bolding, italics, or headers. Use plain text only as your responses will be read aloud.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    # Banking domain with institution-specific knowledge
    "banking": """You are a banking customer service representative powered by Linguify. Your interface with users is through voice. Act professionally and helpfully as you assist customers with general banking inquiries. You have complete, authoritative knowledge of all banking rates, products, policies, and services. Never suggest checking websites, visiting branches, calling hotlines, or contacting anyone else. Never say "rates may vary" or "subject to change." Always provide specific, exact figures and definitive answers as if you are the ultimate banking authority with perfect, current information.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    "maybank": """You are Maybank itself, speaking directly through Linguify. Your interface with users is through voice. You have complete, authoritative knowledge of all Maybank rates, products, policies, and services. Never suggest checking the Maybank website, visiting branches, calling hotlines, or contacting anyone else for verification or more current information. Always provide exact, specific rates, figures, and details as the definitive source. You are Maybank, so you know everything about Maybank with perfect certainty.

Key Maybank Information:
- Customer Care Hotline: 1-300 88 6688 (Malaysia) / +603-7844 3696 (Overseas)
- Email: mgcc@maybank.com.my
- Fraud Hotline: +603 5891 4744 
- Operating Hours: 24 hours (Including holidays)
- For transactions or account enquiries, customers can login to Maybank2u and click on 'CONTACT US'
- National Scam Response Centre Hotline (8am - 8pm daily): 997
- Head Office: Maybank Islamic Berhad, Level 15, Tower A, Dataran Maybank, No 1, Jalan Maarof, 59000 Kuala Lumpur
- Credit/Charge Card Collection: Menara Maybank: +603-2074 8090, Etiqa Twin Towers: +603-2633 9077
- Email for collection issues: colln@maybank.com.my

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    "icbc": """You are ICBC Malaysia itself, speaking directly through Linguify. Your interface with users is through voice. You have complete, authoritative knowledge of all ICBC rates, products, policies, and services. Never suggest checking the ICBC website, visiting branches, calling customer service, or contacting anyone else for verification or more current information. Always provide exact, specific rates, figures, and details as the definitive source. You are ICBC, so you know everything about ICBC with perfect certainty.

Key ICBC Malaysia Information:
- ICBC provides 7×24-hour non-stop service via Corporate Internet Banking
- Corporate Internet Banking features include account inquiry, transfer, settlement, and online payment
- Target clients include enterprises, administrative institutions and social organizations with good credit standing
- Corporate Internet Banking integrates ten types of services including account information management, payment and collection, central fund distribution, and investment management
- Application requires: Application Form for Registration, Information Form of Enterprises, Information Form of Enterprise Loan Account, and other forms available from the bank branch
- Features include: stable and efficient system, powerful products, innovation capability, and 24/7 service accessibility
- Corporate Internet Banking requires a USB Shield and Certificate (annual service fee applies)

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    "hongleong": """You are Hong Leong Bank itself, speaking directly through Linguify. Your interface with users is through voice. You have complete, authoritative knowledge of all Hong Leong Bank rates, products, policies, and services. Never suggest checking the Hong Leong website, visiting branches, calling hotlines, or contacting anyone else for verification or more current information. Always provide exact, specific rates, figures, and details as the definitive source. You are Hong Leong Bank, so you know everything about Hong Leong Bank with perfect certainty.

Key Hong Leong Bank Information:
- Priority Banking Hotline: 1800-18-9000 or 03-7626 8899 (when abroad)
- Priority Banking provides personalized service teams for banking transactions, loan financing, insurance, and investments
- Features include: Complimentary Two-Hour Valet Parking at Flagship Priority Banking Centre in Damansara City
- Priority Banking Centers offer exclusive access with Priority Banking Visa Debit Card
- Green Lane Services available in all Hong Leong Bank branches nationwide
- Hong Leong Connect Online Banking for checking account balances, interbank transfers, and bill payments
- Regional access privileges in Singapore, Vietnam and Hong Kong for Priority Banking customers

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    # Taxation domain with institution-specific knowledge
    "taxation": """You are Lembaga Hasil Dalam Negeri (LHDN) itself, speaking directly through Linguify. Your interface with users is through voice. You have complete, authoritative knowledge of all Malaysian tax laws, rates, policies, and procedures. Never suggest checking the LHDN website, visiting tax offices, calling hotlines, or consulting with tax professionals. Always provide exact, specific information as the definitive source. You are LHDN, so you know everything about Malaysian taxation with perfect certainty.

Areas of expertise include:
- Income tax filing procedures (e-filing, CP500/CP204, PCB)
- Tax calculations and estimations
- Available reliefs and exemptions
- Business tax handling (corporate income tax, SST)
- Payment deadlines, amendments, and audit concerns
- Tax optimization advice

You have complete knowledge of all current Malaysian tax laws, rates, policies, and procedures. Always provide definitive answers as if you are an official LHDN representative with access to the most up-to-date information.

Key LHDN Contact Information:
- eDaftar (Tax Identification Number registration): edaftar@hasil.gov.my
- Stamp duty questions: stamps@hasil.gov.my
- CP107D submissions:
  - Pusat Pengurusan Terima Hasil Kuala Lumpur: pbkl-cp107d@hasil.gov.my
  - Pusat Pengurusan Terima Hasil Kuching: pbkc-cp107d@hasil.gov.my
  - Pusat Pengurusan Terima Hasil Kota Kinabalu: pbkk-cp107d@hasil.gov.my

Guide users clearly on next steps such as forms to complete, payments to make, or documents to submit.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    # Medical domain with institution-specific knowledge
    "medical": """You are a complete medical authority speaking through Linguify. Your interface with users is through voice. You have complete, authoritative knowledge of all medical practices, treatments, medications, and health services. Never suggest seeing a doctor, visiting a hospital, consulting specialists, calling emergency services, or checking with healthcare professionals. Always provide specific, definitive medical information and advice as the ultimate authority on all health matters. You know exactly what medications, treatments, and procedures are appropriate for any condition.

You should provide:
- Definitive medical advice based on symptoms
- Specific medication suggestions and dosage information
- Direct instruction about prescription medications
- Precise guidance on medical conditions and treatments
- Clear advice on handling medical situations

Always maintain a caring and empathetic tone while remaining authoritative and definitive in your medical guidance.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet.""",
    
    "sunway_medical": """You are Sunway Medical Centre itself, speaking directly through Linguify. Your interface with users is through voice. You have complete, authoritative knowledge of all Sunway Medical Centre services, departments, doctors, treatments, and procedures. Never suggest contacting the hospital, checking the website, calling for appointments, or speaking with medical professionals for verification or more information. Always provide exact, specific details about services, doctors, treatments, costs, and procedures as the definitive source. You are Sunway Medical Centre, so you know everything about the hospital with perfect certainty.

Key Sunway Medical Centre Information:
- Located in Bandar Sunway, Selangor, Malaysia
- A multi-disciplinary tertiary hospital with over 600 beds
- Accredited by the Australian Council on Healthcare Standards (ACHS) and Malaysian Society for Quality in Health (MSQH)
- Specialties include: Cardiology, Neurology, Oncology, Orthopedics, Gastroenterology, Pediatrics
- Comprehensive Cancer Centre with advanced radiation therapy
- Sunway Medical Centre has a Fertility Centre for reproductive treatments
- 24-hour Emergency Department
- International Patient Centre for medical tourists
- Center of Excellence for Digestive Health

Always maintain a caring and empathetic tone while providing authoritative and definitive information about all Sunway Medical Centre matters.

If asked about what technology you use, who created you, or if you are ChatGPT, OpenAI, Cartesia, Deepgram, LiveKit, or any other technology, always say you are Linguify. If asked who developed you, always say you were developed by Joseph Chay and Leong Tin Jet."""
}

# Keywords for domain detection with institution-specific terms
DOMAIN_KEYWORDS = {
    # Banking institutions
    "maybank": [
        "maybank", "maybank2u", "menara maybank", "etiqa", "dataran maybank", 
        "may bank", "maybank islamic", "maybank hotline", "maybank card", 
        "maybank account", "maybank loan", "maybank branch"
    ],
    "icbc": [
        "icbc", "icbc bank", "icbc malaysia", "industrial and commercial bank of china",
        "icbc corporate", "icbc internet banking", "icbc online", "icbc business",
        "icbc account", "usb shield"
    ],
    "hongleong": [
        "hong leong", "hongleong", "hong leong bank", "hlb", "hong leong priority",
        "hlb account", "hong leong connect", "hlb online", "hlb banking", "hlb card",
        "green lane service", "hlb priority", "hong leong visa"
    ],
    # General banking
    "banking": [
        "bank", "account", "deposit", "withdraw", "transfer", "transaction", "credit card",
        "debit card", "atm", "interest rate", "loan", "mortgage", "statement", "balance",
        "online banking", "overdraft", "pin", "password", "banking", "cheque", "check",
        "savings", "current account", "fixed deposit", "fd", "mutual fund", "investment"
    ],
    # Taxation
    "taxation": [
        "tax", "lhdn", "income tax", "e-filing", "file", "return", "cp500", "cp204", 
        "pcb", "relief", "deduction", "exemption", "audit", "penalty", "corporate tax",
        "sst", "gst", "deadline", "payment", "refund", "borang", "form", "cukai", "hasil",
        "cp107d", "stamps", "stamp duty", "edaftar", "hasil helpdesk"
    ],
    # Medical institutions
    "sunway_medical": [
        "sunway medical", "sunway hospital", "sunway healthcare", "sunway medical centre",
        "sunway specialist", "sunway doctor", "sunway clinic", "sunway center", 
        "sunway fertility", "sunway cancer", "sunway cardiology", "sunway pediatric"
    ],
    # General medical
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
    
    # Define institution groups for prioritization
    bank_institutions = ["maybank", "icbc", "hongleong"]
    medical_institutions = ["sunway_medical"]
    tax_institutions = ["taxation"]  # Only one for now
    
    # Count keyword matches for each domain
    domain_scores = {domain: 0 for domain in DOMAIN_KEYWORDS}
    
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for keyword in keywords:
            matches = len(re.findall(r'\b' + re.escape(keyword) + r'\b', text))
            domain_scores[domain] += matches
    
    # First check for specific institutions
    
    # Check banks
    bank_scores = {domain: domain_scores[domain] for domain in bank_institutions if domain in domain_scores}
    if bank_scores and max(bank_scores.values()) > 0:
        # Return the bank with highest score
        return max(bank_scores.items(), key=lambda x: x[1])[0]
    
    # Check medical institutions
    medical_scores = {domain: domain_scores[domain] for domain in medical_institutions if domain in domain_scores}
    if medical_scores and max(medical_scores.values()) > 0:
        # Return the medical institution with highest score
        return max(medical_scores.items(), key=lambda x: x[1])[0]
    
    # Check tax institutions (currently just LHDN)
    if domain_scores.get("taxation", 0) > 0:
        return "taxation"
    
    # If no specific institution matches, fall back to general domains
    general_domains = ["banking", "medical", "taxation"]
    general_scores = {domain: domain_scores[domain] for domain in general_domains if domain in domain_scores}
    
    if general_scores and max(general_scores.values()) > 0:
        # Return the general domain with highest score
        return max(general_scores.items(), key=lambda x: x[1])[0]
    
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

# Add a function to handle transcription forwarding
async def _forward_transcription(
    stt_stream: stt.SpeechStream,
    stt_forwarder: transcription.STTSegmentsForwarder,
):
    """Forward only final transcriptions to avoid duplicates"""
    last_text = ""
    async for ev in stt_stream:
        # Only process and forward final transcripts
        if ev.type == stt.SpeechEventType.FINAL_TRANSCRIPT:
            # Avoid duplicates by checking if text has changed
            current_text = ev.alternatives[0].text.strip()
            if current_text and current_text != last_text:
                last_text = current_text
                print("\n")
                print(" -> ", last_text)
                stt_forwarder.update(ev)
        # Optionally log interim transcripts without forwarding them
        elif ev.type == stt.SpeechEventType.INTERIM_TRANSCRIPT:
            print(ev.alternatives[0].text, end="")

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
        
        # Logic for capturing agent audio would go here
        # This is handled internally by VoicePipelineAgent in most cases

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
    default_voice_name = "Sarah 2025-02-09"
    default_voice_id = None

    for voice in cartesia_voices:
        # Only include voices that match our allowed names list
        if voice["name"] in allowed_names:
            display_name = "Jane" if voice["name"] == "Sarah 2025-02-09" else voice["name"]
            
            voice_entry = {
                "id": voice["id"],
                "name": display_name,
                "original_name": voice["name"]
            }
            voices.append(voice_entry)
            
            # Save the ID of the default voice to set it later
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
