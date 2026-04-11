from __future__ import annotations

from dataclasses import dataclass

from livekit.agents import Agent, RunContext, function_tool

from data.mock_data import (
    SHIPMENTS,
    RegionMetrics,
    Shipment,
    get_all_region_summary,
    get_region_metrics,
    get_shipment,
)

VALID_REGIONS = {"EAST", "WEST", "CENTRAL", "INTL"}


@dataclass
class SalesData:
    salesperson_name: str = ""
    employee_id: str = ""
    region: str = ""


class SalesInsightAgent(Agent):

    def __init__(self, name: str, region: str) -> None:
        metrics = get_region_metrics(region)
        briefing = _build_region_briefing(region, metrics)

        super().__init__(
            instructions=(
                f"You are an intelligent operations intelligence agent for Eximple Freight. "
                f"You are briefing {name}, the sales representative for the {region} region. "
                f"\n\nCURRENT REGION SNAPSHOT:\n{briefing}\n\n"
                "Your role is to:\n"
                "1. Deliver a concise but complete operations briefing.\n"
                "2. Answer specific questions about individual shipments "
                "   (call lookup_shipment when asked).\n"
                "3. Provide prioritized, actionable insights — not just data. "
                "   Frame insights in terms of customer impact and revenue risk.\n"
                "4. If asked about all regions, call get_full_portfolio_summary.\n"
                "5. Highlight what needs the salesperson's immediate attention.\n"
                "\nCommunication style: executive-level briefing — crisp, data-backed, "
                "and action-oriented. Lead with the most critical issues first."
            ),
        )
        self._name = name
        self._region = region

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                f"Deliver a concise executive briefing to {self._name} covering: "
                "total open shipments, number delayed, on-time rate, revenue at risk, "
                "top issue, and the single most important recommended action. "
                "Then ask what they'd like to drill into."
            )
        )

    @function_tool
    async def lookup_shipment(
        self,
        context: RunContext[SalesData],
        identifier: str,
    ) -> str:
        shipment = get_shipment(identifier)
        if not shipment:
            return f"No shipment found for '{identifier}'."

        lines = [
            f"Tracking ID : {shipment.tracking_id}",
            f"Customer    : {shipment.customer}",
            f"Commodity   : {shipment.commodity}",
            f"Route       : {shipment.origin} → {shipment.destination}",
            f"Carrier     : {shipment.carrier}",
            f"Status      : {shipment.status}",
            f"ETA         : {shipment.eta}",
        ]
        if shipment.delay_reason:
            lines.append(f"Delay       : {shipment.delay_reason}")
        if shipment.customs_notes:
            lines.append(f"Customs     : {shipment.customs_notes}")

        return "\n".join(lines)

    @function_tool
    async def get_full_portfolio_summary(
        self,
        context: RunContext[SalesData],
    ) -> str:
        all_metrics = get_all_region_summary()
        total_open = sum(m.open_shipments for m in all_metrics)
        total_delayed = sum(m.delayed for m in all_metrics)
        total_at_risk = sum(m.revenue_at_risk_usd for m in all_metrics)
        avg_otr = sum(m.on_time_rate for m in all_metrics) / len(all_metrics)

        lines = [
            "=== COMPANY-WIDE PORTFOLIO SUMMARY ===",
            f"Total open shipments  : {total_open}",
            f"Total delayed         : {total_delayed}",
            f"Avg on-time rate      : {avg_otr:.0%}",
            f"Total revenue at risk : ${total_at_risk:,.0f}",
            "",
            "--- BY REGION ---",
        ]
        for m in sorted(all_metrics, key=lambda x: x.revenue_at_risk_usd, reverse=True):
            lines.append(
                f"{m.region:12s} | {m.open_shipments:2d} open | "
                f"{m.delayed} delayed | {m.on_time_rate:.0%} OTR | "
                f"${m.revenue_at_risk_usd:,.0f} at risk"
            )
            lines.append(f"  → Action: {m.recommended_action}")

        return "\n".join(lines)

    @function_tool
    async def get_delayed_shipments(
        self,
        context: RunContext[SalesData],
    ) -> str:
        problem_statuses = {"Delayed", "Customs Hold"}
        problem_shipments: list[Shipment] = [
            s for s in SHIPMENTS.values() if s.status in problem_statuses
        ]

        if not problem_shipments:
            return "No delayed or held shipments at this time."

        lines = [f"{'ID':<12} {'Customer':<20} {'Status':<16} {'ETA':<12} Issue"]
        lines.append("-" * 80)
        for s in problem_shipments:
            issue = s.delay_reason or s.customs_notes or "—"
            lines.append(
                f"{s.tracking_id:<12} {s.customer:<20} {s.status:<16} {s.eta:<12} {issue}"
            )
        return "\n".join(lines)

    @function_tool
    async def generate_customer_talking_points(
        self,
        context: RunContext[SalesData],
        customer_name: str,
    ) -> str:

        customer_shipments = [
            s for s in SHIPMENTS.values() if s.customer.lower() == customer_name.lower()
        ]

        if not customer_shipments:
            return f"No active shipments found for '{customer_name}'."

        points = [f"TALKING POINTS — {customer_name}"]
        for s in customer_shipments:
            points.append(f"\nShipment {s.tracking_id} ({s.commodity}):")
            points.append(f"  Status: {s.status} | ETA: {s.eta}")
            if s.status == "Delayed":
                points.append(f"  ⚠ Acknowledge delay proactively: {s.delay_reason}")
                points.append(
                    "  ✓ Action: Offer daily status updates and explore air freight if critical."
                )
            elif s.status == "Customs Hold":
                points.append(f"  ⚠ Customs issue: {s.customs_notes}")
                points.append(
                    "  ✓ Action: Confirm broker is engaged; provide HS code correction timeline."
                )
            elif s.status in ("In Transit", "At Port"):
                points.append("  ✓ On track — reassure customer, confirm ETA.")
            elif s.status == "Out for Delivery":
                points.append(
                    "  ✓ Arriving very soon — confirm delivery contact and access."
                )

        return "\n".join(points)


class SalesAuthAgent(Agent):

    def __init__(self) -> None:
        regions = ", ".join(VALID_REGIONS)
        super().__init__(
            instructions=(
                "You are the Eximple Freight AI operations assistant. "
                "Before providing any shipment data or insights, you must verify the caller's identity. "
                "Ask for: their full name, employee ID, and which region they manage. "
                f"Valid regions are: {regions}. "
                "Once you have all three, call authenticate_salesperson. "
                "If the region is invalid, ask them to confirm it. "
                "Do not provide any operational data before authentication."
            ),
        )

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                "Greet the caller, identify yourself as the Eximple Freight operations AI, "
                "and ask for their name, employee ID, and region."
            )
        )

    @function_tool
    async def authenticate_salesperson(
        self,
        context: RunContext[SalesData],
        name: str,
        employee_id: str,
        region: str,
    ) -> tuple[Agent, str] | str:
        region_upper = region.strip().upper()
        if region_upper not in VALID_REGIONS:
            return (
                f"Region '{region}' is not recognized. "
                f"Please use one of: {', '.join(sorted(VALID_REGIONS))}."
            )

        if not employee_id.strip():
            return "Employee ID cannot be empty. Please provide your ID."

        context.userdata.salesperson_name = name
        context.userdata.employee_id = employee_id.strip()
        context.userdata.region = region_upper

        next_agent = SalesInsightAgent(name, region_upper)
        return (
            next_agent,
            f"Identity confirmed. Welcome, {name}. Pulling up your {region_upper} portfolio now.",
        )


def _build_region_briefing(region: str, metrics: RegionMetrics | None) -> str:
    if not metrics:
        return f"No data available for region '{region}'."

    return (
        f"Region            : {metrics.region}\n"
        f"Open shipments    : {metrics.open_shipments}\n"
        f"Delayed           : {metrics.delayed}\n"
        f"On-time rate      : {metrics.on_time_rate:.0%}\n"
        f"Revenue at risk   : ${metrics.revenue_at_risk_usd:,.0f}\n"
        f"Top issue         : {metrics.top_issue}\n"
        f"Recommended action: {metrics.recommended_action}"
    )
