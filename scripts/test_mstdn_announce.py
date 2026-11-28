import json
import unittest
from unittest.mock import patch

from bsky_announce import KINDS
from mstdn_announce import MAX_TEXT, URL_LENGTH, me, post_text, posted_urls, urls_from_jsonl


class PostTextTests(unittest.TestCase):
    def test_prefix_for_each_kind(self):
        cases = {'post': '記事：', 'notes': '技術ノート：', 'ml': '技術ノート：', 'weeknotes': 'Weeknotes：'}
        self.assertEqual(set(cases), set(KINDS))
        for kind, prefix in cases.items():
            with self.subTest(kind=kind):
                url = f'https://debimate.jp/{kind}/%E9%A1%8C/'
                self.assertEqual(post_text(kind, '題名', url), f'{prefix}題名\n{url}')

    def test_long_title_keeps_prefix_and_link(self):
        for kind in KINDS:
            # 長い URL でも 23 字分だけを確保し、URL 自体は切らない。
            for url in ('https://debimate.jp/a/', 'https://debimate.jp/' + '%E9%A1%8C' * 100 + '/'):
                with self.subTest(kind=kind, url=url):
                    prefix = post_text(kind, '', url).split('\n')[0]
                    heading, link = post_text(kind, '長い題名' * 200, url).split('\n')
                    self.assertTrue(heading.startswith(prefix))
                    self.assertTrue(heading.endswith('…'))
                    self.assertEqual(link, url)
                    self.assertEqual(len(heading) + 1 + URL_LENGTH, MAX_TEXT)

    def test_title_at_limit_and_one_over(self):
        url = 'https://debimate.jp/notes/example/'
        title = '題' * (MAX_TEXT - len('技術ノート：\n') - URL_LENGTH)
        self.assertEqual(post_text('notes', title, url), f'技術ノート：{title}\n{url}')
        self.assertEqual(post_text('notes', title + '名', url), f'技術ノート：{title[:-1]}…\n{url}')


class PostedUrlsTests(unittest.TestCase):
    def test_json_lines_normalize_old_and_prefixed_posts(self):
        url = 'https://debimate.jp/notes/%E9%A1%8C/'
        for text in (f'題名\n{url}', post_text('notes', '題名', url)):
            with self.subTest(text=text):
                out = '\n'.join(['', json.dumps({'text': text}), json.dumps({'text': None})])
                self.assertEqual(urls_from_jsonl(out), {'https://debimate.jp/notes/題'})

    def test_html_href_preserves_full_url_and_decodes_entities(self):
        out = json.dumps({'text': '記事', 'content': '<p><a href="https://debimate.jp/notes/%E9%A1%8C/">記事</a>'
                          '<a href="https://debimate.jp/?a=1&amp;b=2">別の記事</a></p>'})
        self.assertEqual(urls_from_jsonl(out), {'https://debimate.jp/notes/題', 'https://debimate.jp/?a=1&b=2'})

    def test_boosts_and_status_urls_are_not_announcements(self):
        out = '\n'.join(json.dumps(n) for n in [
            {'text': None, 'url': 'https://mastodon.social/@example/1'},
            {'text': 'https://debimate.jp/boost/', 'repostOf': {'text': 'https://debimate.jp/boost/'}},
        ])
        self.assertEqual(urls_from_jsonl(out), set())

    def test_commands_use_whoami_and_author_json(self):
        with patch('mstdn_announce.subprocess.run') as run:
            run.return_value.stdout = json.dumps({'username': 'example', 'host': 'mastodon.social'})
            actor = me()
            self.assertEqual(actor, '@example@mastodon.social')
            run.assert_called_once_with(['mstdn', 'whoami', '--json'], check=True, capture_output=True, text=True)
            run.reset_mock()
            run.return_value.stdout = json.dumps({'text': 'https://debimate.jp/notes/example/'})
            self.assertEqual(posted_urls(actor), {'https://debimate.jp/notes/example'})
            run.assert_called_once_with(
                ['mstdn', 'author', actor, '-n', '300', '--filter', 'no-replies', '--json'],
                check=True, capture_output=True, text=True,
            )


if __name__ == '__main__':
    unittest.main()
