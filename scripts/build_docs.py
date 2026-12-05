#!/usr/bin/env python
"""Build client-facing documents in Chinese / English / Vietnamese.

    python scripts/build_docs.py --doc data_dictionary --lang all
    python scripts/build_docs.py --list

Each document is one dict of blocks (h1/h2/p/bul/table) per language, so the
three versions cannot drift in structure. Output: docs/dist/<doc>-<lang>.docx
(convert to PDF with the office tool afterwards).
"""

import argparse
import os
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "dist")

NAVY = RGBColor(0x1F, 0x38, 0x64)
GREY = RGBColor(0x59, 0x59, 0x59)

FONTS = {
    "zh": ("宋体", "微软雅黑"),
    "en": ("Times New Roman", "Arial"),
    "vi": ("Times New Roman", "Arial"),
}

DOCS = {}

# --------------------------------------------------------------------------
# data_dictionary — what the demo database contains and how it is counted
# --------------------------------------------------------------------------
DOCS["data_dictionary"] = {
    "zh": {
        "title": "GTI 数据字典 · 演示数据库",
        "subtitle": "版本 v2.0-phase1 · 2026 年 12 月 · 合成数据，仅用于演示",
        "meta": "编制：GTI 项目组　·　适用范围：演示与方案沟通　·　数据级别：合成数据（synthetic）",
        "blocks": [
            ("h2", "一、适用范围与原则"),
            ("p", "本文定义演示库 demo.db 中的表、视图、口径与已知限制。所有对外数字都从本文定义的视图取，应用层不得重写口径。"),
            ("bul", [
                "一个口径只在一处实现：视图或服务层，改口径必须升版本。",
                "缺失不等于 0：没有记录回答“无数据”，不回答“0”。",
                "回答一律带时间边界，例如“截至 2025-12”。",
            ]),
            ("h2", "二、国家与主体识别"),
            ("p", "一个国家一份配置（越南 vn、中国 cn，另有马来、泰国、印尼、菲律宾、新加坡模板）。主体以 uid 为唯一键，对外展示短码 entity_id。"),
            ("table", [
                ["标识", "国家", "说明"],
                ["MST", "越南", "税号，10 位，分支机构带 -001 后缀；2015 年起与企业登记号合一"],
                ["ERN", "越南", "企业登记号；只有数据源同时给出两个不同号码时才单独成行"],
                ["USCC", "中国", "统一社会信用代码，18 位"],
            ]),
            ("p", "标识存放在 entity_identifiers 表，带核验状态（verified / unverified / conflict）与来源。"),
            ("h2", "三、数据来源与溯源"),
            ("p", "data_sources 记录每个来源的类型、覆盖期、权限范围、可靠性与许可说明；每条贸易记录都带 source_id 与 HS 版本。"),
            ("bul", [
                "来源类型：customs（海关）、registry（工商）、bill_of_lading（提单）、api、manual、synthetic（合成）。",
                "权限范围：内部使用、可分析、可出衍生报告、可再分发、可 API 调用五档。",
                "演示库全部为 synthetic，不得对外称为真实市场数据。",
            ]),
            ("h2", "四、贸易记录与币种"),
            ("p", "金额同时保留原币与美元：amount_original 为原币金额，amount_usd 为折算后金额，fx_rate 表示 1 单位原币折美元，fx_as_of 为汇率日期。"),
            ("bul", [
                "原币种见 currency；演示数据以 VND 为主，另有少量 EUR 计价。",
                "汇率口径按越南国家银行（SBV）月度中心价建模，当前为合成序列，接入真实汇率后替换。",
                "禁止在展示层二次换算；换算只发生在写入阶段。",
            ]),
            ("h2", "五、覆盖度与缺失"),
            ("p", "覆盖度表示某主体在统计期内有几个月存在记录，不等于金额大小。months_with_data 为 0 表示库中没有任何记录。"),
            ("bul", [
                "演示数据：越南 2023-01 至 2025-12，共 36 个月；中国 2025-01 至 2026-09，共 21 个月。",
                "缺月必须在界面上标出，不能默默按 0 参与同比。",
                "同比只用等长窗口，例如 2025 年 1–9 月对 2024 年 1–9 月。",
            ]),
            ("h2", "六、表与视图清单"),
            ("table", [
                ["对象", "用途"],
                ["entities / entity_identifiers", "主体与标识"],
                ["trade_records", "报关明细（原币 + 美元）"],
                ["fx_rates", "汇率序列"],
                ["data_sources", "来源、权限与可靠性"],
                ["ref_geographies / ports / countries", "省份、港口、国别参考数据"],
                ["hs_chapters / industries", "HS 章节与行业标签（含越南语）"],
                ["buyers / bl_records", "海外买家与提单证据"],
                ["v_entity_month / v_entity_profile", "企业 × 月、企业画像"],
                ["v_coverage / v_hs_structure / v_partner_mix", "覆盖度、品类结构、伙伴国"],
                ["v_anomaly / v_duplicate_candidates", "环比异常、重复候选（只提示，不自动处理）"],
            ]),
            ("h2", "七、口径与禁忌"),
            ("bul", [
                "统计一律排除转口记录（transit_flag=1）与金额小于等于 0 的记录。",
                "时间口径为申报月；所有回答带“截至”时间。",
                "不做预测、不给授信建议、不读企业财报。",
                "同名不同主体必须用标识或省份二次确认，不能按名称合并。",
            ]),
            ("h2", "八、已知限制"),
            ("table", [
                ["限制", "影响", "处理"],
                ["全库为合成数据", "不能用于真实授信判断", "材料显著标注“演示数据”"],
                ["越南仅 36 个月", "无法做三年以上趋势", "同比用等长窗口并注明"],
                ["HS 仅到 4 位", "无法到 6/8/10 位品目", "真实数据若带 8 位可直接扩展"],
                ["汇率为合成序列", "折算值仅供演示", "接入 SBV 或客户汇率后替换"],
            ]),
        ],
    },
    "en": {
        "title": "GTI Data Dictionary · Demo Database",
        "subtitle": "Version v2.0-phase1 · December 2026 · Synthetic data, for demonstration only",
        "meta": "Prepared by: GTI project team　·　Use: demonstration and solution discussion　·　Data class: synthetic",
        "blocks": [
            ("h2", "1. Scope and principles"),
            ("p", "This document defines the tables, views, definitions and known limits of the demo database. Every figure shown to a client is read from the views defined here; the application layer must not re-implement the definitions."),
            ("bul", [
                "One definition lives in one place: a view or the service layer. Changing a definition requires a new version.",
                "Missing is not zero: when there is no record, the answer is “no data”, never “0”.",
                "Every answer states its time boundary, for example “as of Dec 2025”.",
            ]),
            ("h2", "2. Countries and entity identity"),
            ("p", "One configuration per country (Vietnam and China enabled; Malaysia, Thailand, Indonesia, the Philippines and Singapore present as templates). An entity is keyed by uid; the short code shown to users is entity_id."),
            ("table", [
                ["Identifier", "Country", "Meaning"],
                ["MST", "Vietnam", "Tax code, 10 digits, branch suffix -001; merged with the enterprise registration number since 2015"],
                ["ERN", "Vietnam", "Enterprise registration number; stored separately only when a source supplies a genuinely different number"],
                ["USCC", "China", "Unified social credit code, 18 characters"],
            ]),
            ("p", "Identifiers live in entity_identifiers with a verification status (verified / unverified / conflict) and the source they came from."),
            ("h2", "3. Sources and provenance"),
            ("p", "data_sources records each source's type, coverage period, permission scope, reliability and licence note; every trade record carries source_id and the HS version."),
            ("bul", [
                "Source types: customs, registry, bill_of_lading, api, manual, synthetic.",
                "Permission scopes: internal use only, analytics allowed, derivative reports allowed, redistribution allowed, API access allowed.",
                "The demo database is entirely synthetic and must never be presented as real market data.",
            ]),
            ("h2", "4. Trade records and currency"),
            ("p", "Amounts keep both the original currency and USD: amount_original is in the original currency, amount_usd is the converted value, fx_rate is USD per one unit of the original currency and fx_as_of is the rate date."),
            ("bul", [
                "The original currency is in currency; demo data is mostly VND with a small share of EUR.",
                "Rates are modelled on the State Bank of Vietnam (SBV) monthly central rate; the current series is synthetic and will be replaced by a real feed.",
                "No conversion is allowed in the presentation layer; conversion happens once, on write.",
            ]),
            ("h2", "5. Coverage and gaps"),
            ("p", "Coverage says how many months in the period have records for an entity; it says nothing about the size of the amounts. months_with_data = 0 means there are no records at all."),
            ("bul", [
                "Demo data: Vietnam 2023-01 → 2025-12 (36 months); China 2025-01 → 2026-09 (21 months).",
                "A missing month must be shown on screen; it must not silently count as zero in a year-on-year figure.",
                "Year-on-year comparisons use equal-length windows, e.g. Jan–Sep 2025 against Jan–Sep 2024.",
            ]),
            ("h2", "6. Tables and views"),
            ("table", [
                ["Object", "Purpose"],
                ["entities / entity_identifiers", "Entities and identifiers"],
                ["trade_records", "Customs lines (original currency + USD)"],
                ["fx_rates", "Exchange-rate series"],
                ["data_sources", "Sources, permissions and reliability"],
                ["ref_geographies / ports / countries", "Province, port and country reference data"],
                ["hs_chapters / industries", "HS chapters and industry labels (Vietnamese included)"],
                ["buyers / bl_records", "Overseas buyers and bill-of-lading evidence"],
                ["v_entity_month / v_entity_profile", "Entity by month, entity profile"],
                ["v_coverage / v_hs_structure / v_partner_mix", "Coverage, product mix, partner mix"],
                ["v_anomaly / v_duplicate_candidates", "Month-on-month anomalies, duplicate candidates (flagged, never auto-fixed)"],
            ]),
            ("h2", "7. Rules and prohibitions"),
            ("bul", [
                "Always exclude transit records (transit_flag = 1) and records with amount <= 0.",
                "The time basis is the declaration month; every answer carries an “as of” date.",
                "No forecasting, no credit recommendation, no reading of company financial statements.",
                "Same-name entities must be disambiguated by identifier or province; never merge on name.",
            ]),
            ("h2", "8. Known limits"),
            ("table", [
                ["Limit", "Impact", "Handling"],
                ["Everything is synthetic", "Cannot support a real credit decision", "Mark all material “demo data”"],
                ["Vietnam has 36 months", "No three-year trend", "Use equal-length windows and say so"],
                ["HS only to 4 digits", "No 6/8/10-digit lines", "Extend when real data carries 8 digits"],
                ["FX series is synthetic", "Converted values are indicative only", "Replace with SBV or client rates"],
            ]),
        ],
    },
    "vi": {
        "title": "Từ điển dữ liệu GTI · Cơ sở dữ liệu trình diễn",
        "subtitle": "Phiên bản v2.0-phase1 · Tháng 12/2026 · Dữ liệu tổng hợp, chỉ dùng để trình diễn",
        "meta": "Biên soạn: Nhóm dự án GTI　·　Phạm vi: trình diễn và trao đổi phương án　·　Cấp dữ liệu: dữ liệu tổng hợp",
        "blocks": [
            ("h2", "1. Phạm vi và nguyên tắc"),
            ("p", "Tài liệu này định nghĩa các bảng, khung nhìn, cách tính và giới hạn đã biết của cơ sở dữ liệu trình diễn. Mọi con số hiển thị cho khách hàng đều lấy từ các khung nhìn tại đây; tầng ứng dụng không được tự tính lại."),
            ("bul", [
                "Mỗi cách tính chỉ tồn tại ở một nơi: khung nhìn hoặc tầng dịch vụ. Thay đổi cách tính phải lên phiên bản mới.",
                "Thiếu dữ liệu không phải là 0: không có bản ghi thì trả lời “không có dữ liệu”, không trả lời “0”.",
                "Mọi câu trả lời đều nêu mốc thời gian, ví dụ “tính đến tháng 12/2025”.",
            ]),
            ("h2", "2. Quốc gia và định danh doanh nghiệp"),
            ("p", "Mỗi quốc gia một tệp cấu hình (Việt Nam và Trung Quốc đang bật; Malaysia, Thái Lan, Indonesia, Philippines, Singapore là mẫu). Doanh nghiệp có khóa duy nhất uid; mã ngắn hiển thị là entity_id."),
            ("table", [
                ["Mã định danh", "Quốc gia", "Ý nghĩa"],
                ["MST", "Việt Nam", "Mã số thuế 10 chữ số, chi nhánh có hậu tố -001; từ 2015 thống nhất với số đăng ký doanh nghiệp"],
                ["ERN", "Việt Nam", "Số đăng ký doanh nghiệp; chỉ lưu riêng khi nguồn dữ liệu cung cấp hai số khác nhau"],
                ["USCC", "Trung Quốc", "Mã tín dụng xã hội thống nhất, 18 ký tự"],
            ]),
            ("p", "Các mã định danh nằm trong bảng entity_identifiers, kèm trạng thái xác minh (verified / unverified / conflict) và nguồn dữ liệu."),
            ("h2", "3. Nguồn dữ liệu và truy xuất nguồn gốc"),
            ("p", "Bảng data_sources ghi loại nguồn, thời kỳ bao phủ, phạm vi quyền, độ tin cậy và ghi chú giấy phép; mỗi bản ghi thương mại đều có source_id và phiên bản HS."),
            ("bul", [
                "Loại nguồn: customs (hải quan), registry (đăng ký doanh nghiệp), bill_of_lading (vận đơn), api, manual, synthetic (tổng hợp).",
                "Phạm vi quyền: chỉ dùng nội bộ, được phân tích, được xuất báo cáo phái sinh, được phân phối lại, được truy cập qua API.",
                "Cơ sở dữ liệu trình diễn hoàn toàn là dữ liệu tổng hợp, không được giới thiệu là dữ liệu thị trường thật.",
            ]),
            ("h2", "4. Bản ghi thương mại và tiền tệ"),
            ("p", "Giá trị được lưu song song nguyên tệ và USD: amount_original là nguyên tệ, amount_usd là giá trị quy đổi, fx_rate là số USD cho một đơn vị nguyên tệ, fx_as_of là ngày tỷ giá."),
            ("bul", [
                "Nguyên tệ nằm ở cột currency; dữ liệu trình diễn chủ yếu là VND, một phần nhỏ là EUR.",
                "Tỷ giá mô phỏng theo tỷ giá trung tâm tháng của Ngân hàng Nhà nước (SBV); chuỗi hiện tại là tổng hợp và sẽ được thay bằng nguồn thật.",
                "Không quy đổi lại ở tầng hiển thị; việc quy đổi chỉ thực hiện một lần khi ghi dữ liệu.",
            ]),
            ("h2", "5. Độ bao phủ và khoảng trống"),
            ("p", "Độ bao phủ cho biết một doanh nghiệp có bản ghi trong bao nhiêu tháng, không nói lên quy mô kim ngạch. months_with_data = 0 nghĩa là không có bản ghi nào."),
            ("bul", [
                "Dữ liệu trình diễn: Việt Nam 01/2023 – 12/2025 (36 tháng); Trung Quốc 01/2025 – 09/2026 (21 tháng).",
                "Tháng thiếu phải được hiển thị rõ; không được lặng lẽ coi là 0 khi tính tăng trưởng.",
                "So sánh cùng kỳ chỉ dùng cửa sổ dài bằng nhau, ví dụ 1–9/2025 so với 1–9/2024.",
            ]),
            ("h2", "6. Danh mục bảng và khung nhìn"),
            ("table", [
                ["Đối tượng", "Mục đích"],
                ["entities / entity_identifiers", "Doanh nghiệp và mã định danh"],
                ["trade_records", "Chi tiết tờ khai (nguyên tệ + USD)"],
                ["fx_rates", "Chuỗi tỷ giá"],
                ["data_sources", "Nguồn, quyền và độ tin cậy"],
                ["ref_geographies / ports / countries", "Dữ liệu tham chiếu tỉnh, cảng, quốc gia"],
                ["hs_chapters / industries", "Chương HS và nhãn ngành (có tiếng Việt)"],
                ["buyers / bl_records", "Người mua nước ngoài và chứng từ vận đơn"],
                ["v_entity_month / v_entity_profile", "Doanh nghiệp theo tháng, hồ sơ doanh nghiệp"],
                ["v_coverage / v_hs_structure / v_partner_mix", "Độ bao phủ, cơ cấu ngành hàng, cơ cấu đối tác"],
                ["v_anomaly / v_duplicate_candidates", "Bất thường so với tháng trước, nghi trùng (chỉ cảnh báo)"],
            ]),
            ("h2", "7. Nguyên tắc và điều cấm"),
            ("bul", [
                "Luôn loại bỏ bản ghi chuyển tải (transit_flag = 1) và bản ghi có giá trị <= 0.",
                "Mốc thời gian là tháng khai báo; mọi câu trả lời kèm mốc “tính đến”.",
                "Không dự báo, không khuyến nghị cấp tín dụng, không đọc báo cáo tài chính doanh nghiệp.",
                "Doanh nghiệp trùng tên phải xác định lại bằng mã định danh hoặc tỉnh; không gộp theo tên.",
            ]),
            ("h2", "8. Giới hạn đã biết"),
            ("table", [
                ["Giới hạn", "Ảnh hưởng", "Cách xử lý"],
                ["Toàn bộ là dữ liệu tổng hợp", "Không dùng để quyết định tín dụng thật", "Ghi rõ “dữ liệu trình diễn” trên mọi tài liệu"],
                ["Việt Nam chỉ có 36 tháng", "Không thể tính xu hướng ba năm", "Dùng cửa sổ dài bằng nhau và nêu rõ"],
                ["HS chỉ đến 4 chữ số", "Không có mã 6/8/10 chữ số", "Mở rộng khi dữ liệu thật có 8 chữ số"],
                ["Chuỗi tỷ giá là tổng hợp", "Giá trị quy đổi chỉ mang tính minh họa", "Thay bằng SBV hoặc tỷ giá của khách hàng"],
            ]),
        ],
    },
}


# --------------------------------------------------------------------------
# rendering helpers
# --------------------------------------------------------------------------
def _set_font(run, lang, size=10.5, bold=False, color=None, heading=False):
    body, head = FONTS[lang]
    name = head if heading else body
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), "微软雅黑" if heading else "宋体")


def _shade(cell, hex_color):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcpr.append(shd)


def _rule(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(10)
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:color"), "1F3864")
    pbdr.append(bottom)
    p._p.get_or_add_pPr().append(pbdr)


def render(doc_key, lang):
    spec = DOCS[doc_key][lang]
    doc = Document()
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(1.8)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    body_font, _ = FONTS[lang]
    normal.font.name = body_font
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.25

    p = doc.add_paragraph()
    _set_font(p.add_run("GTI"), lang, size=9, bold=True, color=GREY, heading=True)
    p.paragraph_format.space_after = Pt(0)

    p = doc.add_paragraph()
    _set_font(p.add_run(spec["title"]), lang, size=17, bold=True, color=NAVY, heading=True)
    p.paragraph_format.space_after = Pt(2)

    p = doc.add_paragraph()
    _set_font(p.add_run(spec["subtitle"]), lang, size=9, color=GREY)
    p.paragraph_format.space_after = Pt(0)

    p = doc.add_paragraph()
    _set_font(p.add_run(spec["meta"]), lang, size=8.5, color=GREY)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(0)
    _rule(doc)

    for kind, payload in spec["blocks"]:
        if kind == "h2":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            _set_font(p.add_run(payload), lang, size=11.5, bold=True, color=NAVY, heading=True)
        elif kind == "p":
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(5)
            _set_font(p.add_run(payload), lang, size=10.5)
        elif kind == "bul":
            for item in payload:
                p = doc.add_paragraph(style="List Bullet")
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.left_indent = Cm(0.7)
                _set_font(p.add_run(item), lang, size=10.5)
        elif kind == "table":
            rows = payload
            table = doc.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Table Grid"
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False
            widths = {2: (6.2, 10.4), 3: (4.2, 3.2, 9.2)}.get(len(rows[0]))
            if widths:
                for i, w in enumerate(widths):
                    table.columns[i].width = Cm(w)
                for row in table.rows:
                    for i, w in enumerate(widths):
                        row.cells[i].width = Cm(w)
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    cell = table.cell(r, c)
                    cell.text = ""
                    para = cell.paragraphs[0]
                    para.paragraph_format.space_after = Pt(1)
                    _set_font(para.add_run(str(value)), lang, size=9,
                              bold=(r == 0), color=RGBColor(0xFF, 0xFF, 0xFF) if r == 0 else None)
                    if r == 0:
                        _shade(cell, "1F3864")
            doc.add_paragraph().paragraph_format.space_after = Pt(2)

    path = os.path.join(OUT, "%s-%s.docx" % (doc_key, lang))
    doc.save(path)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default="all")
    ap.add_argument("--lang", default="all")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        for key in DOCS:
            print(key, "->", ", ".join(sorted(DOCS[key])))
        return

    os.makedirs(OUT, exist_ok=True)
    docs = list(DOCS) if args.doc == "all" else [args.doc]
    langs = ["zh", "en", "vi"] if args.lang == "all" else [args.lang]
    for key in docs:
        for lang in langs:
            print("built", render(key, lang))


if __name__ == "__main__":
    main()
