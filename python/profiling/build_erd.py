"""Generate reports/erd.png from the validated Phase 01 schema.

The diagram shows only the six source tables and relationships observed/validated
against data/raw. It is drawn with Matplotlib so it can be regenerated without
Graphviz or a database connection.

Run:
    python python/profiling/build_erd.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = PROJECT_ROOT / "reports" / "erd.png"

CANVAS_W = 30.6
CANVAS_H = 15.6
HEADER_H = 0.88
ROW_H = 0.34

COLORS = {
    "background": "#F5F7FB",
    "text": "#1E293B",
    "muted": "#64748B",
    "line": "#334155",
    "note_fill": "#EEF2F7",
    "note_edge": "#CBD5E1",
    "sessions": "#1F4E79",
    "pageviews": "#2B6F8A",
    "orders": "#1D6F55",
    "order_items": "#9A5B13",
    "refunds": "#A23B3B",
    "products": "#68489A",
}

BADGE_STYLES = {
    "PK": ("#F4C95D", "#3B2F0B"),
    "FK": ("#3B82F6", "#FFFFFF"),
    "UQ": ("#0D9488", "#FFFFFF"),
    "FK,UQ": ("#2563EB", "#FFFFFF"),
    "LK": ("#8B5CF6", "#FFFFFF"),
}

# (column name, compact logical type, badge or None)
TABLES: dict[str, dict[str, Any]] = {
    "products": {
        "title": "products",
        "subtitle": "4 rows  ·  grain: 1 row per product",
        "color": COLORS["products"],
        "x": 13.10,
        "y_top": 13.15,
        "width": 4.75,
        "columns": [
            ("product_id", "INT", "PK"),
            ("created_at", "TIMESTAMP", None),
            ("product_name", "VARCHAR", None),
        ],
    },
    "website_sessions": {
        "title": "website_sessions",
        "subtitle": "472,871 rows  ·  grain: 1 row per session",
        "color": COLORS["sessions"],
        "x": 0.25,
        "y_top": 9.05,
        "width": 4.70,
        "columns": [
            ("website_session_id", "INT", "PK"),
            ("created_at", "TIMESTAMP", None),
            ("user_id", "INT", "LK"),
            ("is_repeat_session", "FLAG 0/1", None),
            ("utm_source", "VARCHAR", None),
            ("utm_campaign", "VARCHAR", None),
            ("utm_content", "VARCHAR", None),
            ("device_type", "VARCHAR", None),
            ("http_referer", "VARCHAR", None),
        ],
    },
    "website_pageviews": {
        "title": "website_pageviews",
        "subtitle": "1,188,124 rows  ·  grain: 1 row per pageview event",
        "color": COLORS["pageviews"],
        "x": 6.85,
        "y_top": 9.40,
        "width": 4.10,
        "columns": [
            ("website_pageview_id", "INT", "PK"),
            ("created_at", "TIMESTAMP", None),
            ("website_session_id", "INT", "FK"),
            ("pageview_url", "VARCHAR", None),
        ],
    },
    "orders": {
        "title": "orders",
        "subtitle": "32,313 rows  ·  grain: 1 row per order",
        "color": COLORS["orders"],
        "x": 12.75,
        "y_top": 8.85,
        "width": 4.75,
        "columns": [
            ("order_id", "INT", "PK"),
            ("created_at", "TIMESTAMP", None),
            ("website_session_id", "INT", "FK,UQ"),
            ("user_id", "INT", "LK"),
            ("primary_product_id", "INT", "FK"),
            ("items_purchased", "TINYINT", None),
            ("price_usd", "DEC(10,2)", None),
            ("cogs_usd", "DEC(10,2)", None),
        ],
    },
    "order_items": {
        "title": "order_items",
        "subtitle": "40,025 rows  ·  grain: 1 row per product line in an order",
        "color": COLORS["order_items"],
        "x": 19.30,
        "y_top": 8.55,
        "width": 4.70,
        "columns": [
            ("order_item_id", "INT", "PK"),
            ("created_at", "TIMESTAMP", None),
            ("order_id", "INT", "FK"),
            ("product_id", "INT", "FK"),
            ("is_primary_item", "FLAG 0/1", None),
            ("price_usd", "DEC(10,2)", None),
            ("cogs_usd", "DEC(10,2)", None),
        ],
    },
    "order_item_refunds": {
        "title": "order_item_refunds",
        "subtitle": "1,731 rows  ·  grain: 1 row per refund event",
        "color": COLORS["refunds"],
        "x": 25.80,
        "y_top": 8.45,
        "width": 4.50,
        "columns": [
            ("order_item_refund_id", "INT", "PK"),
            ("created_at", "TIMESTAMP", None),
            ("order_item_id", "INT", "FK"),
            ("order_id", "INT", "FK"),
            ("refund_amount_usd", "DEC(10,2)", None),
        ],
    },
}


def draw_badge(ax: plt.Axes, x: float, y_center: float, label: str) -> None:
    fill, text_color = BADGE_STYLES[label]
    width = 0.40 if label == "PK" else 0.54 if label in {"FK", "UQ", "LK"} else 0.68
    height = 0.22
    patch = FancyBboxPatch(
        (x, y_center - height / 2),
        width,
        height,
        boxstyle="round,pad=0,rounding_size=0.045",
        linewidth=0,
        facecolor=fill,
        zorder=5,
    )
    ax.add_patch(patch)
    ax.text(
        x + width / 2,
        y_center,
        label,
        ha="center",
        va="center",
        fontsize=6.3,
        fontweight="bold",
        color=text_color,
        zorder=6,
    )


def draw_table(ax: plt.Axes, spec: dict[str, Any]) -> dict[str, float]:
    x0 = spec["x"]
    width = spec["width"]
    y1 = spec["y_top"]
    columns = spec["columns"]
    height = HEADER_H + ROW_H * len(columns)
    y0 = y1 - height
    color = spec["color"]

    # Soft shadow
    ax.add_patch(
        FancyBboxPatch(
            (x0 + 0.05, y0 - 0.06),
            width,
            height,
            boxstyle="round,pad=0,rounding_size=0.14",
            linewidth=0,
            facecolor="#0F172A",
            alpha=0.10,
            zorder=1,
        )
    )
    # White card
    ax.add_patch(
        FancyBboxPatch(
            (x0, y0),
            width,
            height,
            boxstyle="round,pad=0,rounding_size=0.14",
            linewidth=1.7,
            edgecolor=color,
            facecolor="#FFFFFF",
            zorder=2,
        )
    )
    # Header band
    ax.add_patch(
        FancyBboxPatch(
            (x0 + 0.035, y1 - HEADER_H + 0.025),
            width - 0.07,
            HEADER_H - 0.045,
            boxstyle="round,pad=0,rounding_size=0.11",
            linewidth=0,
            facecolor=color,
            zorder=3,
        )
    )
    ax.text(
        x0 + 0.18,
        y1 - 0.28,
        spec["title"],
        ha="left",
        va="center",
        fontsize=13.2,
        fontweight="bold",
        color="#FFFFFF",
        family="DejaVu Sans",
        zorder=4,
    )
    ax.text(
        x0 + 0.18,
        y1 - 0.62,
        spec["subtitle"],
        ha="left",
        va="center",
        fontsize=7.7,
        color="#E8F1F8",
        family="DejaVu Sans",
        zorder=4,
    )

    rows_top = y1 - HEADER_H
    for index, (column_name, column_type, badge) in enumerate(columns):
        row_top = rows_top - index * ROW_H
        y_center = row_top - ROW_H / 2
        if index % 2 == 1:
            ax.add_patch(
                plt.Rectangle(
                    (x0 + 0.035, row_top - ROW_H),
                    width - 0.07,
                    ROW_H,
                    linewidth=0,
                    facecolor="#F8FAFC",
                    zorder=3,
                )
            )
        if badge:
            draw_badge(ax, x0 + 0.13, y_center, badge)
        ax.text(
            x0 + 0.82,
            y_center,
            column_name,
            ha="left",
            va="center",
            fontsize=9.3,
            color=COLORS["text"],
            family="DejaVu Sans Mono",
            zorder=5,
        )
        ax.text(
            x0 + width - 0.14,
            y_center,
            column_type,
            ha="right",
            va="center",
            fontsize=6.9,
            color=COLORS["muted"],
            family="DejaVu Sans",
            zorder=5,
        )

    return {"x0": x0, "x1": x0 + width, "y0": y0, "y1": y1, "cx": x0 + width / 2, "cy": y0 + height / 2}


def arrow(
    ax: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    color: str = COLORS["line"],
    linewidth: float = 1.8,
    linestyle: str = "-",
    zorder: int = 4,
) -> None:
    patch = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=13,
        linewidth=linewidth,
        linestyle=linestyle,
        color=color,
        shrinkA=0,
        shrinkB=0,
        zorder=zorder,
    )
    ax.add_patch(patch)


def label(
    ax: plt.Axes,
    x: float,
    y: float,
    text: str,
    fontsize: float = 8.6,
    ha: str = "center",
    color: str = COLORS["text"],
    weight: str = "normal",
    rotation: float = 0,
) -> None:
    ax.text(
        x,
        y,
        text,
        ha=ha,
        va="center",
        fontsize=fontsize,
        color=color,
        fontweight=weight,
        rotation=rotation,
        family="DejaVu Sans",
        zorder=7,
        bbox={"facecolor": COLORS["background"], "edgecolor": "none", "pad": 0.8, "alpha": 0.92},
    )


def build_erd(output_path: Path = OUTPUT_PATH) -> None:
    fig, ax = plt.subplots(figsize=(24, 12.24), dpi=200)
    fig.patch.set_facecolor(COLORS["background"])
    ax.set_facecolor(COLORS["background"])
    ax.set_xlim(0, CANVAS_W)
    ax.set_ylim(0, CANVAS_H)
    ax.axis("off")

    # Title
    ax.text(
        0.25,
        15.22,
        "E-commerce Web Analytics — Entity Relationship Diagram (ERD)",
        ha="left",
        va="center",
        fontsize=21,
        fontweight="bold",
        color="#0F172A",
        family="DejaVu Sans",
    )
    ax.text(
        0.25,
        14.77,
        "Six source tables  ·  1,735,068 rows  ·  36 columns  ·  keys, grain and observed cardinalities validated against data/raw (Phase 01)",
        ha="left",
        va="center",
        fontsize=10.2,
        color="#475569",
        family="DejaVu Sans",
    )

    bounds = {name: draw_table(ax, spec) for name, spec in TABLES.items()}
    s = bounds["website_sessions"]
    pv = bounds["website_pageviews"]
    o = bounds["orders"]
    oi = bounds["order_items"]
    r = bounds["order_item_refunds"]
    p = bounds["products"]

    # website_sessions 1 : 1..7 observed website_pageviews
    y_sp = 8.18
    arrow(ax, (s["x1"], y_sp), (pv["x0"], y_sp))
    label(ax, (s["x1"] + pv["x0"]) / 2, y_sp + 0.28, "1 : 1..7 observed")

    # website_sessions 1 : 0..1 orders (website_session_id is unique in orders)
    y_so = 6.32
    arrow(ax, (s["x1"], y_so), (o["x0"], y_so))
    label(ax, (s["x1"] + o["x0"]) / 2, y_so + 0.28, "1 : 0..1   (orders.website_session_id is UNIQUE)")

    # products 1 : 0..N primary orders
    x_po = o["cx"]
    arrow(ax, (x_po, p["y0"]), (x_po, o["y1"]))
    label(ax, x_po + 0.16, 10.05, "1 : 0..N", ha="left", weight="bold")
    label(ax, x_po + 0.16, 9.76, "primary_product_id", ha="left", fontsize=8.0, color=COLORS["muted"])

    # products 1 : 0..N order items (routed above orders)
    route_x = oi["cx"]
    ax.plot([p["x1"], route_x], [12.10, 12.10], color=COLORS["line"], linewidth=1.8, zorder=4)
    arrow(ax, (route_x, 12.10), (route_x, oi["y1"]))
    label(ax, (p["x1"] + route_x) / 2, 12.38, "1 : 0..N order items  (product_id)", weight="bold")

    # orders 1 : 1..2 observed order items
    y_oi = 7.12
    arrow(ax, (o["x1"], y_oi), (oi["x0"], y_oi))
    label(ax, (o["x1"] + oi["x0"]) / 2, y_oi + 0.28, "1 : 1..2 observed")

    # order items 1 : 0..1 observed refunds
    y_ir = 7.12
    arrow(ax, (oi["x1"], y_ir), (r["x0"], y_ir))
    label(ax, (oi["x1"] + r["x0"]) / 2, y_ir + 0.28, "1 : 0..1 observed")

    # Redundant FK: order_item_refunds.order_id -> orders.order_id (validated consistent)
    route_y = 2.72
    ax.plot([o["x0"] + 1.25, o["x0"] + 1.25], [o["y0"], route_y], color="#64748B", linewidth=1.4, linestyle="--", zorder=3)
    ax.plot([o["x0"] + 1.25, r["cx"]], [route_y, route_y], color="#64748B", linewidth=1.4, linestyle="--", zorder=3)
    arrow(ax, (r["cx"], route_y), (r["cx"], r["y0"]), color="#64748B", linewidth=1.4, linestyle="--")
    label(
        ax,
        (o["x0"] + 1.25 + r["cx"]) / 2,
        route_y + 0.20,
        "redundant FK: order_item_refunds.order_id → orders.order_id  (0 mismatches with the refunded item's order)",
        fontsize=8.0,
        color="#475569",
    )

    # Notes panel
    note_x, note_y, note_w, note_h = 0.25, 0.20, CANVAS_W - 0.5, 1.92
    ax.add_patch(
        FancyBboxPatch(
            (note_x, note_y),
            note_w,
            note_h,
            boxstyle="round,pad=0,rounding_size=0.12",
            linewidth=1.0,
            edgecolor=COLORS["note_edge"],
            facecolor=COLORS["note_fill"],
            zorder=2,
        )
    )
    ax.text(
        note_x + 0.18,
        note_y + note_h - 0.28,
        "KEY  /  LEGEND",
        ha="left",
        va="center",
        fontsize=8.3,
        fontweight="bold",
        color="#334155",
        zorder=5,
    )
    legend_x = note_x + 1.55
    for badge, meaning in [
        ("PK", "primary key"),
        ("FK", "foreign key"),
        ("UQ", "unique constraint"),
        ("LK", "logical customer key (user_id)"),
    ]:
        draw_badge(ax, legend_x, note_y + note_h - 0.28, badge)
        legend_width = 0.40 if badge == "PK" else 0.54
        ax.text(
            legend_x + legend_width + 0.08,
            note_y + note_h - 0.28,
            f"= {meaning}",
            ha="left",
            va="center",
            fontsize=7.9,
            color="#334155",
            zorder=5,
        )
        legend_x += legend_width + 0.18 + len(meaning) * 0.088 + 0.28

    notes = [
        "Logical customer key: user_id is shared by website_sessions and orders (0 mismatches); no users source table exists, so a customer dimension must be derived.",
        "Cardinalities show observed ranges in this snapshot. Physical tables support wider ranges in principle (e.g., 1 order item → 0..N refund events, 1 order → 0..N items).",
        "Grain warning: order_items.price_usd / cogs_usd are unit line amounts; orders.price_usd / cogs_usd are order totals. Never sum both grains in one metric.",
        "Products: product 4 (The Hudson River Mini bear) is sold as an add-on from 2014-02-05, while its own product page first appears on 2014-12-05 (not a data error).",
    ]
    for i, text in enumerate(notes):
        ax.text(
            note_x + 0.18,
            note_y + note_h - 0.62 - i * 0.29,
            "•  " + text,
            ha="left",
            va="center",
            fontsize=7.9,
            color="#334155",
            zorder=5,
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    fig.savefig(output_path, dpi=200, facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    print(f"Wrote ERD to {output_path}")


if __name__ == "__main__":
    build_erd()
