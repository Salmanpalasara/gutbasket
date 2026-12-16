from django.db import models


class Order(models.Model):
    STATUS_CHOICES = [
        ("packed", "Packed"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("returned", "Returned"),
    ]

    order_id = models.CharField(max_length=20, primary_key=True)
    customer_phone = models.CharField(max_length=20, db_index=True)
    customer_name = models.CharField(max_length=120)
    created_at = models.DateTimeField(db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, db_index=True)
    courier = models.CharField(max_length=60, blank=True, default="")
    awb = models.CharField(max_length=40, blank=True, default="", db_index=True)
    pincode = models.CharField(max_length=12)
    items = models.TextField()
    total = models.IntegerField()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer_phone", "-created_at"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.order_id} ({self.customer_phone}) - {self.status}"


class Ticket(models.Model):
    STATUS_CHOICES = [
        ("open", "Open"),
        ("closed", "Closed"),
    ]

    ticket_id = models.CharField(max_length=20, primary_key=True)
    customer_phone = models.CharField(max_length=20, db_index=True)
    created_at = models.DateTimeField(db_index=True)
    channel = models.CharField(max_length=30)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, db_index=True)
    reply_text = models.TextField(blank=True, default="")
    replied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "customer_phone"]),
        ]

    def __str__(self) -> str:
        return f"{self.ticket_id} ({self.customer_phone}) - {self.status}"
