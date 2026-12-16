"""Business logic for order search, suggested replies, and support priority flags."""

from datetime import datetime, timedelta
from django.db.models import Count, Q
from django.utils import timezone

from .models import Order, Ticket

DELAYED_SHIPPED_DAYS = 7


def is_order_delayed(order: Order, now: datetime | None = None) -> bool:
    """Return True if an order was shipped more than 7 days ago and is still not delivered."""
    if order.status != "shipped":
        return False
    ref_now = now or timezone.now()
    return order.created_at < (ref_now - timedelta(days=DELAYED_SHIPPED_DAYS))


def search_customer_orders(query: str) -> dict:
    """Look up by phone, order_id, or AWB and return all orders for matched customer(s), newest first."""
    q = query.strip()
    if not q:
        return {"orders": [], "matched_ids": set(), "searched": False}

    direct_matches = list(
        Order.objects.filter(
            Q(customer_phone=q) | Q(order_id__iexact=q) | Q(awb__iexact=q)
        )
    )
    if not direct_matches:
        return {"orders": [], "matched_ids": set(), "searched": True}

    matched_ids = {o.order_id for o in direct_matches}
    customer_phones = {o.customer_phone for o in direct_matches}

    all_customer_orders = list(
        Order.objects.filter(customer_phone__in=customer_phones).order_by("-created_at")
    )
    return {
        "orders": all_customer_orders,
        "matched_ids": matched_ids,
        "searched": True,
    }


def build_suggested_reply(order: Order | None, delayed: bool = False) -> str:
    """Generate an editable support reply tailored to the customer's latest order status."""
    if order is None:
        return (
            "Hi! Thank you for contacting Daily Brew Support. "
            "Could you please share your Order ID (e.g., DB10231) so we can look up your shipment right away?"
        )

    name = order.customer_name or "there"
    if order.status == "packed":
        return (
            f"Hi {name}, your Daily Brew order {order.order_id} ({order.items}) is currently packed "
            "at our warehouse and will be handed over to our courier partner within 1–2 business days. "
            "We'll share your AWB tracking link as soon as it is dispatched!"
        )
    if order.status == "shipped":
        courier = order.courier or "our courier partner"
        awb = order.awb or "pending"
        if delayed:
            return (
                f"Hi {name}, we sincerely apologize for the delay on your order {order.order_id} ({order.items}). "
                f"It was shipped via {courier} (AWB: {awb}) over 7 days ago. "
                f"We have escalated this with {courier} for priority delivery and will update you within 24 hours."
            )
        return (
            f"Hi {name}, your Daily Brew order {order.order_id} ({order.items}) is on the way via {courier} "
            f"(AWB: {awb}). Standard delivery takes 3–7 business days depending on pin code {order.pincode}."
        )
    if order.status == "delivered":
        courier = order.courier or "our courier partner"
        awb = order.awb or "N/A"
        return (
            f"Hi {name}, our courier ({courier}, AWB: {awb}) shows your order {order.order_id} ({order.items}) "
            "as delivered. If you have not received the package or if any bottle arrived damaged, "
            "please reply here (with a photo if damaged) and we will arrange an immediate replacement or refund."
        )
    if order.status == "returned":
        courier = order.courier or "our courier partner"
        return (
            f"Hi {name}, your order {order.order_id} ({order.items}) was returned to our warehouse by {courier}. "
            f"Would you prefer a free reshipment to pin code {order.pincode} or a full refund of ₹{order.total}?"
        )

    return f"Hi {name}, we are checking the status of your order {order.order_id} and will update you shortly."


def get_flagged_data(now: datetime | None = None) -> dict:
    """Compute Flag 1 (delayed shipped >7 days) and Flag 2 (customers with >1 open ticket)."""
    ref_now = now or timezone.now()
    cutoff = ref_now - timedelta(days=DELAYED_SHIPPED_DAYS)

    delayed_orders = list(
        Order.objects.filter(status="shipped", created_at__lt=cutoff).order_by("created_at")
    )

    multi_ticket_rows = list(
        Ticket.objects.filter(status="open")
        .values("customer_phone")
        .annotate(open_count=Count("ticket_id"))
        .filter(open_count__gt=1)
        .order_by("-open_count", "customer_phone")
    )
    multi_ticket_map = {row["customer_phone"]: row["open_count"] for row in multi_ticket_rows}

    return {
        "delayed_orders": delayed_orders,
        "delayed_order_ids": {o.order_id for o in delayed_orders},
        "multi_ticket_customers": multi_ticket_rows,
        "multi_ticket_map": multi_ticket_map,
    }


def get_open_tickets_enriched(multi_ticket_map: dict[str, int], now: datetime | None = None) -> list[dict]:
    """Attach each open ticket's customer latest order, delay flag, multi-ticket flag, and suggested reply."""
    open_tickets = list(Ticket.objects.filter(status="open").order_by("-created_at"))
    phones = {t.customer_phone for t in open_tickets}

    latest_order_by_phone: dict[str, Order] = {}
    if phones:
        for order in Order.objects.filter(customer_phone__in=phones).order_by("-created_at"):
            if order.customer_phone not in latest_order_by_phone:
                latest_order_by_phone[order.customer_phone] = order

    enriched = []
    for ticket in open_tickets:
        latest_order = latest_order_by_phone.get(ticket.customer_phone)
        delayed = is_order_delayed(latest_order, now=now) if latest_order else False
        open_count = multi_ticket_map.get(ticket.customer_phone, 1)
        enriched.append({
            "ticket": ticket,
            "latest_order": latest_order,
            "is_delayed": delayed,
            "open_ticket_count": open_count,
            "has_multiple_open_tickets": open_count > 1,
            "suggested_reply": build_suggested_reply(latest_order, delayed=delayed),
        })
    return enriched
