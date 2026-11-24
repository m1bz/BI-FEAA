"""Typed Excel report writer with bounded memory and native Excel charts."""

from io import BytesIO
import math
import pandas as pd
import xlsxwriter

NAMES = {
    "summary": "Summary",
    "monthly": "Monthly",
    "categories": "By Category",
    "states": "By State",
    "payments": "Payment Methods",
    "forecast": "Forecast",
    "settings": "Settings",
    "detail": "Booking Detail",
}
LABELS = {
    "paid_share_pct": "Bookings with payment (%)",
    "share_pct": "Booking share (%)",
    "revenue_share_pct": "Revenue share (%)",
    "average_revenue_per_booking": "Revenue per all bookings",
    "actual_revenue": "Historical revenue",
    "lower_95": "Lower indicative bound",
    "upper_95": "Upper indicative bound",
}


def build_excel_workbook(tables, score_low, score_high):
    output = BytesIO()
    book = xlsxwriter.Workbook(
        output,
        {
            "constant_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
        },
    )
    formats = {
        "header": book.add_format({"bold": True, "text_wrap": True}),
        "number": book.add_format({"num_format": "#,##0.00;[Red](#,##0.00)"}),
        "integer": book.add_format({"num_format": "#,##0"}),
        "percent": book.add_format({"num_format": "0.0%"}),
        "text": book.add_format({"text_wrap": True, "valign": "top"}),
        "date": book.add_format({"num_format": "yyyy-mm-dd"}),
    }
    sheets = {}
    for key, frame in tables.items():
        sheet = book.add_worksheet(NAMES[key])
        sheets[key] = sheet
        sheet.hide_gridlines(0)
        sheet.set_row(0, 30)
        for col, name in enumerate(frame.columns):
            label = LABELS.get(name, str(name).replace("_", " ").title())
            sheet.write(0, col, label, formats["header"])
            sheet.set_column(
                col, col, 42 if key == "settings" else max(18, min(30, len(label) + 2))
            )
        for row_index, row in enumerate(frame.itertuples(index=False, name=None), 1):
            for col, (name, value) in enumerate(zip(frame.columns, row)):
                if value is None or pd.isna(value):
                    continue
                if name == "pickup_date":
                    sheet.write_datetime(
                        row_index,
                        col,
                        pd.Timestamp(value).to_pydatetime(),
                        formats["date"],
                    )
                elif isinstance(value, (int, float)) or pd.api.types.is_number(value):
                    value = float(value)
                    if not math.isfinite(value):
                        continue
                    if str(name).endswith("_pct"):
                        sheet.write_number(
                            row_index, col, value / 100, formats["percent"]
                        )
                    else:
                        integer = (
                            key == "settings" and value.is_integer()
                        ) or name in {
                            "bookings",
                            "paid_bookings",
                            "transactions",
                            "booking_id",
                            "days",
                        }
                        sheet.write_number(
                            row_index,
                            col,
                            value,
                            formats["integer" if integer else "number"],
                        )
                else:
                    sheet.write_string(row_index, col, str(value), formats["text"])
            if key == "settings":
                sheet.set_row(row_index, 42)
        if len(frame):
            sheet.autofilter(0, 0, len(frame), len(frame.columns) - 1)

    chart_sheet = book.add_worksheet("Charts")

    def chart(key, fields, kind, anchor):
        frame = tables[key]
        if frame.empty:
            return
        obj = book.add_chart({"type": kind})
        for field in fields:
            col = frame.columns.get_loc(field)
            obj.add_series(
                {
                    "name": LABELS.get(field, field.replace("_", " ").title()),
                    "categories": [NAMES[key], 1, 0, len(frame), 0],
                    "values": [NAMES[key], 1, col, len(frame), col],
                }
            )
        obj.set_title(
            {
                "name": {
                    "monthly": "Monthly revenue",
                    "categories": "Bookings by category",
                    "forecast": "History and forecast",
                }[key]
            }
        )
        obj.set_y_axis({"num_format": "#,##0"})
        obj.set_size({"width": 760, "height": 380})
        chart_sheet.insert_chart(anchor, obj)

    chart("monthly", ["revenue"], "line", "A1")
    chart("categories", ["bookings"], "column", "A22")
    chart(
        "forecast",
        ["actual_revenue", "forecast_revenue", "lower_95", "upper_95"],
        "line",
        "A43",
    )
    states = tables["states"]
    if len(states):
        col = states.columns.get_loc("score")
        for criterion, value, color in [
            ("<", score_low, "#F4CCCC"),
            (">=", score_high, "#D9EAD3"),
        ]:
            sheets["states"].conditional_format(
                1,
                col,
                len(states),
                col,
                {
                    "type": "cell",
                    "criteria": criterion,
                    "value": value,
                    "format": book.add_format({"bg_color": color}),
                },
            )
        sheets["states"].conditional_format(
            1,
            col,
            len(states),
            col,
            {
                "type": "cell",
                "criteria": "between",
                "minimum": score_low,
                "maximum": score_high - 0.1,
                "format": book.add_format({"bg_color": "#FFF2CC"}),
            },
        )
    book.close()
    return output.getvalue()
