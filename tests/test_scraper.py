from cloudemusic.scraper import (
    build_comment_api_payload,
    build_raw_comment_from_api,
    detect_manual_intervention_reason,
    extract_hot_comment_payload,
    extract_latest_comment_payload,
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


def test_build_raw_comment_from_api_reads_nickname_profile_and_likes():
    raw_comment = build_raw_comment_from_api(
        {
            "user": {
                "userId": 42,
                "nickname": "测试用户",
            },
            "timeStr": "2026年4月2日",
            "likedCount": 128,
            "content": "很好听",
        }
    )

    assert raw_comment == {
        "user_nickname": "测试用户",
        "user_profile_url": "/user/home?id=42",
        "time_text": "2026年4月2日",
        "liked_count": 128,
        "content": "很好听",
    }


def test_extract_latest_comment_payload_ignores_hot_comments():
    payload = {
        "topComments": [{"commentId": 1, "content": "置顶热门"}],
        "hotComments": [{"commentId": 2, "content": "热门评论"}],
        "comments": [{"commentId": 3, "content": "最新评论"}],
        "cursor": "cursor-2",
    }

    latest_comments, next_cursor = extract_latest_comment_payload(payload)

    assert latest_comments == [{"commentId": 3, "content": "最新评论"}]
    assert next_cursor == "cursor-2"


def test_extract_hot_comment_payload_combines_top_and_hot_comments():
    payload = {
        "topComments": [{"commentId": 1, "content": "置顶热门"}],
        "hotComments": [{"commentId": 2, "content": "热门评论"}],
        "comments": [{"commentId": 3, "content": "最新评论"}],
    }

    hot_comments = extract_hot_comment_payload(payload)

    assert hot_comments == [
        {"commentId": 1, "content": "置顶热门"},
        {"commentId": 2, "content": "热门评论"},
    ]


def test_build_comment_api_payload_uses_cursor_based_paging():
    payload = build_comment_api_payload(
        thread_id="R_SO_4_186016",
        page_number=2,
        cursor="cursor-2",
    )

    assert payload == {
        "rid": "R_SO_4_186016",
        "threadId": "R_SO_4_186016",
        "pageNo": 2,
        "pageSize": 20,
        "cursor": "cursor-2",
        "offset": 0,
        "orderType": 1,
    }
