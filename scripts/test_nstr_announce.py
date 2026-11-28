import json
import unittest
from unittest.mock import patch

from bsky_announce import KINDS
from nstr_announce import me, post_text, posted_urls, urls_from_jsonl


class PostTextTests(unittest.TestCase):
    def test_prefix_for_each_kind(self):
        cases = {'post': '記事：', 'notes': '技術ノート：', 'ml': '技術ノート：', 'weeknotes': 'Weeknotes：'}
        self.assertEqual(set(cases), set(KINDS))
        for kind, prefix in cases.items():
            with self.subTest(kind=kind):
                url = f'https://debimate.jp/{kind}/%E9%A1%8C/'
                self.assertEqual(post_text(kind, '題名', url), f'{prefix}題名\n{url}')

    def test_long_title_and_encoded_url_are_not_truncated(self):
        title = '長い題名' * 1000
        url = 'https://debimate.jp/notes/' + '%E9%A1%8C' * 100 + '/'
        self.assertEqual(post_text('notes', title, url), f'技術ノート：{title}\n{url}')


class PostedUrlsTests(unittest.TestCase):
    def test_only_own_kind_one_notes_count(self):
        actor = 'ab' * 32
        out = '\n'.join(json.dumps(n) for n in [
            {'kind': 1, 'user': {'id': actor, 'username': 'npub1self'},
             'text': '技術ノート：題名\nhttps://debimate.jp/notes/%E9%A1%8C/'},
            {'kind': 1, 'user': {'id': 'cd' * 32}, 'text': 'https://debimate.jp/other/'},
            {'kind': 6, 'user': {'id': actor}, 'text': 'https://debimate.jp/boost/',
             'repostOf': {'text': 'https://debimate.jp/boost/'}},
            {'kind': 1, 'user': None, 'text': 'https://debimate.jp/unknown/'},
            {'kind': 1, 'user': {'id': actor}, 'text': None},
        ])
        self.assertEqual(urls_from_jsonl('\n' + out + '\n', actor), {'https://debimate.jp/notes/題'})

    def test_old_and_prefixed_posts_have_the_same_duplicate_key(self):
        url = 'https://debimate.jp/notes/example/'
        for text in (f'題名\n{url}', post_text('notes', '題名', url)):
            with self.subTest(text=text):
                out = json.dumps({'kind': 1, 'user': {'id': 'ab' * 32}, 'text': text})
                self.assertEqual(urls_from_jsonl(out, 'ab' * 32), {url.rstrip('/')})

    def test_commands_use_hex_identity_and_timeline_json(self):
        actor = 'ab' * 32
        with patch('nstr_announce.subprocess.run') as run:
            run.return_value.stdout = json.dumps({'id': actor, 'username': 'npub1self', 'npub': 'npub1self'})
            self.assertEqual(me(), actor)
            run.assert_called_once_with(['nstr', 'whoami', '--json'], check=True, capture_output=True, text=True)
            run.reset_mock()
            run.return_value.stdout = json.dumps({'kind': 1, 'user': {'id': actor},
                                                 'text': 'https://debimate.jp/notes/example/'})
            self.assertEqual(posted_urls(actor), {'https://debimate.jp/notes/example'})
            run.assert_called_once_with(['nstr', 'timeline', '-n', '300', '--json'],
                                        check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
