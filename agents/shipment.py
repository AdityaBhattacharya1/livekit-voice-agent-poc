from __future__ import annotations

from dataclasses import dataclass

from livekit.agents import Agent, RunContext, function_tool

from data.mock_data import Shipment, get_shipment


@dataclass
class ShipmentData:
    caller_name: str = ""
    tracking_id: str = ""
    current_shipment: Shipment | None = None


class ShipmentStatusAgent(Agent):
    def __init__(self, shipment: Shipment, caller_name: str) -> None:
        status_summary = _build_status_summary(shipment)
        super().__init__(
            instructions=(
                f"You are a knowledgeable shipment tracking specialist at Eximple Freight. "
                f"You are speaking with {caller_name}. "
                f"Here is the current shipment information:\n\n{status_summary}\n\n"
                "Answer questions about this shipment clearly and helpfully. "
                "If the customer asks about a different shipment, call lookup_shipment with the new ID. "
                "If there is a delay or hold, acknowledge it empathetically and explain what is being done. "
                "Offer actionable next steps where possible (e.g., customs broker, re-routing options). "
                "If you cannot answer something, say you will escalate and create a follow-up ticket."
            ),
        )

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions="Deliver the shipment status update clearly and ask if the customer has any questions."
        )

    @function_tool
    async def lookup_shipment(
        self,
        context: RunContext[ShipmentData],
        identifier: str,
    ) -> str:
        shipment = get_shipment(identifier)
        if not shipment:
            return (
                f"No shipment found for '{identifier}'. "
                "Please verify the tracking ID or PO number and try again."
            )

        context.userdata.tracking_id = shipment.tracking_id
        context.userdata.current_shipment = shipment
        return _build_status_summary(shipment)

    @function_tool
    async def escalate_issue(
        self,
        context: RunContext[ShipmentData],
        issue_description: str,
    ) -> str:
        tracking_id = context.userdata.tracking_id or "unknown"
        return (
            f"Escalation logged for shipment {tracking_id}: '{issue_description}'. "
            "Our operations team will contact you within 2 business hours. "
            "You will receive an email confirmation shortly."
        )


class ShipmentLookupAgent(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "You are a friendly shipment tracking agent at Eximple Freight. "
                "Greet the caller and ask for their tracking ID (format: SHP-XXXX) "
                "or PO number (format: PO-XXXXX). "
                "Once they provide an identifier, call the fetch_shipment tool. "
                "If the lookup fails, ask them to double-check the number and try again. "
                "Also ask for their name so you can personalize the interaction."
            ),
        )

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                "Greet the caller, let them know they've reached Eximple shipment tracking, "
                "and ask for their tracking ID or PO number."
            )
        )

    @function_tool
    async def fetch_shipment(
        self,
        context: RunContext[ShipmentData],
        identifier: str,
        caller_name: str,
    ) -> tuple[Agent, str] | str:
        shipment = get_shipment(identifier)
        if not shipment:
            return (
                f"No shipment found for '{identifier}'. "
                "Could you double-check the number? "
                "Tracking IDs look like SHP-1001 and PO numbers look like PO-88421."
            )

        context.userdata.caller_name = caller_name
        context.userdata.tracking_id = shipment.tracking_id
        context.userdata.current_shipment = shipment

        next_agent = ShipmentStatusAgent(shipment, caller_name)
        return next_agent, f"Found it! Let me pull up the details for {caller_name}."


def _build_status_summary(s: Shipment) -> str:
    lines = [
        f"Tracking ID : {s.tracking_id}",
        f"PO Number   : {s.po_number}",
        f"Customer    : {s.customer}",
        f"Commodity   : {s.commodity}",
        f"Route       : {s.origin} → {s.destination}",
        f"Carrier     : {s.carrier}",
        f"Status      : {s.status}",
        f"ETA         : {s.eta}",
        f"Weight      : {s.weight_kg:,.0f} kg",
    ]
    if s.delay_reason:
        lines.append(f"Delay Reason: {s.delay_reason}")
    if s.customs_notes:
        lines.append(f"Customs Note: {s.customs_notes}")
    return "\n".join(lines)
