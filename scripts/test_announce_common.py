import contextlib
import datetime as dt
import io
import subprocess
import unittest
from unittest.mock import call, patch

import bsky_announce as ba
import msky_announce
import mstdn_announce
import nstr_announce


class MainTests(unittest.TestCase):
    def setUp(self):
        # 実際の CLI・サイト・git には触れず、候補選定と投稿直前の分岐を通す。
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        self.run = self.stack.enter_context(patch('announce_common.subprocess.run'))
        self.sleep = self.stack.enter_context(patch('announce_common.time.sleep'))
        self.today = dt.datetime.now(ba.JST).date()
        self.items = [self.item('notes', '新しい題名', 'new')]
        self.rss = self.stack.enter_context(patch.object(ba, 'rss_items', return_value=self.items))
        self.window = self.stack.enter_context(patch.object(ba, 'window', return_value=('base', 'head')))
        self.titles = self.stack.enter_context(patch.object(ba, 'published_titles', return_value=set()))
        self.topics = self.stack.enter_context(patch.object(ba, 'topics_added', return_value=[]))
        self.latest = self.stack.enter_context(patch.object(ba, 'weeknotes_latest', return_value=[]))
        self.live = self.stack.enter_context(patch.object(ba, 'is_live', return_value=True))
        self.done = set()
        for module in (msky_announce, mstdn_announce, nstr_announce):
            self.stack.enter_context(patch.object(module, 'me', return_value='self'))
            self.stack.enter_context(patch.object(module, 'posted_urls', return_value=self.done))

    def item(self, kind, title, slug, date=None):
        return {'kind': kind, 'title': title, 'url': f'https://debimate.jp/{kind}/{slug}/',
                'date': date or self.today}

    def invoke(self, module=msky_announce, *args):
        with patch('sys.argv', ['announce', *args]):
            return module.main()

    def test_all_clients_refuse_entire_batch_above_max(self):
        self.items.append(self.item('post', '別の題名', 'other'))
        for module in (msky_announce, mstdn_announce, nstr_announce):
            with self.subTest(client=module.__name__):
                self.assertEqual(self.invoke(module, '--max', '1'), 1)
        self.run.assert_not_called()
        self.sleep.assert_not_called()

    def test_skip_posted_duplicate_and_unpublished_before_counting_max(self):
        self.items.extend([
            self.item('notes', '重複', 'new'), self.item('notes', '投稿済み', '%E9%A1%8C'),
            self.item('post', '未公開', 'pending'),
        ])
        self.done.add('https://debimate.jp/notes/題')
        self.live.side_effect = lambda url: not url.endswith('/pending/')
        self.assertEqual(self.invoke(msky_announce, '--max', '1'), 0)
        self.run.assert_called_once_with(['msky', 'post', '技術ノート：新しい題名\nhttps://debimate.jp/notes/new/'], check=True)
        self.sleep.assert_not_called()

    def test_each_client_uses_its_dry_run_without_delay(self):
        self.items.append(self.item('post', '別の題名', 'other'))
        for module, command, flags in (
            (msky_announce, 'msky', ['--dry-run']),
            (mstdn_announce, 'mstdn', ['--dry-run']),
            (nstr_announce, 'nstr', ['--dry-run', '--json']),
        ):
            with self.subTest(client=command):
                self.run.reset_mock()
                self.assertEqual(self.invoke(module, '--dry-run'), 0)
                self.assertEqual(self.run.call_args_list, [
                    call([command, 'post', *flags, module.post_text(c['kind'], c['title'], c['url'])], check=True)
                    for c in self.items
                ])
        self.sleep.assert_not_called()

    def test_actual_posts_keep_five_second_interval(self):
        self.items.append(self.item('post', '別の題名', 'other'))
        for module, command in ((msky_announce, 'msky'), (mstdn_announce, 'mstdn'), (nstr_announce, 'nstr')):
            with self.subTest(client=command):
                self.run.reset_mock()
                self.sleep.reset_mock()
                self.assertEqual(self.invoke(module, '--max', '2'), 0)
                self.assertEqual(self.run.call_args_list, [
                    call([command, 'post', module.post_text(c['kind'], c['title'], c['url'])], check=True)
                    for c in self.items
                ])
                self.sleep.assert_called_once_with(5)

    def test_recent_includes_backdated_publications_and_weeknotes(self):
        self.items.extend([
            self.item('post', '昨日', 'yesterday', self.today - dt.timedelta(days=1)),
            self.item('ml', '公開した古い題名', 'backdated', self.today - dt.timedelta(days=30)),
            self.item('notes', '古い題名', 'old', self.today - dt.timedelta(days=30)),
        ])
        self.titles.return_value = {'公開した古い題名'}
        self.topics.return_value = [self.item('weeknotes', '今週の話', 'topic')]
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(self.run.call_count, 4)
        start = dt.datetime.combine(self.today - dt.timedelta(days=1), dt.time(), ba.JST)
        self.window.assert_called_once_with(start, None)
        self.titles.assert_called_once_with('base', 'head')
        self.topics.assert_called_once_with('base', 'head')

    def test_yesterday_and_since_date_windows(self):
        for mode in ('yesterday', 'since'):
            with self.subTest(mode=mode):
                self.window.reset_mock()
                self.assertEqual(self.invoke(msky_announce, '--mode', mode, '--date', '2026-01-02'), 0)
                start = dt.datetime(2026, 1, 2, tzinfo=ba.JST)
                end = dt.datetime(2026, 1, 3, tzinfo=ba.JST) if mode == 'yesterday' else None
                self.window.assert_called_once_with(start, end)

    def test_latest_selects_one_per_requested_kind(self):
        self.items.append(self.item('notes', '古い題名', 'old'))
        self.latest.return_value = [self.item('weeknotes', '今週の話', 'topic')]
        self.assertEqual(self.invoke(msky_announce, '--mode', 'latest', '--kinds', 'notes,weeknotes'), 0)
        self.assertEqual(self.run.call_count, 2)
        self.latest.assert_called_once_with()
        self.window.assert_not_called()

    def test_weeknotes_only_does_not_fetch_rss(self):
        self.assertEqual(self.invoke(msky_announce, '--kinds', 'weeknotes'), 0)
        self.rss.assert_not_called()
        self.run.assert_not_called()

    def test_history_failure_does_not_post(self):
        for module in (msky_announce, mstdn_announce, nstr_announce):
            with self.subTest(client=module.__name__):
                module.posted_urls.side_effect = subprocess.CalledProcessError(4, 'history')
                with self.assertRaises(subprocess.CalledProcessError):
                    self.invoke(module)
        self.run.assert_not_called()

    def test_invalid_kind_and_missing_since_date_do_not_post(self):
        for args in (('--kinds', 'unknown'), ('--mode', 'since')):
            with self.subTest(args=args), self.assertRaises(SystemExit) as error:
                self.invoke(msky_announce, *args)
            self.assertEqual(error.exception.code, 2)
        self.run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
