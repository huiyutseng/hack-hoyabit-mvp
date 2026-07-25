import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import lambda_handler
from src.day2_sources import fetch_social_bluesky, fetch_social_hackernews, fetch_social_reddit
from src.orchestrator import run


class ProductionReadinessTest(unittest.TestCase):
    @patch("src.day2_sources._get_json")
    def test_real_social_adapter_schema(self, mock_get):
        mock_get.return_value = {"data": {"children": [
            {"data": {"title": "ETH adoption upgrade looks bullish", "permalink": "/r/crypto/1", "created_utc": 1, "score": 12, "num_comments": 3}},
            {"data": {"title": "ETH risks remain mixed", "permalink": "/r/crypto/2", "created_utc": 2, "score": 4, "num_comments": 1}},
        ]}}
        evidence = fetch_social_reddit("ETH")
        self.assertEqual(evidence.data_type, "social")
        self.assertEqual(evidence.content["sentiment"], "positive")
        self.assertEqual(evidence.content_reference["post_count"], 2)
        self.assertTrue(evidence.related_claim)

    @patch("src.day2_sources._get_json")
    def test_bluesky_social_adapter_schema(self, mock_get):
        mock_get.return_value = {"posts": [{
            "record": {"text": "ETH adoption and bullish momentum"},
            "uri": "at://did:plc:test/app.bsky.feed.post/abc",
            "author": {"handle": "analyst.example"},
            "indexedAt": "2026-07-25T00:00:00Z",
            "likeCount": 8,
            "replyCount": 2,
            "repostCount": 1,
        }]}
        evidence = fetch_social_bluesky("ETH")
        self.assertEqual(evidence.source, "Bluesky public search")
        self.assertEqual(evidence.content["sentiment"], "positive")
        self.assertEqual(evidence.content_reference["post_count"], 1)

    @patch("src.day2_sources._get_json")
    def test_hackernews_social_adapter_schema(self, mock_get):
        mock_get.return_value = {"hits": [{"objectID": "1", "title": "ETH adoption upgrade", "created_at": "2026-07-25T00:00:00Z", "points": 10, "num_comments": 4}]}
        evidence = fetch_social_hackernews("ETH")
        self.assertEqual(evidence.source, "Hacker News Algolia search")
        self.assertEqual(evidence.content_reference["post_count"], 1)

    @patch("src.orchestrator.analyze_with_llm", side_effect=RuntimeError("provider unavailable"))
    def test_llm_failure_is_logged_and_falls_back(self, _):
        with tempfile.TemporaryDirectory() as directory:
            run("ETH", "分析市場", Path(directory), live=False, use_llm=True)
            log = json.loads((Path(directory) / "execution_log.json").read_text(encoding="utf-8"))
            llm_step = next(step for step in log["steps"] if step["name"] == "llm_reasoning")
            self.assertEqual(llm_step["status"], "fallback:RuntimeError")

    def test_lambda_public_homepage(self):
        response = lambda_handler.handler({"requestContext": {"http": {"method": "GET"}}}, None)
        self.assertEqual(response["statusCode"], 200)
        self.assertIn("加密市場分析", response["body"])

    def test_function_url_has_both_required_permissions(self):
        template = (Path(__file__).parents[1] / "aws" / "template.yaml").read_text(encoding="utf-8")
        self.assertIn("lambda:InvokeFunctionUrl", template)
        self.assertIn("lambda:InvokeFunction", template)
        self.assertIn("InvokedViaFunctionUrl: true", template)


if __name__ == "__main__":
    unittest.main()
