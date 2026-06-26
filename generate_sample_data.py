"""
生成 B站知识区热门视频模拟数据。

用途：
1. 当 B站接口无法访问时，生成符合课程要求字段的原始数据；
2. 默认保存到 data/raw/bilibili_knowledge_raw.csv；
3. 生成的数据带有不同播放量、互动率、时长和发布时间分布，便于后续可视化与聚类展示。
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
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


TITLE_TEMPLATES = [
    "{topic}入门到进阶：{angle}",
    "一口气讲清楚{topic}的底层逻辑",
    "{topic}为什么突然火了？数据和案例全解析",
    "普通人也能听懂的{topic}",
    "{topic}避坑指南：我踩过的{n}个坑",
    "用{minutes}分钟理解{topic}",
    "{topic}实战复盘：从0到1完整流程",
    "{topic}学习路线：收藏这一条就够了",
    "{topic}真的有用吗？我做了一个实验",
    "把复杂的{topic}讲简单：{angle}",
]

TOPICS = [
    "Python数据分析",
    "机器学习",
    "深度学习",
    "ChatGPT提示词",
    "可视化设计",
    "考研数学",
    "英语学习",
    "经济学原理",
    "心理学效应",
    "法律常识",
    "中国历史",
    "世界史",
    "职场沟通",
    "简历优化",
    "论文写作",
    "科研工具",
    "摄影构图",
    "产品经理方法论",
    "Excel自动化",
    "AIGC创作",
]

ANGLES = [
    "案例拆解",
    "高效方法",
    "真实经验",
    "学习路线",
    "误区纠正",
    "热点观察",
    "工具实践",
    "底层原理",
]

UP_NAMES = [
    "知识补给站",
    "数据可视化研究所",
    "硬核学习社",
    "小白也能懂",
    "半小时课堂",
    "阿远讲数据",
    "青柠公开课",
    "林同学的笔记",
    "科技与人文",
    "职场方法库",
    "历史放映室",
    "财经观察员",
    "AI学习档案",
    "论文急救室",
    "心理学小课堂",
]

PARTITIONS = [
    "科学科普",
    "社科·法律·心理",
    "人文历史",
    "财经商业",
    "校园学习",
    "职业职场",
    "设计·创意",
    "野生技能协会",
]

TAG_POOL = {
    "Python数据分析": ["Python", "数据分析", "编程", "实战", "学习"],
    "机器学习": ["机器学习", "算法", "人工智能", "模型", "数学"],
    "深度学习": ["深度学习", "神经网络", "AI", "论文", "技术"],
    "ChatGPT提示词": ["ChatGPT", "提示词", "AIGC", "效率", "AI工具"],
    "可视化设计": ["数据可视化", "设计", "图表", "大屏", "交互"],
    "考研数学": ["考研", "数学", "学习方法", "刷题", "校园学习"],
    "英语学习": ["英语", "学习方法", "口语", "单词", "校园学习"],
    "经济学原理": ["经济学", "财经", "商业", "社会", "科普"],
    "心理学效应": ["心理学", "社科", "情绪", "认知", "实验"],
    "法律常识": ["法律", "案例", "社会", "常识", "科普"],
    "中国历史": ["历史", "中国史", "人文", "文化", "故事"],
    "世界史": ["历史", "世界史", "人文", "文明", "战争"],
    "职场沟通": ["职场", "沟通", "效率", "表达", "成长"],
    "简历优化": ["求职", "简历", "面试", "职业", "职场"],
    "论文写作": ["论文", "科研", "写作", "文献", "学习"],
    "科研工具": ["科研", "效率工具", "文献", "论文", "软件"],
    "摄影构图": ["摄影", "设计", "构图", "审美", "技能"],
    "产品经理方法论": ["产品经理", "商业", "需求分析", "职场", "方法论"],
    "Excel自动化": ["Excel", "办公", "自动化", "函数", "效率"],
    "AIGC创作": ["AIGC", "AI绘画", "创作", "工具", "设计"],
}


def format_duration(seconds: int) -> str:
    """将秒数转成 B站常见的 mm:ss 或 hh:mm:ss 格式。"""

    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def make_bvid(index: int) -> str:
    """生成外观接近 BV 号的唯一编号。"""

    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    rng = random.Random(2026 + index)
    suffix = "".join(rng.choice(alphabet) for _ in range(10))
    return f"BV{suffix}"


def generate_sample_data(count: int = 260, seed: int = 2026) -> pd.DataFrame:
    """生成模拟原始数据。"""

    random.seed(seed)
    np.random.seed(seed)

    now = datetime.now().replace(microsecond=0)
    rows: list[dict[str, object]] = []

    for i in range(count):
        topic = random.choice(TOPICS)
        partition = random.choice(PARTITIONS)
        up_name = random.choice(UP_NAMES)
        up_id = 100000 + UP_NAMES.index(up_name) * 1000 + random.randint(1, 999)

        # 按四类传播特征生成不同量级，后续聚类会更有层次。
        cluster_seed = np.random.choice(
            ["高播放高互动", "高播放低互动", "低播放高收藏", "普通传播"],
            p=[0.18, 0.20, 0.20, 0.42],
        )

        if cluster_seed == "高播放高互动":
            views = int(np.random.lognormal(mean=13.1, sigma=0.45))
            like_rate = np.random.uniform(0.055, 0.12)
            favorite_rate = np.random.uniform(0.025, 0.07)
            coin_rate = np.random.uniform(0.018, 0.055)
            comment_rate = np.random.uniform(0.006, 0.018)
            share_rate = np.random.uniform(0.003, 0.012)
        elif cluster_seed == "高播放低互动":
            views = int(np.random.lognormal(mean=12.8, sigma=0.5))
            like_rate = np.random.uniform(0.012, 0.038)
            favorite_rate = np.random.uniform(0.004, 0.018)
            coin_rate = np.random.uniform(0.002, 0.011)
            comment_rate = np.random.uniform(0.0015, 0.006)
            share_rate = np.random.uniform(0.0008, 0.004)
        elif cluster_seed == "低播放高收藏":
            views = int(np.random.lognormal(mean=10.0, sigma=0.55))
            like_rate = np.random.uniform(0.035, 0.085)
            favorite_rate = np.random.uniform(0.06, 0.16)
            coin_rate = np.random.uniform(0.018, 0.055)
            comment_rate = np.random.uniform(0.004, 0.014)
            share_rate = np.random.uniform(0.002, 0.009)
        else:
            views = int(np.random.lognormal(mean=10.5, sigma=0.7))
            like_rate = np.random.uniform(0.018, 0.06)
            favorite_rate = np.random.uniform(0.006, 0.04)
            coin_rate = np.random.uniform(0.003, 0.025)
            comment_rate = np.random.uniform(0.001, 0.01)
            share_rate = np.random.uniform(0.0005, 0.006)

        views = max(views, 1200)
        likes = int(views * like_rate)
        favorites = int(views * favorite_rate)
        coins = int(views * coin_rate)
        comments = int(views * comment_rate)
        shares = int(views * share_rate)
        danmaku = int(views * np.random.uniform(0.001, 0.018))

        duration_seconds = int(np.random.choice(
            [
                np.random.randint(90, 240),
                np.random.randint(240, 900),
                np.random.randint(900, 1800),
                np.random.randint(1800, 4200),
            ],
            p=[0.16, 0.42, 0.28, 0.14],
        ))

        publish_time = now - timedelta(
            days=int(np.random.randint(0, 365)),
            hours=int(np.random.randint(0, 24)),
            minutes=int(np.random.randint(0, 60)),
        )

        title = random.choice(TITLE_TEMPLATES).format(
            topic=topic,
            angle=random.choice(ANGLES),
            n=random.randint(3, 9),
            minutes=max(3, duration_seconds // 60),
        )
        bvid = make_bvid(i)
        tags = TAG_POOL.get(topic, [topic, "知识", "学习"])
        tags = "、".join(random.sample(tags, k=min(4, len(tags))))

        rows.append(
            {
                "视频标题": title,
                "BV号": bvid,
                "视频链接": f"https://www.bilibili.com/video/{bvid}",
                "UP主名称": up_name,
                "UP主ID": up_id,
                "发布时间": publish_time.strftime("%Y-%m-%d %H:%M:%S"),
                "视频时长": format_duration(duration_seconds),
                "播放量": views,
                "弹幕数": danmaku,
                "评论数": comments,
                "收藏数": favorites,
                "投币数": coins,
                "分享数": shares,
                "点赞数": likes,
                "标签": tags,
                "分区": partition,
                "爬取时间": now.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    return pd.DataFrame(rows, columns=RAW_COLUMNS)


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 B站知识区热门视频模拟数据")
    parser.add_argument("--count", type=int, default=260, help="生成视频数量，默认 260")
    parser.add_argument("--seed", type=int, default=2026, help="随机种子，默认 2026")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw/bilibili_knowledge_raw.csv"),
        help="输出 CSV 路径",
    )
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df = generate_sample_data(count=args.count, seed=args.seed)
    df.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"已生成模拟原始数据：{args.output}，共 {len(df)} 条。")


if __name__ == "__main__":
    main()
