"""Printable summary of the filtered car rental report."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services.exports import category_findings, report_metrics

INK = colors.HexColor("#14283d")
BLUE = colors.HexColor("#2278a4")
PALE = colors.HexColor("#edf4f8")


def build_pdf_report(base, context, forecast, method, validation, confidence="95%"):
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4, leftMargin=42, rightMargin=42, topMargin=36, bottomMargin=36,
        title="Car rental report",
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle("Report title", parent=styles["Heading1"], fontSize=24, leading=28, textColor=INK)
    body = ParagraphStyle("Report body", parent=styles["BodyText"], fontSize=10, leading=13, textColor=INK)
    small = ParagraphStyle("Report detail", parent=body, fontSize=9, leading=11)
    width = document.width - 12

    def paragraph(text, style=body):
        return Paragraph(escape(text), style)

    story = [paragraph("Car rental report", title), Spacer(1, 8)]
    filters = Table(
        [[paragraph(label, small), paragraph(value, small)] for label, value in context.items()],
        colWidths=[120, width - 120],
    )
    filters.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [PALE, colors.white]),
    ]))
    story.extend([filters, Spacer(1, 12)])

    metrics = report_metrics(base)
    indicators = [
        ("Bookings", f"{metrics['bookings']:,}"),
        ("Revenue", f"{metrics['revenue']:,.2f}"),
        ("Revenue per booking", f"{metrics['average_revenue_per_booking']:,.2f}"),
    ]
    cards = Table(
        [[Paragraph(f"{label}<br/><b>{value}</b>", body) for label, value in indicators]],
        colWidths=[width / 3] * 3,
    )
    cards.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PALE),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.extend([cards, paragraph(
        f"Payment records cover {metrics['paid_share_pct']:.1f}% of bookings in this selection. "
        "Revenue uses source units. The average includes all filtered bookings.",
        small,
    )])

    categories = base["categories"].sort_values("bookings", ascending=False)
    if not categories.empty:
        bar_width = width - 234
        maximum = categories.bookings.max()
        chart_rows = []
        for row in categories.itertuples():
            bar = Drawing(bar_width, 11)
            bar.add(Rect(0, 1, bar_width * row.bookings / maximum, 9, fillColor=BLUE, strokeColor=None))
            chart_rows.append([paragraph(row.category), bar, paragraph(f"{row.bookings:,} ({row.share_pct:.1f}%)")])
        category_chart = Table(chart_rows, colWidths=[104, bar_width + 12, 118])
        category_chart.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        story.append(KeepTogether([
            paragraph("Bookings by category", styles["Heading2"]),
            category_chart,
            *[paragraph(finding) for finding in category_findings(categories)],
        ]))

    story.append(paragraph("Revenue outlook", styles["Heading2"]))
    if forecast.empty:
        story.append(paragraph("Select an interval with at least one complete calendar month for a forecast."))
    else:
        first, last = forecast.month.iloc[0], forecast.month.iloc[-1]
        total = forecast.forecast_revenue.sum()
        band_note = f" (confidence band: {confidence})" if confidence != "No band" else " (no confidence band)"
        story.append(paragraph(f"{method} forecasts {total:,.2f} in total for {first} to {last}{band_note}."))
        story.append(paragraph(validation, small))
        if (forecast.forecast_revenue < 0).any():
            story.append(paragraph("The model produced negative values in some months.", small))

    document.build(story)
    return output.getvalue()
