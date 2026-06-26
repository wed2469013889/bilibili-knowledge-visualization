"""
根据清洗后的 CSV 自动生成中文数据分析报告。

运行：
    python 04_生成数据分析报告.py

输出：
    数据分析报告.md
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
CLEAN_PATH = ROOT / "data" / "processed" / "bilibili_knowledge_clean.csv"
REPORT_PATH = ROOT / "数据分析报告.md"


def number_wan(value: float) -> str:
    """数字转中文万/亿单位。"""

    if value >= 100000000:
        return f"{value / 100000000:.2f} 亿"
    if value >= 10000:
        return f"{value / 10000:.2f} 万"
    return f"{value:.0f}"


def percent(value: float) -> str:
    """小数转百分比字符串。"""

    return f"{value * 100:.2f}%"


def markdown_table(df: pd.DataFrame) -> str:
    """不依赖 tabulate，手动生成 Markdown 表格。"""

    if df.empty:
        return "暂无数据"

    columns = [str(column) for column in df.columns]
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    for _, row in df.iterrows():
        values = [str(row[column]).replace("\n", " ") for column in df.columns]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def top_text(df: pd.DataFrame, metric: str, n: int = 5) -> str:
    """生成某指标 TopN 的 Markdown 表格。"""

    table = df.nlargest(n, metric)[["视频标题", "UP主名称", metric, "传播类型"]].copy()
    table[metric] = table[metric].map(lambda x: number_wan(float(x)))
    return markdown_table(table)


def build_report(df: pd.DataFrame) -> str:
    """根据清洗数据生成分析报告正文。"""

    total_videos = len(df)
    total_views = df["播放量"].sum()
    up_count = df["UP主名称"].nunique()
    partition_count = df["分区"].nunique()
    avg_duration = df["视频时长_分钟"].mean()

    rate_summary = {
        "平均点赞率": percent(df["点赞率"].mean()),
        "平均投币率": percent(df["投币率"].mean()),
        "平均收藏率": percent(df["收藏率"].mean()),
        "平均评论率": percent(df["评论率"].mean()),
        "平均分享率": percent(df["分享率"].mean()),
        "平均综合互动率": percent(df["综合互动率"].mean()),
    }

    duration_counts = df["视频时长分组"].value_counts().rename_axis("视频时长分组").reset_index(name="视频数量")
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
    cluster_profile["平均播放量"] = cluster_profile["平均播放量"].map(lambda x: number_wan(float(x)))
    for column in ["平均点赞率", "平均收藏率", "平均综合互动率"]:
        cluster_profile[column] = cluster_profile[column].map(lambda x: percent(float(x)))

    up_profile = (
        df.groupby("UP主名称", as_index=False)
        .agg(视频数量=("BV号", "count"), 总播放量=("播放量", "sum"), 平均综合互动率=("综合互动率", "mean"))
        .sort_values("总播放量", ascending=False)
        .head(8)
    )
    up_profile["总播放量"] = up_profile["总播放量"].map(lambda x: number_wan(float(x)))
    up_profile["平均综合互动率"] = up_profile["平均综合互动率"].map(lambda x: percent(float(x)))

    best_view = df.nlargest(1, "播放量").iloc[0]
    best_interaction = df.nlargest(1, "综合互动率").iloc[0]
    corr_views_likes = df["播放量"].corr(df["点赞数"])
    corr_views_favorites = df["播放量"].corr(df["收藏数"])

    report = f"""# B站知识区热门视频传播效果数据分析报告

## 一、项目概述

本项目以 B站知识区热门视频为研究对象，围绕视频播放量、点赞数、收藏数、投币数、评论数、分享数等传播指标，完成数据采集、数据清洗、互动率计算、可视化分析、KMeans 聚类和 Streamlit 交互式展示。

当前报告基于 `{CLEAN_PATH.as_posix()}` 自动生成。若后续替换为真实爬取数据，可重新运行 `python 04_生成数据分析报告.py` 更新本报告。

## 二、数据概况

- 视频数量：{total_videos} 条
- UP主数量：{up_count} 个
- 分区数量：{partition_count} 个
- 总播放量：{number_wan(float(total_views))}
- 平均视频时长：{avg_duration:.2f} 分钟
- 播放量最高视频：{best_view["视频标题"]}，UP主为 {best_view["UP主名称"]}，播放量 {number_wan(float(best_view["播放量"]))}
- 综合互动率最高视频：{best_interaction["视频标题"]}，UP主为 {best_interaction["UP主名称"]}，综合互动率 {percent(float(best_interaction["综合互动率"]))}

## 三、互动率分析

| 指标 | 数值 |
| --- | --- |
{chr(10).join([f"| {key} | {value} |" for key, value in rate_summary.items()])}

从互动率结果看，知识区视频的互动并不只由播放量决定。收藏率、投币率和综合互动率更能反映用户对内容长期价值和知识密度的认可。对于知识类内容而言，收藏和投币通常代表“后续复习”和“内容认可”，因此比单纯播放量更适合衡量深度传播效果。

## 四、热门视频排行

### 播放量 Top5

{top_text(df, "播放量")}

### 点赞数 Top5

{top_text(df, "点赞数")}

### 收藏数 Top5

{top_text(df, "收藏数")}

### 投币数 Top5

{top_text(df, "投币数")}

### 评论数 Top5

{top_text(df, "评论数")}

## 五、视频时长分析

{markdown_table(duration_counts)}

从当前数据看，10-30 分钟和 3-10 分钟的视频数量较多，说明知识区热门内容往往需要一定解释空间，但过长视频占比相对较低。短视频适合快速传播，中等时长视频更适合承载结构化知识讲解。

## 六、UP主分析

{markdown_table(up_profile)}

UP主维度体现出明显的头部效应：部分 UP主凭借选题稳定性、内容系列化和粉丝基础获得更高总播放量。但平均综合互动率可以补充识别“播放不一定最高，但用户认可度较强”的创作者。

## 七、相关性分析

- 播放量与点赞数相关系数：{corr_views_likes:.4f}
- 播放量与收藏数相关系数：{corr_views_favorites:.4f}

播放量与点赞数、收藏数通常呈正相关，说明更高曝光会带来更多互动。但相关性不能完全解释互动质量，因此本项目进一步计算点赞率、收藏率、投币率、评论率、分享率和综合互动率，用于衡量单位播放量下的用户反馈强度。

## 八、聚类分析

{markdown_table(cluster_profile)}

本项目使用 KMeans 将视频划分为四类：

- 高播放高互动型：播放量和互动率均较高，代表传播效果最理想的视频。
- 高播放低互动型：播放量高但互动率相对低，可能依靠话题热度或平台推荐获得曝光。
- 低播放高收藏型：播放量不一定突出，但收藏率较高，说明内容具有较强资料价值。
- 普通传播型：播放和互动处于常规水平，可作为整体内容生态的基准样本。

PCA 二维散点图用于展示聚类结果在低维空间中的分布，帮助观察不同传播类型之间的边界和离散程度。

## 九、结论

1. 知识区热门视频具有明显长尾分布，少数头部视频贡献了较高播放量。
2. 仅看播放量无法完整评价传播效果，收藏率、投币率和综合互动率更能反映知识内容的深度价值。
3. 中等时长视频在样本中占比较高，说明热门知识内容通常需要一定讲解时间。
4. UP主影响力和选题方向共同影响视频传播效果，头部 UP主更容易获得曝光，但高互动内容也可能来自播放量较低的视频。
5. KMeans 聚类可以将视频划分为四种传播类型，为内容运营和选题优化提供参考。

## 十、项目运行入口

- 采集真实数据：`python 01_爬取B站知识区热门视频数据.py`
- 生成模拟数据：`python generate_sample_data.py`
- 清洗并聚类：`python 02_清洗并聚类B站数据.py`
- 生成本报告：`python 04_生成数据分析报告.py`
- 启动交互应用：`streamlit run app.py`
"""
    return report


def main() -> None:
    if not CLEAN_PATH.exists():
        raise FileNotFoundError(f"未找到清洗数据：{CLEAN_PATH}，请先运行 02_清洗并聚类B站数据.py。")

    df = pd.read_csv(CLEAN_PATH, encoding="utf-8-sig")
    report = build_report(df)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"已生成数据分析报告：{REPORT_PATH}")


if __name__ == "__main__":
    main()
