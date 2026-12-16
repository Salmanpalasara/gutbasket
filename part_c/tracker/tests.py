"""Tests for Part C Order Tracking & Customer Support Tool."""

from datetime import datetime, timedelta
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Order, Ticket
from .services import build_suggested_reply, get_flagged_data, search_customer_orders


class TrackerTests(TestCase):
    def setUp(self):
        self.now = timezone.make_aware(datetime(2026, 12, 12, 9, 0, 0))
        # Customer 1: 2 orders (older shipped >7d ago, newer packed)
        self.o1 = Order.objects.create(
            order_id="DB10231",
            customer_phone="9876500011",
            customer_name="Asha R",
            created_at=self.now - timedelta(days=22),
            status="shipped",
            courier="Delhivery",
            awb="DL883201",
            pincode="560034",
            items="Cold Brew 6-pack x1",
            total=540,
        )
        self.o2 = Order.objects.create(
            order_id="DB10233",
            customer_phone="9876500011",
            customer_name="Asha R",
            created_at=self.now - timedelta(days=17),
            status="packed",
            courier="",
            awb="",
            pincode="560034",
            items="Instant Coffee x3",
            total=747,
        )
        # Customer 2: recent shipped (<7d) and delivered
        self.o3 = Order.objects.create(
            order_id="DB10232",
            customer_phone="9876500022",
            customer_name="Rohit K",
            created_at=self.now - timedelta(days=2),
            status="shipped",
            courier="BlueDart",
            awb="BD772110",
            pincode="400050",
            items="Beans 250g x2",
            total=798,
        )
        # Customer 3: returned
        self.o4 = Order.objects.create(
            order_id="DB10234",
            customer_phone="9876500033",
            customer_name="Meera S",
            created_at=self.now - timedelta(days=24),
            status="returned",
            courier="Delhivery",
            awb="DL883355",
            pincode="110017",
            items="Cold Brew 6-pack x1",
            total=540,
        )

        # Open tickets: Asha has 2 open tickets (Flag 2), Meera has 1
        self.t1 = Ticket.objects.create(
            ticket_id="T501",
            customer_phone="9876500011",
            created_at=self.now - timedelta(days=5),
            channel="whatsapp",
            message="where is my order??",
            status="open",
        )
        self.t2 = Ticket.objects.create(
            ticket_id="T503",
            customer_phone="9876500011",
            created_at=self.now - timedelta(days=1),
            channel="email",
            message="still waiting",
            status="open",
        )
        self.t3 = Ticket.objects.create(
            ticket_id="T502",
            customer_phone="9876500033",
            created_at=self.now - timedelta(days=4),
            channel="email",
            message="refund please",
            status="open",
        )

    def test_search_by_phone_order_id_and_awb_newest_first(self):
        # Search by Order ID DB10231 should return BOTH of Asha's orders, newest first (DB10233 then DB10231)
        res_order = search_customer_orders("DB10231")
        self.assertEqual([o.order_id for o in res_order["orders"]], ["DB10233", "DB10231"])
        self.assertEqual(res_order["matched_ids"], {"DB10231"})

        # Search by AWB DL883201 (case-insensitive) should also return all of Asha's orders newest first
        res_awb = search_customer_orders("dl883201")
        self.assertEqual([o.order_id for o in res_awb["orders"]], ["DB10233", "DB10231"])

        # Search by phone
        res_phone = search_customer_orders("9876500011")
        self.assertEqual(len(res_phone["orders"]), 2)

    def test_flags_delayed_and_multi_tickets(self):
        flags = get_flagged_data(now=self.now)
        self.assertEqual(flags["delayed_order_ids"], {"DB10231"})
        self.assertEqual(flags["multi_ticket_map"], {"9876500011": 2})

    def test_suggested_replies_cover_all_statuses(self):
        self.assertIn("packed", build_suggested_reply(self.o2).lower())
        self.assertIn("BD772110", build_suggested_reply(self.o3, delayed=False))
        self.assertIn("over 7 days ago", build_suggested_reply(self.o1, delayed=True))
        self.assertIn("returned", build_suggested_reply(self.o4).lower())

    def test_dashboard_and_ticket_reply_edit_flow(self):
        client = Client()
        resp = client.get(reverse("dashboard") + "?q=DB10231")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "DB10233")
        self.assertContains(resp, "DB10231")

        # Edit and send reply for T502
        reply_url = reverse("send_ticket_reply", args=["T502"])
        post_resp = client.post(reply_url, {"reply_text": "Custom edited refund confirmation sent."})
        self.assertEqual(post_resp.status_code, 302)

        t502 = Ticket.objects.get(ticket_id="T502")
        self.assertEqual(t502.status, "closed")
        self.assertEqual(t502.reply_text, "Custom edited refund confirmation sent.")
