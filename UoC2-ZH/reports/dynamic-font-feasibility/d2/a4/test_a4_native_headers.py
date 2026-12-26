"""Native header comparison invariants with small, game-independent fixtures."""
from copy import deepcopy
from types import SimpleNamespace as NS
import unittest

import a4_native_headers as headers


COMMON = NS(shadow=35, border=1, width=250, titlebar=70)


def sample(width, digest="same"):
    return dict(large_width=494, small=True, subtitle={"text": "目标", "sha256": "abc"},
                title=dict(text="普罗斯库罗夫-切尔诺夫策战役", x=33, y=64, px=27, width=width,
                           ink=dict(bounds=[33, 40, 33+width, 68], sha256=digest)))


class HeaderTests(unittest.TestCase):
    def setUp(self):
        self.frame = headers._frame([479, 734], COMMON, 150)

    def test_physically_available_width_includes_right_title_inset(self):
        for scale, window, threshold, room in ((100, 320, 204, 227), (150, 479, 307, 341),
                                               (200, 640, 408, 454)):
            with self.subTest(scale=scale):
                frame = headers._frame([window, 0], COMMON, scale)
                self.assertEqual((frame["wrap_threshold"], frame["inner_budget"]), (threshold, room))
        with self.assertRaises(RuntimeError):
            headers._frame([480, 735], COMMON, 150)

    def test_soft_threshold_equality_is_reported_but_does_not_force_a_rewrite(self):
        for width, wrapped in ((306, False), (307, True), (333, True)):
            old, new = headers._compare(sample(width), sample(width), self.frame, False)
            self.assertEqual(old, new)
            self.assertEqual(old["at_wrap_limit"], wrapped)
            self.assertEqual(old["frame_gap"], 341-width)

    def test_selected_run_must_recover_inside_the_frame(self):
        before, after = headers._compare(sample(360), sample(328), self.frame, True)
        self.assertEqual((before["frame_gap"], after["ink_gap"]), (-19, 13))
        for old, new in ((333, 328), (360, 341), (360, 342), (360, 360)):
            with self.subTest(old=old, new=new), self.assertRaises(RuntimeError):
                headers._compare(sample(old), sample(new), self.frame, True)

    def test_equal_width_does_not_prove_equal_header_or_subtitle_pixels(self):
        old = sample(333)
        for key in ("title", "subtitle", "small", "large_width"):
            new = deepcopy(old)
            if key == "title":
                new["title"]["ink"]["sha256"] = "different"
            elif key == "subtitle":
                new["subtitle"]["sha256"] = "different"
            else:
                new[key] = 0
            with self.subTest(field=key), self.assertRaises(RuntimeError):
                headers._compare(old, new, self.frame, False)

    def test_cropping_replacement_or_a_branch_change_is_not_a_fix(self):
        for key in ("bounds", "text", "small", "subtitle"):
            new = sample(328)
            if key == "bounds":
                new["title"]["ink"]["bounds"][2] += 1
            elif key == "text":
                new["title"]["text"] = "普罗斯库罗夫"
            else:
                new[key] = False
            with self.subTest(field=key), self.assertRaises(RuntimeError):
                headers._compare(sample(360), new, self.frame, True)

    def test_whole_name_guards_cover_both_header_sizes_and_shared_score(self):
        calls = []

        def bitmap(face, size, text):
            calls.append((face, size, text))
            return b"mask"

        self.assertEqual(headers._neighbors(NS(bitmap=bitmap), 150, {"战役"}), 12)
        self.assertEqual(set(calls), {(f, px, text) for f in ("stock", "mounted")
                                     for px in (22, 27, 37) for text in ("甲战役", "战役乙", " 战役", "战役 ")})
        with self.assertRaises(RuntimeError):
            headers._neighbors(NS(bitmap=lambda face, size, text: face), 150, {"战役"})

    def test_overlap_uses_device_positions_alpha_and_row_stride(self):
        def canvas(x, y, alpha):
            # Two BGRA pixels, then four padding bytes on each scanline.
            data = bytes(12) + b"\0\0\0\0\0\0\0" + bytes([alpha]) + b"\xff"*4
            return NS(get_width=lambda: 2, get_height=lambda: 2, get_stride=lambda: 12,
                      get_data=lambda: data), x, y

        title = canvas(-10, 30, 255)
        self.assertEqual(headers._overlap(title, canvas(-10, 30, 1)), 1)
        self.assertEqual(headers._overlap(title, canvas(-10, 30, 0)), 0)
        self.assertEqual(headers._overlap(title, canvas(-9, 30, 255)), 0)
        self.assertEqual(headers._overlap(title, canvas(-10, 29, 255)), 0)

    def test_cannot_trade_overflow_for_subtitle_contact(self):
        name = sample(360)["title"]["text"]

        def trace(width, shadow, plain):
            def render(title=None, capture=False):
                result = sample(width if title else 99, "aa")
                if capture:
                    result["overlap"] = dict(with_shadow=shadow, without_shadow=plain)
                return result
            return render

        old = trace(360, 2, 0)
        _, contact = headers._scenarios((old, trace(328, 1, 0)), [name], {name}, self.frame)
        self.assertEqual(contact[name]["mounted"]["with_shadow"], 1)
        for shadow, plain in ((3, 0), (1, 1)):
            with self.subTest(shadow=shadow, plain=plain), self.assertRaises(RuntimeError):
                headers._scenarios((old, trace(328, shadow, plain)), [name], {name}, self.frame)


if __name__ == "__main__":
    unittest.main()
