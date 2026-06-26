"""
B站知识区热门视频数据清洗、特征工程、KMeans 聚类与 PCA 降维。

输入：
    data/raw/bilibili_knowledge_raw.csv

输出：
    data/processed/bilibili_knowledge_clean.csv
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd


RAW_COLUMNS = [
    "视频标题",
    "BV号",
    "视频链接",
    "UP主名称",
    "UP主ID",
    "发布时间",
    "视频时长",
    "播放量",
    "弹幕数",
    "评论数",
    "收藏数",
    "投币数",
    "分享数",
    "点赞数",
    "标签",
    "分区",
    "爬取时间",
]

NUMERIC_COLUMNS = ["播放量", "弹幕数", "评论数", "收藏数", "投币数", "分享数", "点赞数"]
RATE_COLUMNS = ["点赞率", "投币率", "收藏率", "评论率", "分享率", "综合互动率"]
CLUSTER_FEATURES = ["播放量", "点赞率", "投币率", "收藏率", "评论率", "分享率", "综合互动率"]


def ensure_columns(df: pd.DataFrame) -> pd.DataFrame:
    """补齐缺失字段，避免后续流程中断。"""

    for column in RAW_COLUMNS:
        if column not in df.columns:
            df[column] = "" if column not in NUMERIC_COLUMNS else 0
    return df[RAW_COLUMNS].copy()


def parse_duration_to_seconds(value: object) -> int:
    """解析视频时长，支持秒数、mm:ss、hh:mm:ss。"""

    if pd.isna(value):
        return 0
    if isinstance(value, (int, float, np.integer, np.floating)):
        return max(0, int(value))

    text = str(value).strip()
    if not text:
        return 0
    if text.isdigit():
        return int(text)

    parts = text.split(":")
    try:
        numbers = [int(part) for part in parts]
    except ValueError:
        return 0

    if len(numbers) == 2:
        return numbers[0] * 60 + numbers[1]
    if len(numbers) == 3:
        return numbers[0] * 3600 + numbers[1] * 60 + numbers[2]
    return 0


def duration_group(minutes: float) -> str:
    """按课程分析需要划分视频时长区间。"""

    if minutes < 3:
        return "0-3分钟"
    if minutes < 10:
        return "3-10分钟"
    if minutes < 30:
        return "10-30分钟"
    if minutes < 60:
        return "30-60分钟"
    return "60分钟以上"


def safe_rate(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """计算率，播放量为 0 时返回 0。"""

    denominator = denominator.replace(0, np.nan)
    return (numerator / denominator).replace([np.inf, -np.inf], np.nan).fillna(0)


def standardize_matrix(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """标准化特征矩阵。"""

    mean = matrix.mean(axis=0)
    std = matrix.std(axis=0)
    std[std == 0] = 1
    return (matrix - mean) / std, mean, std


def fallback_kmeans(matrix: np.ndarray, n_clusters: int = 4, seed: int = 2026, max_iter: int = 200) -> np.ndarray:
    """NumPy 兜底版 KMeans；环境安装 scikit-learn 时会优先使用官方实现。"""

    rng = np.random.default_rng(seed)
    if len(matrix) < n_clusters:
        return np.arange(len(matrix)) % max(1, n_clusters)

    # 使用分位点初始化，保证结果稳定。
    order = np.argsort(matrix[:, 0] + matrix[:, -1])
    init_indices = np.linspace(0, len(order) - 1, n_clusters, dtype=int)
    centers = matrix[order[init_indices]].copy()
    labels = np.zeros(len(matrix), dtype=int)

    for _ in range(max_iter):
        distances = np.linalg.norm(matrix[:, None, :] - centers[None, :, :], axis=2)
        new_labels = distances.argmin(axis=1)
        if np.array_equal(labels, new_labels):
            break
        labels = new_labels
        for cluster_id in range(n_clusters):
            mask = labels == cluster_id
            if mask.any():
                centers[cluster_id] = matrix[mask].mean(axis=0)
            else:
                centers[cluster_id] = matrix[rng.integers(0, len(matrix))]

    return labels


def fallback_pca_2d(matrix: np.ndarray) -> np.ndarray:
    """NumPy 兜底版 PCA，返回二维坐标。"""

    centered = matrix - matrix.mean(axis=0)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    components = vt[:2].T
    coords = centered @ components
    if coords.shape[1] == 1:
        coords = np.column_stack([coords[:, 0], np.zeros(len(coords))])
    return coords[:, :2]


def run_kmeans_and_pca(df: pd.DataFrame, n_clusters: int = 4, seed: int = 2026) -> pd.DataFrame:
    """使用 KMeans 聚类，并用 PCA 降到二维用于可视化。"""

    feature_df = df[CLUSTER_FEATURES].copy()
    feature_df = feature_df.replace([np.inf, -np.inf], np.nan).fillna(0)

    # 对播放量做 log1p，减少极端爆款视频对聚类的挤压。
    feature_df["播放量"] = np.log1p(feature_df["播放量"].clip(lower=0))
    matrix = feature_df.to_numpy(dtype=float)
    scaled, _, _ = standardize_matrix(matrix)

    try:
        from sklearn.cluster import KMeans
        from sklearn.decomposition import PCA

        kmeans = KMeans(n_clusters=n_clusters, random_state=seed, n_init=20)
        labels = kmeans.fit_predict(scaled)
        coords = PCA(n_components=2, random_state=seed).fit_transform(scaled)
    except Exception:
        labels = fallback_kmeans(scaled, n_clusters=n_clusters, seed=seed)
        coords = fallback_pca_2d(scaled)

    result = df.copy()
    result["聚类编号"] = labels
    result["PCA1"] = coords[:, 0]
    result["PCA2"] = coords[:, 1]
    result["传播类型"] = assign_cluster_names(result)
    return result


def assign_cluster_names(df: pd.DataFrame) -> pd.Series:
    """根据聚类中心特征，将无序聚类编号映射为课程要求的四类传播类型。"""

    centers = (
        df.groupby("聚类编号")
        .agg({"播放量": "mean", "综合互动率": "mean", "收藏率": "mean"})
        .sort_index()
    )

    if centers.empty:
        return pd.Series(["普通传播型"] * len(df), index=df.index)

    normalized = centers.copy()
    for column in normalized.columns:
        std = normalized[column].std(ddof=0)
        normalized[column] = 0 if std == 0 or math.isnan(std) else (normalized[column] - normalized[column].mean()) / std

    remaining = set(centers.index.tolist())
    mapping: dict[int, str] = {}

    def choose(score: pd.Series) -> int:
        available = score.loc[list(remaining)]
        return int(available.idxmax())

    high_play_high_interact = choose(normalized["播放量"] + normalized["综合互动率"])
    mapping[high_play_high_interact] = "高播放高互动型"
    remaining.remove(high_play_high_interact)

    if remaining:
        high_play_low_interact = choose(normalized["播放量"] - normalized["综合互动率"])
        mapping[high_play_low_interact] = "高播放低互动型"
        remaining.remove(high_play_low_interact)

    if remaining:
        low_play_high_favorite = choose(normalized["收藏率"] - normalized["播放量"])
        mapping[low_play_high_favorite] = "低播放高收藏型"
        remaining.remove(low_play_high_favorite)

    for cluster_id in remaining:
        mapping[int(cluster_id)] = "普通传播型"

    return df["聚类编号"].map(mapping).fillna("普通传播型")


def clean_data(raw_path: Path, output_path: Path) -> pd.DataFrame:
    """执行完整清洗与特征工程流程。"""

    df = pd.read_csv(raw_path, encoding="utf-8-sig")
    df = ensure_columns(df)

    # 去重：BV号是视频唯一标识，缺失时用标题和 UP主兜底。
    df["BV号"] = df["BV号"].astype(str).str.strip()
    df = df.drop_duplicates(subset=["BV号"], keep="first")
    df = df.drop_duplicates(subset=["视频标题", "UP主名称"], keep="first")

    for column in NUMERIC_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0).clip(lower=0).astype(int)

    text_defaults = {
        "视频标题": "未知标题",
        "视频链接": "",
        "UP主名称": "未知UP主",
        "UP主ID": "未知",
        "标签": "未标注",
        "分区": "知识",
    }
    for column, default in text_defaults.items():
        df[column] = df[column].fillna(default).astype(str).str.strip()
        df.loc[df[column] == "", column] = default

    df["发布时间_dt"] = pd.to_datetime(df["发布时间"], errors="coerce")
    df["爬取时间_dt"] = pd.to_datetime(df["爬取时间"], errors="coerce")
    df["发布时间_dt"] = df["发布时间_dt"].fillna(df["爬取时间_dt"]).fillna(pd.Timestamp.now())
    df["爬取时间_dt"] = df["爬取时间_dt"].fillna(pd.Timestamp.now())
    df["发布时间"] = df["发布时间_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df["爬取时间"] = df["爬取时间_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")

    df["视频时长_秒"] = df["视频时长"].apply(parse_duration_to_seconds)
    df["视频时长_分钟"] = (df["视频时长_秒"] / 60).round(2)
    df["视频时长分组"] = df["视频时长_分钟"].apply(duration_group)

    df["发布日期"] = df["发布时间_dt"].dt.date.astype(str)
    df["发布小时"] = df["发布时间_dt"].dt.hour
    df["发布星期"] = df["发布时间_dt"].dt.day_name().map(
        {
            "Monday": "周一",
            "Tuesday": "周二",
            "Wednesday": "周三",
            "Thursday": "周四",
            "Friday": "周五",
            "Saturday": "周六",
            "Sunday": "周日",
        }
    )
    df["发布月份"] = df["发布时间_dt"].dt.to_period("M").astype(str)

    plays = df["播放量"]
    df["点赞率"] = safe_rate(df["点赞数"], plays)
    df["投币率"] = safe_rate(df["投币数"], plays)
    df["收藏率"] = safe_rate(df["收藏数"], plays)
    df["评论率"] = safe_rate(df["评论数"], plays)
    df["分享率"] = safe_rate(df["分享数"], plays)
    df["弹幕率"] = safe_rate(df["弹幕数"], plays)

    # 综合互动率采用加权公式：收藏、投币、评论、分享更能体现深度互动。
    weighted_interactions = (
        df["点赞数"]
        + df["弹幕数"]
        + df["收藏数"] * 2
        + df["投币数"] * 2
        + df["评论数"] * 3
        + df["分享数"] * 3
    )
    df["综合互动率"] = safe_rate(weighted_interactions, plays)

    for column in RATE_COLUMNS + ["弹幕率"]:
        df[column] = df[column].round(6)

    df = run_kmeans_and_pca(df, n_clusters=4, seed=2026)

    # 删除临时 datetime 字段，保留适合展示和分析的字段。
    df = df.drop(columns=["发布时间_dt", "爬取时间_dt"], errors="ignore")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="清洗 B站知识区热门视频数据并完成聚类")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/raw/bilibili_knowledge_raw.csv"),
        help="原始数据路径",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/processed/bilibili_knowledge_clean.csv"),
        help="清洗后数据路径",
    )
    args = parser.parse_args()

    if not args.input.exists():
        raise FileNotFoundError(f"未找到原始数据：{args.input}，请先运行爬虫或 generate_sample_data.py。")

    cleaned = clean_data(args.input, args.output)
    print(f"已保存清洗数据：{args.output}，共 {len(cleaned)} 条。")
    print("传播类型分布：")
    print(cleaned["传播类型"].value_counts())


if __name__ == "__main__":
    main()
