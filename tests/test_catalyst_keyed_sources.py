"""Catalyst Desk keyed sources (Reddit API, X API) against simulated responses, offline."""

from datetime import UTC, datetime, timedelta

import pytest
import requests

from trade_researcher.dataflows.date_window import get_current_date
from trade_researcher.dataflows.sources import social

TODAY = get_current_date()
NOW = datetime.now(UTC)


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    for name in ("_reddit_token", "_reddit_refused", "_hot_cache", "_hot_rss_gap"):
        monkeypatch.setattr(social, name, None)
    for var in ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "X_BEARER_TOKEN"):
        monkeypatch.delenv(var, raising=False)


def _http_error(status: int) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(f"{status} error for url", response=response)


class _TokenResponse:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise _http_error(self.status_code)

    def json(self):
        return self.body


def _reddit_keys(monkeypatch, token_response):
    monkeypatch.setenv("REDDIT_CLIENT_ID", "id")
    monkeypatch.setenv("REDDIT_CLIENT_SECRET", "secret")
    posts = []
    monkeypatch.setattr(social.requests, "post", lambda *a, **k: posts.append(k) or token_response)
    return posts


def _post(id_, title, hours_ago, comments=0, score=10, sub="stocks", text=""):
    return {"kind": "t3", "data": {"id": id_, "title": title, "selftext": text, "subreddit": sub, "score": score,
                                   "num_comments": comments, "upvote_ratio": 0.9, "author": f"u{id_}",
                                   "created_utc": (NOW - timedelta(hours=hours_ago)).timestamp()}}


def test_reddit_api_reads_matching_posts_and_their_top_comments(monkeypatch):
    _reddit_keys(monkeypatch, _TokenResponse({"access_token": "tok", "expires_in": 3600}))
    calls = []

    def fake_get(url, *, params=None, headers=None, timeout=None):
        calls.append((url, params, headers))
        if url.endswith("/search"):
            return {"data": {"children": [
                _post("a", "PLTR earnings run-up", 2, comments=40),
                _post("b", "Palantir wins a contract", 5, comments=5),
                _post("c", "Unrelated post about pallets", 6),         # search matched loosely
                _post("d", "PLTR from last month", 24 * 20),           # outside the week
            ]}}
        return [{}, {"data": {"children": [{"kind": "t1", "data": {"body": "Calls printing", "score": 50}},
                                          {"kind": "more", "data": {}}]}}]

    monkeypatch.setattr(social, "_get_json", fake_get)
    feed = social.fetch_reddit("PLTR", TODAY, ("stocks",), name="Palantir Technologies")

    assert feed.platform == "Reddit (API)" and feed.available
    assert feed.metrics["posts"] == 2
    assert feed.metrics["total_comments"] == 45
    assert any("Calls printing" in line for line in feed.posts)
    search = calls[0]
    assert search[1]["q"] == 'PLTR OR "Palantir"'
    assert search[2]["Authorization"] == "bearer tok"


def test_rejected_reddit_keys_fall_back_once_and_say_why(monkeypatch):
    token_posts = _reddit_keys(monkeypatch, _TokenResponse({}, status=401))
    monkeypatch.setattr(social, "_hot_via_rss", lambda retry=True: [{"title": "AMD to the moon", "selftext": ""}])

    first = social.fetch_reddit("AMD", TODAY)
    second = social.fetch_reddit("NVDA", TODAY)

    assert first.platform == "Reddit (hot posts)" and first.available
    assert "credentials rejected (401)" in first.note
    assert first.metrics["hot_posts_mentioning"] == 1
    assert "credentials rejected (401)" in second.note
    assert len(token_posts) == 1   # the refusal is remembered, not retried per ticker
    assert "secret" not in first.note


def test_reddit_token_error_in_a_200_body_is_a_refusal(monkeypatch):
    _reddit_keys(monkeypatch, _TokenResponse({"error": "invalid_grant"}))
    monkeypatch.setattr(social, "_hot_via_rss", lambda retry=True: [])
    feed = social.fetch_reddit("AMD", TODAY)
    assert "Reddit API failed" in feed.note and "invalid_grant" in feed.note


def test_reddit_search_does_not_report_silence_for_a_date_it_cannot_reach(monkeypatch):
    _reddit_keys(monkeypatch, _TokenResponse({"access_token": "tok"}))
    monkeypatch.setattr(social, "_get_json", lambda *a, **k: pytest.fail("no request for an unreachable date"))
    old = (NOW - timedelta(days=30)).strftime("%Y-%m-%d")
    feed = social._reddit_via_api("PLTR", old, ("stocks",))
    assert not feed.available and "7 days" in feed.note


def _tweet(text, hours_ago, author="1", likes=0, retweets=0):
    return {"text": text, "author_id": author,
            "created_at": (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "public_metrics": {"like_count": likes, "retweet_count": retweets, "reply_count": 0}}


def test_x_reads_cashtag_posts_and_computes_engagement(monkeypatch):
    monkeypatch.setenv("X_BEARER_TOKEN", "xtok")
    seen = {}

    def fake_get(url, *, params=None, headers=None, timeout=None):
        seen.update(url=url, params=params, headers=headers)
        return {"data": [_tweet("$NVDA breakout", 1, "1", likes=10, retweets=5),
                         _tweet("$NVDA earnings soon", 3, "2", likes=1),
                         {"text": "no timestamp"}]}

    monkeypatch.setattr(social, "_get_json", fake_get)
    feed = social.fetch_x("NVDA", TODAY)

    assert feed.available and feed.metrics["posts"] == 2
    assert feed.metrics["engagement_total"] == 21   # 10 + 2x5, then 1
    assert feed.metrics["unique_authors"] == 2
    assert seen["params"]["query"] == "$NVDA -is:retweet lang:en"
    assert "end_time" not in seen["params"]          # today: no end bound
    assert seen["headers"]["Authorization"] == "Bearer xtok"


@pytest.mark.parametrize("status, meaning", [(401, "credentials rejected"), (403, "lacks this endpoint"),
                                             (429, "rate-limited")])
def test_x_failures_say_what_they_mean_without_the_token(monkeypatch, status, meaning):
    monkeypatch.setenv("X_BEARER_TOKEN", "xtok-secret")

    def fail(*a, **k):
        raise _http_error(status)

    monkeypatch.setattr(social, "_get_json", fail)
    feed = social.fetch_x("NVDA", TODAY)
    assert not feed.available and meaning in feed.note
    assert "xtok-secret" not in feed.note


def test_x_skips_a_date_beyond_recent_search(monkeypatch):
    monkeypatch.setenv("X_BEARER_TOKEN", "xtok")
    monkeypatch.setattr(social, "_get_json", lambda *a, **k: pytest.fail("no request for an unreachable date"))
    feed = social.fetch_x("NVDA", (NOW - timedelta(days=10)).strftime("%Y-%m-%d"))
    assert not feed.available and "7 days" in feed.note


def test_x_bounds_a_recent_past_date(monkeypatch):
    monkeypatch.setenv("X_BEARER_TOKEN", "xtok")
    seen = {}
    monkeypatch.setattr(social, "_get_json", lambda url, **k: seen.update(k) or {"data": []})
    day = (NOW - timedelta(days=3)).strftime("%Y-%m-%d")
    social.fetch_x("NVDA", day)
    end = datetime.strptime(day, "%Y-%m-%d") + timedelta(days=1)
    assert seen["params"]["end_time"] == end.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_without_keys_both_sources_say_how_to_turn_them_on():
    assert "X_BEARER_TOKEN" in social.fetch_x("NVDA", TODAY).note
    assert not social.reddit_api_configured()


def _rss_response(status: int, *, retry_after: str | None = None, body: bytes = b""):
    response = requests.Response()
    response.status_code = status
    if retry_after is not None:
        response.headers["Retry-After"] = retry_after
    response._content = body
    return response


def test_hot_rss_404_does_not_retry_and_points_at_free_api_keys(monkeypatch):
    calls = []
    slept = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return _rss_response(404, body=b'<?xml version="1.0"?><feed><title>Not Found</title></feed>')

    monkeypatch.setattr(social.requests, "get", fake_get)
    monkeypatch.setattr(social.time, "sleep", lambda s: slept.append(s))

    assert social.reddit_hot_posts() is None
    feed = social.fetch_reddit("NVDA", TODAY)

    assert len(calls) == 1
    assert slept == []
    assert not feed.available
    assert "retired" in feed.note.lower()
    assert "REDDIT_CLIENT_ID" in feed.note and "REDDIT_CLIENT_SECRET" in feed.note


def test_hot_rss_429_still_retries_once(monkeypatch):
    calls = []
    slept = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return _rss_response(429, retry_after="2")

    monkeypatch.setattr(social.requests, "get", fake_get)
    monkeypatch.setattr(social.time, "sleep", lambda s: slept.append(s))

    assert social._hot_via_rss() is None
    assert len(calls) == 2
    assert slept == [2.0]


def test_transient_hot_rss_failure_is_not_cached(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        raise requests.ConnectionError("boom")

    monkeypatch.setattr(social.requests, "get", fake_get)
    assert social.reddit_hot_posts() is None
    assert social.reddit_hot_posts() is None
    assert len(calls) == 2
    assert "unreachable" in social.reddit_keyless_unavailable_note().lower()


def test_retired_hot_rss_none_is_cached(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return _rss_response(404)

    monkeypatch.setattr(social.requests, "get", fake_get)
    assert social.reddit_hot_posts() is None
    assert social.reddit_hot_posts() is None
    assert len(calls) == 1
    assert "retired" in social.reddit_keyless_unavailable_note().lower()
