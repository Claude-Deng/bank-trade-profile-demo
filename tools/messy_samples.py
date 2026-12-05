"""Build a few deliberately messy Excel files used to test the sniffer.

Each file imitates a different client habit, so the sniffer has to cope with
titles, merged headers, two-level headers, totals rows, units and mixed types.
"""
from pathlib import Path
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font

OUT = Path(__file__).parent / "samples"
OUT.mkdir(exist_ok=True)


def sample_a():
    """Title block, unit note, one level header, totals row, 万元 amounts."""
    wb = Workbook()
    ws = wb.active
    ws.title = "2025出口"
    ws["A1"] = "宁波海川贸易有限公司 2025 年出口明细表"
    ws["A1"].font = Font(bold=True, size=14)
    ws.merge_cells("A1:G1")
    ws["A3"] = "制表：张三        单位：万元        制表日期：2026-01-08"
    ws.merge_cells("A3:G3")
    headers = ["序号", "统一社会信用代码", "企业名称", "出口日期", "HS编码", "目的国", "金额(万元)"]
    for i, h in enumerate(headers, 1):
        ws.cell(row=5, column=i, value=h).font = Font(bold=True)
    rows = [
        (1, "91330200MA2H1WQ4XK", "宁波海川贸易有限公司", date(2025, 1, 15), "940360", "malaysia", 128.5),
        (2, "91330200MA2H1WQ4XK", "宁波海川贸易有限公司", date(2025, 2, 3), "940161", "Singapore", 96.2),
        (3, "91330200MA2H1WQ4XK", "宁波海川贸易有限公司", date(2025, 2, 20), "940350", "US", 210.0),
        (4, "91330200MA2H1WQ4XK", "宁波海川贸易有限公司", date(2025, 3, 1), "940360", "jp", 45.75),
        (5, "91330200MA2H1WQ4XK", "宁波海川贸易有限公司", date(2025, 3, 18), "940169", "United States", 302.4),
    ]
    for r, row in enumerate(rows, 6):
        for c, v in enumerate(row, 1):
            ws.cell(row=r, column=c, value=v)
    ws.cell(row=11, column=3, value="合计").font = Font(bold=True)
    ws.cell(row=11, column=7, value=782.85).font = Font(bold=True)
    wb.save(OUT / "A_标题单位万元.xlsx")


def sample_b():
    """Two level merged header, text amounts with $ and commas, hs as number."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws["A1"] = "企业信息"
    ws.merge_cells("A1:B1")
    ws["C1"] = "申报信息"
    ws.merge_cells("C1:G1")
    level2 = ["名称", "代码", "月份", "HS", "国别", "币种", "金额"]
    for i, h in enumerate(level2, 1):
        ws.cell(row=2, column=i, value=h).font = Font(bold=True)
    rows = [
        ("苏州恒越精密机械有限公司", "91320500MA1YQ3KQ2P", "2025-01", 848180, "泰国", "USD", "$12,450.00"),
        ("苏州恒越精密机械有限公司", "91320500MA1YQ3KQ2P", "2025-01", 848190, "泰国", "USD", "$8,300.5"),
        ("苏州恒越精密机械有限公司", "91320500MA1YQ3KQ2P", "2025-02", 848180, "việt nam", "USD", "$21,000.00"),
        ("苏州恒越精密机械有限公司", "91320500MA1YQ3KQ2P", "2025-02", 848299, "INDIA", "USD", "$5,460.00"),
        ("苏州恒越精密机械有限公司", "91320500MA1YQ3KQ2P", "2025-03", 848180, "德国", "EUR", "€9,120.00"),
    ]
    for r, row in enumerate(rows, 3):
        for c, v in enumerate(row, 1):
            ws.cell(row=r, column=c, value=v)
    wb.save(OUT / "B_两级表头文本金额.xlsx")


def sample_c():
    """Two tables stacked in one sheet, different column orders."""
    wb = Workbook()
    ws = wb.active
    ws.title = "汇总"
    ws["A1"] = "表一：出口明细"
    ws["A1"].font = Font(bold=True)
    ws.merge_cells("A1:E1")
    head1 = ["企业名称", "HS", "金额", "月份", "国别"]
    for i, h in enumerate(head1, 1):
        ws.cell(row=2, column=i, value=h).font = Font(bold=True)
    rows1 = [
        ("东莞市锐达电子有限公司", "851762", 88000, "2025-01", "United States"),
        ("东莞市锐达电子有限公司", "851770", 15400, "2025-01", "Germany"),
        ("东莞市锐达电子有限公司", "851762", 102000, "2025-02", "United States"),
    ]
    for r, row in enumerate(rows1, 3):
        for c, v in enumerate(row, 1):
            ws.cell(row=r, column=c, value=v)
    ws["A8"] = "表二：库存（与出口无关）"
    ws["A8"].font = Font(bold=True)
    head2 = ["代码", "名称", "数量", "重量(kg)"]
    for i, h in enumerate(head2, 1):
        ws.cell(row=9, column=i, value=h).font = Font(bold=True)
    rows2 = [("SKU001", "沙发 A", 120, 3600), ("SKU002", "餐桌 B", 80, 2100)]
    for r, row in enumerate(rows2, 10):
        for c, v in enumerate(row, 1):
            ws.cell(row=r, column=c, value=v)
    wb.save(OUT / "C_一表多块.xlsx")


if __name__ == "__main__":
    sample_a()
    sample_b()
    sample_c()
    print("wrote:", ", ".join(p.name for p in sorted(OUT.glob("*.xlsx"))))
