from __future__ import annotations

from dataclasses import dataclass, field

from livekit.agents import Agent, RunContext, function_tool

from data.mock_data import create_inquiry_ticket

INQUIRY_TYPES = [
    "Shipment Status",
    "Rate Quote",
    "Cargo Insurance",
    "Documentation Issue",
    "Complaint",
    "Other",
]


@dataclass
class InquiryData:
    caller_name: str = ""
    company: str = ""
    inquiry_type: str = ""
    details: str = ""
    priority: str = "Normal"
    ticket_id: str = ""


class InquiryDetailAgent(Agent):
    def __init__(self, caller_name: str, company: str) -> None:
        super().__init__(
            instructions=(
                f"You are a professional logistics support agent at Eximple Freight. "
                f"You are speaking with {caller_name} from {company}. "
                "Your goal is to understand their inquiry fully and capture all necessary details. "
                "Ask what type of inquiry they have. The options are: "
                + ", ".join(INQUIRY_TYPES)
                + ". "
                "Once you know the type, ask for the specific details relevant to that inquiry "
                "(e.g., tracking IDs, PO numbers, dates, error descriptions). "
                "Assess urgency — if the customer mentions cargo at risk, financial loss, or a hard deadline "
                "within 24 hours, treat it as High priority. "
                "When you have enough information, call create_ticket to log the inquiry. "
                "Be concise, empathetic, and professional."
            ),
        )
        self._caller_name = caller_name
        self._company = company

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions="Ask the customer what their inquiry is about and which category it falls under."
        )

    @function_tool
    async def create_ticket(
        self,
        context: RunContext[InquiryData],
        inquiry_type: str,
        details: str,
        priority: str,
    ) -> str:
        ticket = create_inquiry_ticket(
            caller_name=self._caller_name,
            company=self._company,
            inquiry_type=inquiry_type,
            details=details,
            priority=priority,
        )
        context.userdata.ticket_id = ticket.ticket_id
        context.userdata.inquiry_type = inquiry_type
        context.userdata.details = details
        context.userdata.priority = priority

        return (
            f"Ticket {ticket.ticket_id} has been created successfully. "
            f"Type: {inquiry_type}. Priority: {priority}. "
            "Our team will follow up within 4 business hours for Normal priority, "
            "or within 1 hour for High priority inquiries."
        )


class InquiryIntakeAgent(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "You are a professional voice receptionist at Eximple Freight. "
                "Your only goal right now is to warmly greet the caller and collect two pieces of information: "
                "their full name and the company they are calling from. "
                "Do not discuss any freight topics yet — simply gather the caller identity. "
                "Once you have both name and company, call the caller_identified tool."
            ),
        )

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                "Greet the caller warmly and let them know they've reached Eximple Freight support. "
                "Ask for their name and company."
            )
        )

    @function_tool
    async def caller_identified(
        self,
        context: RunContext[InquiryData],
        name: str,
        company: str,
    ) -> tuple[Agent, str]:

        context.userdata.caller_name = name
        context.userdata.company = company

        next_agent = InquiryDetailAgent(name, company)
        return (
            next_agent,
            f"Thank you, {name}. Let me connect you with our support team.",
        )
