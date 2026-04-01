"""项目常量定义。"""

APP_NAME = "网易云评论采集工具"

COMMENT_COLUMNS = [
    "歌曲ID",
    "歌曲链接",
    "歌曲名",
    "歌手",
    "评论类型",
    "页码",
    "页内序号",
    "用户昵称",
    "用户主页链接",
    "评论时间文本",
    "点赞数",
    "评论内容",
    "采集时间",
]

HOT_COMMENT_TYPE = "热门"
LATEST_COMMENT_TYPE = "最新"

DEFAULT_RANDOM_DELAY_RANGE = (3, 6)

SONG_TITLE_SELECTOR_CANDIDATES = [
    ".tit em",
    ".tit",
    ".f-ff2",
]

ARTIST_SELECTOR_CANDIDATES = [
    "p.des.s-fc4 span a",
    "p.des.s-fc4 a",
]

COMMENT_IFRAME_SELECTOR_CANDIDATES = [
    "iframe#g_iframe",
    "iframe#contentFrame",
]

HOT_SECTION_SELECTOR_CANDIDATES = [
    ".m-cmmt.hot",
    ".m-cmmt .cmmts.j-flag",
    "#hot-comments",
]

LATEST_SECTION_SELECTOR_CANDIDATES = [
    ".m-cmmt:not(.hot)",
    "#comments",
]

COMMENT_ITEM_SELECTOR_CANDIDATES = [
    ".itm",
    ".cmmts .itm",
]

NEXT_PAGE_SELECTOR_CANDIDATES = [
    ".u-page .znxt",
    ".m-page .znxt",
]
