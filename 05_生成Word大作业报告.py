"""
生成课程大作业 Word 报告。

输出：
    B站知识区热门视频传播效果数据可视化分析报告.docx

说明：
- 全文使用宋体、黑色、一倍行距；
- 图表图片来自 Streamlit 网页截图后裁剪的图片；
- 如需更新报告，先重新运行数据清洗、截图流程，再运行本脚本。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
CLEAN_PATH = ROOT / "data" / "processed" / "bilibili_knowledge_clean.csv"
IMAGE_DIR = ROOT / "outputs" / "report_images"
OUTPUT_DOCX = ROOT / "B站知识区热门视频传播效果数据可视化分析报告.docx"

FONT_NAME = "宋体"
BLACK = RGBColor(0, 0, 0)


def set_run_font(run, size: float = 11, bold: bool = False) -> None:
    """统一设置 run 字体为宋体、黑色。"""

    run.font.name = FONT_NAME
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    run._element.rPr.rFonts.set(qn("w:ascii"), FONT_NAME)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), FONT_NAME)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = BLACK


def set_paragraph_format(paragraph, indent: bool = False, align=None, space_after: float = 0) -> None:
    """统一段落格式：一倍行距，必要时首行缩进。"""

    fmt = paragraph.paragraph_format
    fmt.line_spacing_rule = WD_LINE_SPACING.SINGLE
    fmt.line_spacing = 1.0
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(space_after)
    fmt.first_line_indent = Cm(0.74) if indent else None
    if align is not None:
        paragraph.alignment = align


def add_paragraph(doc: Document, text: str = "", size: float = 11, bold: bool = False,
                  indent: bool = True, align=None, space_after: float = 0):
    """添加普通段落。"""

    p = doc.add_paragraph()
    set_paragraph_format(p, indent=indent, align=align, space_after=space_after)
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold)
    return p


def add_heading(doc: Document, text: str, level: int = 1) -> None:
    """添加黑色宋体标题。"""

    size = {1: 15, 2: 13, 3: 12}.get(level, 11)
    p = doc.add_paragraph()
    set_paragraph_format(p, indent=False, space_after=4)
    p.style = doc.styles[f"Heading {min(level, 3)}"]
    run = p.add_run(text)
    set_run_font(run, size=size, bold=True)


def set_cell_text(cell, text: str, bold: bool = False, size: float = 10.5, align=None) -> None:
    """设置表格单元格文本格式。"""

    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p = cell.paragraphs[0]
    p.alignment = align or WD_ALIGN_PARAGRAPH.LEFT
    set_paragraph_format(p, indent=False)
    p.text = ""
    run = p.add_run(str(text))
    set_run_font(run, size=size, bold=bold)


def set_cell_shading(cell, fill: str = "FFFFFF") -> None:
    """设置单元格底色。"""

    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_table_borders(table) -> None:
    """设置黑色细边框。"""

    tbl = table._tbl
    tbl_pr = tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "6")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "000000")


def add_table(doc: Document, rows: list[list[object]], widths: list[float] | None = None) -> None:
    """添加格式统一的表格。"""

    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)

    for r_idx, row in enumerate(rows):
        for c_idx, value in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            set_cell_text(cell, value, bold=(r_idx == 0), align=WD_ALIGN_PARAGRAPH.CENTER if r_idx == 0 else None)
            set_cell_shading(cell, "FFFFFF")
            if widths:
                cell.width = Inches(widths[c_idx])

    add_paragraph(doc, "", indent=False, space_after=2)


def add_caption(doc: Document, text: str) -> None:
    """添加图片题注。"""

    add_paragraph(doc, text, size=10.5, bold=False, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)


def add_figure(doc: Document, image_name: str, caption: str, width: float = 6.1) -> None:
    """插入网页截图裁剪图。"""

    image_path = IMAGE_DIR / image_name
    if not image_path.exists():
        add_paragraph(doc, f"（缺少图片：{image_name}）", indent=False)
        return
    p = doc.add_paragraph()
    set_paragraph_format(p, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
    run = p.add_run()
    run.add_picture(str(image_path), width=Inches(width))
    add_caption(doc, caption)


def number_wan(value: float) -> str:
    """数字转中文单位。"""

    if value >= 100000000:
        return f"{value / 100000000:.2f}亿"
    if value >= 10000:
        return f"{value / 10000:.2f}万"
    return f"{value:.0f}"


def percent(value: float) -> str:
    return f"{value * 100:.2f}%"


def add_cover(doc: Document) -> None:
    """封面页。"""

    for _ in range(3):
        add_paragraph(doc, "", indent=False)

    add_paragraph(doc, "温州大学", size=22, bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    add_paragraph(doc, "数据可视化课程大作业", size=24, bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)
    add_paragraph(doc, "题目：B站知识区热门视频传播效果的数据可视化分析与交互式展示",
                  size=15, bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=24)

    rows = [
        ["课程名称", "数据可视化"],
        ["项目名称", "B站知识区热门视频传播效果的数据可视化分析与交互式展示"],
        ["学生姓名", "________________"],
        ["学号", "________________"],
        ["班级", "________________"],
        ["指导教师", "________________"],
        ["完成日期", "2026年6月25日"],
    ]
    table = doc.add_table(rows=len(rows), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    for r_idx, row in enumerate(rows):
        for c_idx, value in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            set_cell_text(cell, value, bold=(c_idx == 0), size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
            set_cell_shading(cell, "FFFFFF")
            cell.width = Inches(1.7 if c_idx == 0 else 4.6)

    doc.add_page_break()


def add_manual_toc(doc: Document) -> None:
    """手工目录，避免不同 Word 环境字段未更新。"""

    add_paragraph(doc, "目  录", size=16, bold=True, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    toc_items = [
        "摘要",
        "1 绪论",
        "2 数据采集与数据预处理",
        "3 数据可视化分析",
        "4 Streamlit交互式展示系统设计",
        "5 聚类分析与传播类型解释",
        "6 结论与建议",
        "参考文献",
        "附录：项目文件结构",
    ]
    for item in toc_items:
        add_paragraph(doc, item, size=11, indent=False, space_after=4)
    doc.add_page_break()


def build_document() -> None:
    if not CLEAN_PATH.exists():
        raise FileNotFoundError(f"未找到清洗数据：{CLEAN_PATH}")

    df = pd.read_csv(CLEAN_PATH, encoding="utf-8-sig")
    doc = Document()

    section = doc.sections[0]
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.54)
    section.right_margin = Cm(2.54)

    for style_name in ["Normal", "Heading 1", "Heading 2", "Heading 3"]:
        style = doc.styles[style_name]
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
    add_manual_toc(doc)

    add_heading(doc, "摘要", 1)
    add_paragraph(
        doc,
        "本项目以B站知识区热门视频为研究对象，围绕视频播放量、点赞数、收藏数、投币数、评论数、分享数等传播指标，"
        "完成公开数据采集、模拟数据兜底、数据清洗、互动率计算、KMeans聚类和Streamlit交互式展示。"
        "在数据处理方面，项目对原始数据进行去重、缺失值处理、时间格式转换、视频时长分组和互动率特征构造；"
        "在可视化方面，围绕播放量分布、点赞量分布、收藏量分布、热门视频排行、发布时间、视频时长、UP主、标题关键词、相关性热力图和聚类散点图展开分析。"
        "结果表明，知识区热门视频呈现明显长尾特征，播放量与点赞数、收藏数具有较强正相关，但收藏率、投币率和综合互动率更能反映知识内容的深度价值。",
    )
    add_paragraph(doc, "关键词：B站知识区；传播效果；互动率；数据可视化；KMeans聚类；Streamlit", indent=False)

    add_heading(doc, "1 绪论", 1)
    add_heading(doc, "1.1 研究背景", 2)
    add_paragraph(
        doc,
        "随着在线学习和知识分享平台的发展，B站知识区逐渐成为用户获取课程辅导、科学科普、职业技能和人文社科内容的重要渠道。"
        "与娱乐类视频相比，知识类视频的传播效果不仅体现在播放量上，也体现在点赞、收藏、投币、评论和分享等互动行为中。"
        "其中，收藏和投币通常代表用户对内容长期价值和创作者劳动的认可，因此需要结合多维指标评价视频传播效果。",
    )
    add_heading(doc, "1.2 项目目标", 2)
    add_paragraph(
        doc,
        "本项目目标是构建一个从数据采集到交互展示的完整数据可视化分析流程，使用Python采集或生成B站知识区热门视频数据，"
        "完成清洗与特征工程，计算多类互动率指标，并使用Streamlit开发交互式Web应用，最终形成可复现、可展示、可解释的课程大作业成果。",
    )

    add_heading(doc, "2 数据采集与数据预处理", 1)
    add_heading(doc, "2.1 数据来源与字段设计", 2)
    add_paragraph(
        doc,
        "项目优先通过B站公开Web接口采集知识区热门/排行视频数据。考虑到接口可能因网络、限流或风控不可访问，项目同时提供模拟数据生成脚本，"
        "保证在离线或接口失效环境下仍可完整运行数据清洗、建模和展示流程。",
    )
    field_rows = [
        ["类别", "字段"],
        ["基础信息", "视频标题、BV号、视频链接、UP主名称、UP主ID、发布时间、视频时长、标签、分区、爬取时间"],
        ["传播指标", "播放量、弹幕数、评论数、收藏数、投币数、分享数、点赞数"],
        ["清洗新增", "视频时长_秒、视频时长_分钟、视频时长分组、发布日期、发布小时、发布星期、发布月份"],
        ["互动率指标", "点赞率、投币率、收藏率、评论率、分享率、弹幕率、综合互动率"],
        ["建模结果", "聚类编号、PCA1、PCA2、传播类型"],
    ]
    add_table(doc, field_rows, widths=[1.35, 5.15])

    add_heading(doc, "2.2 数据清洗方法", 2)
    add_paragraph(
        doc,
        "清洗流程包括：以BV号为主要标识去重，缺失文本字段填充为“未知”或“未标注”，数值字段转换为非负整数，"
        "发布时间和爬取时间统一转换为标准日期时间格式，视频时长由字符串转换为秒和分钟，并划分为0-3分钟、3-10分钟、10-30分钟、30-60分钟、60分钟以上五类。",
    )
    add_heading(doc, "2.3 互动率计算", 2)
    add_paragraph(
        doc,
        "互动率用于衡量单位播放量下的用户反馈强度。基础互动率包括点赞率、投币率、收藏率、评论率和分享率。综合互动率采用加权方式，"
        "对收藏、投币、评论和分享赋予更高权重，以突出知识类视频的深度互动价值。",
    )
    add_paragraph(
        doc,
        "综合互动率 =（点赞数 + 弹幕数 + 2×收藏数 + 2×投币数 + 3×评论数 + 3×分享数）/ 播放量",
        indent=False,
        align=WD_ALIGN_PARAGRAPH.CENTER,
    )

    add_heading(doc, "3 数据可视化分析", 1)
    total_views = df["播放量"].sum()
    summary_rows = [
        ["指标", "数值"],
        ["视频数量", f"{len(df)}条"],
        ["UP主数量", f"{df['UP主名称'].nunique()}个"],
        ["分区数量", f"{df['分区'].nunique()}个"],
        ["总播放量", number_wan(float(total_views))],
        ["平均点赞率", percent(float(df["点赞率"].mean()))],
        ["平均收藏率", percent(float(df["收藏率"].mean()))],
        ["平均综合互动率", percent(float(df["综合互动率"].mean()))],
    ]
    add_table(doc, summary_rows, widths=[2.2, 4.3])
    add_figure(doc, "01_传播类型概览.png", "图3-1 传播类型概览", width=5.95)

    add_heading(doc, "3.1 播放量、点赞量与收藏量分布", 2)
    add_paragraph(
        doc,
        "从分布图可以看出，播放量、点赞量和收藏量均存在明显的长尾特征。少量头部视频获得较高曝光和互动，多数视频集中在中低区间。"
        "这说明知识区热门视频的传播效果存在不均衡现象，平台推荐、选题热度和UP主影响力共同影响视频表现。",
    )
    add_figure(doc, "02_播放点赞收藏分布.png", "图3-2 播放量、点赞量、收藏量分布", width=6.1)

    add_heading(doc, "3.2 热门视频排行", 2)
    best_view = df.nlargest(1, "播放量").iloc[0]
    best_like = df.nlargest(1, "点赞数").iloc[0]
    add_paragraph(
        doc,
        f"播放量最高的视频为《{best_view['视频标题']}》，UP主为{best_view['UP主名称']}，播放量达到{number_wan(float(best_view['播放量']))}。"
        f"点赞数最高的视频为《{best_like['视频标题']}》，说明该视频在曝光基础上获得了较强用户认可。",
    )
    add_figure(doc, "03_播放量Top10.png", "图3-3 播放量Top10", width=6.1)
    add_figure(doc, "04_点赞数Top10.png", "图3-4 点赞数Top10", width=6.1)

    add_heading(doc, "3.3 互动率分析", 2)
    add_paragraph(
        doc,
        "互动率分析显示，播放量高的视频不一定拥有最高的单位互动强度。综合互动率能够综合反映点赞、弹幕、收藏、投币、评论和分享行为，"
        "更适合评价知识类内容的传播质量。播放量与综合互动率散点图中，不同传播类型形成一定分布差异，为后续聚类解释提供依据。",
    )
    add_figure(doc, "05_互动率分析.png", "图3-5 互动率对比与播放量-综合互动率关系", width=6.1)

    add_heading(doc, "3.4 发布时间与视频时长分析", 2)
    add_paragraph(
        doc,
        "发布时间分析用于观察视频发布在一天内和一周内的分布情况；视频时长分析用于判断不同长度视频在知识区中的占比和互动差异。"
        "当前数据中，10-30分钟和3-10分钟的视频占比较高，说明热门知识视频通常需要一定讲解时间，但过长视频占比相对较低。",
    )
    add_figure(doc, "06_时间与时长分析.png", "图3-6 发布时间与视频时长分析", width=6.05)

    add_heading(doc, "3.5 UP主与标题关键词分析", 2)
    add_paragraph(
        doc,
        "UP主分析体现了创作者维度的传播差异。部分UP主凭借内容系列化、选题稳定性和粉丝基础获得较高总播放量。"
        "标题关键词分析则反映了热门知识内容的主题偏好，例如数据分析、机器学习、学习方法、AI工具等关键词更容易出现在样本中。",
    )
    add_figure(doc, "07_UP主与关键词分析.png", "图3-7 UP主总播放量与标题关键词分析", width=6.1)

    add_heading(doc, "3.6 相关性分析", 2)
    corr_views_likes = df["播放量"].corr(df["点赞数"])
    corr_views_fav = df["播放量"].corr(df["收藏数"])
    add_paragraph(
        doc,
        f"相关性热力图显示，播放量与点赞数、收藏数等绝对互动指标具有较强正相关，其中播放量与点赞数相关系数约为{corr_views_likes:.4f}，"
        f"播放量与收藏数相关系数约为{corr_views_fav:.4f}。但互动率指标能够从单位播放量角度补充衡量内容质量，避免仅用播放量评价传播效果。",
    )
    add_figure(doc, "08_相关性与聚类分析.png", "图3-8 相关性热力图与KMeans聚类PCA散点图", width=6.1)

    add_heading(doc, "4 Streamlit交互式展示系统设计", 1)
    add_paragraph(
        doc,
        "交互式Web应用使用Streamlit开发，左侧栏提供分区、传播类型和播放量范围筛选，主页面通过单选导航切换不同分析模块。"
        "页面包括：首页、数据概览、热门视频排行、互动率分析、时间与时长分析、UP主与关键词分析、相关性与聚类分析。"
        "用户可以根据筛选条件实时查看不同范围视频的指标变化，从而实现数据探索和结果展示。",
    )
    page_rows = [
        ["页面", "主要功能"],
        ["首页", "展示项目主题、核心指标、数据流程和传播类型概览"],
        ["数据概览", "展示播放量、点赞量、收藏量分布和明细数据"],
        ["热门视频排行", "展示播放量、点赞数、收藏数、投币数、评论数Top10"],
        ["互动率分析", "展示各类互动率均值和播放量-综合互动率散点图"],
        ["时间与时长分析", "展示发布小时、发布星期、视频时长分组和时长互动差异"],
        ["UP主与关键词分析", "展示UP主总播放量排行和标题关键词高频词"],
        ["相关性与聚类分析", "展示传播指标相关性热力图和KMeans聚类PCA散点图"],
    ]
    add_table(doc, page_rows, widths=[1.8, 4.7])

    add_heading(doc, "5 聚类分析与传播类型解释", 1)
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
    rows = [["传播类型", "视频数量", "平均播放量", "平均点赞率", "平均收藏率", "平均综合互动率"]]
    for _, row in cluster_profile.iterrows():
        rows.append(
            [
                row["传播类型"],
                int(row["视频数量"]),
                number_wan(float(row["平均播放量"])),
                percent(float(row["平均点赞率"])),
                percent(float(row["平均收藏率"])),
                percent(float(row["平均综合互动率"])),
            ]
        )
    add_table(doc, rows, widths=[1.45, 0.85, 1.1, 1.0, 1.0, 1.1])
    add_paragraph(
        doc,
        "KMeans聚类将视频划分为高播放高互动型、高播放低互动型、低播放高收藏型和普通传播型四类。"
        "其中，高播放高互动型代表传播效果最理想的视频；高播放低互动型说明视频获得较多曝光但互动深度不足；"
        "低播放高收藏型虽然播放量有限，但内容资料价值较高；普通传播型则构成知识区视频传播生态的基础样本。",
    )

    add_heading(doc, "6 结论与建议", 1)
    conclusions = [
        "知识区热门视频传播效果呈现明显长尾分布，少数头部视频贡献了较高播放量。",
        "播放量与点赞数、收藏数具有较强正相关，但单纯播放量不能完整评价知识视频的内容价值。",
        "收藏率、投币率和综合互动率更能反映知识类视频的深度传播效果。",
        "中等时长视频在样本中占比较高，说明知识区内容通常需要一定讲解空间。",
        "UP主影响力、标题关键词和选题方向共同影响视频传播效果。",
        "交互式可视化应用能够帮助用户从多个维度探索热门视频传播规律。",
    ]
    for item in conclusions:
        add_paragraph(doc, item, indent=True)
    add_paragraph(
        doc,
        "后续可以进一步扩大真实数据采集规模，加入视频评论文本情感分析、粉丝量、更新频率和推荐位曝光等变量，"
        "从内容质量、用户反馈和平台机制三个层面建立更完整的传播效果评价模型。",
    )

    add_heading(doc, "参考文献", 1)
    refs = [
        "[1] Bilibili公开Web接口数据，https://api.bilibili.com/。",
        "[2] Streamlit Documentation，https://docs.streamlit.io/。",
        "[3] Scikit-learn Documentation，https://scikit-learn.org/。",
        "[4] Altair Documentation，https://altair-viz.github.io/。",
        "[5] Python pandas Documentation，https://pandas.pydata.org/。",
    ]
    for ref in refs:
        add_paragraph(doc, ref, indent=False)

    add_heading(doc, "附录：项目文件结构", 1)
    appendix_rows = [
        ["文件或目录", "说明"],
        ["01_爬取B站知识区热门视频数据.py", "爬取B站知识区热门视频数据"],
        ["generate_sample_data.py", "接口不可用时生成模拟数据"],
        ["02_清洗并聚类B站数据.py", "数据清洗、互动率计算、KMeans聚类、PCA降维"],
        ["03_一键运行项目流程.py", "自动运行爬取或模拟数据生成，并执行清洗聚类"],
        ["04_生成数据分析报告.py", "生成Markdown分析报告"],
        ["05_生成Word大作业报告.py", "生成本Word课程报告"],
        ["app.py", "Streamlit交互式Web应用"],
        ["data/raw/bilibili_knowledge_raw.csv", "原始数据"],
        ["data/processed/bilibili_knowledge_clean.csv", "清洗后数据"],
        ["outputs/report_images", "从Streamlit网页裁剪得到的图表截图"],
    ]
    add_table(doc, appendix_rows, widths=[2.8, 3.7])

    doc.core_properties.title = "B站知识区热门视频传播效果的数据可视化分析与交互式展示"
    doc.core_properties.subject = "数据可视化课程大作业"
    doc.core_properties.keywords = "B站,知识区,数据可视化,Streamlit,KMeans"
    doc.save(OUTPUT_DOCX)
    print(f"已生成Word报告：{OUTPUT_DOCX}")


if __name__ == "__main__":
    build_document()
