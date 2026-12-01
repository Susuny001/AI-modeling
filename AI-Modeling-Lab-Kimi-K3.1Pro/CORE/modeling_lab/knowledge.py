from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

REQUIRED_SECTIONS = [
    "解决什么问题", "适用场景", "数学原理", "公式及推导", "基本假设",
    "数据要求", "求解方法", "Python 示例", "验证方式", "常见错误",
    "不适用条件", "真实应用案例",
]


@dataclass
class MethodCard:
    slug: str
    title: str
    text: str

    @property
    def complete(self) -> bool:
        return all(f"## {name}" in self.text for name in REQUIRED_SECTIONS)


def load_cards(knowledge_dir: str | Path) -> list[MethodCard]:
    cards = []
    for path in sorted(Path(knowledge_dir).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip()
        cards.append(MethodCard(path.stem, title, text))
    return cards


def load_project_cards(root: str | Path) -> list[MethodCard]:
    """加载基础卡与已验证且仍启用的升级卡；篡改或丢失升级卡时拒绝静默忽略。"""
    project = Path(root).resolve()
    cards = load_cards(project / "KNOWLEDGE" / "METHOD_CARDS")
    registry = project / "CONTINUOUS_LEARNING_ENGINE" / "learning_state.json"
    if not registry.exists():
        return cards
    from .utils import read_json, sha256_file
    for entry in read_json(registry).get("active_knowledge", []):
        if not entry.get("active"):
            continue
        path = project / entry["path"]
        if not path.is_file() or sha256_file(path) != entry["sha256"]:
            raise ValueError(f"已验证知识卡缺失或哈希改变：{entry['path']}")
        text = path.read_text(encoding="utf-8")
        cards.append(MethodCard(path.stem, text.splitlines()[0].lstrip("# ").strip(), text))
    return cards


def rank_methods(query: str, cards: list[MethodCard], top_k: int = 5) -> list[tuple[MethodCard, int, list[str]]]:
    """可解释的关键词初筛，只负责缩小候选，不替代数学判断。"""
    raw_tokens = re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}", query)
    tokens = [t.lower() for t in raw_tokens]
    # 中文没有空格，补充 2～4 字片段，避免整句被当成一个检索词。
    for segment in re.findall(r"[\u4e00-\u9fff]{2,}", query):
        for size in (2, 3, 4):
            tokens.extend(segment[i:i + size] for i in range(len(segment) - size + 1))
    aliases = {
        "预测": ["时间序列", "回归", "机器学习"], "最优": ["优化", "线性规划"],
        "分类": ["机器学习", "回归"], "评价": ["综合评价"], "仿真": ["蒙特卡洛"],
        "变化": ["微分方程", "动力学"], "灵敏": ["敏感性"], "检验": ["模型检验"],
    }
    expanded = set(tokens)
    for token in tokens:
        expanded.update(aliases.get(token, []))
    ranked = []
    for card in cards:
        lower = card.text.lower()
        hits = sorted(t for t in expanded if t.lower() in lower)
        score = sum(3 if t in card.title.lower() else 1 for t in hits)
        if score:
            ranked.append((card, score, hits))
    ranked.sort(key=lambda item: (-item[1], item[0].slug))
    return ranked[:top_k]


def validate_card_directory(path: str | Path) -> list[str]:
    errors = []
    cards = load_cards(path)
    if not cards:
        errors.append("知识库为空")
    for card in cards:
        if not card.complete:
            missing = [s for s in REQUIRED_SECTIONS if f"## {s}" not in card.text]
            errors.append(f"{card.slug} 缺少：{', '.join(missing)}")
    return errors
