import importlib.util
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "create_glab_mr.py"
SPEC = importlib.util.spec_from_file_location("create_glab_mr", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


MILESTONES = [
    {"id": 3, "iid": 2, "title": "开源鸿蒙V6.1 DNAKE V1.1.4 release版本"},
    {"id": 4, "iid": 3, "title": "开源鸿蒙V6.1 DNAKE V1.2.0 release版本"},
    {"id": 5, "iid": 4, "title": "开源鸿蒙V6.1 DNAKE V1.1.0 release版本"},
    {"id": 6, "iid": 5, "title": "开源鸿蒙V6.1 DNAKE V1.3.0 release版本"},
    {"id": 7, "iid": 6, "title": "开源鸿蒙V6.1 DNAKE V1.4.0 release版本"},
]


class TitleTests(unittest.TestCase):
    def test_parses_chip_and_xts_fields(self):
        parsed = MODULE.parse_title("[修改] [A333/A537] [XTS] 修复 Display HATS 失败问题")
        self.assertEqual("修改", parsed["action"])
        self.assertEqual("A333/A537", parsed["chip"])
        self.assertTrue(parsed["xts"])
        self.assertEqual("修复 Display HATS 失败问题", parsed["summary"])

    def test_rejects_legacy_compact_xts_title(self):
        with self.assertRaisesRegex(MODULE.MrError, "spaces"):
            MODULE.parse_title("[修改][XTS] 修复 PlayerVideo 问题")

    def test_rejects_second_chip_field(self):
        with self.assertRaisesRegex(MODULE.MrError, "only one chip"):
            MODULE.parse_title("[修改] [RK3568] [A333/A537] 修改音频问题")

    def test_requires_xts_field_for_xts_paths(self):
        with self.assertRaisesRegex(MODULE.MrError, "include an \[XTS\]"):
            MODULE.validate_message("[修改] 修复音频问题", "具体:\n修复测试失败。", ["test/xts/demo.cpp"])

    def test_branch_suffix_removes_structured_fields(self):
        suffix = MODULE.normalize_branch_suffix("[优化] [RK3568] 优化 boot_time 问题")
        self.assertEqual("boot_time", suffix)

    def test_explicit_branch_skips_suffix_derivation(self):
        # --branch 是「推不出英文后缀」时的逃生口，必须与后缀推导解耦：
        # 推导函数会对非 ASCII 抛错，但显式分支名不该经过它。
        import inspect
        src = inspect.getsource(MODULE.execute)
        self.assertIn('if args.branch:', src)
        self.assertLess(src.index('if args.branch:'), src.index('normalize_branch_suffix(subject)'),
                        '显式 --branch 必须在调用 normalize_branch_suffix() 之前短路')

    def test_branch_suffix_rejects_non_ascii_subject(self):
        # 用户规定：分支名一律英文，纯中文摘要不得自动推导后缀，必须显式 --branch。
        with self.assertRaisesRegex(MODULE.MrError, "English branch name"):
            MODULE.normalize_branch_suffix("[优化] [RK3568] 优化 开机时长问题")


class LabelTests(unittest.TestCase):
    def test_common_xts_title_derives_common_and_xts_labels(self):
        parsed = MODULE.parse_title("[修改] [XTS] 修复 PlayerVideo 问题")
        self.assertEqual({"XTS", "通用框架层修改"}, set(MODULE.resolve_labels(parsed, [])))

    def test_common_title_allows_explicit_cross_chip_labels(self):
        parsed = MODULE.parse_title("[修改] 兼容 ALSA 适配")
        labels = MODULE.resolve_labels(parsed, ["A333/A537,RK3568", "应用修复"])
        self.assertEqual({"A333/A537", "RK3568", "通用框架层修改", "应用修复"}, set(labels))

    def test_rejects_conflicting_chip_label(self):
        parsed = MODULE.parse_title("[优化] [RK3568] 优化启动时序")
        with self.assertRaisesRegex(MODULE.MrError, "conflict"):
            MODULE.resolve_labels(parsed, ["A333/A537"])


class MilestoneTests(unittest.TestCase):
    def test_matches_unique_minor_branch_version(self):
        milestone = MODULE.match_milestone_text("v1.2.x/v6.1.0.31_feature", MILESTONES)
        self.assertEqual("开源鸿蒙V6.1 DNAKE V1.2.0 release版本", milestone["title"])

    def test_exact_patch_beats_minor_family(self):
        milestone = MODULE.match_milestone_text("v1.1.4/v6.1.0.31_feature", MILESTONES)
        self.assertEqual("开源鸿蒙V6.1 DNAKE V1.1.4 release版本", milestone["title"])

    def test_ambiguous_minor_returns_none(self):
        self.assertIsNone(MODULE.match_milestone_text("v1.1.x/v6.1.0.31_feature", MILESTONES))

    def test_base_version_is_not_treated_as_release_milestone(self):
        self.assertIsNone(MODULE.match_milestone_text("v6.1.0.31_xts_audio", MILESTONES))

    def test_create_command_includes_metadata(self):
        milestone = MILESTONES[1]
        command = MODULE.mr_create_command(
            "v1.2.x/v6.1.0.31_audio",
            "v6.1.0.31_release",
            "[修改] [RK3568] 修改音频问题",
            "具体:\n修复音频问题。",
            "cx",
            ["RK3568", "应用修复"],
            milestone,
        )
        self.assertIn("--label", command)
        self.assertIn("RK3568,应用修复", command)
        self.assertIn("--milestone", command)
        self.assertIn(milestone["title"], command)


class VerificationBlockTests(unittest.TestCase):
    """MR 纪要的三行设备/产品块：门禁靠它决定构建哪个 DEVICE，且不占 `具体:` 额度。"""

    class Args:
        smoke_device = None
        regression_device = None
        build_product = None
        from_state = None

    def args(self, **overrides):
        args = self.Args()
        for key, value in overrides.items():
            setattr(args, key, value)
        return args

    def test_block_is_split_out_of_the_body(self):
        body = "具体:\n    修一个问题。\n\n冒烟设备: 150100424a4e4234520765692807890d\n构建产品: a537_medical_edp_1920x1080"
        core, block = MODULE.split_verification_block(body)
        self.assertEqual(core, "具体:\n    修一个问题。")
        self.assertEqual(block, [("冒烟设备", "150100424a4e4234520765692807890d"),
                                 ("构建产品", "a537_medical_edp_1920x1080")])

    def test_regression_device_defaults_to_smoke_device(self):
        lines = MODULE.resolve_verification(
            self.args(smoke_device="150100424a4e4234520765692807890d",
                      build_product=["a537_medical_edp_1920x1080"]), [])
        self.assertEqual(lines, [
            "冒烟设备: 150100424a4e4234520765692807890d",
            "CI 回归设备: 150100424a4e4234520765692807890d",
            "构建产品: a537_medical_edp_1920x1080",
        ])

    def test_existing_block_is_kept_when_nothing_is_passed(self):
        declared = [("冒烟设备", "150100424a4e4234520765692807890d"),
                    ("构建产品", "a333_medical_dsi_800x1280")]
        self.assertEqual(MODULE.resolve_verification(self.args(), declared), [
            "冒烟设备: 150100424a4e4234520765692807890d",
            "CI 回归设备: 150100424a4e4234520765692807890d",
            "构建产品: a333_medical_dsi_800x1280",
        ])
        self.assertEqual(MODULE.resolve_verification(self.args(), []), [])

    def test_invalid_values_are_rejected(self):
        with self.assertRaisesRegex(MODULE.MrError, "hdc serial"):
            MODULE.resolve_verification(self.args(smoke_device="not a serial"), [])
        with self.assertRaisesRegex(MODULE.MrError, "cpu>_<variant"):
            MODULE.resolve_verification(self.args(build_product=["A537-BAD"]), [])
        with self.assertRaisesRegex(MODULE.MrError, "At most"):
            MODULE.resolve_verification(
                self.args(build_product=["a333_x", "a537_y", "rk3568_z"]), [])

    def test_state_file_supplies_smoke_evidence(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text(json.dumps({"stage": "smoke", "artifacts": {"smokeEvidence": {
                "serial": "150100424a4e4234520765692807890d",
                "product": "a537_medical_edp_1920x1080", "verdict": "PASS"}}}),
                encoding="utf-8")
            lines = MODULE.resolve_verification(self.args(from_state=str(path)), [])
        self.assertIn("冒烟设备: 150100424a4e4234520765692807890d", lines)
        self.assertIn("构建产品: a537_medical_edp_1920x1080", lines)

    def test_verification_block_does_not_consume_detail_budget(self):
        args = self.args()
        args.max_body_lines = 2
        args.max_body_chars = 40
        args.max_title_chars = 30
        subject = "[修复] 修正门禁产品选择"
        body = "具体:\n    现象一行。\n    改动一行。\n\n冒烟设备: 150100424a4e4234520765692807890d\n构建产品: a537_medical_edp_1920x1080"
        core, _ = MODULE.split_verification_block(body)
        MODULE.validate_message_size(subject, core, False, args)
        with self.assertRaisesRegex(MODULE.MrError, "limit is 2"):
            MODULE.validate_message_size(subject, body, False, args)


if __name__ == "__main__":
    unittest.main()


class UpdateMrTests(unittest.TestCase):
    """--update-mr：Same-MR 修复路径（不碰 git，只更新描述与截图）。"""

    @staticmethod
    def make_args(**overrides):
        from types import SimpleNamespace
        base = dict(repo="/nonexistent", message_file=None, files=None,
                    update_mr="314", screenshot=None, defaults=None,
                    remote=None, hostname=None, dry_run=True)
        base.update(overrides)
        return SimpleNamespace(**base)

    def test_requires_numeric_iid(self):
        with self.assertRaisesRegex(MODULE.MrError, "numeric"):
            MODULE.execute_update(self.make_args(update_mr="mr314"))

    def test_rejects_files_with_update_mr(self):
        with self.assertRaisesRegex(MODULE.MrError, "already be pushed"):
            MODULE.execute_update(self.make_args(files=["a.txt"]))

    def test_screenshot_section_only_allows_uploads_links(self):
        body = ("## 测试结果:\n\n- PASS\n\n## 测试结果截图:\n\n"
                "![x](/uploads/abc/x.png)\n")
        MODULE.verify_screenshot_section(body)  # 不抛
        bad = body.replace("/uploads/abc/x.png", "/tmp/x.png")
        with self.assertRaisesRegex(MODULE.MrError, "/uploads/"):
            MODULE.verify_screenshot_section(bad)

    def test_append_screenshot_links_lands_in_screenshot_section(self):
        body = MODULE.append_screenshot_links(
            "## 测试结果:\n\n- PASS\n\n## 测试结果截图:\n", ["/uploads/abc/x.png"])
        section = MODULE.section_body(body, "## 测试结果截图:")
        self.assertIn("/uploads/abc/x.png", section)

    def test_message_file_update_validates_the_record(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         encoding="utf-8") as handle:
            handle.write("[修复] [A333/A537] [XTS] 标题\n\n"
                         "## 具体:\n\n描述不足\n")
            path = handle.name
        from types import SimpleNamespace
        args = self.make_args(message_file=path, screenshot=["/nonexistent.png"])
        with self.assertRaises(MODULE.MrError):
            MODULE.execute_update(args)  # 校验在访问 GitLab 前发生
