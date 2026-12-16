"""Generate realistic orders.csv (~1,000 rows) and tickets.csv starting from the assignment samples."""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent

SAMPLE_ORDERS = [
    ["DB10231", "9876500011", "Asha R", "2026-11-20T10:12:00", "shipped", "Delhivery", "DL883201", "560034", "Cold Brew 6-pack x1", 540],
    ["DB10232", "9876500022", "Rohit K", "2026-11-21T14:40:00", "delivered", "BlueDart", "BD772110", "400050", "Beans 250g x2", 798],
    ["DB10233", "9876500011", "Asha R", "2026-11-25T09:05:00", "packed", "", "", "560034", "Instant Coffee x3", 747],
    ["DB10234", "9876500033", "Meera S", "2026-11-18T18:22:00", "returned", "Delhivery", "DL883355", "110017", "Cold Brew 6-pack x1", 540],
]

SAMPLE_TICKETS = [
    ["T501", "9876500011", "2026-11-26T11:00:00", "whatsapp", "where is my order??", "open"],
    ["T502", "9876500033", "2026-11-26T12:30:00", "email", "I never got my coffee, refund please", "open"],
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ananya", "Diya", "Isha",
    "Kavya", "Meera", "Neha", "Pooja", "Priya", "Riya", "Rohan", "Siddharth", "Tanvi", "Vikram",
    "Nikhil", "Karan", "Sneha", "Shreya", "Varun", "Dev", "Nandini", "Manish", "Swati", "Rahul",
]
LAST_INITIALS = list("ABCDEFGHJKLMNPRSTV")

PINCODES = ["560034", "560038", "400050", "400001", "110017", "110001", "500081", "600020", "411004", "700019"]
COURIERS = [
    ("Delhivery", "DL"),
    ("BlueDart", "BD"),
    ("Xpressbees", "XB"),
    ("Shadowfax", "SF"),
]
PRODUCTS = [
    ("Cold Brew 6-pack", 540),
    ("Hazelnut Cold Brew 6-pack", 570),
    ("Beans 250g", 399),
    ("Instant Coffee", 249),
]
STATUS_WEIGHTS = ["delivered", "delivered", "delivered", "shipped", "packed", "returned"]
CHANNELS = ["whatsapp", "email", "web_chat"]

TICKET_MESSAGES = {
    "packed": [
        "Hi, when will my order be dispatched?",
        "Order placed days ago, still showing packed. Update please.",
        "Can I change my delivery address before it ships?",
    ],
    "shipped": [
        "Where is my order? Tracking hasn't moved.",
        "My coffee hasn't arrived yet, please check with courier.",
        "AWB shows in transit for days, urgent update needed!",
    ],
    "delivered": [
        "App says delivered but I didn't receive the package.",
        "One bottle in my cold brew pack was leaking on delivery.",
        "Need invoice copy for my delivered order.",
    ],
    "returned": [
        "Order was returned to origin, when do I get my refund?",
        "Courier never called and marked it returned. Please resend or refund.",
    ],
}


def generate() -> None:
    rng = random.Random(42)
    base_now = datetime(2026, 12, 12, 9, 0, 0)

    # Create a pool of ~420 customers so many customers have multiple orders.
    customers = [
        ("9876500011", "Asha R", "560034"),
        ("9876500022", "Rohit K", "400050"),
        ("9876500033", "Meera S", "110017"),
    ]
    used_phones = {c[0] for c in customers}
    for i in range(420):
        while True:
            phone = f"98{rng.randint(10000000, 99999999)}"
            if phone not in used_phones:
                used_phones.add(phone)
                break
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_INITIALS)}"
        pincode = rng.choice(PINCODES)
        customers.append((phone, name, pincode))

    orders = list(SAMPLE_ORDERS)
    used_awbs = {row[6] for row in orders if row[6]}

    # Track each customer's latest order for realistic ticket generation.
    latest_order_by_phone: dict[str, tuple[str, str]] = {}
    for row in orders:
        latest_order_by_phone[row[1]] = (row[3], row[4])

    total_orders = 1000
    for idx in range(len(SAMPLE_ORDERS), total_orders):
        order_id = f"DB{10231 + idx}"
        phone, name, pincode = rng.choice(customers)
        days_ago = rng.randint(0, 35)
        seconds_offset = rng.randint(0, 86399)
        created_dt = base_now - timedelta(days=days_ago, seconds=seconds_offset)
        created_at = created_dt.strftime("%Y-%m-%dT%H:%M:%S")

        status = rng.choice(STATUS_WEIGHTS)
        if status == "packed":
            courier, awb = "", ""
        else:
            courier, prefix = rng.choice(COURIERS)
            while True:
                awb = f"{prefix}{rng.randint(100000, 999999)}"
                if awb not in used_awbs:
                    used_awbs.add(awb)
                    break

        product_name, unit_price = rng.choice(PRODUCTS)
        qty = rng.randint(1, 3)
        items = f"{product_name} x{qty}"
        total = unit_price * qty

        orders.append([order_id, phone, name, created_at, status, courier, awb, pincode, items, total])
        prev = latest_order_by_phone.get(phone)
        if prev is None or created_at > prev[0]:
            latest_order_by_phone[phone] = (created_at, status)

    orders_path = DATA_DIR / "orders.csv"
    with open(orders_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["order_id", "customer_phone", "customer_name", "created_at", "status", "courier", "awb", "pincode", "items", "total"])
        writer.writerows(orders)

    # Build tickets.csv starting from the 2 sample tickets + realistic open/closed tickets,
    # including customers with multiple open tickets (Flag 2).
    tickets = list(SAMPLE_TICKETS)
    # Give Asha R (9876500011) a second open ticket so sample data showcases Flag 2 immediately.
    tickets.append(["T503", "9876500011", "2026-12-10T15:20:00", "email", "Still waiting for my packed Instant Coffee order DB10233!", "open"])

    # Pick customers representing each of the 4 statuses.
    by_status: dict[str, list[str]] = {"packed": [], "shipped": [], "delivered": [], "returned": []}
    for phone, (_, st) in latest_order_by_phone.items():
        if phone not in ("9876500011", "9876500033"):
            by_status[st].append(phone)

    ticket_num = 504
    multi_ticket_phones = []
    for st in ("packed", "shipped", "delivered", "returned"):
        sample_phones = by_status[st][:5]
        for j, phone in enumerate(sample_phones):
            dt = (base_now - timedelta(days=rng.randint(0, 6), hours=rng.randint(1, 12))).strftime("%Y-%m-%dT%H:%M:%S")
            msg = rng.choice(TICKET_MESSAGES[st])
            t_status = "closed" if j == 4 else "open"
            tickets.append([f"T{ticket_num}", phone, dt, rng.choice(CHANNELS), msg, t_status])
            ticket_num += 1
            if j == 0 and st in ("shipped", "packed", "returned"):
                multi_ticket_phones.append((phone, st))

    # Add second open ticket for those selected customers to exercise Flag 2.
    for phone, st in multi_ticket_phones:
        dt = (base_now - timedelta(hours=rng.randint(2, 36))).strftime("%Y-%m-%dT%H:%M:%S")
        tickets.append([f"T{ticket_num}", phone, dt, "whatsapp", "Following up again — please respond ASAP!", "open"])
        ticket_num += 1

    tickets_path = DATA_DIR / "tickets.csv"
    with open(tickets_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ticket_id", "customer_phone", "created_at", "channel", "message", "status"])
        writer.writerows(tickets)

    print(f"Generated {len(orders)} orders -> {orders_path}")
    print(f"Generated {len(tickets)} tickets -> {tickets_path}")


if __name__ == "__main__":
    generate()
