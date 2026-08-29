from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "outputs" / "project_practice_report"
OUTPUT_PATH = OUTPUT_DIR / "海南民族文化旅游社交网络分析系统_项目实践报告_正式版.docx"
ASSET_DIR = ROOT / "outputs" / "practice_report_assets"

PRESET = "narrative_proposal"
PAGE_WIDTH_MM = 210
PAGE_HEIGHT_MM = 297
MARGIN_MM = 25.4
CONTENT_WIDTH_DXA = 9026
CONTENT_WIDTH_IN = CONTENT_WIDTH_DXA / 1440
TABLE_INDENT_DXA = 120

BLUE = "000000"
DARK_BLUE = "000000"
INK = "000000"
MUTED = "000000"
LIGHT = "F2F2F2"
LINE = "BFBFBF"
TEAL = "000000"
CORAL = "000000"
GOLD = "000000"
SOFT_TEAL = "F7F7F7"
SOFT_GOLD = "F7F7F7"
WHITE = "FFFFFF"


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def set_run_font(run, *, east_asia="宋体", latin="Times New Roman", size=11, bold=False, color="000000", italic=False):
    run.font.name = latin
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), latin)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), latin)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east_asia)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = rgb(color)


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def prevent_row_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def shade_cell(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), color)


def set_cell_border(cell, color=LINE, size="6"):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "start", "bottom", "end", "insideH", "insideV"):
        tag = f"w:{edge}"
        node = borders.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            borders.append(node)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), size)
        node.set(qn("w:color"), color)


def set_cell_width(cell, width_dxa):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(width_dxa))
    tc_w.set(qn("w:type"), "dxa")


def configure_table(table, widths, header=True, header_fill=LIGHT):
    if sum(widths) != CONTENT_WIDTH_DXA:
        raise ValueError(f"Table widths must total {CONTENT_WIDTH_DXA}: {widths}")
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    table_pr = table._tbl.tblPr
    table_width = table_pr.find(qn("w:tblW"))
    table_width.set(qn("w:w"), str(CONTENT_WIDTH_DXA))
    table_width.set(qn("w:type"), "dxa")
    layout = table_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        table_pr.append(layout)
    layout.set(qn("w:type"), "fixed")
    indent = table_pr.find(qn("w:tblInd"))
    if indent is None:
        indent = OxmlElement("w:tblInd")
        table_pr.append(indent)
    indent.set(qn("w:w"), str(TABLE_INDENT_DXA))
    indent.set(qn("w:type"), "dxa")

    grid_cols = table._tbl.tblGrid.gridCol_lst
    for col, width in zip(grid_cols, widths):
        col.set(qn("w:w"), str(width))
    for row_index, row in enumerate(table.rows):
        prevent_row_split(row)
        for cell, width in zip(row.cells, widths):
            set_cell_width(cell, width)
            set_cell_margins(cell)
            set_cell_border(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        if header and row_index == 0:
            set_repeat_table_header(row)
            for cell in row.cells:
                shade_cell(cell, header_fill)


def set_cell_text(cell, value, *, bold=False, color="000000", size=9.2, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(str(value))
    set_run_font(run, size=size, bold=bold, color=color)


def add_table(doc, headers, rows, widths, font_size=9.2):
    table = doc.add_table(rows=1, cols=len(headers))
    for idx, value in enumerate(headers):
        set_cell_text(table.rows[0].cells[idx], value, bold=True, color=INK, size=font_size)
    for row_data in rows:
        row = table.add_row()
        for idx, value in enumerate(row_data):
            set_cell_text(row.cells[idx], value, size=font_size)
    configure_table(table, widths)
    return table


def add_body(doc, text, *, bold_prefix=None, after=8, align=WD_ALIGN_PARAGRAPH.JUSTIFY, keep=False):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.333
    p.paragraph_format.keep_together = keep
    if bold_prefix and text.startswith(bold_prefix):
        first = p.add_run(bold_prefix)
        set_run_font(first, bold=True)
        rest = p.add_run(text[len(bold_prefix):])
        set_run_font(rest)
    else:
        run = p.add_run(text)
        set_run_font(run)
    return p


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = False
    run = p.add_run(text)
    set_run_font(run, size=9, color=MUTED)
    return p


def add_figure(doc, path, caption, width=CONTENT_WIDTH_IN):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_together = True
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(path), width=Inches(width))
    add_caption(doc, caption)


def add_callout(doc, title, body, fill=SOFT_TEAL, accent=TEAL):
    table = doc.add_table(rows=1, cols=1)
    cell = table.cell(0, 0)
    shade_cell(cell, fill)
    set_cell_border(cell, color=accent, size="10")
    set_cell_margins(cell, top=130, bottom=130, start=180, end=180)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(title)
    set_run_font(run, bold=True, color=accent, size=10.5)
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    p2.paragraph_format.line_spacing = 1.25
    run2 = p2.add_run(body)
    set_run_font(run2, size=9.5, color="000000")
    configure_table(table, [CONTENT_WIDTH_DXA], header=False)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_metric_strip(doc, metrics):
    widths = [2256, 2256, 2257, 2257]
    table = doc.add_table(rows=1, cols=4)
    for idx, (value, label) in enumerate(metrics):
        cell = table.cell(0, idx)
        shade_cell(cell, LIGHT)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(value)
        set_run_font(run, bold=True, size=18, color="000000")
        p2 = cell.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_after = Pt(0)
        run2 = p2.add_run(label)
        set_run_font(run2, size=8.8, color=MUTED)
    configure_table(table, widths, header=False)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run("第 ")
    set_run_font(run, size=8.5, color=MUTED)
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr)
    run._r.append(fld_char2)
    run2 = paragraph.add_run(" 页")
    set_run_font(run2, size=8.5, color=MUTED)


def clear_paragraph(paragraph):
    paragraph._p.clear_content()


def restart_page_numbering(section, start=1):
    sect_pr = section._sectPr
    pg_num_type = sect_pr.find(qn("w:pgNumType"))
    if pg_num_type is None:
        pg_num_type = OxmlElement("w:pgNumType")
        sect_pr.append(pg_num_type)
    pg_num_type.set(qn("w:start"), str(start))


def configure_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(11)
    normal.font.color.rgb = rgb("000000")
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.333

    for name, size, color, before, after in (
        ("Heading 1", 16, BLUE, 18, 10),
        ("Heading 2", 13, BLUE, 12, 6),
        ("Heading 3", 12, DARK_BLUE, 8, 4),
    ):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = rgb("000000")
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.keep_together = True


def configure_section(section):
    section.page_width = Mm(PAGE_WIDTH_MM)
    section.page_height = Mm(PAGE_HEIGHT_MM)
    section.top_margin = Mm(MARGIN_MM)
    section.bottom_margin = Mm(MARGIN_MM)
    section.left_margin = Mm(MARGIN_MM)
    section.right_margin = Mm(MARGIN_MM)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    header = section.header
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run("海南民族文化旅游社交网络分析系统  |  项目实践报告")
    set_run_font(run, size=8.5, color=MUTED)

    footer = section.footer
    add_page_number(footer.paragraphs[0])


def add_cover(doc):
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(74)

    kicker = doc.add_paragraph()
    kicker.alignment = WD_ALIGN_PARAGRAPH.CENTER
    kicker.paragraph_format.space_after = Pt(18)
    run = kicker.add_run("研究生培养“项目制”教学改革项目 · 基础成果")
    set_run_font(run, east_asia="微软雅黑", size=11, bold=True, color=GOLD)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(10)
    run = title.add_run("海南民族文化旅游\n社交网络分析系统")
    set_run_font(run, east_asia="微软雅黑", size=27, bold=True, color=INK)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(60)
    run = subtitle.add_run("项目实践报告（正式版）")
    set_run_font(run, east_asia="微软雅黑", size=16, bold=False, color=DARK_BLUE)

    table = doc.add_table(rows=2, cols=2)
    cover_items = [
        ("项目组", "第4项目组（内容1 + 内容5）"),
        ("研究内容", "内容1：数据处理；内容5：关系挖掘与聚类"),
        ("数据来源", "既有微博历史采集结果"),
        ("报告版本", "V2.0 · 2026年8月"),
    ]
    for idx, (label, value) in enumerate(cover_items):
        cell = table.cell(idx // 2, idx % 2)
        shade_cell(cell, LIGHT)
        set_cell_border(cell, color=LINE)
        set_cell_margins(cell, top=150, bottom=150, start=160, end=160)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(4)
        r1 = p.add_run(label)
        set_run_font(r1, size=8.5, color=MUTED)
        p2 = cell.add_paragraph()
        p2.paragraph_format.space_after = Pt(0)
        r2 = p2.add_run(value)
        set_run_font(r2, size=10.2, bold=True, color=INK)
    configure_table(table, [4513, 4513], header=False)

    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note.paragraph_format.space_before = Pt(52)
    note.paragraph_format.space_after = Pt(0)
    run = note.add_run("研究对象为话题传播参与者，不据此推断用户真实民族身份")
    set_run_font(run, size=9.2, color=MUTED, italic=True)


def page_break(doc):
    doc.add_page_break()


def add_heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    return p


def build_report():
    doc = Document()
    configure_styles(doc)
    cover_section = doc.sections[0]
    configure_section(cover_section)
    cover_section.different_first_page_header_footer = True
    clear_paragraph(cover_section.first_page_header.paragraphs[0])
    clear_paragraph(cover_section.first_page_footer.paragraphs[0])
    add_cover(doc)

    body_section = doc.add_section(WD_SECTION.NEW_PAGE)
    body_section.header.is_linked_to_previous = False
    body_section.footer.is_linked_to_previous = False
    body_section.different_first_page_header_footer = False
    clear_paragraph(body_section.header.paragraphs[0])
    clear_paragraph(body_section.footer.paragraphs[0])
    configure_section(body_section)
    restart_page_numbering(body_section, 1)

    add_heading(doc, "摘要", 1)
    add_body(doc, "本项目面向“数据挖掘应用与实践”课程的项目制基础成果要求，选取必做内容1“社交网络数据采集与存储”和内容5“多民族个体用户关系挖掘与群体聚类”开展实践。项目复用既有微博历史采集结果，不重新发起网络爬取；在本地完成数据导入、去重、主题相关性筛选、用户特征构建、关系网络建模、群体聚类和可视化系统开发。")
    add_body(doc, "数据处理阶段从308,384条原始采集记录出发，去重后得到190,753条微博，识别20,323条候选微博，自动保留3,966条高置信相关微博，最终形成1,505名核心研究用户。系统整合97,133条核心用户对外有向互动边和335条核心用户内部有向边，并从用户属性、内容兴趣和互动行为三个视图开展KMeans聚类。")
    add_body(doc, "实验结果表明，K=2在轮廓系数等客观指标上更优，能够形成“低频个体参与者”和“机构与高影响传播者”两类稳定结构；为增强项目展示和用户画像解释，系统同时提供K=3结果，将高影响传播者进一步区分为“高影响力机构传播者”和“核心互动型传播者”。模型比较结果显示，KMeans在K=2和K=3两组多模型比较中综合得分均居首，适合作为本项目的基线实现。")
    add_body(doc, "最终原型形成综合总览、数据处理、筛选审计、内容传播、用户聚类、关系网络、用户明细、典型案例和方法说明九个模块。系统增加年份、文化主题、用户群体和地域类型四项全局筛选，使内容、网络、用户与案例页面围绕同一研究子集联动；同时保留筛选规则、样本证据和结果边界，便于课程验收时追溯数据来源与分析过程。")
    add_metric_strip(doc, [("3,966", "主题相关微博"), ("1,505", "核心研究用户"), ("97,133", "对外有向关系"), ("9", "可视化功能模块")])
    add_body(doc, "关键词：海南民族文化旅游；微博用户；多视图聚类；社会网络分析；可视化系统", after=0, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_callout(doc, "成果定位", "本报告是项目实践成果，不以论文创新性为首要目标。重点证明：现有数据能够形成清晰的处理流程、可复核的用户分群结果和可运行的可视化原型。")

    page_break(doc)
    add_heading(doc, "报告结构", 1)
    add_body(doc, "报告按“需求—数据—方法—系统—验证—结论”的顺序组织，便于课程验收时从项目目标直接追溯到数据表、算法结果和系统页面。")
    structure_rows = [
        ("1", "项目概述", "说明课程要求、课题范围和项目目标"),
        ("2", "需求分析", "定义系统用户、功能和非功能需求"),
        ("3", "数据来源与研究对象", "交代数据范围、筛选口径和样本规模"),
        ("4", "数据处理与存储", "呈现必做内容1的实践过程"),
        ("5", "特征与关系建模", "说明用户多视图特征和有向边构建"),
        ("6", "群体聚类实验", "比较K值并形成解释性用户画像"),
        ("7", "可视化系统设计与实现", "介绍系统架构、页面与交互"),
        ("8", "结果分析", "解释用户群体和关系网络特征"),
        ("9", "系统测试与验证", "记录构建、响应式和画布检查结果"),
        ("10", "项目实施与成果总结", "复盘实施阶段、关键问题和完成情况"),
        ("11", "局限、改进与结论", "明确结论边界和后续工作"),
    ]
    add_table(doc, ["章节", "主题", "主要内容"], structure_rows, [900, 2350, 5776])
    add_heading(doc, "交付物清单", 2)
    deliverables = [
        ("可视化原型系统", "visual-system/", "可运行；九个功能模块"),
        ("前端统计数据", "visual-system/src/data/dashboard.json", "由现有CSV自动汇总生成"),
        ("数据汇总脚本", "scripts/build_dashboard_data.py", "可重复生成系统数据"),
        ("项目实践报告", "outputs/project_practice_report/", "本报告DOCX版本"),
        ("分析中间结果", "outputs/", "筛选、特征、关系、聚类和验证结果"),
    ]
    add_table(doc, ["交付物", "位置", "状态说明"], deliverables, [1950, 3770, 3306], font_size=8.8)

    page_break(doc)
    add_heading(doc, "1 项目概述", 1)
    add_heading(doc, "1.1 项目背景", 2)
    add_body(doc, "项目指南将数据采集、知识抽取、图谱构建、模型训练和系统应用组织为一条完整实践链路，要求项目组从五项研究内容中选择2—3项，其中内容1为必选，并构建可视化原型系统、撰写项目实践报告或论文。基于小组分工，本项目以内容1和内容5为主线，将既有微博采集结果转化为可展示、可检索、可解释的分析成果。")
    add_heading(doc, "1.2 研究问题", 2)
    add_callout(doc, "核心问题", "哪些类型的微博用户参与了海南黎族、苗族文化及相关民族文化旅游话题传播？这些用户在账号属性、内容兴趣、互动行为和内部关系位置上存在哪些差异？")
    add_heading(doc, "1.3 项目目标", 2)
    goal_rows = [
        ("G1", "完成现有微博数据的导入、去重、筛选和结构化存储展示", "内容1"),
        ("G2", "形成可用于聚类的核心用户多视图特征表", "内容5"),
        ("G3", "构建核心用户对外关系与内部关系网络", "内容5"),
        ("G4", "比较不同K值并生成可解释的用户群体画像", "内容5"),
        ("G5", "开发可现场演示的可视化原型并完成实践报告", "成果要求"),
    ]
    add_table(doc, ["编号", "目标", "对应要求"], goal_rows, [820, 6310, 1896])
    add_heading(doc, "1.4 项目边界", 2)
    add_body(doc, "本项目不重新采集微博数据，不尝试识别或推断用户的真实民族身份，也不将现有样本外推为整个微博平台的总体分布。系统中的“多民族个体用户”统一解释为“参与海南民族文化旅游相关话题传播的微博用户”。")

    page_break(doc)
    add_heading(doc, "2 需求分析", 1)
    add_heading(doc, "2.1 使用场景", 2)
    add_body(doc, "系统面向课程验收、项目汇报和组内分析三类场景。汇报者需要快速说明数据从哪里来、如何筛选、得到哪些用户群体；教师或评审需要核对指标、样本规模和结论边界；分析者需要检索具体用户并查看其群体归属、互动特征和网络位置。")
    add_heading(doc, "2.2 功能需求", 2)
    function_rows = [
        ("F1", "综合总览", "展示样本规模、筛选漏斗、文化主题、时间和账号类型分布"),
        ("F2", "数据处理", "展示导入、去重、筛选、存储流程及核心数据文件"),
        ("F3", "筛选审计", "追溯自动保留、待复核、筛选理由和样本证据"),
        ("F4", "内容传播", "分析年度趋势、主题交叉、关键词、话题标签和传播路径"),
        ("F5", "用户聚类", "支持K=2/K=3切换，展示指标、PCA投影和群体画像"),
        ("F6", "关系网络", "显示核心用户内部有向关系，支持群体和强度过滤"),
        ("F7", "用户明细", "按昵称、ID、IP、群体和账号类型检索1,505名用户"),
        ("F8", "典型案例", "围绕代表用户和文化主题组织可复核的案例证据链"),
        ("F9", "方法说明", "说明研究口径、特征视图、聚类流程和解释原则"),
    ]
    add_table(doc, ["编号", "模块", "功能描述"], function_rows, [760, 1750, 6516])
    add_heading(doc, "2.3 非功能需求", 2)
    nonfunctional = [
        ("可复现性", "系统数据由Python脚本从结构化CSV统一生成，避免手工抄录指标。"),
        ("可用性", "采用固定侧栏、清晰模块名称和紧凑表格，适合重复浏览和演示。"),
        ("响应式", "支持桌面端与移动端布局，图表尺寸随容器变化。"),
        ("性能", "前端静态加载3,966条微博、1,505名用户和259个网络节点，无需在线数据库。"),
        ("一致性", "四项全局筛选在总览、内容、网络、用户和案例页面保持同一口径。"),
        ("诚实性", "在系统显著位置展示研究对象口径、网络稀疏性和聚类解释限制。"),
    ]
    add_table(doc, ["要求", "实现方式"], nonfunctional, [1700, 7326])

    page_break(doc)
    add_heading(doc, "3 数据来源与研究对象", 1)
    add_heading(doc, "3.1 数据来源", 2)
    add_body(doc, "项目使用上一阶段形成的微博历史采集结果。原始数据覆盖微博正文、发布时间、发布位置、点赞数、评论数、转发数、源关键词、用户属性和用户互动关系等字段。依据教师确认，本阶段可以直接复用既有数据，因此内容1的实践重点由“重新爬取”调整为“历史数据导入、去重、筛选和结构化存储”。")
    add_heading(doc, "3.2 研究对象定义", 2)
    add_callout(doc, "正式定义", "参与海南黎族、苗族文化及相关民族文化旅游话题传播的微博用户；本定义仅描述样本中的传播参与行为，不判断用户本人是否属于某一民族。")
    add_heading(doc, "3.3 筛选逻辑", 2)
    add_body(doc, "筛选采用民族证据、地域证据和文化证据联合判断。黎族、苗族、黎锦、三月三等直接关联词可形成强证据；景点、美食等宽泛词只有与民族、海南地域或具体文化事项共同出现时才保留。对语义歧义、单一泛旅游词和缺少民族文化联系的内容进行降级，进入待复核集合。")
    rule_rows = [
        ("R1 强关联保留", "正文或来源字段命中明确黎苗文化事项", "黎锦、黎陶、黎族鱼茶、苗族五色饭等"),
        ("R2 组合条件保留", "民族/文化证据与海南地域证据同时成立", "海南+三月三、保亭+黎苗文化等"),
        ("R3 待复核", "只命中宽泛文化词，正文证据不足", "美食、景点、歌舞、非遗等孤立出现"),
        ("R4 负向降级", "命中人名、影视角色或普通旅游误匹配", "记者黎锦、黎语冰、普通服饰体验等"),
    ]
    add_table(doc, ["规则", "判断条件", "典型说明"], rule_rows, [1900, 3850, 3276], font_size=8.7)
    add_body(doc, "筛选不是简单关键词计数，而是分层使用正文、来源关键词、地域锚点、民族锚点、文化事项和负向模式。强关联规则保证高置信样本可以直接进入建模；组合条件用于扩大覆盖面；证据不足的记录保留在待复核集合中，不直接删除，从而兼顾精度、召回率和后续可追溯性。")
    add_heading(doc, "3.4 文化主题分类", 2)
    add_body(doc, "在研究对象筛选完成后，系统进一步将相关微博映射为民族节庆、非遗技艺、民族饮食、民族文化景点和民族歌舞民俗五类文化主题。一条微博可以同时命中多个主题，例如“三月三长桌宴”可同时属于民族节庆和民族饮食；因此主题统计采用多标签口径，而不是互斥单分类。")
    add_heading(doc, "3.5 数据规模", 2)
    scale_rows = [
        ("原始采集记录", "308,384", "多关键词采集，包含重复微博"),
        ("去重后微博", "190,753", "按微博ID等规则合并"),
        ("候选微博", "20,323", "命中基础主题词或组合证据"),
        ("自动保留微博", "3,966", "满足高置信主题规则"),
        ("待人工复核微博", "16,357", "证据不足或存在歧义"),
        ("候选用户", "11,473", "候选微博涉及用户"),
        ("核心研究用户", "1,505", "进入特征建模与聚类"),
    ]
    add_table(doc, ["阶段", "数量", "说明"], scale_rows, [2550, 1550, 4926])
    add_body(doc, "在3,966条自动保留微博中，非遗技艺相关微博1,986条、民族节庆957条、民族歌舞民俗946条、民族饮食743条、民族文化景点622条。由于一条微博可同时命中多个主题，主题计数之和大于自动保留微博总数。", after=0)
    add_heading(doc, "3.6 筛选审计样本", 2)
    add_body(doc, "建模阶段保留400条筛选验证样本，其中自动保留样本200条、待复核样本200条，用于检查规则覆盖和语义边界。前端筛选审计工作台从中组织200条分层展示样本，分别覆盖高置信保留和待复核记录，并呈现正文、来源关键词、命中证据、负向证据、评分和重复采集行数。该工作台的目的在于支持复核，而不是把算法预标注等同于人工真值。", after=0)

    page_break(doc)
    add_heading(doc, "4 数据处理与存储", 1)
    add_heading(doc, "4.1 数据处理流程", 2)
    process_rows = [
        ("1", "历史数据导入", "读取微博正文、用户属性和用户关系CSV"),
        ("2", "去重与标准化", "统一ID、时间、数值和缺失值，合并重复采集记录"),
        ("3", "主题相关性筛选", "结合民族、地域、文化和负向证据计算筛选状态"),
        ("4", "研究对象形成", "形成自动保留微博、待复核微博和核心用户集合"),
        ("5", "特征与关系汇总", "构建110字段用户特征表和有向互动边表"),
        ("6", "前端统计接口", "将关键指标汇总为dashboard.json供系统静态读取"),
    ]
    add_table(doc, ["步骤", "处理环节", "输出"], process_rows, [800, 2250, 5976])
    add_heading(doc, "4.2 结构化数据表", 2)
    data_rows = [
        ("related_weibo_posts.csv", "3,966", "主题相关微博及筛选证据"),
        ("pending_review_posts.csv", "16,357", "待复核微博"),
        ("core_users.csv", "1,505", "核心研究用户"),
        ("user_features.csv", "1,505 × 110", "用户属性、内容、互动与网络特征"),
        ("user_edges.csv", "97,133", "核心用户指向全部互动对象的有向边"),
        ("core_user_edges.csv", "335", "核心用户之间的内部有向边"),
        ("cluster_assignments.csv", "1,505", "聚类编号、中心距离与PCA坐标"),
    ]
    add_table(doc, ["文件", "规模", "用途"], data_rows, [3200, 1550, 4276], font_size=8.8)
    add_heading(doc, "4.3 筛选质量说明", 2)
    add_body(doc, "项目保留了400条筛选验证样本，其中包含自动保留样本和待复核样本。当前复核标签由算法语义审查形成，并非两名标注者独立人工双标。因此，它更适合作为规则流程检查，而不能作为严格的独立测试集；报告不将其准确率包装为人工验证结论。")
    add_callout(doc, "内容1完成度", "虽然本阶段没有重新联网爬取，但已经完成既有社交网络数据的读取、去重、标准化、筛选、结构化输出和系统化展示，能够作为内容1的可验收实践成果。")
    add_heading(doc, "4.4 可复现性设计", 2)
    add_body(doc, "项目将规则、脚本和结果分开保存。筛选词表集中记录在config/weibo_topic_rules.json中；研究对象构建、用户特征汇总、聚类实验和前端数据生成分别由独立Python脚本完成；每个阶段的CSV、JSON和图表保存在outputs目录。当前端需要更新时，只需重新运行汇总脚本即可生成dashboard.json，避免在页面代码中手工填写指标。")
    add_body(doc, "所有用户ID和微博ID在处理过程中均作为字符串保存，防止电子表格或数值类型导致长整数精度丢失。日期字段统一为可解析格式，点赞、评论、转发和粉丝数统一转换为数值；缺失值按照字段含义填充为空文本、0或“未知/其他”。这些处理使后续建模和系统展示使用同一数据口径。", after=0)
    add_heading(doc, "4.5 数据管理与使用边界", 2)
    management_rows = [
        ("本地存储", "原始数据、处理中间表和系统数据均保存在项目目录，不依赖云数据库"),
        ("只读原始表", "分析脚本读取原始CSV后生成新文件，不覆盖既有采集结果"),
        ("分层输出", "原始层、筛选层、建模层和展示层分别保存，便于追踪数据来源"),
        ("公开展示限制", "报告只展示汇总指标和必要案例，不批量公开用户ID及完整关系明细"),
        ("结果有效期", "全部结论对应2025年8月16日前的历史数据快照，不代表实时状态"),
    ]
    add_table(doc, ["管理要求", "实施方式"], management_rows, [2100, 6926], font_size=8.7)
    add_body(doc, "本项目使用的是社交平台历史公开信息，但公开可见不等于可以脱离研究目的无限扩散。因而系统定位为课程本地分析原型，保留原始链接用于结果复核，同时在报告中避免输出大规模个人标识信息。", after=0)

    page_break(doc)
    add_heading(doc, "5 用户特征与关系建模", 1)
    add_heading(doc, "5.1 多视图特征体系", 2)
    feature_rows = [
        ("用户属性视图", "14", "账号类型、认证、地域、粉丝数、关注数、微博数及其变换"),
        ("内容兴趣视图", "11", "五类文化主题的微博数、占比、主题广度和来源关键词"),
        ("互动行为视图", "12", "点赞、评论、转发、互动对象、强度、活跃跨度和比例"),
        ("核心网络视图", "10", "入度、出度、邻居数、PageRank、连通分量、互惠与孤立"),
    ]
    add_table(doc, ["视图", "建模/补充特征数", "主要变量"], feature_rows, [1900, 1800, 5326])
    add_body(doc, "主聚类模型使用用户属性、内容兴趣和互动行为三个视图。核心网络特征不直接进入主模型，原因是核心用户内部关系较稀疏；网络指标作为解释和消融分析的补充证据，避免少量内部边对群体划分产生过度影响。")
    add_heading(doc, "5.2 特征预处理", 2)
    preprocess_rows = [
        ("长尾计数", "对粉丝数、互动数等采用log1p变换，降低极端值影响"),
        ("比例变量", "保留0—1区间，表示主题占比和互动类型占比"),
        ("类别变量", "采用独热编码表示账号类型、认证和地域"),
        ("视图尺度", "每个视图分别StandardScaler标准化后等权拼接"),
        ("标识字段", "ID、昵称、文本日期等不直接进入聚类模型"),
    ]
    add_table(doc, ["类型", "处理方式"], preprocess_rows, [1800, 7226])
    add_heading(doc, "5.3 关系网络构建", 2)
    add_body(doc, "互动关系按“源用户→目标用户”形成有向边，并分别记录点赞、评论和转发次数及强度。核心用户对外关系包含97,133条有向边，用于刻画用户的全部互动行为；核心用户内部网络包含335条有向边，用于关系图展示和网络位置解释。内部网络中有259名非孤立用户、1,246名孤立用户，最大连通分量规模为172，互惠有向边48条。")
    add_heading(doc, "5.4 网络指标及解释口径", 2)
    metric_rows = [
        ("入度", "指向该用户的核心内部有向边数量", "观察被核心用户互动的程度"),
        ("出度", "该用户指向其他核心用户的有向边数量", "观察主动互动范围"),
        ("加权度", "按点赞、评论、转发次数累计的边强度", "区分偶发联系和重复互动"),
        ("PageRank", "结合入边数量与来源节点重要性计算", "辅助识别网络中的关键传播位置"),
        ("连通分量", "忽略方向后彼此可达的一组节点", "判断网络是否形成较大互动结构"),
        ("互惠关系", "两个用户之间同时存在双向有向边", "观察双向互动迹象"),
    ]
    add_table(doc, ["指标", "定义", "项目中的用途"], metric_rows, [1600, 3900, 3526], font_size=8.6)
    add_body(doc, "由于内部网络覆盖不足，PageRank、连通分量和互惠关系仅作为画像补充。系统不会把内部孤立用户解释为“没有社交关系”，因为这些用户仍可能与大量非核心账号发生互动；相应地，97,133条对外关系比335条内部关系更能反映总体互动量。", after=0)
    add_heading(doc, "5.5 关系数据质量检查", 2)
    relation_checks = [
        ("方向一致性", "统一使用源用户→目标用户，避免在不同页面交换方向"),
        ("重复合并", "同一源用户和目标用户的多条记录按互动类型与强度汇总"),
        ("内部边识别", "仅当源用户和目标用户都属于1,505名核心用户时进入内部网络"),
        ("孤立节点保留", "内部无边用户仍保留在用户表和聚类样本中，不从研究对象删除"),
        ("指标分层", "对外关系用于行为特征，内部关系用于网络图和结构解释"),
    ]
    add_table(doc, ["检查项", "处理说明"], relation_checks, [2100, 6926], font_size=8.7)
    add_body(doc, "质量检查的核心是区分“用户没有互动”与“当前内部网络没有捕获到互动”。前者是行为结论，后者只是数据覆盖状态。本项目只报告后者，并通过对外关系总量、内部非孤立用户数和最大连通分量等指标共同说明网络数据的可用范围。", after=0)

    page_break(doc)
    add_heading(doc, "6 群体聚类实验", 1)
    add_heading(doc, "6.1 基线模型与K值选择", 2)
    add_body(doc, "基线采用“视图内标准化 + 三视图等权拼接 + KMeans”。在K=2至8之间比较轮廓系数、Calinski-Harabasz指数、Davies-Bouldin指数、随机种子稳定性和最小簇规模。综合客观指标，K=2更合适；考虑到系统需要形成更具体的用户画像，同时保留K=3作为解释性方案。")
    compare_rows = [
        ("K=2", "0.192", "266.45", "2.208", "0.995", "989 / 516", "客观推荐"),
        ("K=3", "0.174", "202.25", "2.118", "0.938", "945 / 420 / 140", "解释性展示"),
    ]
    add_table(doc, ["方案", "轮廓系数", "CH", "DBI", "随机种子ARI", "簇规模", "用途"], compare_rows, [900, 1120, 1050, 1050, 1250, 1850, 1806], font_size=8.5)
    add_figure(doc, ROOT / "outputs" / "interpretive_clustering_k3" / "k_selection_metrics.png", "图6-1  K=2至8的聚类指标比较", width=5.95)

    page_break(doc)
    add_heading(doc, "6.2 K=3解释性群体画像", 2)
    cluster_rows = [
        ("1 低频个体参与者", "945（62.8%）", "1,183", "1.61", "4", "7.4%", "普通未认证用户居多，低频参与话题传播"),
        ("2 高影响力机构传播者", "420（27.9%）", "453,188", "2.97", "101.5", "19.5%", "媒体、政府、文化机构占比较高，传播影响力强"),
        ("3 核心互动型传播者", "140（9.3%）", "125,445", "6.64", "59.5", "76.4%", "相关发文更频繁，在核心内部网络中连接明显"),
    ]
    add_table(doc, ["群体", "规模", "粉丝中位数", "平均相关微博", "互动记录中位数", "网络非孤立占比", "解释"], cluster_rows, [1500, 1050, 1050, 1050, 1150, 1150, 2076], font_size=7.9)
    add_figure(doc, ROOT / "outputs" / "interpretive_clustering_k3" / "pca_clusters.png", "图6-2  K=3群体的PCA二维投影", width=5.85)
    add_body(doc, "PCA图用于辅助观察群体在低维空间中的分布，不代表原始特征只有两个维度，也不应仅凭二维投影判断聚类质量。群体命名来自簇内账号类型、粉丝规模、发文数量、互动强度和网络连接比例的联合特征。", after=0)

    page_break(doc)
    add_heading(doc, "6.3 多模型比较", 2)
    add_body(doc, "为避免仅凭单一算法形成结论，项目在相同三视图特征空间中比较KMeans、高斯混合模型、Ward层次聚类、谱聚类和Birch，并分别考察K=2与K=3。综合得分只用于同一K内部排序，由轮廓系数、CH指数、DBI指数、子采样稳定性和簇规模平衡共同构成，不作为跨实验的绝对评价。")
    model_rows = [
        ("KMeans", "0.890", "1", "0.689", "1", "两组均为综合第一"),
        ("谱聚类", "0.508", "2", "0.450", "3", "轮廓较高，但稳定性与簇平衡不足"),
        ("Birch", "0.501", "3", "0.519", "2", "速度快，综合表现次于KMeans"),
        ("高斯混合GMM", "0.425", "4", "0.428", "5", "稳定性较好，但分离度偏弱"),
        ("Ward层次聚类", "0.352", "5", "0.436", "4", "结果可解释，综合指标一般"),
    ]
    add_table(doc, ["模型", "K=2得分", "排名", "K=3得分", "排名", "结论"], model_rows, [1650, 1100, 700, 1100, 700, 3776], font_size=8.5)
    add_figure(doc, ROOT / "outputs" / "model_comparison" / "model_comparison.png", "图6-3  K=2与K=3多模型综合比较", width=6.1)
    add_body(doc, "比较结果支持继续采用KMeans作为系统主模型。该选择不表示KMeans在任何数据上都优于其他方法，而是说明在本项目样本、特征和评价口径下，它在可解释性、稳定性、簇规模平衡和运行成本之间更合适。", after=0)

    page_break(doc)
    add_heading(doc, "6.4 视图消融分析", 2)
    add_body(doc, "项目进一步比较属性、内容、互动单视图及其组合。互动单视图在同组综合评价中最高，说明点赞、评论、转发、互动对象和活跃跨度对区分用户参与方式具有较强作用；内容与属性视图则提供群体命名和业务解释所需的信息。主系统仍采用三视图等权方案，原因是项目目标不只是追求单一内部指标，还需要形成包含账号属性、内容兴趣与互动行为的完整画像。")
    add_figure(doc, ROOT / "outputs" / "model_comparison" / "view_ablation_k2.png", "图6-4  K=2条件下的多视图特征消融比较", width=6.0)
    add_heading(doc, "6.5 聚类结果解释原则", 2)
    add_body(doc, "第一，群体名称是对簇中心和统计分布的概括，不是用户身份标签。第二，粉丝数反映潜在影响范围，不能替代真实传播效果。第三，网络非孤立占比只说明用户是否出现在已采集的核心内部关系中。第四，K=2承担客观基线，K=3承担系统展示和业务解释，两者用途不同，不应混写为唯一真值。", after=0)

    page_break(doc)
    add_heading(doc, "7 可视化系统设计与实现", 1)
    add_heading(doc, "7.1 技术架构", 2)
    architecture_rows = [
        ("数据层", "CSV / JSON", "保存筛选结果、用户特征、聚类结果和关系边"),
        ("汇总层", "Python + pandas", "清洗字段、计算统计指标并生成dashboard.json"),
        ("展示层", "React + Vite", "实现九个功能模块、状态管理与响应式布局"),
        ("可视化层", "ECharts", "绘制柱状图、折线图、饼图、热力图、桑基图、散点图和关系网络"),
        ("图标与交互", "Lucide React", "提供导航、筛选、检索、分页和工具提示"),
    ]
    add_table(doc, ["层次", "技术", "作用"], architecture_rows, [1500, 2000, 5526])
    add_heading(doc, "7.2 系统模块", 2)
    module_rows = [
        ("综合总览", "四项核心指标、筛选漏斗、文化主题、年度趋势、账号类型、高互动微博"),
        ("数据处理", "六步处理流程、结构化文件、关键词、地域与质量边界"),
        ("筛选审计", "筛选分流、理由分布、规则说明、样本检索和证据详情"),
        ("内容传播", "年度趋势、主题热力、关键词、话题标签、互动排行和传播路径"),
        ("用户聚类", "K切换、指标卡、群体画像、PCA散点、账号构成和K值比较"),
        ("关系网络", "群体过滤、关系强度过滤、节点详情和网络概况"),
        ("用户明细", "昵称/ID/IP检索、群体筛选、账号筛选和分页表格"),
        ("典型案例", "代表用户、主题案例、一阶关系网络和代表微博证据链"),
        ("方法说明", "研究问题、四类特征、聚类流程、解释原则和交付定位"),
    ]
    add_table(doc, ["页面", "展示内容"], module_rows, [1800, 7226])
    add_heading(doc, "7.3 全局联动机制", 2)
    add_body(doc, "综合总览、内容传播、关系网络、用户明细和典型案例共享年份、文化主题、用户群体和地域类型四项筛选条件。用户选择任一条件后，系统首先确定符合条件的微博集合，再映射到关联核心用户，并据此刷新统计卡片、图表、网络节点、用户列表和案例内容。页面顶部持续显示当前研究子集规模，避免不同页面使用不一致样本。", after=0)

    page_break(doc)
    add_heading(doc, "7.4 系统界面", 2)
    add_figure(doc, ASSET_DIR / "system_overview_current.png", "图7-1  系统综合总览页面", width=6.18)
    add_body(doc, "总览页在首屏明确标注研究对象口径，并用筛选漏斗串联内容1的数据处理过程和内容5的核心用户结果。指标卡、主题分布和时间趋势能够支撑项目汇报时的整体介绍。", after=0)

    page_break(doc)
    add_figure(doc, ASSET_DIR / "system_audit.png", "图7-2  筛选审计页面", width=6.18)
    add_body(doc, "筛选审计页将去重微博分为候选、自动保留和待人工复核三条路径，显示3,414条强关联保留记录和552条组合条件保留记录。样本工作台支持按状态和关键词检索，并在详情区呈现命中证据与原始链接。", after=0)

    page_break(doc)
    add_figure(doc, ASSET_DIR / "system_content.png", "图7-3  内容传播分析页面", width=6.18)
    add_body(doc, "内容传播页围绕3,966条相关微博展示2011—2025年年度趋势、主题交叉、关键词与主题热力、话题标签、互动排行和“关键词—文化主题—用户群体”传播路径。所有图表均随全局筛选条件联动。", after=0)

    page_break(doc)
    add_figure(doc, ASSET_DIR / "system_clusters_current.png", "图7-4  用户聚类页面（K=3解释性方案）", width=6.18)
    add_body(doc, "聚类页支持K=2和K=3结果切换。每个群体卡片展示规模、主要账号、粉丝中位数、平均相关微博、互动记录中位数和网络非孤立占比；PCA散点和账号类型构成用于补充比较。", after=0)

    page_break(doc)
    add_figure(doc, ASSET_DIR / "system_network_current.png", "图7-5  核心用户内部关系网络页面", width=6.18)
    add_body(doc, "关系页将259名非孤立用户和335条内部有向边绘制为力导向图。节点颜色对应K=3群体，节点大小综合粉丝数与网络邻居数，边宽反映加权互动强度；用户可按群体和最小关系强度过滤并点击查看节点详情。", after=0)

    page_break(doc)
    add_figure(doc, ASSET_DIR / "system_cases.png", "图7-6  典型案例分析页面", width=6.18)
    add_body(doc, "典型案例页提供用户案例和主题案例两种模式。用户案例将代表账号的群体归属、粉丝规模、相关微博、互动强度、主题参与和一阶关系网络组织在同一页面；主题案例则比较主题年度变化、群体构成、代表用户与代表微博，形成从统计到原始内容的证据链。", after=0)

    page_break(doc)
    add_heading(doc, "8 结果分析", 1)
    add_heading(doc, "8.1 用户群体结构", 2)
    add_body(doc, "低频个体参与者是样本主体，占62.8%。该群体以普通未认证用户为主，粉丝中位数和互动记录均较低，说明民族文化旅游话题的传播基础仍由大量轻量参与用户构成。其参与方式更接近单次发布、转发或低频互动。")
    add_body(doc, "高影响力机构传播者占27.9%，粉丝中位数约45.3万，互动记录中位数为101.5。媒体、政府和文化机构在该群体中较集中，说明正式机构账号、新闻媒体和文化传播主体是扩大话题可见度的重要力量。")
    add_body(doc, "核心互动型传播者规模最小，占9.3%，但平均相关微博达到6.64条，核心网络非孤立占比达到76.4%。这一群体并非粉丝最多，却更频繁地参与相关内容，并更可能出现在核心用户之间的互动结构中，适合在系统中单独识别。")
    add_heading(doc, "8.2 内容兴趣", 2)
    add_body(doc, "非遗技艺是自动保留微博中数量最多的主题，说明黎锦、传统技艺、非遗活动等内容具有较强识别度和传播基础。民族节庆与民族歌舞民俗数量接近，三月三等节庆活动能够同时带动歌舞、仪式和地方旅游内容。民族饮食和文化景点同样可纳入研究，但必须与民族或文化证据组合使用，不能仅凭“美食”“景点”等泛词判断相关性。")
    add_heading(doc, "8.3 关系网络", 2)
    add_body(doc, "核心用户之间的内部关系明显稀疏：1,505名核心用户中仅259名在内部网络中非孤立。这一现象并不意味着其缺少传播行为，因为核心用户对外关系共有97,133条；它更可能说明多数核心用户与大量非核心用户互动，而核心用户彼此之间的直接关系采集较少。因此，本项目把网络结构用于补充解释，而不将其作为唯一结论来源。")
    add_heading(doc, "8.4 典型案例的使用方式", 2)
    add_body(doc, "典型案例不是从个别微博反推总体结论，而是用于解释统计结果。用户案例优先选择各群体中距离簇中心较近、主题信息较完整或网络位置具有代表性的账号；主题案例则从五类文化主题中汇总年度趋势、用户群体构成和高互动内容。汇报时可先展示总体分布，再进入案例页核对代表微博，从而形成“总体指标—群体画像—具体内容”的递进证据。")
    add_heading(doc, "8.5 对项目实践的启示", 2)
    add_body(doc, "结果显示，海南民族文化旅游话题同时依赖大规模低频参与者、具有覆盖能力的机构传播者和高频互动的核心传播者。若面向实际文化传播场景，机构账号适合承担权威发布和扩大可见度，核心互动型用户适合承担持续讨论和社群连接，普通参与者则构成话题扩散的广泛基础。该判断只描述本样本中的传播角色，不涉及价值排序。")
    add_heading(doc, "8.6 内容、用户与网络的联合解释", 2)
    joint_rows = [
        ("低频个体参与者", "相关微博均值1.61；以非遗技艺为主", "网络非孤立占比7.4%", "构成广泛参与基础"),
        ("高影响力机构传播者", "粉丝中位数45.3万；相关微博均值2.97", "网络非孤立占比19.5%", "承担信息发布和覆盖扩展"),
        ("核心互动型传播者", "相关微博均值6.64；主题广度较高", "网络非孤立占比76.4%", "承担持续参与和内部连接"),
    ]
    add_table(doc, ["群体", "内容与属性证据", "网络证据", "综合角色"], joint_rows, [1900, 3400, 1800, 1926], font_size=8.4)
    add_body(doc, "联合解释表表明，群体差异不是由单个变量决定。高影响力机构传播者的主要特征是粉丝覆盖和机构属性，核心互动型传播者的主要特征是持续发文和内部连接，低频个体参与者则以数量规模形成传播基础。系统通过全局筛选和典型案例，使上述统计判断能够返回原始微博和具体用户进行复核。", after=0)
    add_callout(doc, "关键判断", "项目数据足以支撑用户多视图聚类、画像比较和原型系统；但若未来转向严格论文研究，应补充人工双标、独立验证集和更完整的核心用户关系采集。", fill=SOFT_GOLD, accent=GOLD)

    page_break(doc)
    add_heading(doc, "9 系统测试与验证", 1)
    add_heading(doc, "9.1 构建与功能测试", 2)
    test_rows = [
        ("生产构建", "npm run build", "通过", "Vite生成可部署dist目录，无构建错误"),
        ("综合总览", "4个ECharts画布", "通过", "漏斗、主题、年度和账号图均渲染"),
        ("数据处理", "文件表和2个图表", "通过", "核心文件记录数与汇总数据一致"),
        ("筛选审计", "2个图表和样本工作台", "通过", "状态过滤、搜索和证据详情可用"),
        ("内容传播", "6个可视化画布", "通过", "趋势、热力、排行和桑基路径均渲染"),
        ("聚类切换", "K=2 / K=3", "通过", "指标、群体卡、散点和构成同步更新"),
        ("关系网络", "259节点、335边", "通过", "支持缩放、拖动、过滤和节点详情"),
        ("用户检索", "昵称、ID、IP", "通过", "搜索结果和分页实时更新"),
        ("典型案例", "用户/主题双模式", "通过", "代表用户、主题和微博证据可切换"),
        ("方法说明", "口径与限制", "通过", "明确禁止身份推断和过度解释"),
    ]
    add_table(doc, ["测试项", "检查内容", "结果", "说明"], test_rows, [1700, 2300, 1000, 4026], font_size=8.6)
    add_heading(doc, "9.2 响应式与画布验证", 2)
    add_body(doc, "系统在1,440×1,000桌面视口和390×844移动视口下分别检查。移动端侧栏折叠为顶部菜单，统计卡片调整为两列，图表宽度随容器缩放，页面未出现横向溢出。")
    canvas_rows = [
        ("桌面端总览", "4", "画布宽423—625像素", "非空"),
        ("桌面端内容传播", "6", "趋势、热力、排行和桑基路径", "非空"),
        ("桌面端筛选审计", "2", "分流结果和筛选理由", "非空"),
        ("桌面端典型案例", "2", "主题参与和一阶网络/趋势", "非空"),
        ("关系网络", "1", "821×620像素", "非空"),
    ]
    add_table(doc, ["场景", "画布数", "尺寸/内容", "像素检查"], canvas_rows, [2100, 1200, 3726, 2000])
    add_figure(doc, ASSET_DIR / "system_mobile.png", "图9-1  系统移动端响应式页面", width=2.45)
    add_heading(doc, "9.3 数据一致性与联动测试", 2)
    consistency_rows = [
        ("全量状态", "全部年份、主题、群体、地域", "3,966条微博；1,505名核心用户"),
        ("组合筛选", "2025年 + 非遗技艺", "596条微博；313名核心用户"),
        ("主题联动", "民族饮食", "743条微博；383名核心用户"),
        ("网络联动", "民族饮食研究子集", "54个非孤立节点；54条内部边"),
        ("重置操作", "清除四项筛选", "恢复3,966条微博和1,505名用户"),
    ]
    add_table(doc, ["测试", "条件", "结果"], consistency_rows, [1700, 3300, 4026], font_size=8.6)
    add_body(doc, "联动测试表明，全局筛选不仅修改页面标签，还会重新计算微博数、用户数、主题分布、代表内容和网络子图。测试完成后系统已恢复全量状态，便于验收时直接演示。", after=0)
    page_break(doc)
    add_heading(doc, "10 项目实施与成果总结", 1)
    add_heading(doc, "10.1 实施阶段", 2)
    stage_rows = [
        ("阶段一", "课题理解与数据盘点", "核对项目指南，明确内容1和内容5；检查微博正文、用户属性和关系表"),
        ("阶段二", "研究对象筛选", "制定民族、地域、文化和负向规则，形成自动保留与待复核集合"),
        ("阶段三", "特征与网络建模", "汇总用户属性、内容兴趣、互动行为和内部网络指标"),
        ("阶段四", "聚类实验", "比较K值、算法和视图组合，确定K=2基线与K=3解释方案"),
        ("阶段五", "系统开发", "完成九模块前端、全局筛选、审计、网络和案例联动"),
        ("阶段六", "测试与报告", "完成生产构建、桌面/移动验证、结果复核和文档整理"),
    ]
    add_table(doc, ["阶段", "工作主题", "主要完成内容"], stage_rows, [1300, 2300, 5426], font_size=8.6)
    add_heading(doc, "10.2 关键问题与处理", 2)
    problem_rows = [
        ("研究对象容易被误解", "将“多民族用户”限定为民族文化话题传播参与者，不推断真实民族身份"),
        ("景点、美食等词过宽", "仅在与海南、民族或具体文化事项形成组合证据时保留"),
        ("原始记录重复较多", "按微博ID等字段去重，并保留重复行数作为审计信息"),
        ("内部关系网络稀疏", "主聚类使用属性、内容和互动三视图，网络仅用于补充解释"),
        ("K=2解释较粗", "保留K=2客观基线，同时提供K=3解释性群体画像"),
        ("页面信息割裂", "增加四项全局筛选，使五个核心分析页面围绕同一子集联动"),
    ]
    add_table(doc, ["问题", "处理方式"], problem_rows, [3000, 6026], font_size=8.7)
    add_heading(doc, "10.3 基础成果完成情况", 2)
    completion_rows = [
        ("内容1：数据采集与存储", "已完成历史数据导入、去重、标准化、筛选和结构化存储展示", "完成"),
        ("内容5：关系挖掘与群体聚类", "已完成多视图特征、关系网络、K值比较和三类用户画像", "完成"),
        ("可视化原型系统", "九个模块可运行，支持全局筛选、审计、网络和案例分析", "完成"),
        ("项目实践报告", "形成数据、方法、系统、测试和结论完整记录", "完成"),
    ]
    add_table(doc, ["验收项", "完成说明", "状态"], completion_rows, [2600, 5176, 1250], font_size=8.8)
    add_body(doc, "按照项目指南，基础成果由可视化原型系统和项目实践报告共同构成。当前版本已经形成可运行系统、结构化数据、分析脚本、聚类结果、测试记录和正式报告，具备开展课程展示与结项验收的基本条件。", after=0)

    page_break(doc)
    add_heading(doc, "11 局限、改进与结论", 1)
    add_heading(doc, "11.1 当前局限", 2)
    limitation_rows = [
        ("数据时效", "使用历史采集快照，不代表当前微博实时状态"),
        ("筛选验证", "400条验证样本不是人工双人独立标注，指标可能偏乐观"),
        ("关系完整性", "内部网络边较少，存在1,246名内部孤立用户"),
        ("群体命名", "名称来自簇特征解释，不是用户的真实社会身份标签"),
        ("平台代表性", "关键词采样和微博平台机制可能带来选择偏差"),
    ]
    add_table(doc, ["局限", "影响"], limitation_rows, [1900, 7126])
    add_heading(doc, "11.2 后续改进", 2)
    improvement_rows = [
        ("P1", "组织两名成员独立标注筛选样本，计算一致性并形成独立测试集"),
        ("P2", "补采核心用户之间的关注、转发和评论关系，提高网络覆盖率"),
        ("P3", "增加时间窗口筛选，比较节庆前后或年度之间的群体变化"),
        ("P4", "增加群体代表微博、关键词云和主题对比，增强解释性"),
        ("P5", "在课程基础成果稳定后，再评估是否扩展为普通会议论文"),
    ]
    add_table(doc, ["优先级", "改进内容"], improvement_rows, [1200, 7826])
    add_heading(doc, "11.3 结论", 2)
    add_body(doc, "本项目证明了既有微博数据能够支撑“内容1 + 内容5”的完整实践链路。通过规则筛选和结构化处理，项目形成3,966条高置信相关微博、1,505名核心用户、97,133条对外有向关系和335条内部关系；通过多视图KMeans获得客观K=2结构和解释性K=3画像；通过React与ECharts完成九模块可视化系统。")
    add_body(doc, "就项目制基础成果而言，当前版本已经具备可演示、可复核、可继续迭代的条件。下一阶段应优先围绕系统内容完善、人工筛选复核和汇报材料组织推进，不必立即承担论文级模型创新压力。", after=0)
    add_callout(doc, "最终判断", "本课题可完成。现有数据足以完成可视化原型和项目实践报告；最需要注意的不是算力，而是研究对象口径、筛选验证的真实性和网络稀疏性的如实说明。")

    page_break(doc)
    add_heading(doc, "参考文献", 1)
    references = [
        "[1] 胥桂仙. 研究生培养“项目制”教改项目简介：数据挖掘应用与实践[项目指南]. 2026.",
        "[2] MacQueen J. Some Methods for Classification and Analysis of Multivariate Observations[C]//Proceedings of the Fifth Berkeley Symposium on Mathematical Statistics and Probability. 1967: 281-297.",
        "[3] Rousseeuw P J. Silhouettes: A Graphical Aid to the Interpretation and Validation of Cluster Analysis[J]. Journal of Computational and Applied Mathematics, 1987, 20: 53-65.",
        "[4] Calinski T, Harabasz J. A Dendrite Method for Cluster Analysis[J]. Communications in Statistics, 1974, 3(1): 1-27.",
        "[5] Davies D L, Bouldin D W. A Cluster Separation Measure[J]. IEEE Transactions on Pattern Analysis and Machine Intelligence, 1979, PAMI-1(2): 224-227.",
        "[6] Page L, Brin S, Motwani R, Winograd T. The PageRank Citation Ranking: Bringing Order to the Web[R]. Stanford InfoLab, 1999.",
        "[7] Pedregosa F, Varoquaux G, Gramfort A, et al. Scikit-learn: Machine Learning in Python[J]. Journal of Machine Learning Research, 2011, 12: 2825-2830.",
        "[8] Apache ECharts. ECharts可视化图表库[软件文档].",
        "[9] React Team. React用户界面开发库[软件文档].",
    ]
    for item in references:
        add_body(doc, item, after=5, align=WD_ALIGN_PARAGRAPH.LEFT)

    page_break(doc)
    add_heading(doc, "附录A 系统运行说明", 1)
    add_heading(doc, "A.1 数据更新", 2)
    add_body(doc, "当筛选表、用户特征表或聚类结果更新后，在项目根目录执行下列命令重新生成前端统计数据：", align=WD_ALIGN_PARAGRAPH.LEFT)
    add_callout(doc, "命令", "C:\\Users\\34399\\.cache\\codex-runtimes\\codex-primary-runtime\\dependencies\\python\\python.exe scripts\\build_dashboard_data.py", fill=LIGHT, accent=DARK_BLUE)
    add_heading(doc, "A.2 启动系统", 2)
    run_rows = [
        ("1", "推荐方式", "双击项目根目录中的“启动可视化系统.bat”"),
        ("2", "进入目录", "cd C:\\pycharm\\group_4\\visual-system"),
        ("3", "安装依赖", "npm install"),
        ("4", "启动服务", "npm run dev -- --port 4173"),
        ("5", "打开地址", "http://localhost:4173/"),
        ("6", "生产构建", "npm run build"),
    ]
    add_table(doc, ["步骤", "操作", "命令/地址"], run_rows, [900, 1800, 6326], font_size=8.8)
    add_heading(doc, "A.3 核心输出目录", 2)
    path_rows = [
        ("outputs/research_object_tables_v2/processed_data", "微博筛选和核心用户初表"),
        ("outputs/modeling_tables_v2", "用户特征与有向关系边"),
        ("outputs/baseline_clustering", "K=2基线结果"),
        ("outputs/interpretive_clustering_k3", "K=3解释性结果"),
        ("outputs/project_practice_report", "项目实践报告"),
        ("visual-system", "可视化系统源码与构建结果"),
    ]
    add_table(doc, ["目录", "内容"], path_rows, [4700, 4326], font_size=8.8)

    page_break(doc)
    add_heading(doc, "附录B 核心字段与指标说明", 1)
    add_heading(doc, "B.1 微博层字段", 2)
    post_fields = [
        ("微博ID", "微博记录的唯一标识，按字符串保存"),
        ("用户ID", "微博发布用户标识，按字符串保存"),
        ("微博正文", "主题筛选、关键词和案例分析的主要文本"),
        ("发布时间", "用于年度趋势和时间范围筛选"),
        ("来源关键词", "原始采集任务使用的关键词及补充证据"),
        ("文化主题", "五类多标签主题，可同时命中多个类别"),
        ("筛选状态", "自动保留或待人工复核"),
        ("筛选理由", "强关联、组合条件、证据不足或负向降级"),
        ("点赞/评论/转发", "用于内容互动强度和代表微博排行"),
    ]
    add_table(doc, ["字段", "说明"], post_fields, [2300, 6726], font_size=8.7)
    add_heading(doc, "B.2 用户层字段", 2)
    user_fields = [
        ("账号类型", "普通用户、其他认证账号、媒体/政府/文化机构等"),
        ("地域类型", "海南、其他国内、海外、未知/其他"),
        ("相关微博数", "用户发布的自动保留微博数量"),
        ("主题类别数", "用户参与的文化主题广度"),
        ("互动记录数", "用户关系表中涉及点赞、评论、转发的记录量"),
        ("互动对象数", "去重后的互动目标用户数量"),
        ("核心网络指标", "入度、出度、PageRank、连通分量和互惠状态"),
        ("聚类编号", "K=2基线或K=3解释方案下的群体归属"),
        ("中心距离", "用户到所属簇中心的标准化空间距离"),
    ]
    add_table(doc, ["字段", "说明"], user_fields, [2300, 6726], font_size=8.7)
    add_heading(doc, "B.3 报告复核要点", 2)
    add_body(doc, "复核本项目时，应同时检查四项内容：一是研究对象定义是否始终指向话题传播参与者；二是3,966条自动保留微博与16,357条待复核微博是否明确区分；三是K=2基线和K=3解释方案是否分别说明用途；四是335条内部关系的稀疏性是否在系统和报告中如实披露。", after=0)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT_PATH)
    return OUTPUT_PATH


if __name__ == "__main__":
    path = build_report()
    print(path)
