import unittest

from gen_weeknotes_topic_redirects import headings, plan, topic_key

WEEK = "/weeknotes/2026-08-10/"


class PlanTest(unittest.TestCase):
    def test_edited_heading_redirects_to_its_new_topic(self):
        old = "#### [Awesome Go](https://github.com/avelino/awesome-go) に 自作 OSS を3つ登録（合計4個登録）"
        new = "#### [Awesome Go](https://github.com/avelino/awesome-go) に自作 OSS を3つ登録（合計4個登録）"
        other = "#### フライパンを壊した"
        self.assertEqual(plan([other, new], [old, other], WEEK),
                         {topic_key(old): f"{WEEK}{topic_key(new)}/"})

    def test_removed_topic_redirects_to_week_page(self):
        gone = "#### 生姜醤油ラーメンとカップラーメン"
        self.assertEqual(plan(["#### フライパンを壊した"], [gone], WEEK), {topic_key(gone): WEEK})

    def test_current_headings_are_left_alone(self):
        current = ["#### sqly v1.0.0 リリース"]
        self.assertEqual(plan(current, current, WEEK), {})

    def test_headings_inside_code_fences_are_not_topics(self):
        source = "#### 本物\n```md\n#### 例\n```\n#### もう一つ\n"
        self.assertEqual(headings(source), ["#### 本物", "#### もう一つ"])


if __name__ == "__main__":
    unittest.main()
