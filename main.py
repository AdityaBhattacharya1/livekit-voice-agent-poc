from __future__ import annotations

import json
import logging

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    RunContext,
    cli,
    inference,
)
from livekit.plugins import deepgram, google, silero

from agents.inquiry import InquiryData, InquiryIntakeAgent
from agents.rfq import RFQData, RFQIntroAgent
from agents.sales import SalesAuthAgent, SalesData
from agents.shipment import ShipmentData, ShipmentLookupAgent

load_dotenv()

logger = logging.getLogger(__name__)

AgentType = str


def _detect_agent_type(ctx: JobContext) -> AgentType:
    try:
        if ctx.job.metadata:
            meta = json.loads(ctx.job.metadata)
            agent_type = meta.get("agent_type", "").lower()
            if agent_type in ("inquiry", "shipment", "rfq", "sales"):
                logger.info("Agent type from metadata: %s", agent_type)
                return agent_type
    except (json.JSONDecodeError, AttributeError):
        pass

    room_name = (ctx.room.name or "").lower()
    for prefix in ("inquiry", "shipment", "rfq", "sales"):
        if room_name.startswith(prefix):
            logger.info("Agent type from room prefix: %s", prefix)
            return prefix

    logger.warning(
        "Could not detect agent type from room '%s'; defaulting to 'inquiry'", room_name
    )
    return "inquiry"


server = AgentServer()


@server.rtc_session()
async def entrypoint(ctx: JobContext) -> None:
    agent_type = _detect_agent_type(ctx)
    logger.info("Starting '%s' pipeline for room '%s'", agent_type, ctx.room.name)

    if agent_type == "inquiry":
        session: AgentSession = AgentSession[InquiryData](
            vad=silero.VAD.load(),
            stt=deepgram.STT(model="nova-3"),
            llm=google.realtime.RealtimeModel(voice="Puck", temperature=0.4),
            tts=inference.TTS(model="deepgram/aura-2", voice="athena", language="en"),
            userdata=InquiryData(),
        )
        await session.start(agent=InquiryIntakeAgent(), room=ctx.room)

    elif agent_type == "shipment":
        session = AgentSession[ShipmentData](
            vad=silero.VAD.load(),
            stt=deepgram.STT(model="nova-3"),
            llm=google.realtime.RealtimeModel(voice="Puck", temperature=0.4),
            tts=inference.TTS(model="deepgram/aura-2", voice="athena", language="en"),
            userdata=ShipmentData(),
        )
        await session.start(agent=ShipmentLookupAgent(), room=ctx.room)

    elif agent_type == "rfq":
        session = AgentSession[RFQData](
            vad=silero.VAD.load(),
            stt=deepgram.STT(model="nova-3"),
            llm=google.realtime.RealtimeModel(
                voice="Puck",
                temperature=0.2,
                model="gemini-live-2.5-flash-native-audio",
            ),
            tts=inference.TTS(model="deepgram/aura-2", voice="athena", language="en"),
            userdata=RFQData(),
        )
        await session.start(agent=RFQIntroAgent(), room=ctx.room)

    elif agent_type == "sales":
        session = AgentSession[SalesData](
            vad=silero.VAD.load(),
            stt=deepgram.STT(model="nova-3"),
            llm=google.realtime.RealtimeModel(
                voice="Puck",
                temperature=0.2,
                model="gemini-live-2.5-flash-native-audio",
            ),
            tts=inference.TTS(model="deepgram/aura-2", voice="athena", language="en"),
            userdata=SalesData(),
        )
        await session.start(agent=SalesAuthAgent(), room=ctx.room)

    else:
        logger.error("Unknown agent type '%s'; aborting session.", agent_type)


if __name__ == "__main__":
    cli.run_app(server)
