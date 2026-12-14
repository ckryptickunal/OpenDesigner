"""Tests for inventory.py (engine.py inventory): the tree of every design value a project's code uses."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine as e  # noqa: E402
import inventory  # noqa: E402

CSS = """:root { --brand: #3b4cca; --unused-gap: 12px; }
.card { padding: 16px; margin: 15px; border-radius: 8px; color: #111827; background: #ffffff; box-shadow: 0 1px 2px rgba(0,0,0,.1); }
.btn { padding: 8px 16px; border-radius: 6px; background: var(--brand); font-size: 14px; font-weight: 600; transition: background 150ms ease; }
.nav { color: #111111; gap: 8px; font-size: 15px; }
/* color: #ff0000 */
.x { color: #00ff00; } /* od-ignore */
"""
TSX = """export const Card = () => <div className="p-4 text-sm bg-blue-500 rounded-lg p-[13px] bg-[#10141f]" style={{ color: '#10141f', padding: 12 }}>hi</div>;
export const t = { color: theme.primary };
"""


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = e.main(argv)
    return rc, out.getvalue()


class Inventory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        os.makedirs(os.path.join(self.p, "src"))
        Path(self.p, "src", "app.css").write_text(CSS)
        Path(self.p, "src", "Card.tsx").write_text(TSX)
        subprocess.run(["git", "init", "-q", self.p], check=True)
        self.d = os.path.join(self.p, "opendesigner")

    def tearDown(self):
        self.tmp.cleanup()

    def data(self):
        rc, out = run(["--dir", self.d, "inventory", "--project", self.p, "--json"])
        self.assertIn(rc, (0, None))
        return json.loads(out)

    def branch(self, data, cid):
        return next(b for b in data["branches"] if b["id"] == cid)

    def colours(self, data):
        return {c["label"] for g in self.branch(data, "colour")["groups"] if g.get("kind") == "family" for c in g["children"]}

    def test_works_before_any_system_exists(self):
        data = self.data()
        self.assertFalse(data["bound"])
        self.assertFalse(os.path.exists(os.path.join(self.d, "state.json")), "inventory must not create a system")
        self.assertEqual(data["filesScanned"], 2)
        self.assertIn("sketch", data["next"])

    def test_counts_css_style_objects_and_tailwind(self):
        data = self.data()
        cols = self.colours(data)
        self.assertIn("#111827", " ".join(cols) + " ".join(
            v["value"] for g in self.branch(data, "colour")["groups"] for c in g["children"] for v in c.get("children", [])))
        space = self.branch(data, "space")
        values = {v["value"] for g in space["groups"] for v in g["children"]}
        self.assertTrue({"8px", "16px", "13px", "15px", "12px"} <= values, values)
        tw = [v for g in space["groups"] for v in g["children"] if v.get("label") == "p-4"]
        self.assertEqual(tw[0]["tokenUses"], 1, "a Tailwind theme class is a token use; the CSS 16px beside it is not")
        arb = [v for g in space["groups"] for v in g["children"] if v["value"] == "13px"]
        self.assertFalse(arb[0]["token"], "an arbitrary value like p-[13px] is written by hand")
        sizes = {v["value"] for g in self.branch(data, "size")["groups"] for v in g["children"]}
        self.assertEqual(sizes, {"14px", "15px"})  # text-sm is 14px at Tailwind's default scale

    def test_skips_comments_od_ignore_and_code_expressions(self):
        flat = json.dumps(self.data())
        self.assertNotIn("#ff0000", flat)
        self.assertNotIn("#00ff00", flat)
        self.assertNotIn("theme.primary", flat)

    def test_look_alikes_merge_and_every_value_has_a_place(self):
        data = self.data()
        space = self.branch(data, "space")
        self.assertLess(space["after"], space["written"])
        sixteen = next(g for g in space["groups"] if any(v["value"] == "16px" for v in g["children"]))
        self.assertEqual({v["value"] for v in sixteen["children"]}, {"16px", "15px"})
        for b in data["branches"]:
            for g in b["groups"]:
                for leaf in (c for x in g["children"] for c in (x.get("children") or [x])):
                    self.assertTrue(leaf["where"], leaf)
                    self.assertTrue(all(re.search(r":\d+$", w) for w in leaf["where"]), leaf["where"])

    def test_groups_never_chain(self):
        groups = inventory._size_groups({10: 5, 11: 4, 12: 3, 13: 2, 14: 1})
        for g in groups:
            self.assertLessEqual(max(g) - min(g), 2, groups)

    def test_defined_tokens_and_unused_ones(self):
        data = self.data()
        self.assertEqual(data["summary"]["tokens"], 2)
        brand = next(t for t in self.branch(data, "colour")["defined"] if t["name"] == "--brand")
        self.assertEqual(brand["uses"], 1)
        self.assertEqual(self.branch(data, "space")["unused"], 1)

    def test_tailwind_classes(self):
        self.assertEqual(inventory.tailwind_hits("md:p-4"), [("space", None, 16, True, "p-4")])
        self.assertEqual(inventory.tailwind_hits("rounded-lg"), [("radius", None, 8, True, "rounded-lg")])
        self.assertEqual(inventory.tailwind_hits("text-[17px]"), [("size", None, 17, False, "text-[17px]")])
        self.assertEqual(inventory.tailwind_hits("hover:bg-[#abcdef]")[0][2], "#abcdef")
        self.assertEqual(inventory.tailwind_hits("font-semibold"), [("weight", None, 600, True, "font-semibold")])
        self.assertEqual(inventory.tailwind_hits("flex"), [])
        self.assertEqual(inventory.tailwind_hits("text-center"), [])

    def test_once_a_system_exists_groups_name_their_token(self):
        run(["--dir", self.d, "init", "--name", "Fx"])
        run(["--dir", self.d, "sketch", "--name", "Fx", "--audience", "regular", "--platforms", "web", "--feel", "calm,minimal"])
        data = self.data()
        self.assertTrue(data["bound"])
        space = {g["label"]: g.get("token", {}).get("path") for g in self.branch(data, "space")["groups"]}
        self.assertEqual(space.get("8px"), "space.8")
        self.assertIn("audit-page", data["next"])

    def test_page_is_written_with_the_data(self):
        rc, out = run(["--dir", self.d, "inventory", "--project", self.p])
        page = Path(self.d, "inventory.html").read_text()
        blob = re.search(r'type="application/json" id="od-data">(.*?)</script>', page, re.S).group(1)
        self.assertEqual(json.loads(blob)["filesScanned"], 2)
        self.assertNotRegex(page, r"https?://(?!www\.w3\.org)", "the page makes no network requests")
        self.assertIn("after look-alikes merge", out.replace("Merging look-alikes leaves", "after look-alikes merge"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
