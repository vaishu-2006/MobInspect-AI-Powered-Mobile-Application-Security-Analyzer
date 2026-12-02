from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from xml.sax.saxutils import escape


def build_pdf(result):
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=letter,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="MobInspect Security Report",
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="FindingTitle",
            parent=styles["Heading3"],
            textColor=colors.HexColor("#12213a"),
            spaceBefore=8,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="FindingBody",
            parent=styles["BodyText"],
            fontSize=9,
            leading=13,
            alignment=TA_LEFT,
        )
    )
    app = result["application"]
    story = [
        Paragraph("MOBINSPECT", styles["Title"]),
        Paragraph("Mobile Application Security Report", styles["Heading2"]),
        Spacer(1, 10),
    ]
    details = [
        ["Application", app["name"]],
        ["Package / bundle", app["package"]],
        ["Version", app["version"]],
        ["Platform", app["platform"]],
        ["Scan timestamp (UTC)", result["scanned_at"]],
        ["Security score", "{}/100".format(result["security_score"])],
        ["Total MobSF findings", str(result["total_findings"])],
    ]
    table = Table(details, colWidths=[1.65 * inch, 5.2 * inch], repeatRows=0)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef3fb")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#18263d")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dce4ef")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.extend([table, Spacer(1, 14), Paragraph("Finding summary", styles["Heading2"])])
    summary = [["Severity", "Count"]] + [
        [severity, str(count)] for severity, count in result["counts"].items()
    ]
    summary_table = Table(summary, colWidths=[2.5 * inch, 1 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#12213a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dce4ef")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 1), (1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend(
        [
            summary_table,
            Spacer(1, 10),
            Paragraph(
                "Score method: " + escape(result["score_method"]),
                styles["BodyText"],
            ),
            Spacer(1, 8),
            Paragraph("Detailed MobSF findings", styles["Heading2"]),
        ]
    )
    if not result["findings"]:
        story.append(
            Paragraph(
                "MobSF reported no findings in the returned report. This does not guarantee that the application is free of vulnerabilities.",
                styles["FindingBody"],
            )
        )
    for finding in result["findings"]:
        content = [
            Paragraph(
                "{} · {}".format(escape(finding["severity"]), escape(finding["title"])),
                styles["FindingTitle"],
            ),
            Paragraph("<b>Category:</b> " + escape(finding["category"]), styles["FindingBody"]),
            Paragraph("<b>Description:</b> " + escape(finding["description"]), styles["FindingBody"]),
        ]
        if finding.get("component"):
            content.append(
                Paragraph("<b>Affected component:</b> " + escape(finding["component"]), styles["FindingBody"])
            )
        if finding.get("recommendation"):
            content.append(
                Paragraph("<b>Recommended remediation:</b> " + escape(finding["recommendation"]), styles["FindingBody"])
            )
        story.append(KeepTogether(content))
    document.build(story)
    output.seek(0)
    return output
