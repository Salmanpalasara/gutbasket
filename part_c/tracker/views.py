"""Views for the Daily Brew internal order tracking & customer support dashboard."""

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Order, Ticket
from .services import get_flagged_data, get_open_tickets_enriched, is_order_delayed, search_customer_orders


def dashboard(request):
    query = request.GET.get("q", "").strip()
    now = timezone.now()

    search_result = search_customer_orders(query)
    flags = get_flagged_data(now=now)
    open_tickets = get_open_tickets_enriched(flags["multi_ticket_map"], now=now)
    closed_tickets = list(Ticket.objects.filter(status="closed").order_by("-replied_at", "-created_at")[:15])

    search_orders_with_flags = [
        {"order": o, "is_delayed": is_order_delayed(o, now=now), "is_matched": o.order_id in search_result["matched_ids"]}
        for o in search_result["orders"]
    ]

    context = {
        "query": query,
        "searched": search_result["searched"],
        "search_orders": search_orders_with_flags,
        "open_tickets": open_tickets,
        "closed_tickets": closed_tickets,
        "delayed_orders": flags["delayed_orders"],
        "delayed_count": len(flags["delayed_orders"]),
        "multi_ticket_customers": flags["multi_ticket_customers"],
        "multi_ticket_count": len(flags["multi_ticket_customers"]),
        "total_orders": Order.objects.count(),
        "open_ticket_count": len(open_tickets),
    }
    return render(request, "tracker/dashboard.html", context)


@require_POST
def send_ticket_reply(request, ticket_id: str):
    ticket = get_object_or_404(Ticket, ticket_id=ticket_id)
    reply_text = request.POST.get("reply_text", "").strip()
    if not reply_text:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "error": "Reply text cannot be empty."}, status=400)
        messages.error(request, "Reply text cannot be empty.")
        return redirect("dashboard")

    ticket.reply_text = reply_text
    ticket.replied_at = timezone.now()
    ticket.status = "closed"
    ticket.save(update_fields=["reply_text", "replied_at", "status"])

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "ticket_id": ticket.ticket_id})

    messages.success(request, f"Reply sent and ticket {ticket.ticket_id} marked resolved.")
    return redirect("dashboard")
