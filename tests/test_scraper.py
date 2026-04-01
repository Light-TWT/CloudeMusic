from cloudemusic.scraper import (
    detect_manual_intervention_reason,
    should_stop_latest_collection,
)


def test_detect_manual_intervention_reason_for_captcha():
    reason = detect_manual_intervention_reason(
        page_text="请完成安全验证后继续访问",
        has_comment_items=False,
    )

    assert reason == "检测到安全验证，请手动处理后继续。"


def test_detect_manual_intervention_reason_for_missing_comments():
    reason = detect_manual_intervention_reason(
        page_text="页面加载完成",
        has_comment_items=False,
    )

    assert reason == "评论区当前不可读，请检查是否登录失效或页面结构变更。"


def test_should_stop_latest_collection_when_requested_pages_exhausted():
    assert should_stop_latest_collection(current_page=2, requested_pages=2, has_items=True) is True


def test_should_stop_latest_collection_when_page_has_no_items():
    assert should_stop_latest_collection(current_page=1, requested_pages=5, has_items=False) is True
