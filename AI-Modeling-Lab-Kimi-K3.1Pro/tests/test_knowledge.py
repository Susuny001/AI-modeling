from modeling_lab.knowledge import load_cards, rank_methods, REQUIRED_SECTIONS


def test_method_cards_complete(knowledge_dir):
    cards = load_cards(knowledge_dir)
    assert len(cards) >= 20
    assert all(card.complete for card in cards)
    assert set(REQUIRED_SECTIONS) == set(REQUIRED_SECTIONS)


def test_method_ranking(knowledge_dir):
    cards = load_cards(knowledge_dir)
    ranked = rank_methods("带整数约束的路径优化", cards)
    assert ranked
    assert any("规划" in card.title for card, _, _ in ranked)
