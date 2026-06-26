"""
一键运行项目流程：
1. 优先尝试爬取 B站知识区热门视频；
2. 如果爬虫失败，自动生成模拟数据；
3. 执行清洗、互动率计算、KMeans 聚类和 PCA 降维。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RAW_PATH = ROOT / "data" / "raw" / "bilibili_knowledge_raw.csv"
CLEAN_PATH = ROOT / "data" / "processed" / "bilibili_knowledge_clean.csv"


def run(command: list[str]) -> bool:
    """运行子命令，失败时返回 False。"""

    print("运行：", " ".join(command))
    completed = subprocess.run(command, cwd=ROOT)
    return completed.returncode == 0


def main() -> None:
    python = sys.executable
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)

    crawler_ok = run([python, "01_爬取B站知识区热门视频数据.py", "--max-items", "220"])
    if not crawler_ok:
        print("爬虫不可用，改用模拟数据继续完成项目展示。")
        run([python, "generate_sample_data.py", "--count", "260"])

    if not RAW_PATH.exists():
        raise FileNotFoundError(f"原始数据仍未生成：{RAW_PATH}")

    clean_ok = run([python, "02_清洗并聚类B站数据.py"])
    if not clean_ok:
        raise RuntimeError("清洗与聚类流程运行失败，请检查依赖安装。")

    print(f"流程完成：\n- 原始数据：{RAW_PATH}\n- 清洗数据：{CLEAN_PATH}")
    print("启动可视化应用：streamlit run app.py")


if __name__ == "__main__":
    main()
