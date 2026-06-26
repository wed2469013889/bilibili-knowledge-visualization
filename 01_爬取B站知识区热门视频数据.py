"""
爬取 B站知识区热门/排行视频数据。

说明：
- 默认调用 B站公开 Web API，字段整理后保存为 data/raw/bilibili_knowledge_raw.csv；
- B站接口可能因网络、风控或接口调整不可访问。如果失败，请运行 generate_sample_data.py；
- 本脚本只读取公开数据，不登录、不绕过权限、不采集用户隐私。
"""

from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import requests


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

# B站知识区及常见子分区 tid。接口调整时，可只保留 36。
KNOWLEDGE_RIDS = {
    36: "知识",
    201: "科学科普",
    124: "社科·法律·心理",
    228: "人文历史",
    207: "财经商业",
    208: "校园学习",
    209: "职业职场",
    229: "设计·创意",
    122: "野生技能协会",
}


def seconds_to_duration(seconds: int | str | None) -> str:
    """将秒数转为 mm:ss 或 hh:mm:ss。"""

    try:
        seconds_int = int(seconds or 0)
    except (TypeError, ValueError):
        return ""

    hours, remainder = divmod(seconds_int, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def unix_to_datetime(value: int | str | None) -> str:
    """将 B站返回的 Unix 时间戳转为本地时间字符串。"""

    try:
        return datetime.fromtimestamp(int(value or 0)).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError):
        return ""


def make_session() -> requests.Session:
    """创建带常见请求头的会话，降低接口拒绝概率。"""

    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0 Safari/537.36"
            ),
            "Referer": "https://www.bilibili.com/",
            "Accept": "application/json, text/plain, */*",
        }
    )
    return session


def request_json(session: requests.Session, url: str, params: dict[str, Any]) -> dict[str, Any]:
    """请求 JSON 数据，并检查 B站业务状态码。"""

    response = session.get(url, params=params, timeout=15)
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != 0:
        raise RuntimeError(f"B站接口返回异常：code={payload.get('code')} message={payload.get('message')}")
    return payload


def fetch_tags(session: requests.Session, bvid: str, sleep_seconds: float = 0.2) -> str:
    """补充视频标签；如果标签接口失败，则返回空字符串。"""

    try:
        payload = request_json(
            session,
            "https://api.bilibili.com/x/tag/archive/tags",
            {"bvid": bvid},
        )
        time.sleep(sleep_seconds)
        tags = [item.get("tag_name", "") for item in payload.get("data", [])]
        return "、".join([tag for tag in tags if tag])
    except Exception:
        return ""


def parse_archive(item: dict[str, Any], fallback_partition: str, crawl_time: str, tags: str) -> dict[str, Any]:
    """将 B站接口单条视频记录转换成课程要求字段。"""

    stat = item.get("stat") or {}
    owner = item.get("owner") or {}
    bvid = item.get("bvid") or ""
    partition = item.get("tname") or fallback_partition

    return {
        "视频标题": item.get("title", ""),
        "BV号": bvid,
        "视频链接": f"https://www.bilibili.com/video/{bvid}" if bvid else "",
        "UP主名称": owner.get("name", ""),
        "UP主ID": owner.get("mid", ""),
        "发布时间": unix_to_datetime(item.get("pubdate")),
        "视频时长": seconds_to_duration(item.get("duration")),
        "播放量": stat.get("view", 0),
        "弹幕数": stat.get("danmaku", 0),
        "评论数": stat.get("reply", 0),
        "收藏数": stat.get("favorite", 0),
        "投币数": stat.get("coin", 0),
        "分享数": stat.get("share", 0),
        "点赞数": stat.get("like", 0),
        "标签": tags,
        "分区": partition,
        "爬取时间": crawl_time,
    }


def fetch_knowledge_rank(max_items: int = 220, sleep_seconds: float = 0.3) -> pd.DataFrame:
    """按知识区及子分区排行接口采集热门视频。"""

    session = make_session()
    rows: list[dict[str, Any]] = []
    seen_bvids: set[str] = set()
    crawl_time = datetime.now().replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")

    for rid, partition in KNOWLEDGE_RIDS.items():
        if len(rows) >= max_items:
            break

        payload = request_json(
            session,
            "https://api.bilibili.com/x/web-interface/ranking/v2",
            {"rid": rid, "type": "all"},
        )
        archives = payload.get("data", {}).get("list", []) or []

        for item in archives:
            if len(rows) >= max_items:
                break
            bvid = item.get("bvid")
            if not bvid or bvid in seen_bvids:
                continue
            seen_bvids.add(bvid)

            tags = fetch_tags(session, bvid, sleep_seconds=max(0.05, sleep_seconds / 2))
            rows.append(parse_archive(item, partition, crawl_time, tags))
            time.sleep(sleep_seconds)

    if not rows:
        raise RuntimeError("未采集到数据，可能是接口不可访问或返回结构已变化。")

    return pd.DataFrame(rows, columns=RAW_COLUMNS)


def main() -> None:
    parser = argparse.ArgumentParser(description="爬取 B站知识区热门视频数据")
    parser.add_argument("--max-items", type=int, default=220, help="最多采集视频数，默认 220")
    parser.add_argument("--sleep", type=float, default=0.3, help="请求间隔秒数，默认 0.3")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw/bilibili_knowledge_raw.csv"),
        help="输出 CSV 路径",
    )
    args = parser.parse_args()

    try:
        df = fetch_knowledge_rank(max_items=args.max_items, sleep_seconds=args.sleep)
    except Exception as exc:
        print(f"爬取失败：{exc}")
        print("可运行：python generate_sample_data.py 生成模拟数据，保证项目继续展示。")
        raise

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"已保存原始数据：{args.output}，共 {len(df)} 条。")


if __name__ == "__main__":
    main()
