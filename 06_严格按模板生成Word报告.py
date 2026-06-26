"""
严格按照《数据可视化大作业模板.doc》结构生成 Word 课程论文。

模板提取到的关键要求：
1. 题名页包含：题目、班级、姓名、学号；
2. 摘要不超过 300 字；
3. 关键词约 4 个，用中文分号“；”分隔；
4. 大作业课程论文字数一般要求 4000 字以上；
5. 章节结构包含：引言、数据采集与预处理、数据分析与可视化、
   基于 Streamlit 的交互式 Web 应用设计与开发、总结与展望、参考文献、附件程序代码；
6. 图居中，图题在图下方；表题在表上方；
7. 参考文献不少于 10 篇，其中至少 1 篇外文文献；
8. 全文字体宋体、黑色、一倍行距。
"""

from __future__ import annotations

from pathlib import Path
import re

import pandas as pd
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
CLEAN_PATH = ROOT / "data" / "processed" / "bilibili_knowledge_clean.csv"
IMAGE_DIR = ROOT / "outputs" / "report_images"
OUTPUT_DOCX = ROOT / "B站知识区热门视频传播效果数据可视化分析报告_严格版.docx"

FONT_NAME = "宋体"
BLACK = RGBColor(0, 0, 0)


ABSTRACT_TEXT = (
    "本文以B站知识区热门视频为研究对象，围绕播放量、弹幕数、评论数、收藏数、投币数、分享数和点赞数等指标，"
    "构建从数据采集、清洗处理、特征计算到交互式可视化展示的完整分析流程。项目使用Python采集公开数据，"
    "并在接口不可访问时通过模拟数据保证系统可运行；在数据处理阶段完成去重、缺失值处理、时间转换、时长分组和互动率计算；"
    "在分析阶段结合分布图、排行图、热力图、关键词图和聚类散点图解释视频传播特征。结果表明，知识区热门视频存在明显长尾效应，"
    "播放量与点赞、收藏等绝对互动指标正相关，但收藏率、投币率和综合互动率更能反映内容深度价值。"
)
KEYWORDS = "B站知识区；传播效果；数据可视化；互动率聚类"


def set_run_font(run, size: float = 11, bold: bool = False) -> None:
    run.font.name = FONT_NAME
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    run._element.rPr.rFonts.set(qn("w:ascii"), FONT_NAME)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), FONT_NAME)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = BLACK


def set_paragraph_format(paragraph, indent: bool = False, align=None, after: float = 0) -> None:
    fmt = paragraph.paragraph_format
    fmt.line_spacing_rule = WD_LINE_SPACING.SINGLE
    fmt.line_spacing = 1.0
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(after)
    fmt.first_line_indent = Cm(0.74) if indent else None
    if align is not None:
        paragraph.alignment = align


def add_p(doc: Document, text: str = "", size: float = 11, bold: bool = False,
          indent: bool = True, align=None, after: float = 0):
    p = doc.add_paragraph()
    set_paragraph_format(p, indent=indent, align=align, after=after)
    if text:
        run = p.add_run(text)
        set_run_font(run, size=size, bold=bold)
    return p


def add_heading(doc: Document, text: str, level: int = 1) -> None:
    p = doc.add_paragraph()
    p.style = doc.styles[f"Heading {min(level, 3)}"]
    set_paragraph_format(p, indent=False, after=4)
    run = p.add_run(text)
    size = {1: 15, 2: 13, 3: 12}.get(level, 11)
    set_run_font(run, size=size, bold=True)


def add_page_number(section) -> None:
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(p, indent=False)
    run = p.add_run("第 ")
    set_run_font(run, 9)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    p._p.append(fld_begin)
    p._p.append(instr)
    p._p.append(fld_end)
    run = p.add_run(" 页")
    set_run_font(run, 9)


def set_cell_text(cell, text: object, bold: bool = False, size: float = 10.5, align=None) -> None:
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p = cell.paragraphs[0]
    p.text = ""
    p.alignment = align or WD_ALIGN_PARAGRAPH.LEFT
    set_paragraph_format(p, indent=False)
    run = p.add_run(str(text))
    set_run_font(run, size=size, bold=bold)


def set_cell_shading(cell, fill: str = "FFFFFF") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = borders.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "6")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "000000")


def add_table_caption(doc: Document, caption: str) -> None:
    add_p(doc, caption, size=10.5, bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)


def add_table(doc: Document, caption: str, rows: list[list[object]], widths: list[float] | None = None) -> None:
    add_table_caption(doc, caption)
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    for r_idx, row in enumerate(rows):
        for c_idx, value in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            set_cell_text(
                cell,
                value,
                bold=(r_idx == 0),
                align=WD_ALIGN_PARAGRAPH.CENTER if r_idx == 0 else WD_ALIGN_PARAGRAPH.LEFT,
            )
            set_cell_shading(cell, "FFFFFF")
            if widths:
                cell.width = Inches(widths[c_idx])
    add_p(doc, "", indent=False, after=4)


def add_figure(doc: Document, image_name: str, caption: str, width: float = 6.1) -> None:
    path = IMAGE_DIR / image_name
    p = doc.add_paragraph()
    set_paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    if path.exists():
        run = p.add_run()
        run.add_picture(str(path), width=Inches(width))
    else:
        run = p.add_run(f"（缺少图片：{image_name}）")
        set_run_font(run)
    add_p(doc, caption, size=10.5, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, after=4)


def number_wan(value: float) -> str:
    if value >= 100000000:
        return f"{value / 100000000:.2f}亿"
    if value >= 10000:
        return f"{value / 10000:.2f}万"
    return f"{value:.0f}"


def percent(value: float) -> str:
    return f"{value * 100:.2f}%"


def cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def add_cover(doc: Document) -> None:
    for _ in range(4):
        add_p(doc, "", indent=False)
    add_p(doc, "数据可视化课程论文", size=24, bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, after=24)
    add_p(doc, "题    目：B站知识区热门视频传播效果的数据可视化分析与交互式展示", size=14, bold=True, indent=False, after=10)
    add_p(doc, "班　　级：____________________________", size=14, indent=False, after=10)
    add_p(doc, "姓    名：____________________________", size=14, indent=False, after=10)
    add_p(doc, "学    号：____________________________", size=14, indent=False, after=10)
    add_p(doc, "完成日期：2026年6月25日", size=14, indent=False, after=10)
    doc.add_page_break()


def add_toc(doc: Document) -> None:
    add_p(doc, "目      录", size=16, bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, after=12)
    items = [
        "摘要",
        "1 引言",
        "1.1 课题背景与意义",
        "1.2 本课题的主要研究内容",
        "1.3 论文组织结构",
        "2 数据采集与预处理",
        "2.1 数据采集",
        "2.2 数据预处理",
        "2.3 互动率指标与公式设计",
        "3 数据分析与可视化",
        "3.1 描述性统计分析",
        "3.1.1 平均水平分析",
        "3.1.2 分布情况分析",
        "3.2 数据建模",
        "3.3 案例分析结果与讨论",
        "4 基于Streamlit的交互式Web应用设计与开发",
        "4.1 应用设计框架",
        "4.2 应用开发与实现",
        "5 总结与展望",
        "参考文献",
        "附件1 程序代码",
    ]
    for item in items:
        add_p(doc, item, indent=False, after=3)
    doc.add_page_break()


def code_excerpt(path: Path, start: int, end: int) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    selected = lines[start - 1:end]
    return "\n".join(f"{idx + start:>4}  {line}" for idx, line in enumerate(selected))


def add_code_block(doc: Document, title: str, code: str) -> None:
    add_p(doc, title, size=11, bold=True, indent=False, after=2)
    for line in code.splitlines():
        p = add_p(doc, line[:110], size=8.5, indent=False, after=0)
        for run in p.runs:
            set_run_font(run, size=8.5)


def build() -> None:
    if not CLEAN_PATH.exists():
        raise FileNotFoundError(CLEAN_PATH)

    df = pd.read_csv(CLEAN_PATH, encoding="utf-8-sig")
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(2.54)
    sec.right_margin = Cm(2.54)
    add_page_number(sec)

    for name in ["Normal", "Heading 1", "Heading 2", "Heading 3"]:
        style = doc.styles[name]
        style.font.name = FONT_NAME
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
        style._element.rPr.rFonts.set(qn("w:ascii"), FONT_NAME)
        style._element.rPr.rFonts.set(qn("w:hAnsi"), FONT_NAME)
        style.font.color.rgb = BLACK
        style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        style.paragraph_format.line_spacing = 1.0
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(0)

    add_cover(doc)
    add_toc(doc)

    add_heading(doc, "摘要", 1)
    add_p(doc, ABSTRACT_TEXT)
    add_p(doc, f"关键词：{KEYWORDS}", indent=False)
    doc.add_page_break()

    add_heading(doc, "1 引言", 1)
    add_heading(doc, "1.1 课题背景与意义", 2)
    add_p(
        doc,
        "随着移动互联网和在线视频平台的发展，知识类视频逐渐成为大众学习、技能提升和信息获取的重要媒介。B站知识区聚集了科学科普、校园学习、职业职场、财经商业、人文历史等多类内容，具有主题丰富、用户互动活跃、内容传播周期较长等特征。与一般娱乐视频相比，知识区视频的价值不仅体现在短时间内获得多少播放量，还体现在用户是否愿意点赞、收藏、投币、评论和分享。尤其是收藏、投币等行为，往往代表用户认可视频内容具有复习价值、资料价值或较高知识密度。",
    )
    add_p(
        doc,
        "从数据可视化课程实践角度看，B站知识区视频数据具有明显的分析价值：一方面，视频的播放量、点赞数、收藏数等指标可以用于描述传播规模；另一方面，各类互动率能够衡量单位播放量下的用户反馈强度，从而避免单纯以播放量评价内容质量。通过对热门视频进行采集、清洗、统计分析和可视化展示，可以帮助理解知识内容在网络平台上的传播规律，也能为创作者选题、平台内容运营和学习资源筛选提供参考。本文结合Python数据处理、机器学习聚类和Streamlit交互式展示技术，完成一个可运行的数据可视化课程大作业系统[1-5]。",
    )
    add_heading(doc, "1.2 本课题的主要研究内容", 2)
    add_p(
        doc,
        "本课题围绕“B站知识区热门视频传播效果的数据可视化分析与交互式展示”展开，主要研究内容包括五个方面。第一，设计数据采集脚本，优先通过B站公开接口采集知识区热门视频数据，并保存为原始CSV文件；第二，设计模拟数据生成脚本，当接口不可访问时仍能生成字段完整、分布合理的样本数据，保证课程项目可以独立运行；第三，完成数据清洗与特征工程，包括去重、缺失值处理、时间格式转换、视频时长分组、互动率计算和综合互动率构造；第四，完成可视化分析，围绕播放量分布、点赞量分布、收藏量分布、热门排行、发布时间、时长、UP主、标题关键词、相关性热力图等内容展开解释；第五，使用KMeans聚类将视频划分为高播放高互动型、高播放低互动型、低播放高收藏型和普通传播型，并用PCA降维绘制散点图。",
    )
    add_p(
        doc,
        "本项目不仅关注静态图表结果，也重视交互式展示系统的设计。Streamlit应用提供分区、传播类型和播放量范围筛选功能，页面包括首页、数据概览、热门视频排行、互动率分析、时间与时长分析、UP主与关键词分析、相关性与聚类分析。通过交互式筛选和多页面导航，用户可以根据不同维度观察样本变化，从而实现对传播效果的探索式分析。",
    )
    add_heading(doc, "1.3 论文组织结构", 2)
    add_p(
        doc,
        "本文结构安排如下：第1章为引言，说明课题背景、研究意义和主要研究内容；第2章介绍数据采集与预处理过程，包括字段设计、数据清洗、互动率公式和模拟数据兜底方案；第3章进行数据分析与可视化，从描述性统计、分布情况、排行分析、相关性分析和聚类建模等方面解释视频传播特征；第4章介绍基于Streamlit的交互式Web应用设计与开发过程；第5章总结研究结论并提出后续改进方向；最后给出参考文献和附件程序代码。",
    )
    doc.add_page_break()

    add_heading(doc, "2 数据采集与预处理", 1)
    add_heading(doc, "2.1 数据采集", 2)
    add_p(
        doc,
        "数据采集脚本为“01_爬取B站知识区热门视频数据.py”。脚本通过requests创建带请求头的会话，调用B站公开Web接口获取知识区及其常见子分区热门/排行视频信息。采集字段严格按照课程要求设计，包括视频标题、BV号、视频链接、UP主名称、UP主ID、发布时间、视频时长、播放量、弹幕数、评论数、收藏数、投币数、分享数、点赞数、标签、分区和爬取时间。采集结果保存到data/raw/bilibili_knowledge_raw.csv，便于后续清洗和分析。",
    )
    add_p(
        doc,
        "考虑到公开视频接口可能出现网络不可达、接口结构调整、访问频率限制或风控问题，项目提供generate_sample_data.py作为兜底方案。模拟数据并非简单随机数堆砌，而是按照高播放高互动、高播放低互动、低播放高收藏和普通传播四种传播特征生成不同量级的播放量和互动率，使后续可视化和聚类分析仍具有层次。当前报告使用的样本包含清洗后视频252条、UP主15个、分区8个，总播放量约5656.38万。",
    )
    field_rows = [
        ["类别", "字段内容"],
        ["基础信息", "视频标题、BV号、视频链接、UP主名称、UP主ID、发布时间、视频时长、标签、分区、爬取时间"],
        ["传播指标", "播放量、弹幕数、评论数、收藏数、投币数、分享数、点赞数"],
        ["清洗新增", "视频时长_秒、视频时长_分钟、视频时长分组、发布日期、发布小时、发布星期、发布月份"],
        ["互动率指标", "点赞率、投币率、收藏率、评论率、分享率、弹幕率、综合互动率"],
        ["建模结果", "聚类编号、PCA1、PCA2、传播类型"],
    ]
    add_table(doc, "表2-1 数据字段说明", field_rows, widths=[1.3, 5.2])

    add_heading(doc, "2.2 数据预处理", 2)
    add_p(
        doc,
        "数据预处理脚本为“02_清洗并聚类B站数据.py”。清洗过程首先检查原始CSV是否包含课程要求字段，若缺少字段则补齐默认值；其次以BV号为视频唯一标识进行去重，并用“视频标题+UP主名称”作为兜底去重条件；随后将播放量、弹幕数、评论数、收藏数、投币数、分享数和点赞数统一转换为非负整数，避免文本型数字或缺失值影响计算。对于文本字段，脚本将缺失标题、UP主、标签和分区填充为可解释的默认值，以保证展示页面不出现空白字段。",
    )
    add_p(
        doc,
        "时间字段方面，发布时间和爬取时间统一转换为标准日期时间格式，并进一步提取发布日期、发布小时、发布星期和发布月份，用于时间维度分析。视频时长方面，脚本支持秒数、mm:ss和hh:mm:ss三类常见格式，并统一转换为秒和分钟。根据知识区视频内容长度特点，项目将视频划分为0-3分钟、3-10分钟、10-30分钟、30-60分钟和60分钟以上五组。这种分组既能保持解释性，又能辅助观察中短视频与长视频在传播效果上的差异。",
    )
    add_heading(doc, "2.3 互动率指标与公式设计", 2)
    add_p(
        doc,
        "互动率指标用于衡量单位播放量下的用户反馈强度。点赞率、投币率、收藏率、评论率和分享率分别由对应互动数除以播放量得到。与绝对数量相比，互动率能够降低播放规模差异带来的影响，更适合比较不同播放层级视频的内容吸引力。对于知识区视频而言，收藏和投币通常比一次性点赞更能体现用户对知识价值的认可，因此综合互动率采用加权公式，把收藏、投币、评论和分享赋予更高权重。",
    )
    add_p(doc, "综合互动率 =（点赞数 + 弹幕数 + 2×收藏数 + 2×投币数 + 3×评论数 + 3×分享数）/ 播放量", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_p(
        doc,
        "该公式兼顾轻互动和深互动行为，其中点赞和弹幕代表基础反馈，收藏和投币代表较强认可，评论和分享则表示更高参与度和二次传播意愿。通过该指标，可以从用户行为强度角度补充评价视频传播效果。",
    )
    doc.add_page_break()

    add_heading(doc, "3 数据分析与可视化", 1)
    add_heading(doc, "3.1 描述性统计分析", 2)
    summary_rows = [
        ["指标", "数值"],
        ["视频数量", f"{len(df)}条"],
        ["UP主数量", f"{df['UP主名称'].nunique()}个"],
        ["分区数量", f"{df['分区'].nunique()}个"],
        ["总播放量", number_wan(float(df["播放量"].sum()))],
        ["平均播放量", number_wan(float(df["播放量"].mean()))],
        ["平均点赞率", percent(float(df["点赞率"].mean()))],
        ["平均投币率", percent(float(df["投币率"].mean()))],
        ["平均收藏率", percent(float(df["收藏率"].mean()))],
        ["平均综合互动率", percent(float(df["综合互动率"].mean()))],
    ]
    add_table(doc, "表3-1 数据概况统计", summary_rows, widths=[2.2, 4.3])
    add_p(
        doc,
        "从总体统计结果看，样本覆盖多个知识区子分区和不同类型UP主，能够支撑播放规模、互动强度、内容主题和传播类型等多维分析。平均综合互动率明显高于单一互动率，说明加权指标有效整合了不同用户行为。对于课程项目而言，描述性统计不仅提供样本基本认识，也为后续分布图、排行图和聚类建模提供基准。",
    )
    add_figure(doc, "01_传播类型概览.png", "图3-1 传播类型概览", width=6.0)

    add_heading(doc, "3.1.1 平均水平分析", 3)
    add_p(
        doc,
        "平均水平分析主要关注播放量和互动率的总体表现。播放量反映视频获得平台曝光和用户点击的规模，点赞率、收藏率、投币率等指标则反映用户对内容的反馈强度。当前样本中，平均点赞率约为4.91%，平均收藏率约为3.95%，平均投币率约为2.08%，平均综合互动率约为21.47%。这表明知识区视频不仅依赖播放规模，还存在较明显的深度互动行为。尤其是收藏行为在知识视频中具有特殊含义，常常代表用户认为内容值得后续复习或作为资料保存。",
    )
    add_heading(doc, "3.1.2 分布情况分析", 3)
    add_p(
        doc,
        "播放量、点赞量和收藏量分布均呈现长尾特征。多数视频集中在中低区间，少数视频形成头部峰值。这种分布符合平台内容传播的一般规律，即平台推荐、标题吸引力、内容主题热度和UP主影响力共同推动少数视频获得更大传播。点赞量和收藏量同样存在差异，说明用户的即时认可和长期收藏意愿并不完全一致，需要结合多个指标综合解释。",
    )
    add_figure(doc, "02_播放点赞收藏分布.png", "图3-2 播放量、点赞量、收藏量分布", width=6.1)

    add_p(
        doc,
        "热门排行可以更直观地识别头部视频。播放量Top10反映了曝光规模最大的内容，点赞数Top10则更强调用户正向反馈。比较两类排行可以发现，部分高播放视频同时拥有较高点赞数，说明其内容兼具传播广度和用户认可；也有视频播放量较高但互动率一般，可能更多依赖标题热点或平台推荐流量。",
    )
    add_figure(doc, "03_播放量Top10.png", "图3-3 播放量Top10", width=6.1)
    add_figure(doc, "04_点赞数Top10.png", "图3-4 点赞数Top10", width=6.1)

    add_heading(doc, "3.2 数据建模", 2)
    add_p(
        doc,
        "本项目使用KMeans聚类对视频传播类型进行建模。聚类特征包括播放量、点赞率、投币率、收藏率、评论率、分享率和综合互动率。由于播放量具有长尾分布，建模前对播放量进行log1p变换，并对所有特征进行标准化处理，以减少极端爆款视频对聚类中心的影响。聚类数设定为4，与课程要求中的四类传播类型对应。KMeans完成后，再根据各聚类中心的平均播放量、平均综合互动率和收藏率，将无序聚类编号映射为高播放高互动型、高播放低互动型、低播放高收藏型和普通传播型[3][8]。",
    )
    cluster_profile = (
        df.groupby("传播类型", as_index=False)
        .agg(
            视频数量=("BV号", "count"),
            平均播放量=("播放量", "mean"),
            平均点赞率=("点赞率", "mean"),
            平均收藏率=("收藏率", "mean"),
            平均综合互动率=("综合互动率", "mean"),
        )
        .sort_values("视频数量", ascending=False)
    )
    cluster_rows = [["传播类型", "视频数量", "平均播放量", "平均点赞率", "平均收藏率", "平均综合互动率"]]
    for _, row in cluster_profile.iterrows():
        cluster_rows.append([
            row["传播类型"],
            int(row["视频数量"]),
            number_wan(float(row["平均播放量"])),
            percent(float(row["平均点赞率"])),
            percent(float(row["平均收藏率"])),
            percent(float(row["平均综合互动率"])),
        ])
    add_table(doc, "表3-2 KMeans聚类类型统计", cluster_rows, widths=[1.45, 0.85, 1.1, 1.0, 1.0, 1.1])

    add_p(
        doc,
        "相关性热力图显示，播放量与点赞数、收藏数等绝对互动指标具有较强正相关，这是因为曝光规模扩大后，用户互动总量通常也会同步增加。但互动率指标与播放量之间并不总是强正相关，说明播放规模和传播质量是两个不同层面的评价维度。PCA二维散点图用于展示聚类结果在低维空间中的分布，可以直观观察不同传播类型之间的差异。",
    )
    add_figure(doc, "08_相关性与聚类分析.png", "图3-5 相关性热力图与KMeans聚类PCA散点图", width=6.1)

    add_heading(doc, "3.3 案例分析结果与讨论", 2)
    add_p(
        doc,
        "互动率分析结果表明，播放量并不是衡量知识视频传播效果的唯一标准。综合互动率较高的视频往往具有更强的信息密度、实用价值或讨论价值。对于知识区内容而言，用户收藏、投币和评论行为更能反映其学习价值和后续复用价值。因此，在内容评价和运营决策中，应同时关注播放规模和单位播放互动强度。",
    )
    add_figure(doc, "05_互动率分析.png", "图3-6 互动率对比与播放量-综合互动率关系", width=6.1)
    add_p(
        doc,
        "发布时间与视频时长分析显示，视频发布在不同小时和星期之间存在一定差异，但知识区热门视频更明显的特征体现在时长结构上。10-30分钟和3-10分钟视频数量较多，说明知识内容需要一定讲解空间，过短视频可能难以承载完整知识点，过长视频又可能提高观看门槛。不同视频时长的平均综合互动率差异不大，但中等时长视频更适合兼顾内容完整性和用户观看耐心。",
    )
    add_figure(doc, "06_时间与时长分析.png", "图3-7 发布时间与视频时长分析", width=6.0)
    add_p(
        doc,
        "UP主与关键词分析进一步说明，创作者影响力和选题方向会共同影响视频传播效果。部分UP主凭借稳定内容风格和粉丝基础获得较高总播放量，而关键词高频结果则体现出数据分析、人工智能、学习方法、职业技能等主题更容易成为知识区热门内容。对于创作者而言，选题应兼顾热点性、资料价值和表达清晰度；对于用户而言，关键词分析可帮助快速识别当前知识区的学习热点。",
    )
    add_figure(doc, "07_UP主与关键词分析.png", "图3-8 UP主总播放量与标题关键词分析", width=6.1)
    doc.add_page_break()

    add_heading(doc, "4 基于Streamlit的交互式Web应用设计与开发", 1)
    add_heading(doc, "4.1 应用设计框架", 2)
    add_p(
        doc,
        "交互式Web应用采用Streamlit框架开发[5]。应用整体布局由左侧筛选栏和右侧内容展示区组成。左侧栏提供分区筛选、传播类型筛选和播放量范围筛选，用户可以根据研究需要选择特定分区或传播类型；右侧内容区通过页面导航展示不同分析模块。该设计兼顾了可视化展示和探索式分析需求，使用户能够在不修改代码的情况下观察不同筛选条件下的数据变化。",
    )
    add_table(
        doc,
        "表4-1 Streamlit页面功能设计",
        [
            ["页面", "功能说明"],
            ["首页", "展示项目主题、核心指标、数据流程和传播类型概览"],
            ["数据概览", "展示播放量、点赞量、收藏量分布和明细数据"],
            ["热门视频排行", "展示播放量、点赞数、收藏数、投币数、评论数Top10"],
            ["互动率分析", "展示各类互动率均值和播放量-综合互动率散点图"],
            ["时间与时长分析", "展示发布小时、发布星期、视频时长分组和时长互动差异"],
            ["UP主与关键词分析", "展示UP主总播放量排行和标题关键词高频词"],
            ["相关性与聚类分析", "展示传播指标相关性热力图和KMeans聚类PCA散点图"],
        ],
        widths=[1.8, 4.7],
    )
    add_heading(doc, "4.2 应用开发与实现", 2)
    add_p(
        doc,
        "应用开发过程主要包括数据加载、全局筛选、页面导航、图表绘制和表格展示五个步骤。数据加载函数使用缓存机制读取清洗后的CSV文件，提高页面响应速度；筛选模块基于分区、传播类型和播放量范围动态过滤数据；导航模块使用单选控件切换页面；图表模块使用Altair绘制柱状图、直方图、散点图和热力图；表格模块使用Streamlit数据表展示明细和聚合结果。为了便于报告截图，应用主题设置为浅色，保证图表白底黑字，符合课程论文插图要求。",
    )
    add_p(
        doc,
        "在开发过程中，主要技术难点包括公开视频接口不可用时的兜底方案、长尾数据的可视化尺度选择、中文关键词提取、聚类标签解释和交互页面响应式布局。针对接口问题，项目提供模拟数据生成脚本；针对长尾数据，分布图采用log10变换；针对关键词提取，优先使用jieba分词，缺失时使用正则切分兜底；针对聚类解释，项目不是直接展示无序聚类编号，而是根据聚类中心特征映射为具有业务含义的四类传播类型。",
    )
    doc.add_page_break()

    add_heading(doc, "5 总结与展望", 1)
    add_p(
        doc,
        "本文完成了一个面向B站知识区热门视频传播效果的数据可视化课程大作业项目。项目从数据采集开始，构建了原始数据保存、清洗数据保存、互动率计算、描述性统计分析、可视化展示、KMeans聚类和Streamlit交互应用的完整流程。通过播放量分布、点赞量分布、收藏量分布、Top10排行、互动率分析、时间与时长分析、UP主与关键词分析、相关性热力图和PCA聚类散点图，本文较系统地展示了知识区热门视频的传播特征。",
    )
    add_p(
        doc,
        "研究结论主要包括：第一，知识区热门视频传播效果呈现明显长尾分布，少数头部视频贡献较高播放量；第二，播放量与点赞数、收藏数等绝对互动指标具有较强正相关，但播放量不能完全代表内容质量；第三，收藏率、投币率和综合互动率更能反映知识类视频的深度价值；第四，中等时长视频在样本中占比较高，说明知识内容通常需要一定讲解空间；第五，UP主影响力、标题关键词和选题方向共同影响视频传播效果；第六，聚类分析能够把视频划分为具有解释意义的传播类型，为内容运营和选题优化提供参考。",
    )
    add_p(
        doc,
        "本项目仍有进一步改进空间。后续可以扩大真实数据采集规模，加入粉丝数、充电数、合集信息、评论文本情感和发布时间后的传播周期等变量；也可以结合自然语言处理方法分析标题情绪、关键词组合和评论反馈；在模型方面，可以尝试层次聚类、随机森林或回归模型，对视频传播效果进行预测；在交互展示方面，可以增加详情页、视频链接跳转、动态词云和多指标联动筛选，使应用更加贴近真实数据产品。",
    )

    add_heading(doc, "参考文献", 1)
    references = [
        "Bilibili. Bilibili Web Interface API and public video metadata service[EB/OL]. https://api.bilibili.com/.",
        "McKinney W. Data Structures for Statistical Computing in Python[C]. Proceedings of the 9th Python in Science Conference, 2010:56-61.",
        "Pedregosa F, Varoquaux G, Gramfort A, et al. Scikit-learn: Machine Learning in Python[J]. Journal of Machine Learning Research, 2011, 12:2825-2830.",
        "VanderPlas J, Granger B, Heer J, et al. Altair: Interactive Statistical Visualizations for Python[J]. Journal of Open Source Software, 2018, 3(32):1057.",
        "Streamlit Inc. Streamlit Documentation[EB/OL]. https://docs.streamlit.io/.",
        "McKinney W. Python for Data Analysis[M]. 3rd ed. O'Reilly Media, 2022.",
        "李航. 统计学习方法[M]. 北京: 清华大学出版社, 2019.",
        "张良均. Python数据分析与挖掘实战[M]. 北京: 机械工业出版社, 2019.",
        "Bostock M, Ogievetsky V, Heer J. D3 Data-Driven Documents[J]. IEEE Transactions on Visualization and Computer Graphics, 2011, 17(12):2301-2309.",
        "Few S. Show Me the Numbers: Designing Tables and Graphs to Enlighten[M]. Analytics Press, 2012.",
    ]
    for idx, ref in enumerate(references, start=1):
        add_p(doc, f"[{idx}] {ref}", indent=False)

    doc.add_page_break()
    add_heading(doc, "附件1 程序代码", 1)
    add_p(
        doc,
        "本附件列出项目关键程序代码片段，完整代码文件保存在项目根目录。代码包括数据采集、数据清洗、互动率计算、聚类建模和Streamlit页面展示等部分。",
    )
    add_code_block(doc, "附件1-1 数据采集核心代码（01_爬取B站知识区热门视频数据.py）", code_excerpt(ROOT / "01_爬取B站知识区热门视频数据.py", 76, 126))
    add_code_block(doc, "附件1-2 互动率与聚类核心代码（02_清洗并聚类B站数据.py）", code_excerpt(ROOT / "02_清洗并聚类B站数据.py", 274, 340))
    add_code_block(doc, "附件1-3 Streamlit页面导航核心代码（app.py）", code_excerpt(ROOT / "app.py", 528, 568))

    doc.core_properties.title = "B站知识区热门视频传播效果的数据可视化分析与交互式展示"
    doc.core_properties.subject = "数据可视化课程论文"
    doc.core_properties.keywords = KEYWORDS
    doc.save(OUTPUT_DOCX)

    # 生成后进行字数和结构提示。
    text = "\n".join(p.text for p in Document(OUTPUT_DOCX).paragraphs)
    print(f"已生成：{OUTPUT_DOCX}")
    print(f"摘要字数（汉字）：{cjk_count(ABSTRACT_TEXT)}")
    print(f"正文汉字数（含附件）：{cjk_count(text)}")
    print(f"图片数量：{len(Document(OUTPUT_DOCX).inline_shapes)}")
    print(f"表格数量：{len(Document(OUTPUT_DOCX).tables)}")


if __name__ == "__main__":
    build()
