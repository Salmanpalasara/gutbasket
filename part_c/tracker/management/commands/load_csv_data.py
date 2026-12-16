"""Import orders.csv and tickets.csv into SQLite using bulk_create."""

import csv
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from tracker.models import Order, Ticket


class Command(BaseCommand):
    help = "Load orders.csv and tickets.csv into SQLite database"

    def handle(self, *args, **options):
        data_dir = Path(settings.BASE_DIR) / "data"
        orders_path = data_dir / "orders.csv"
        tickets_path = data_dir / "tickets.csv"

        tz = timezone.get_current_timezone()

        Order.objects.all().delete()
        Ticket.objects.all().delete()

        order_objs = []
        with open(orders_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                dt = timezone.make_aware(datetime.fromisoformat(row["created_at"]), tz)
                order_objs.append(
                    Order(
                        order_id=row["order_id"].strip(),
                        customer_phone=row["customer_phone"].strip(),
                        customer_name=row["customer_name"].strip(),
                        created_at=dt,
                        status=row["status"].strip().lower(),
                        courier=row["courier"].strip(),
                        awb=row["awb"].strip(),
                        pincode=row["pincode"].strip(),
                        items=row["items"].strip(),
                        total=int(row["total"]),
                    )
                )
        Order.objects.bulk_create(order_objs, batch_size=500)

        ticket_objs = []
        with open(tickets_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                dt = timezone.make_aware(datetime.fromisoformat(row["created_at"]), tz)
                ticket_objs.append(
                    Ticket(
                        ticket_id=row["ticket_id"].strip(),
                        customer_phone=row["customer_phone"].strip(),
                        created_at=dt,
                        channel=row["channel"].strip(),
                        message=row["message"].strip(),
                        status=row["status"].strip().lower(),
                    )
                )
        Ticket.objects.bulk_create(ticket_objs, batch_size=500)

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded {len(order_objs)} orders and {len(ticket_objs)} tickets into SQLite."
            )
        )
