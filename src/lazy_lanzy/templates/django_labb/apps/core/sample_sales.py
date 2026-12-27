"""Illustrative sales data for the public demo. Replace with application queries."""

CHANNELS = [
    ("Online", 186, 21420),
    ("Retail", 111, 9860),
    ("Wholesale", 54, 8550),
    ("Partners", 19, 2170),
]
ORDERS = sum(row[1] for row in CHANNELS)
REVENUE = sum(row[2] for row in CHANNELS)
MONTHS = [
    ("Jan", 24700, 238),
    ("Feb", 30950, 272),
    ("Mar", 28340, 292),
    ("Apr", 37600, 314),
    ("May", 35200, 330),
    ("Jun", REVENUE, ORDERS),
]
RECENT = [
    ("AV", "Avery Vega", 1842, "Online", "Shipped", "$128.00"),
    ("KC", "Kai Chen", 1841, "Retail", "Delivered", "$86.00"),
    ("RM", "Rowan Moss", 1840, "Wholesale", "Processing", "$460.00"),
    ("NE", "Nora Ellis", 1839, "Online", "Shipped", "$74.00"),
    ("JL", "Jules Lee", 1838, "Partners", "Delivered", "$215.00"),
]


def channels():
    return [
        {
            "name": name,
            "orders": count,
            "share": round(count / ORDERS * 100),
            "revenue": f"${revenue:,}",
            "average": f"${revenue / count:.2f}",
        }
        for name, count, revenue in CHANNELS
    ]


def metric(label, icon, value, prior, pattern):
    delta = (value / prior - 1) * 100
    return {
        "label": label,
        "icon": icon,
        "value": pattern.format(value),
        "change": f"{abs(delta):.1f}%",
        "direction": "up" if delta >= 0 else "down",
    }


def chart(key, label, index, step, prefix=""):
    return {
        "key": key,
        "label": label,
        "ticks": [f"{prefix}{n * step:,}" for n in range(5, -1, -1)],
        "bars": [
            {
                "month": row[0],
                "value": f"{prefix}{row[index]:,}",
                "height": round(row[index] * 100 / (step * 5)),
            }
            for row in MONTHS
        ],
    }


def overview():
    _, previous_sales, previous_orders = MONTHS[-2]
    rows = channels()
    stops = []
    start = 0
    for index, row in enumerate(rows, 1):
        end = start + row["share"] if index < len(rows) else 100
        stops.append(f"var(--slice-{index}) {start}% {end}%")
        start = end
    statuses = [
        ("Delivered", 248),
        ("Shipped", 84),
        ("Processing", 30),
        ("Cancelled", 8),
    ]
    return {
        "metrics": [
            metric("Gross revenue", "trend", REVENUE, previous_sales, "${:,}"),
            metric("Orders", "bag", ORDERS, previous_orders, "{:,}"),
            metric(
                "Average order",
                "receipt",
                REVENUE / ORDERS,
                previous_sales / previous_orders,
                "${:.2f}",
            ),
            metric("Repeat customers", "people", 98, 106, "{:,}"),
        ],
        "charts": [
            chart("revenue", "Revenue", 1, 10000, "$"),
            chart("orders", "Orders", 2, 80),
        ],
        "channels": rows,
        "gradient": ", ".join(stops),
        "total_orders": ORDERS,
        "statuses": [(name, n, round(100 * n / ORDERS)) for name, n in statuses],
        "recent": RECENT,
    }
