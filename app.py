"""
Streamlit 交互式应用：
《B站知识区热门视频传播效果的数据可视化分析与交互式展示》
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parent
RAW_PATH = ROOT / "data" / "raw" / "bilibili_knowledge_raw.csv"
CLEAN_PATH = ROOT / "data" / "processed" / "bilibili_knowledge_clean.csv"

NUMERIC_COLUMNS = ["播放量", "弹幕数", "评论数", "收藏数", "投币数", "分享数", "点赞数"]
RATE_COLUMNS = ["点赞率", "投币率", "收藏率", "评论率", "分享率", "综合互动率"]
WEEKDAY_ORDER = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
DURATION_ORDER = ["0-3分钟", "3-10分钟", "10-30分钟", "30-60分钟", "60分钟以上"]


st.set_page_config(
    page_title="B站知识区热门视频传播效果分析",
    page_icon="📊",
    layout="wide",
)


def local_css() -> None:
    """设置少量页面样式，让大作业展示更整洁。"""

    st.markdown(
        """
        <style>
        .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
        div[data-testid="stMetric"] {
            border: 1px solid #e6e8eb;
            border-radius: 8px;
            padding: 12px 14px;
            background: #ffffff;
        }
        div[data-testid="stMetric"] label { color: #475467; }
        .small-note { color: #667085; font-size: 0.92rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(show_spinner=False)
def load_clean_data() -> pd.DataFrame:
    """读取清洗后的数据。"""

    if not CLEAN_PATH.exists():
        return pd.DataFrame()
    df = pd.read_csv(CLEAN_PATH, encoding="utf-8-sig")
    for column in NUMERIC_COLUMNS + RATE_COLUMNS + ["视频时长_分钟", "PCA1", "PCA2"]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0)
    return df


def format_number(value: float) -> str:
    """将大数字格式化为中文单位。"""

    if pd.isna(value):
        return "0"
    value = float(value)
    if value >= 100000000:
        return f"{value / 100000000:.2f}亿"
    if value >= 10000:
        return f"{value / 10000:.2f}万"
    return f"{value:,.0f}"


def format_percent(value: float) -> str:
    """小数转百分比。"""

    if pd.isna(value):
        return "0.00%"
    return f"{value * 100:.2f}%"


def base_bar_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str,
    color: str = "#2f80ed",
    sort: str | list[str] = "-y",
    height: int = 360,
) -> alt.Chart:
    """生成通用柱状图。"""

    return (
        alt.Chart(df, title=title)
        .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3, color=color)
        .encode(
            x=alt.X(f"{x}:N", sort=sort, title=None, axis=alt.Axis(labelLimit=150)),
            y=alt.Y(f"{y}:Q", title=None),
            tooltip=[alt.Tooltip(f"{x}:N"), alt.Tooltip(f"{y}:Q", format=",.0f")],
        )
        .properties(height=height)
    )


def histogram_chart(df: pd.DataFrame, column: str, title: str, color: str) -> alt.Chart:
    """生成对数分箱直方图，适合播放量/点赞量这类长尾数据。"""

    chart_df = df[[column]].copy()
    chart_df[f"log_{column}"] = np.log10(chart_df[column].clip(lower=1))
    return (
        alt.Chart(chart_df, title=title)
        .mark_bar(color=color, opacity=0.86)
        .encode(
            x=alt.X(f"log_{column}:Q", bin=alt.Bin(maxbins=32), title=f"log10({column})"),
            y=alt.Y("count():Q", title="视频数量"),
            tooltip=[alt.Tooltip("count():Q", title="视频数量")],
        )
        .properties(height=330)
    )


def top_chart(df: pd.DataFrame, metric: str, title: str, color: str = "#2f80ed") -> alt.Chart:
    """生成 Top10 横向排行图。"""

    top_df = df.nlargest(10, metric)[["视频标题", "UP主名称", metric, "BV号"]].copy()
    top_df["标题短名"] = top_df["视频标题"].str.slice(0, 24)
    return (
        alt.Chart(top_df, title=title)
        .mark_bar(color=color, cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
        .encode(
            x=alt.X(f"{metric}:Q", title=None),
            y=alt.Y("标题短名:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
            tooltip=[
                alt.Tooltip("视频标题:N"),
                alt.Tooltip("UP主名称:N"),
                alt.Tooltip(f"{metric}:Q", format=",.0f"),
                alt.Tooltip("BV号:N"),
            ],
        )
        .properties(height=360)
    )


def make_filters(df: pd.DataFrame) -> pd.DataFrame:
    """侧边栏筛选器。"""

    st.sidebar.markdown("### 数据筛选")
    partitions = sorted(df["分区"].dropna().unique().tolist()) if "分区" in df.columns else []
    clusters = sorted(df["传播类型"].dropna().unique().tolist()) if "传播类型" in df.columns else []
    selected_partitions = st.sidebar.multiselect("分区", partitions, default=partitions)
    selected_clusters = st.sidebar.multiselect("传播类型", clusters, default=clusters)

    max_play = int(df["播放量"].max()) if not df.empty else 0
    play_range = st.sidebar.slider(
        "播放量范围",
        min_value=0,
        max_value=max(1, max_play),
        value=(0, max(1, max_play)),
        step=max(1, max_play // 100),
    )

    filtered = df.copy()
    if selected_partitions:
        filtered = filtered[filtered["分区"].isin(selected_partitions)]
    if selected_clusters:
        filtered = filtered[filtered["传播类型"].isin(selected_clusters)]
    filtered = filtered[(filtered["播放量"] >= play_range[0]) & (filtered["播放量"] <= play_range[1])]
    return filtered


def extract_keywords(df: pd.DataFrame, top_n: int = 30) -> pd.DataFrame:
    """从标题和标签中提取高频关键词。"""

    stopwords = {
        "一个",
        "一口气",
        "讲清楚",
        "入门",
        "进阶",
        "为什么",
        "真的",
        "有用",
        "分钟",
        "理解",
        "完整",
        "流程",
        "方法",
        "案例",
        "学习",
        "视频",
        "知识",
        "这个",
        "就是",
        "可以",
        "如何",
    }

    text = " ".join(df.get("视频标题", pd.Series(dtype=str)).fillna("").astype(str).tolist())
    text += " " + " ".join(df.get("标签", pd.Series(dtype=str)).fillna("").astype(str).tolist())

    try:
        import jieba

        words = jieba.lcut(text)
    except Exception:
        words = re.split(r"[\s、,，。:：；;！!？?\-_/|（）()《》【】\[\]]+", text)

    cleaned = []
    for word in words:
        word = word.strip()
        if len(word) < 2:
            continue
        if word in stopwords:
            continue
        if re.fullmatch(r"\d+", word):
            continue
        cleaned.append(word)

    counter = Counter(cleaned)
    return pd.DataFrame(counter.most_common(top_n), columns=["关键词", "出现次数"])


def show_home(df: pd.DataFrame) -> None:
    st.title("B站知识区热门视频传播效果的数据可视化分析与交互式展示")
    st.caption("围绕播放量、互动率、发布时间、视频时长、UP主、关键词、相关性与聚类结果进行综合分析。")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("视频数量", f"{len(df):,}")
    col2.metric("总播放量", format_number(df["播放量"].sum()))
    col3.metric("平均点赞率", format_percent(df["点赞率"].mean()))
    col4.metric("平均综合互动率", format_percent(df["综合互动率"].mean()))

    st.subheader("项目数据流程")
    process_df = pd.DataFrame(
        {
            "步骤": ["数据采集", "数据清洗", "特征工程", "聚类建模", "交互展示"],
            "说明": [
                "爬取 B站知识区公开热门/排行视频数据，接口不可用时生成模拟数据",
                "去重、缺失值处理、时间格式转换、数值字段规范化",
                "生成时长分组、发布时间特征、点赞率/投币率/收藏率等互动率",
                "使用 KMeans 分为四类传播类型，并用 PCA 降维展示",
                "使用 Streamlit 构建多页面交互式可视化应用",
            ],
        }
    )
    st.dataframe(process_df, width="stretch", hide_index=True)

    st.subheader("传播类型概览")
    cluster_df = df["传播类型"].value_counts().reset_index()
    cluster_df.columns = ["传播类型", "视频数量"]
    st.altair_chart(
        base_bar_chart(cluster_df, "传播类型", "视频数量", "四类传播类型分布", "#00a676"),
        width="stretch",
        theme=None,
    )


def show_overview(df: pd.DataFrame) -> None:
    st.header("数据概览")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("去重后视频数", f"{len(df):,}")
    col2.metric("UP主数量", f"{df['UP主名称'].nunique():,}")
    col3.metric("分区数量", f"{df['分区'].nunique():,}")
    col4.metric("平均时长", f"{df['视频时长_分钟'].mean():.1f} 分钟")

    c1, c2, c3 = st.columns(3)
    c1.altair_chart(histogram_chart(df, "播放量", "播放量分布", "#2f80ed"), width="stretch", theme=None)
    c2.altair_chart(histogram_chart(df, "点赞数", "点赞量分布", "#f2994a"), width="stretch", theme=None)
    c3.altair_chart(histogram_chart(df, "收藏数", "收藏量分布", "#9b51e0"), width="stretch", theme=None)

    st.subheader("明细数据")
    display_columns = [
        "视频标题",
        "UP主名称",
        "分区",
        "发布时间",
        "视频时长分组",
        "播放量",
        "点赞数",
        "收藏数",
        "投币数",
        "评论数",
        "综合互动率",
        "传播类型",
        "视频链接",
    ]
    st.dataframe(df[display_columns], width="stretch", hide_index=True)


def show_rankings(df: pd.DataFrame) -> None:
    st.header("热门视频排行")
    tabs = st.tabs(["播放量 Top10", "点赞数 Top10", "收藏数 Top10", "投币数 Top10", "评论数 Top10"])
    ranking_settings = [
        ("播放量", "#2f80ed"),
        ("点赞数", "#f2994a"),
        ("收藏数", "#9b51e0"),
        ("投币数", "#00a676"),
        ("评论数", "#eb5757"),
    ]
    for tab, (metric, color) in zip(tabs, ranking_settings):
        with tab:
            st.altair_chart(top_chart(df, metric, f"{metric} Top10", color), width="stretch", theme=None)
            table_df = df.nlargest(10, metric)[["视频标题", "UP主名称", "BV号", metric, "视频链接"]].copy()
            st.dataframe(table_df, width="stretch", hide_index=True)


def show_interactions(df: pd.DataFrame) -> None:
    st.header("互动率分析")
    rate_means = df[RATE_COLUMNS].mean().reset_index()
    rate_means.columns = ["指标", "平均值"]
    rate_means["平均值百分比"] = rate_means["平均值"] * 100

    c1, c2 = st.columns([1, 1])
    c1.altair_chart(
        (
            alt.Chart(rate_means, title="平均互动率对比")
            .mark_bar(color="#2f80ed", cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(
                x=alt.X("指标:N", sort=RATE_COLUMNS, title=None),
                y=alt.Y("平均值百分比:Q", title="百分比"),
                tooltip=[alt.Tooltip("指标:N"), alt.Tooltip("平均值:Q", format=".2%")],
            )
            .properties(height=360)
        ),
        width="stretch",
        theme=None,
    )

    scatter = (
        alt.Chart(df, title="播放量与综合互动率关系")
        .mark_circle(size=70, opacity=0.68)
        .encode(
            x=alt.X("播放量:Q", scale=alt.Scale(type="log"), title="播放量（对数轴）"),
            y=alt.Y("综合互动率:Q", title="综合互动率"),
            color=alt.Color("传播类型:N", title="传播类型"),
            tooltip=[
                alt.Tooltip("视频标题:N"),
                alt.Tooltip("UP主名称:N"),
                alt.Tooltip("播放量:Q", format=",.0f"),
                alt.Tooltip("综合互动率:Q", format=".2%"),
                alt.Tooltip("传播类型:N"),
            ],
        )
        .properties(height=360)
    )
    c2.altair_chart(scatter, width="stretch", theme=None)

    st.subheader("高互动视频")
    st.dataframe(
        df.nlargest(15, "综合互动率")[
            ["视频标题", "UP主名称", "播放量", "点赞率", "收藏率", "投币率", "综合互动率", "传播类型"]
        ],
        width="stretch",
        theme=None,
        hide_index=True,
    )


def show_time_duration(df: pd.DataFrame) -> None:
    st.header("时间与时长分析")
    hourly = df.groupby("发布小时", as_index=False).agg(视频数量=("BV号", "count"), 平均播放量=("播放量", "mean"))
    weekday = df.groupby("发布星期", as_index=False).agg(视频数量=("BV号", "count"), 平均播放量=("播放量", "mean"))
    duration = df.groupby("视频时长分组", as_index=False).agg(
        视频数量=("BV号", "count"),
        平均播放量=("播放量", "mean"),
        平均综合互动率=("综合互动率", "mean"),
    )

    c1, c2 = st.columns(2)
    c1.altair_chart(
        base_bar_chart(hourly, "发布小时", "视频数量", "不同小时发布视频数量", "#2f80ed", sort=None),
        width="stretch",
        theme=None,
    )
    c2.altair_chart(
        base_bar_chart(weekday, "发布星期", "视频数量", "不同星期发布视频数量", "#00a676", sort=WEEKDAY_ORDER),
        width="stretch",
        theme=None,
    )

    c3, c4 = st.columns(2)
    c3.altair_chart(
        base_bar_chart(duration, "视频时长分组", "视频数量", "视频时长分组数量", "#9b51e0", sort=DURATION_ORDER),
        width="stretch",
        theme=None,
    )
    c4.altair_chart(
        (
            alt.Chart(duration, title="不同视频时长的平均综合互动率")
            .mark_bar(color="#f2994a", cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(
                x=alt.X("视频时长分组:N", sort=DURATION_ORDER, title=None),
                y=alt.Y("平均综合互动率:Q", title="平均综合互动率"),
                tooltip=[alt.Tooltip("视频时长分组:N"), alt.Tooltip("平均综合互动率:Q", format=".2%")],
            )
            .properties(height=360)
        ),
        width="stretch",
        theme=None,
    )


def show_up_keywords(df: pd.DataFrame) -> None:
    st.header("UP主与关键词分析")
    up_df = (
        df.groupby("UP主名称", as_index=False)
        .agg(
            视频数量=("BV号", "count"),
            总播放量=("播放量", "sum"),
            平均播放量=("播放量", "mean"),
            平均综合互动率=("综合互动率", "mean"),
        )
        .sort_values("总播放量", ascending=False)
        .head(15)
    )

    c1, c2 = st.columns([1, 1])
    c1.altair_chart(
        (
            alt.Chart(up_df, title="UP主总播放量 Top15")
            .mark_bar(color="#2f80ed", cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                x=alt.X("总播放量:Q", title=None),
                y=alt.Y("UP主名称:N", sort="-x", title=None),
                tooltip=[
                    alt.Tooltip("UP主名称:N"),
                    alt.Tooltip("视频数量:Q"),
                    alt.Tooltip("总播放量:Q", format=",.0f"),
                    alt.Tooltip("平均综合互动率:Q", format=".2%"),
                ],
            )
            .properties(height=430)
        ),
        width="stretch",
        theme=None,
    )

    keywords = extract_keywords(df, top_n=25)
    c2.altair_chart(
        (
            alt.Chart(keywords, title="标题与标签关键词 Top25")
            .mark_bar(color="#00a676", cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                x=alt.X("出现次数:Q", title=None),
                y=alt.Y("关键词:N", sort="-x", title=None),
                tooltip=[alt.Tooltip("关键词:N"), alt.Tooltip("出现次数:Q")],
            )
            .properties(height=430)
        ),
        width="stretch",
        theme=None,
    )

    st.subheader("UP主分析明细")
    st.dataframe(up_df, width="stretch", hide_index=True)


def show_correlation_cluster(df: pd.DataFrame) -> None:
    st.header("相关性与聚类分析")
    corr_columns = ["播放量", "点赞数", "收藏数", "投币数", "评论数", "分享数", "弹幕数"] + RATE_COLUMNS
    corr = df[corr_columns].corr(numeric_only=True).reset_index().melt(id_vars="index")
    corr.columns = ["指标X", "指标Y", "相关系数"]

    c1, c2 = st.columns([1, 1])
    heatmap = (
        alt.Chart(corr, title="传播指标相关性热力图")
        .mark_rect()
        .encode(
            x=alt.X("指标X:N", title=None),
            y=alt.Y("指标Y:N", title=None),
            color=alt.Color("相关系数:Q", scale=alt.Scale(scheme="redblue", domain=(-1, 1))),
            tooltip=[
                alt.Tooltip("指标X:N"),
                alt.Tooltip("指标Y:N"),
                alt.Tooltip("相关系数:Q", format=".3f"),
            ],
        )
        .properties(height=460)
    )
    c1.altair_chart(heatmap, width="stretch", theme=None)

    pca = (
        alt.Chart(df, title="KMeans 聚类结果 PCA 二维散点图")
        .mark_circle(size=78, opacity=0.72)
        .encode(
            x=alt.X("PCA1:Q", title="PCA1"),
            y=alt.Y("PCA2:Q", title="PCA2"),
            color=alt.Color("传播类型:N", title="传播类型"),
            tooltip=[
                alt.Tooltip("视频标题:N"),
                alt.Tooltip("UP主名称:N"),
                alt.Tooltip("播放量:Q", format=",.0f"),
                alt.Tooltip("综合互动率:Q", format=".2%"),
                alt.Tooltip("传播类型:N"),
            ],
        )
        .properties(height=460)
    )
    c2.altair_chart(pca, width="stretch", theme=None)

    st.subheader("四类传播类型画像")
    profile = (
        df.groupby("传播类型", as_index=False)
        .agg(
            视频数量=("BV号", "count"),
            平均播放量=("播放量", "mean"),
            平均点赞率=("点赞率", "mean"),
            平均收藏率=("收藏率", "mean"),
            平均投币率=("投币率", "mean"),
            平均综合互动率=("综合互动率", "mean"),
        )
        .sort_values("视频数量", ascending=False)
    )
    st.dataframe(profile, width="stretch", hide_index=True)


def show_missing_data_help() -> None:
    st.title("B站知识区热门视频传播效果分析")
    st.warning("未找到清洗后的数据文件。")
    st.markdown(
        f"""
        请先在项目根目录运行以下命令生成数据：

        ```bash
        python generate_sample_data.py
        python 02_清洗并聚类B站数据.py
        streamlit run app.py
        ```

        需要的清洗数据路径：`{CLEAN_PATH}`
        """
    )


def main() -> None:
    local_css()
    df = load_clean_data()
    if df.empty:
        show_missing_data_help()
        return

    filtered = make_filters(df)
    if filtered.empty:
        st.warning("当前筛选条件下没有数据，请调整左侧筛选器。")
        return

    st.sidebar.markdown("---")
    page = st.sidebar.radio(
        "页面导航",
        [
            "首页",
            "数据概览",
            "热门视频排行",
            "互动率分析",
            "时间与时长分析",
            "UP主与关键词分析",
            "相关性与聚类分析",
        ],
    )

    if page == "首页":
        show_home(filtered)
    elif page == "数据概览":
        show_overview(filtered)
    elif page == "热门视频排行":
        show_rankings(filtered)
    elif page == "互动率分析":
        show_interactions(filtered)
    elif page == "时间与时长分析":
        show_time_duration(filtered)
    elif page == "UP主与关键词分析":
        show_up_keywords(filtered)
    elif page == "相关性与聚类分析":
        show_correlation_cluster(filtered)


if __name__ == "__main__":
    main()
