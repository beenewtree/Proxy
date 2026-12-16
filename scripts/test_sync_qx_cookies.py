import json
import tempfile
import unittest
from pathlib import Path

from sync_qx_cookies import (
    ParsedSource,
    Rule,
    build_boxjs_subscription,
    build_qinglong_manifest,
    deduplicate_rules,
    default_staggered_cron,
    detect_runtime_mode,
    extract_script_crons,
    extract_script_keys,
    extract_script_name,
    filter_rules,
    load_sources,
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

    def test_extract_script_keys_resolves_constants_and_filters_noise(self):
        script = """/*
@Description: 奶茶多合一签到
*/
const $ = new Env("TeaMilk");
const ckName = "teaMilk_data";
const userCookie = $.toObj($.isNode() ? process.env[ckName] : $.getdata(ckName)) || {};
$.is_debug = ($.isNode() ? process.env.IS_DEDUG : $.getdata('is_debug')) || 'false';
$.is_remove = ($.isNode() ? process.env["teaMilk_remove"] : $.getdata("teaMilk_remove")) || 'false';
$.is_water = ($.isNode() ? process.env["yht_water"] : $.getdata("yht_water")) || 'false';
let code = ($.isNode() ? require('crypto-js') : $.getdata('CryptoJS_code')) || '';
function Env(t, e) {
  let api = this.getdata("@chavy_boxjs_userCfgs.httpapi");
  let secret = process.env.INTERNAL_ONLY_SHOULD_IGNORE;
}
"""
        cookie_keys, aux_keys = extract_script_keys(script)

        self.assertEqual(cookie_keys, ["teaMilk_data"])
        self.assertEqual(aux_keys, ["teaMilk_remove", "yht_water"])
        self.assertEqual(extract_script_name(script, "奶茶获取token"), "奶茶多合一签到")
        self.assertEqual(detect_runtime_mode(script), "node")

    def test_extract_script_crons_reads_qx_and_loon_headers(self):
        script = """/*
[task_local]
15 8 * * * https://example.com/checkin.js, tag=示例签到, enabled=true
cron "30 9 * * *" script-path=https://example.com/checkin.js, tag="二次签到"
*/
const $ = new Env("Demo");
"""
        tasks = extract_script_crons(script, "默认任务")

        self.assertEqual(
            tasks,
            [
                {"schedule": "15 8 * * *", "name": "示例签到"},
                {"schedule": "30 9 * * *", "name": "二次签到"},
            ],
        )

    def test_detect_runtime_mode_identifies_pure_qx_script(self):
        pure_qx = """
const ck = $prefs.valueForKey("my_cookie");
$task.fetch({ url: "https://example.com" }).then(() => $done());
"""
        self.assertEqual(detect_runtime_mode(pure_qx), "qx_shim")
        cookie_keys, aux_keys = extract_script_keys(pure_qx)
        self.assertEqual(cookie_keys, ["my_cookie"])
        self.assertEqual(aux_keys, [])

    def test_build_qinglong_manifest_handles_opt_out_split_cookie_and_overrides(self):
        teamilk_script = """/*
@Description: 奶茶多合一签到
*/
const ckName = "teaMilk_data";
const data = process.env[ckName];
$.is_water = process.env["yht_water"] || 'false';
"""
        split_run_script = """
const token = $.getdata("split_token");
if ($.isNode()) {}
"""
        sources = [
            {
                "name": "MaYIHEI/paperclip",
                "enabled": True,
                "type": "loon_lpx",
                "url": "https://example.com/paperclip.lpx",
                "qinglong": False,
                "include_tags": [],
                "exclude_tags": [],
            },
            {
                "name": "Sliverkiss (Gist)",
                "enabled": True,
                "type": "script_comment",
                "platform": "小程序",
                "url": "https://gist.example/teaMilk.js",
                "include_tags": [],
                "exclude_tags": [],
            },
            {
                "name": "SplitNoRun",
                "enabled": True,
                "type": "qx_snippet",
                "url": "https://example.com/split.snippet",
                "include_tags": [],
                "exclude_tags": [],
            },
            {
                "name": "SplitWithRun",
                "enabled": True,
                "type": "qx_snippet",
                "url": "https://example.com/split2.snippet",
                "run_url": "https://example.com/split_checkin.js",
                "cron": "10 8 * * *",
                "task_name": "分离式签到",
                "include_tags": [],
                "exclude_tags": [],
            },
        ]
        rules_by_source = [
            [Rule("^p", "script-request-header", "https://example.com/app/p.js", "P")],
            [
                Rule("^t1", "script-response-body", "https://gist.example/teaMilk.js", "奶茶获取token"),
                Rule("^t2", "script-request-body", "https://gist.example/teaMilk.js", "奶茶获取token"),
            ],
            [Rule("^s1", "script-request-header", "https://example.com/foo.cookie.js", "Foo Cookie")],
            [Rule("^s2", "script-request-header", "https://example.com/bar.cookie.js", "Bar Cookie")],
        ]
        manifest = build_qinglong_manifest(
            sources,
            rules_by_source,
            ["", teamilk_script, "", ""],
            fetcher=lambda url: split_run_script if url == "https://example.com/split_checkin.js" else "",
        )
        apps = manifest["apps"]

        self.assertEqual(len(apps), 3)
        self.assertEqual(apps[0]["app_id"], "ext.sliverkiss_teamilk")
        self.assertEqual(apps[0]["name"], "奶茶多合一签到")
        self.assertEqual(apps[0]["cookie_keys"], ["teaMilk_data"])
        self.assertEqual(apps[0]["aux_keys"], ["yht_water"])
        self.assertEqual(apps[0]["cron_source"], "auto_staggered")
        self.assertEqual(apps[0]["tasks"][0]["schedule"], default_staggered_cron("ext.sliverkiss_teamilk"))
        self.assertEqual(apps[0]["status"], "ready")

        self.assertEqual(apps[1]["status"], "needs_run_url")

        self.assertEqual(apps[2]["status"], "ready")
        self.assertEqual(apps[2]["name"], "分离式签到")
        self.assertEqual(apps[2]["cookie_keys"], ["split_token"])
        self.assertEqual(apps[2]["tasks"], [{"schedule": "10 8 * * *", "name": "分离式签到"}])
        self.assertEqual(apps[2]["cron_source"], "explicit")

    def test_load_sources_supports_local_relative_path_and_rejects_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            local_js = root / "quantumultx" / "local" / "demo.js"
            local_js.parent.mkdir(parents=True, exist_ok=True)
            local_js.write_text("// demo\n", encoding="utf-8")

            ok_cfg = root / "sources.json"
            ok_cfg.write_text(
                json.dumps(
                    [
                        {
                            "name": "LocalDemo",
                            "enabled": True,
                            "type": "script_comment",
                            "url": "quantumultx/local/demo.js",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            loaded = load_sources(ok_cfg, root=root)
            self.assertEqual(len(loaded), 1)

            bad_cfg = root / "bad.json"
            bad_cfg.write_text(
                json.dumps(
                    [
                        {
                            "name": "BadPath",
                            "enabled": True,
                            "type": "script_comment",
                            "url": "../outside.js",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_sources(bad_cfg, root=root)

    def test_build_boxjs_subscription_merges_upstream_and_manifest_apps(self):
        upstream_boxjs = json.dumps(
            {
                "id": "MaYIHEI.paperclip",
                "name": "Paperclip",
                "apps": [
                    {
                        "id": "paperclip.ppmt",
                        "name": "泡泡玛特",
                        "keys": ["ppmt_data", "ppmt_clear"],
                        "settings": [],
                    }
                ],
            }
        )
        sources = [
            {
                "name": "MaYIHEI/paperclip",
                "enabled": True,
                "boxjs_url": "https://example.com/paperclip.boxjs.json",
            },
            {
                "name": "Sliverkiss (Gist)",
                "enabled": True,
                "icon": "quantumultx/local/icons/demo.png",
            },
        ]
        manifest = {
            "apps": [
                {
                    "app_id": "ext.sliverkiss_mxbc",
                    "name": "蜜雪冰城",
                    "source": "Sliverkiss (Gist)",
                    "run_url": "https://gist.example/mxbc.js",
                    "cookie_keys": ["mxbc_data"],
                    "aux_keys": ["mxbc_notify"],
                },
                {
                    "app_id": "paperclip.ppmt",
                    "name": "重复 ID 应跳过",
                    "source": "Dup",
                    "run_url": "https://example.com/dup.js",
                    "cookie_keys": ["dup_data"],
                    "aux_keys": [],
                },
            ]
        }
        sub = build_boxjs_subscription(
            sources,
            manifest,
            fetcher=lambda url: upstream_boxjs if url == "https://example.com/paperclip.boxjs.json" else "",
        )
        self.assertEqual(sub["id"], "beenewtree.proxy.boxjs")
        self.assertEqual(len(sub["apps"]), 2)
        self.assertEqual(sub["apps"][0]["id"], "paperclip.ppmt")
        self.assertEqual(sub["apps"][1]["id"], "ext.sliverkiss_mxbc")
        self.assertEqual(sub["apps"][1]["keys"], ["mxbc_data", "mxbc_notify"])
        self.assertEqual(sub["apps"][1]["settings"][0]["type"], "textarea")
        self.assertEqual(sub["apps"][1]["settings"][1]["type"], "boolean")
        self.assertEqual(
            sub["apps"][1]["icons"],
            [
                "https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/local/icons/demo.png",
                "https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/local/icons/demo.png",
            ],
        )


if __name__ == "__main__":
    unittest.main()
