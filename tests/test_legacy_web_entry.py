from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.research_web import find_platform, launch_research_web


class LegacyEntryTests(unittest.TestCase):
    def test_explicit_platform_is_checked_and_arguments_are_forwarded(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);(root/'scripts').mkdir()
            script=root/'scripts/run_platform.py';script.write_text('pass',encoding='utf-8')
            with patch('app.research_web.os.environ',{'RESEARCH_PLATFORM_ROOT':str(root)}),patch('app.research_web.subprocess.call',return_value=0) as run:
                self.assertEqual(find_platform(),root.resolve())
                with self.assertRaises(SystemExit) as finished:launch_research_web(['--web','--port','8780','--no-browser'])
                self.assertEqual(finished.exception.code,0)
                self.assertEqual(run.call_args.args[0][2:5],['--port','8780','--no-browser'])
                self.assertNotIn('--web', run.call_args.args[0])

    def test_bad_explicit_platform_is_not_replaced_silently(self):
        with patch('app.research_web.os.environ',{'RESEARCH_PLATFORM_ROOT':'missing-platform'}):
            with self.assertRaises(FileNotFoundError):find_platform()


if __name__=='__main__':unittest.main()
