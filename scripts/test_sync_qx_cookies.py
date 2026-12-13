import unittest

from sync_qx_cookies import (
    ParsedSource,
    Rule,
    deduplicate_rules,
    filter_rules,
    merge_hostnames,
    parse_loon_lpx,
    parse_qx_snippet,
    parse_script_comment,
    render_snippet,
    rule_platform,
)


class SyncQxCookiesTests(unittest.TestCase):
    def test_loon_rules_convert_action_and_ignore_header_conditions(self):
        parsed = parse_loon_lpx(
            """[Script]
request if ${url} ~= /^https:\\/\\/example\\.com\\/path/i && ${request.header['x-app']} == "app" then script("https://example.com/a.js") with tag="Header", requires_body=true
response if ${url} ~= /^https:\\/\\/example\\.com\\/path/i then script("https://example.com/b.js") with tag="Response"
request if ${url} ~= /https:\\/\\/example\\.com\\/other/i && ${request.header['referer']} ~= /wx-example/ then script("https://example.com/c.js") with tag="Header regex"
[MITM]
hostname = api.example.com, *.example.net
"""
        )

        self.assertEqual(parsed.hostnames, ("api.example.com", "*.example.net"))
        self.assertEqual(parsed.rules[0].regex, r"^https:\/\/example\.com\/path")
        self.assertEqual(parsed.rules[0].kind, "script-request-body")
        self.assertEqual(parsed.rules[1].kind, "script-response-header")
        self.assertEqual(parsed.rules[2].regex, r"https:\/\/example\.com\/other")

    def test_qx_snippet_preserves_rule_and_preceding_tag_comment(self):
        parsed = parse_qx_snippet(
            """hostname = api.example.com

# Example Cookie
^https:\\/\\/api\\.example\\.com\\/path url script-request-header https://cdn.example.com/cookie.js
"""
        )

        self.assertEqual(parsed.hostnames, ("api.example.com",))
        self.assertEqual(parsed.rules[0].tag, "Example Cookie")
        self.assertEqual(parsed.rules[0].kind, "script-request-header")

    def test_platform_is_inferred_from_script_path(self):
        self.assertEqual(
            rule_platform(
                Rule("^app", "script-request-header", "https://raw.example/app/a.js", "App")
            ),
            "App",
        )
        self.assertEqual(
            rule_platform(
                Rule(
                    "^mini",
                    "script-request-header",
                    "https://raw.example/miniprogram/a.js",
                    "Mini",
                )
            ),
            "小程序",
        )
        self.assertEqual(
            rule_platform(
                Rule("^unknown", "script-request-header", "https://raw.example/a.js", "Unknown")
            ),
            "未注明",
        )

    def test_script_comment_extracts_only_header_configuration(self):
        parsed = parse_script_comment(
            """// hostname = api.example.com
// # Example Cookie
// ^https:\\/\\/api\\.example\\.com url script-request-header https://cdn.example.com/cookie.js
const value = 1;
// hostname = ignored.example.com
"""
        )

        self.assertEqual(parsed.hostnames, ("api.example.com",))
        self.assertEqual(parsed.rules[0].tag, "Example Cookie")

    def test_script_comment_falls_back_to_classic_loon_rules(self):
        parsed = parse_script_comment(
            """/*
[Script]
http-response ^https:\\/\\/webapi\\.qmai\\.cn\\/login script-path=https://example.com/teaMilk.js, requires-body=true, timeout=60, tag=奶茶获取token
http-request ^https:\\/\\/webapi\\.qmai\\.cn\\/sign script-path=https://example.com/teaMilk.js, timeout=60, tag=奶茶签到

[MITM]
hostname = webapi2.qmai.cn, webapi.qmai.cn
*/
const $ = new Env("TeaMilk");
"""
        )

        self.assertEqual(parsed.hostnames, ("webapi2.qmai.cn", "webapi.qmai.cn"))
        self.assertEqual(len(parsed.rules), 2)
        self.assertEqual(parsed.rules[0].kind, "script-response-body")
        self.assertEqual(parsed.rules[0].tag, "奶茶获取token")
        self.assertEqual(parsed.rules[1].kind, "script-request-header")
        self.assertEqual(parsed.rules[1].tag, "奶茶签到")

    def test_platform_uses_source_default_when_path_is_unspecified(self):
        rule = Rule("^https://example", "script-response-body", "https://gist.example/teaMilk.js", "奶茶获取token")
        self.assertEqual(rule_platform(rule, "小程序"), "小程序")
        self.assertEqual(
            rule_platform(Rule("^app", "script-request-header", "https://raw.example/app/a.js", "App"), "小程序"),
            "App",
        )

    def test_hostname_wildcard_removes_covered_subdomains(self):
        self.assertEqual(
            merge_hostnames(
                ["api.example.com", "*.example.com", "example.com", "api.example.com"]
            ),
            ["*.example.com", "example.com"],
        )

    def test_tag_filters_include_allowlist_and_apply_exclusions(self):
        source = {
            "include_tags": ["Keep Cookie", "Drop Cookie"],
            "exclude_tags": ["Drop Cookie"],
        }
        rules = (
            Rule("^keep", "script-request-header", "https://example.com/keep.js", "Keep Cookie"),
            Rule("^drop", "script-request-header", "https://example.com/drop.js", "Drop Cookie"),
            Rule("^other", "script-request-header", "https://example.com/other.js", "Other Cookie"),
        )

        self.assertEqual(filter_rules(source, rules), [rules[0]])

    def test_duplicate_url_regex_keeps_only_the_first_rule(self):
        sources = [
            {"name": "first/repo", "url": "https://example.com/a", "include_tags": [], "exclude_tags": []},
            {"name": "second/repo", "url": "https://example.com/b", "include_tags": [], "exclude_tags": []},
        ]
        first_rule = Rule(r"^https:\/\/example\.com\/", "script-request-header", "https://example.com/a.js", "First Cookie")
        duplicate_rule = Rule(r"^https:\/\/example\.com\/", "script-response-body", "https://example.com/b.js", "Duplicate Cookie")
        parsed = [
            ParsedSource(("example.com",), (first_rule,)),
            ParsedSource(("example.com",), (duplicate_rule,)),
        ]
        rules_by_source = deduplicate_rules([[first_rule], [duplicate_rule]])

        snippet = render_snippet(sources, parsed, rules_by_source)

        self.assertIn("# [未注明] First Cookie\n^https", snippet)
        self.assertNotIn("Duplicate Cookie", snippet)
        self.assertNotIn("同 URL 冲突", snippet)
        self.assertEqual(snippet.count(r"^https:\/\/example\.com\/"), 1)
        self.assertEqual(snippet.splitlines()[1], "hostname = example.com")


if __name__ == "__main__":
    unittest.main()
