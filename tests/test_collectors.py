"""Adversarial tests: source parsers, collectors, offline mode, run_collection."""
import json
import os
import tempfile
import unittest

from util import FIXTURES, desk


def hn_payload(**overrides):
    hit = {"objectID": "h1", "title": "A story about privacy rules",
           "url": "https://example.com/story", "created_at_i": 1700000000,
           "points": 10, "num_comments": 2}
    hit.update(overrides)
    return {"hits": [hit]}


def reddit_payload(**overrides):
    entry = {"id": "r1", "title": "A reddit post about privacy rules",
             "permalink": "/r/news/comments/r1/privacy/",
             "created_utc": 1700000000, "score": 55, "num_comments": 12}
    entry.update(overrides)
    return {"data": {"children": [{"kind": "t3", "data": entry}]}}


def se_payload(**overrides):
    question = {"question_id": 1, "title": "How do privacy rules work?",
                "link": "https://example.stackexchange.com/q/1", "score": 4,
                "answer_count": 1, "creation_date": 1700000000}
    question.update(overrides)
    return {"items": [question]}


GNEWS_XML = (
    "<?xml version='1.0' encoding='UTF-8'?><rss version='2.0'><channel>"
    "<item><title>Privacy rules announced</title>"
    "<link>https://news.example.com/privacy</link>"
    "<pubDate>Tue, 01 Dec 2026 08:00:00 GMT</pubDate>"
    "<source url='https://news.example.com'>The Gazette</source></item>"
    "</channel></rss>"
)


class ParserTests(unittest.TestCase):
    def test_parse_hn_happy_path(self):
        items = desk.parse_hn(hn_payload())
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["source"], "hackernews")
        self.assertEqual(item["score"], 10)
        self.assertEqual(item["url"], "https://example.com/story")

    def test_parse_hn_falls_back_to_hn_link_for_http_urls(self):
        items = desk.parse_hn(hn_payload(url="http://insecure.example.com/x"))
        self.assertEqual(items[0]["url"],
                         "https://news.ycombinator.com/item?id=h1")

    def test_parse_hn_skips_entries_without_title(self):
        payload = {"hits": [{"objectID": "x"}, {"title": "ok", "objectID": "y"},
                            "not-a-dict"]}
        items = desk.parse_hn(payload)
        self.assertEqual(len(items), 1)

    def test_parse_hn_rejects_wrong_shape(self):
        with self.assertRaises(desk.DeskError):
            desk.parse_hn({"unexpected": True})
        with self.assertRaises(desk.DeskError):
            desk.parse_hn([1, 2, 3])

    def test_parse_reddit_happy_path(self):
        items = desk.parse_reddit(reddit_payload())
        self.assertEqual(items[0]["url"],
                         "https://www.reddit.com/r/news/comments/r1/privacy/")

    def test_parse_reddit_drops_suspicious_permalink(self):
        items = desk.parse_reddit(
            reddit_payload(permalink="https://evil.example.com/x"))
        self.assertIsNone(items[0]["url"])

    def test_parse_reddit_rejects_wrong_shape(self):
        with self.assertRaises(desk.DeskError):
            desk.parse_reddit({"data": {"children": "nope"}})

    def test_parse_gnews_extracts_publisher_and_date(self):
        items = desk.parse_gnews(GNEWS_XML)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["publisher"], "The Gazette")
        self.assertEqual(items[0]["created_utc"], 1796112000)

    def test_parse_gnews_strips_publisher_suffix_without_source_element(self):
        xml = GNEWS_XML.replace(
            "<source url='https://news.example.com'>The Gazette</source>", "")
        xml = xml.replace("Privacy rules announced",
                          "Privacy rules announced - The Gazette")
        items = desk.parse_gnews(xml)
        self.assertEqual(items[0]["title"], "Privacy rules announced")
        self.assertEqual(items[0]["publisher"], "The Gazette")

    def test_parse_gnews_strips_dangling_trailing_dash(self):
        xml = GNEWS_XML.replace(
            "Privacy rules announced", "Privacy rules announced -")
        items = desk.parse_gnews(xml)
        self.assertEqual(items[0]["title"], "Privacy rules announced")

    def test_parse_gnews_rejects_doctype(self):
        bomb = ("<?xml version='1.0'?><!DOCTYPE rss [<!ENTITY x 'y'>]>"
                + GNEWS_XML.split("?>", 1)[1])
        with self.assertRaises(desk.DeskError):
            desk.parse_gnews(bomb)

    def test_parse_gnews_rejects_utf16_dtd_bypass(self):
        bomb = ("<?xml version='1.0' encoding='UTF-16'?>"
                "<!DOCTYPE rss [<!ENTITY lol 'INJECTED'>]>"
                "<rss><channel><item><title>&lol;</title></item>"
                "</channel></rss>").encode("utf-16")
        with self.assertRaises(desk.DeskError):
            desk.parse_gnews(bomb)

    def test_parse_gnews_rejects_nul_bytes(self):
        with self.assertRaises(desk.DeskError):
            desk.parse_gnews(GNEWS_XML.encode() + b"\x00")

    def test_parse_gnews_rejects_entity_declarations(self):
        bomb = GNEWS_XML.replace(
            "<rss version='2.0'>", "<rss version='2.0'>&evil;")
        # no DOCTYPE: parser fails on the undefined entity -> DeskError
        with self.assertRaises(desk.DeskError):
            desk.parse_gnews(bomb)

    def test_parse_gnews_rejects_invalid_xml(self):
        with self.assertRaises(desk.DeskError):
            desk.parse_gnews("this is not xml at all")

    def test_parse_se_happy_path(self):
        items = desk.parse_stackexchange(se_payload())
        self.assertEqual(items[0]["source"], "stackexchange")
        self.assertEqual(items[0]["comments"], 1)

    def test_parse_se_rejects_wrong_shape(self):
        with self.assertRaises(desk.DeskError):
            desk.parse_stackexchange({"nope": True})


class MakeItemTests(unittest.TestCase):
    def test_drops_javascript_urls(self):
        item = desk.make_item("hn", "1", "title", "javascript:alert(1)")
        self.assertIsNone(item["url"])

    def test_drops_control_characters_from_titles(self):
        item = desk.make_item("hn", "1", "ti\x00tle")
        self.assertEqual(item["title"], "ti tle")

    def test_rejects_empty_titles(self):
        self.assertIsNone(desk.make_item("hn", "1", "   "))

    def test_rejects_oversized_scores(self):
        item = desk.make_item("hn", "1", "t", score=99_999_999, comments=-5)
        self.assertIsNone(item["score"])
        self.assertIsNone(item["comments"])

    def test_created_utc_is_range_checked(self):
        far_future = desk.make_item("hn", "1", "t", created_utc=10**12)
        self.assertIsNone(far_future["created_utc"])
        negative = desk.make_item("hn", "2", "t", created_utc=-5)
        self.assertIsNone(negative["created_utc"])
        sane = desk.make_item("hn", "3", "t", created_utc=1_800_000_000)
        self.assertEqual(sane["created_utc"], 1_800_000_000)

    def test_bool_scores_are_rejected(self):
        item = desk.make_item("hn", "1", "t", score=True)
        self.assertIsNone(item["score"])

    def test_ids_are_stable_and_source_scoped(self):
        a = desk.make_item("hn", "1", "t")
        b = desk.make_item("reddit", "1", "t")
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(a["id"], desk.make_item("hn", "1", "t")["id"])


class CollectorTests(unittest.TestCase):
    def _capture_fetch(self, payload=b"{}"):
        seen = []

        def fake_fetch(url):
            seen.append(url)
            return payload

        return fake_fetch, seen

    def test_hn_query_mode_encodes_window_filter(self):
        payload = json.dumps(hn_payload()).encode()
        fetch_fn, seen = self._capture_fetch(payload)
        desk.collect_hackernews("privacy", "daily", 30, fetch_fn, 1_800_000_000)
        url = seen[0]
        self.assertIn("https://hn.algolia.com/api/v1/search_by_date", url)
        self.assertIn("query=privacy", url)
        self.assertIn("%3E", url)  # numericFilters '>' must be encoded

    def test_hn_front_page_mode(self):
        fetch_fn, seen = self._capture_fetch(b'{"hits": []}')
        desk.collect_hackernews(None, "daily", 30, fetch_fn, 1_800_000_000)
        self.assertIn("tags=front_page", seen[0])

    def test_reddit_subreddit_names_are_validated(self):
        fetch_fn, _ = self._capture_fetch(b'{"data": {"children": []}}')
        with self.assertRaises(desk.DeskError):
            desk.collect_reddit("x", "daily", 10, fetch_fn,
                                ["news<script>"], 1)
        with self.assertRaises(desk.DeskError):
            desk.collect_reddit("x", "daily", 10, fetch_fn,
                                ["a b c"], 1)

    def test_reddit_multi_subreddit_url_is_wellformed(self):
        fetch_fn, seen = self._capture_fetch(b'{"data": {"children": []}}')
        desk.collect_reddit(None, "weekly", 10, fetch_fn,
                            ["news", "worldnews"], 1_800_000_000)
        self.assertIn("/r/news+worldnews/top.json", seen[0])
        self.assertIn("t=week", seen[0])

    def test_se_site_is_validated(self):
        fetch_fn, _ = self._capture_fetch(b'{"items": []}')
        with self.assertRaises(desk.DeskError):
            desk.collect_stackexchange("x", "daily", 10, fetch_fn,
                                       "stackoverflow;drop", 1)

    def test_gnews_search_mode_includes_when(self):
        fetch_fn, seen = self._capture_fetch(GNEWS_XML.encode())
        desk.collect_gnews("privacy", "weekly", 30, fetch_fn, 1)
        self.assertIn("when=7d", seen[0])

    def test_invalid_json_payload_raises_desk_error(self):
        fetch_fn, _ = self._capture_fetch(b"<html>not json</html>")
        with self.assertRaises(desk.DeskError):
            desk.collect_hackernews("x", "daily", 10, fetch_fn, 1)

    def test_deeply_nested_json_is_isolated_not_fatal(self):
        fetch_fn, _ = self._capture_fetch(b"[" * 100_000)
        with self.assertRaises(desk.DeskError):
            desk.collect_hackernews("x", "daily", 10, fetch_fn, 1)


class RunCollectionTests(unittest.TestCase):
    def test_offline_run_from_committed_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = desk.run_collection(
                topic="electric vehicles", offline_dir=FIXTURES,
                data_dir=tmp, stamp="20261202T120000Z")
            self.assertGreater(snap["item_count"], 10)
            self.assertTrue(all(r["ok"] for r in snap["sources"].values()))
            path = os.path.join(tmp, "electric-vehicles",
                                "20261202T120000Z", "snapshot.json")
            self.assertTrue(os.path.isfile(path))

    def test_source_failure_is_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            only_gnews = os.path.join(tmp, "fixtures")
            os.makedirs(only_gnews)
            with open(os.path.join(only_gnews, "gnews.xml"), "w") as fh:
                fh.write(GNEWS_XML)
            snap = desk.run_collection(
                topic="x", offline_dir=only_gnews, data_dir=tmp,
                sources=["gnews", "hackernews"],
                stamp="20261202T120000Z")
            self.assertTrue(snap["sources"]["gnews"]["ok"])
            self.assertFalse(snap["sources"]["hackernews"]["ok"])
            self.assertIn("fixture missing",
                          snap["sources"]["hackernews"]["error"])
            self.assertEqual(snap["item_count"], 1)

    def test_duplicate_items_are_deduped(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixtures = os.path.join(tmp, "f")
            os.makedirs(fixtures)
            dup = reddit_payload()
            dup["data"]["children"].append(dup["data"]["children"][0])
            with open(os.path.join(fixtures, "reddit.json"), "w") as fh:
                json.dump(dup, fh)
            snap = desk.run_collection(
                topic="x", offline_dir=fixtures, data_dir=tmp,
                sources=["reddit"], stamp="20261202T120000Z")
            self.assertEqual(snap["item_count"], 1)

    def test_unknown_source_rejected(self):
        with self.assertRaises(desk.DeskError):
            desk.run_collection(sources=["twitter"], data_dir="/tmp/x")

    def test_bad_window_rejected(self):
        with self.assertRaises(desk.DeskError):
            desk.run_collection(window="hourly", data_dir="/tmp/x")

    def test_snapshot_uses_safe_topic_slug(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = desk.run_collection(
                topic="../../etc/passwd", offline_dir=FIXTURES,
                data_dir=tmp, sources=["gnews"], stamp="20261202T120000Z")
            self.assertIn("etc-passwd", snap["_dir"])
            self.assertNotIn("..", snap["_dir"])


if __name__ == "__main__":
    unittest.main()
