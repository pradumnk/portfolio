"""
styles.py
---------
Registers all xlsxwriter cell formats used across the 17 workbook sheets.
Returns a dict of format name → xlsxwriter.Format object.
"""


def register_formats(workbook) -> dict:
    fmt = {}
    fmt["header"] = workbook.add_format({
        "bold": True, "bg_color": "#1F4E79", "font_color": "white",
        "border": 1, "align": "center", "valign": "vcenter",
    })
    fmt["subheader"] = workbook.add_format({
        "bold": True, "bg_color": "#2E75B6", "font_color": "white", "border": 1,
    })
    fmt["inr"] = workbook.add_format({"num_format": "#,##0.00", "border": 1})
    fmt["inr_large"] = workbook.add_format({"num_format": "#,##0", "border": 1, "bold": True})
    fmt["percent"] = workbook.add_format({"num_format": "0.00%", "border": 1})
    fmt["number"] = workbook.add_format({"num_format": "#,##0.000000", "border": 1})
    fmt["text"] = workbook.add_format({"border": 1})
    fmt["date"] = workbook.add_format({"num_format": "dd-mmm-yyyy", "border": 1})
    fmt["warning"] = workbook.add_format({"bg_color": "#FFE699", "bold": True, "border": 1})
    fmt["danger"] = workbook.add_format({
        "bg_color": "#FF7676", "bold": True, "font_color": "white", "border": 1,
    })
    fmt["good"] = workbook.add_format({"bg_color": "#C6EFCE", "border": 1})
    fmt["card_title"] = workbook.add_format({
        "bold": True, "font_size": 11, "bg_color": "#D6E4F0", "border": 1,
    })
    fmt["card_value"] = workbook.add_format({
        "bold": True, "font_size": 14, "num_format": "#,##0", "border": 2,
    })
    fmt["card_value_pct"] = workbook.add_format({
        "bold": True, "font_size": 14, "num_format": "0.00%", "border": 2,
    })
    return fmt
