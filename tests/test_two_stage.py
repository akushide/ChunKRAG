import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from chunkrag.two_stage import body, routed_docs, two_stage


def ch(cid, doc, text="متن"):
    return {"id": cid, "doc_id": doc, "text": f"[عنوان {doc} | فصل]\n{text}"}


class TestTwoStage(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(routed_docs("مرخصی استادها با کارمندان چه فرقی دارد؟"), ["FM", "NoFM"])
        self.assertEqual(routed_docs("عضو غیر هیئت علمی چقدر مرخصی دارد؟"), ["NoFM"])
        self.assertEqual(routed_docs("عضو هیئت علمی در سال ۱۴۰۵"), ["FM", "Nesab1405"])
        self.assertEqual(routed_docs("خرید کالا چگونه است؟"), [])

    def test_header_is_ignored(self):
        self.assertEqual(body("[آیین‌نامه مالی و معاملاتی | فصل]\nمتن"), "متن")
        base = [ch("a", "FM", "متن بدون ارجاع"), ch("b", "FM"), ch("c", "FM")]
        base[0]["text"] = "[آیین‌نامه مالی و معاملاتی | فصل]\nمتن"
        final, info = two_stage(base, 3, "پرسش", lambda d, anc: None)
        self.assertEqual(info["xref"], [])
        self.assertFalse(info["changed"])

    def test_xref_replaces_last_and_keeps_k(self):
        ranked = [ch("a", "FM", "کمک‌هزینه به‌میزان بیست درصد نصاب معاملات کوچک مصوب هیئت‌وزیران"),
                  ch("b", "FM"), ch("c", "NoFM"), ch("d", "FM")]
        nesab = ch("n1", "Nesab1405")
        seen = {}

        def best(doc, anchor):
            seen[doc] = anchor["id"] if anchor else None
            return nesab if doc == "Nesab1405" else None

        final, info = two_stage(ranked, 3, "کمک‌هزینهٔ ازدواج چقدر است؟", best)
        self.assertEqual([c["id"] for c in final], ["a", "b", "n1"])
        self.assertEqual(info["xref"], ["Nesab1405"])
        self.assertEqual(seen["Nesab1405"], "a")          # anchored on the referring chunk
        self.assertTrue(info["changed"])

    def test_route_anchor_and_no_duplicates(self):
        ranked = [ch("a", "FM"), ch("b", "FM"), ch("c", "NoFM")]
        anchors = {}

        def best(doc, anchor):
            anchors[doc] = anchor["id"] if anchor else None
            return {"FM": ranked[0], "NoFM": ch("x", "NoFM")}[doc]

        final, info = two_stage(ranked, 3, "استعفای استاد و کارمند", best)
        self.assertEqual([c["id"] for c in final], ["a", "b", "x"])   # FM best already in top-k
        self.assertEqual(anchors, {"FM": "c", "NoFM": "a"})
        self.assertEqual(info["added"], ["NoFM"])

    def test_at_most_two_added_and_one_kept(self):
        ranked = [ch("a", "Mali", "طبق آیین‌نامه استخدامی اعضای غیر هیئت علمی و نصاب معاملات مصوب هیئت وزیران")]
        ranked += [ch(f"m{i}", "Mali") for i in range(6)]
        extra = {"FM": ch("f", "FM"), "NoFM": ch("n", "NoFM"), "Nesab1405": ch("s", "Nesab1405")}
        final, info = two_stage(ranked, 3, "استاد در ۱۴۰۵", lambda d, anc: extra[d])
        self.assertEqual(len(final), 3)
        self.assertEqual([c["id"] for c in final], ["a", "f", "s"])
        final, _ = two_stage(ranked, 1, "استاد در ۱۴۰۵", lambda d, anc: extra[d])
        self.assertEqual([c["id"] for c in final], ["a"])

    def test_protect_anchors_keeps_referring_chunk(self):
        ranked = [ch("a", "FM"), ch("b", "FM"),
                  ch("r", "FM", "بیست درصد نصاب معاملات کوچک مصوب هیئت‌وزیران")]
        nesab = ch("n1", "Nesab1405")
        best = lambda d, anc: nesab if d == "Nesab1405" else None
        v1, _ = two_stage(ranked, 3, "کمک‌هزینهٔ ازدواج", best)
        self.assertEqual([c["id"] for c in v1], ["a", "b", "n1"])        # v1 drops the referring chunk
        v2, _ = two_stage(ranked, 3, "کمک‌هزینهٔ ازدواج", best, protect_anchors=True)
        self.assertEqual([c["id"] for c in v2], ["a", "r", "n1"])


if __name__ == "__main__":
    unittest.main()
