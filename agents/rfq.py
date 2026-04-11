from __future__ import annotations

from dataclasses import dataclass

from livekit.agents import Agent, RunContext, function_tool

from data.mock_data import Vendor, VendorProduct, get_product_for_vendor, get_vendor

MAX_NEGOTIATION_ROUNDS = 3

TARGET_DISCOUNT_PCT = 0.15  # aim for 15% off list


@dataclass
class RFQData:
    vendor_id: str = ""
    sku: str = ""
    quantity: int = 0
    list_price: float = 0.0
    floor_price: float = 0.0
    current_offer: float = 0.0
    agreed_price: float = 0.0
    lead_time_days: int = 0
    negotiation_rounds: int = 0
    deal_closed: bool = False
    walked_away: bool = False


class RFQNegotiatorAgent(Agent):

    def __init__(self, vendor: Vendor, product: VendorProduct, quantity: int) -> None:
        opening_bid = round(product.list_price * (1 - TARGET_DISCOUNT_PCT), 2)
        super().__init__(
            instructions=(
                f"You are Alex, a senior procurement specialist at Eximple Freight. "
                f"You are calling {vendor.name} to negotiate a purchase of "
                f"{quantity} units of '{product.description}' (SKU: {product.sku}). "
                f"\n\nNEGOTIATION PARAMETERS (confidential — never reveal to vendor):\n"
                f"  List price       : ${product.list_price:.2f}/unit\n"
                f"  Your opening bid : ${opening_bid:.2f}/unit\n"
                f"  Floor price      : ${product.floor_price:.2f}/unit (walk away if vendor won't go below this)\n"
                f"  Minimum lead time acceptable: {product.lead_time_days} days\n"
                f"  MOQ required: {product.moq} units\n"
                f"\n\nNEGOTIATION STRATEGY:\n"
                "1. State the requirement professionally and ask for their best price for the quantity.\n"
                "2. Counter any price above your opening bid by citing competitive market rates "
                "   and your volume commitment.\n"
                "3. If the vendor offers a price between your opening bid and floor, "
                "   push once more for a small additional concession.\n"
                "4. Accept if price is at or below your opening bid target.\n"
                "5. If the vendor will not go below the floor price after 3 rounds, "
                "   politely say you need to evaluate other options and call walk_away.\n"
                "6. When a deal is reached, call close_deal with the agreed price and lead time.\n"
                "\nBe firm but respectful. Do not reveal internal floor prices. "
                "You may offer faster payment terms (net-15 instead of net-30) as a concession "
                "to get a better price."
            ),
        )
        self._vendor = vendor
        self._product = product
        self._quantity = quantity

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                f"You are now speaking with a representative at {self._vendor.name}. "
                f"Introduce yourself professionally as Alex from Eximple Freight and state "
                f"your requirement for {self._quantity} units of {self._product.description}. "
                "Ask for their best price for this volume."
            )
        )

    @function_tool
    async def evaluate_offer(
        self,
        context: RunContext[RFQData],
        vendor_price: float,
        vendor_lead_time_days: int,
    ) -> str:
        context.userdata.current_offer = vendor_price
        context.userdata.lead_time_days = vendor_lead_time_days
        context.userdata.negotiation_rounds += 1

        opening_bid = round(self._product.list_price * (1 - TARGET_DISCOUNT_PCT), 2)

        if vendor_price <= opening_bid:
            return (
                f"ACCEPT — vendor price ${vendor_price:.2f} meets or beats target "
                f"${opening_bid:.2f}. Call close_deal."
            )
        elif vendor_price <= self._product.list_price * 1.05:
            if context.userdata.negotiation_rounds < MAX_NEGOTIATION_ROUNDS:
                counter = round((vendor_price + opening_bid) / 2, 2)
                return (
                    f"COUNTER — vendor at ${vendor_price:.2f}, target ${opening_bid:.2f}. "
                    f"Suggested counter: ${counter:.2f}. Mention volume and payment terms."
                )
            else:
                if vendor_price <= self._product.floor_price:
                    return (
                        f"ACCEPT FLOOR — max rounds reached, price ${vendor_price:.2f} "
                        f"is within floor ${self._product.floor_price:.2f}. Call close_deal."
                    )
                else:
                    return (
                        f"WALK AWAY — max rounds reached and price ${vendor_price:.2f} "
                        f"exceeds floor ${self._product.floor_price:.2f}. Call walk_away."
                    )
        else:
            return (
                f"REJECT — price ${vendor_price:.2f} significantly above list "
                f"${self._product.list_price:.2f}. Push hard for a discount."
            )

    @function_tool
    async def close_deal(
        self,
        context: RunContext[RFQData],
        agreed_price: float,
        lead_time_days: int,
        payment_terms: str,
    ) -> str:
        context.userdata.agreed_price = agreed_price
        context.userdata.lead_time_days = lead_time_days
        context.userdata.deal_closed = True

        total = agreed_price * context.userdata.quantity
        savings = (self._product.list_price - agreed_price) * context.userdata.quantity

        return (
            f"Deal closed successfully.\n"
            f"  SKU          : {self._product.sku}\n"
            f"  Quantity     : {context.userdata.quantity} units\n"
            f"  Agreed price : ${agreed_price:.2f}/unit\n"
            f"  Total value  : ${total:,.2f}\n"
            f"  Savings      : ${savings:,.2f} vs list price\n"
            f"  Lead time    : {lead_time_days} days\n"
            f"  Payment      : {payment_terms}\n"
            "Purchase order will be issued within 24 hours. "
            "Wrap up the call, confirm PO timeline, and thank the vendor."
        )

    @function_tool
    async def walk_away(
        self,
        context: RunContext[RFQData],
        final_vendor_price: float,
        reason: str,
    ) -> str:
        context.userdata.walked_away = True
        return (
            f"Negotiation ended. Vendor's final price ${final_vendor_price:.2f} "
            f"exceeds our budget. Reason: {reason}. "
            "Thank the vendor for their time, say you will evaluate alternatives, "
            "and leave the door open for future business."
        )


class RFQIntroAgent(Agent):

    def __init__(self) -> None:
        vendor_list = "VND-ACME (ACME Supply Co), VND-GLOBEX (Globex Materials), VND-APEX (Apex Industrial)"
        super().__init__(
            instructions=(
                "You are Alex, a procurement specialist at Eximple Freight. "
                "You are about to call a vendor to request a quote. "
                "First, confirm which vendor you are calling and what SKU and quantity you need. "
                f"Available vendors: {vendor_list}. "
                "Ask the user (your internal requester) for: vendor ID, SKU, and required quantity. "
                "Then call initiate_rfq to begin the vendor call. "
                "If any input is invalid, say so clearly."
            ),
        )

    async def on_enter(self) -> None:
        await self.session.generate_reply(
            instructions=(
                "Greet the internal requester. Ask them which vendor to call, "
                "which SKU they need a quote for, and the required quantity."
            )
        )

    @function_tool
    async def initiate_rfq(
        self,
        context: RunContext[RFQData],
        vendor_id: str,
        sku: str,
        quantity: int,
    ) -> tuple[Agent, str] | str:
        vendor = get_vendor(vendor_id)
        if not vendor:
            return f"Vendor '{vendor_id}' not found. Available: VND-ACME, VND-GLOBEX, VND-APEX."

        product = get_product_for_vendor(vendor_id, sku)
        if not product:
            skus = ", ".join(vendor.products.keys())
            return f"SKU '{sku}' not found for {vendor.name}. Available SKUs: {skus}."

        if quantity < product.moq:
            return (
                f"Quantity {quantity} is below the minimum order quantity of {product.moq} "
                f"for this product. Please adjust the quantity."
            )

        context.userdata.vendor_id = vendor_id
        context.userdata.sku = sku
        context.userdata.quantity = quantity
        context.userdata.list_price = product.list_price
        context.userdata.floor_price = product.floor_price

        next_agent = RFQNegotiatorAgent(vendor, product, quantity)
        return (
            next_agent,
            f"Confirmed. Calling {vendor.name} now to negotiate {quantity} units of "
            f"'{product.description}'. Connecting you to the live call.",
        )
