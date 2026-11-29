"""Process ownership, cleanup and serialization checks. No real Prism launch."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import prism_runtime as runtime


class NativeRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.prism = self.root/'Prism.exe'
        self.record = {'pid':123, 'path':str(self.prism), 'start_filetime':'100'}

    def session(self, state):
        session = runtime.NativeSession(self.prism, self.root/'run.pzc', 'ole', None)
        session.journal = self.root/'active.json'
        session.journal.write_text('{}', encoding='utf-8')
        session.owner_path.write_text(json.dumps(state), encoding='utf-8')
        session.process = Mock()
        session.process.poll.return_value = 0
        session.process.returncode = 0
        return session

    def test_pid_reuse_or_different_executable_is_not_same_process(self):
        self.assertTrue(runtime.same_identity(self.record, self.record))
        for change in ({'start_filetime':'101'}, {'pid':124}, {'path':str(self.root/'Other.exe')}):
            self.assertFalse(runtime.same_identity(self.record, {**self.record, **change}))

    def test_preexisting_or_other_application_never_gets_closed(self):
        for state in ({'owned':self.record, 'baseline':[self.record]},
                      {'owned':{**self.record, 'path':str(self.root/'Other.exe')}, 'baseline':[]}):
            session = self.session(state)
            with patch.object(runtime, 'ProcessHandle') as process_handle, self.assertRaises(RuntimeError):
                session.finish(success=False)
            process_handle.assert_not_called()
            self.assertTrue(session.journal.exists())
            self.assertEqual(json.loads(session.report_path.read_text())['status'], 'cleanup_failed')

    def test_graceful_exit_is_verified_and_not_terminated(self):
        session = self.session({'owned':self.record, 'baseline':[]})
        handle = Mock()
        handle.exited.return_value = True
        with patch.object(runtime, 'ProcessHandle', return_value=handle):
            result = session.finish(success=True)
        handle.terminate.assert_not_called()
        handle.close.assert_called_once()
        self.assertEqual(result['status'], 'clean')
        self.assertFalse(result['forced'])
        self.assertFalse(session.journal.exists())

    def test_hung_owned_worker_is_reclaimed_on_error(self):
        session = self.session({'owned':self.record, 'baseline':[]})
        handle = Mock()
        handle.exited.side_effect = [False, True]
        with patch.object(runtime, 'ProcessHandle', return_value=handle) as factory:
            result = session.finish(success=False)
        factory.assert_called_once_with(self.record)
        handle.terminate.assert_called_once()
        self.assertTrue(result['native_exited'])
        self.assertTrue(result['forced'])

    def test_unconfirmed_ownership_stops_with_journal_and_no_process_close(self):
        session = self.session({'phase':'ownership_unconfirmed', 'baseline':[], 'owned':None})
        with patch.object(runtime, 'ProcessHandle') as factory, self.assertRaisesRegex(RuntimeError, 'unconfirmed'):
            session.finish(success=False)
        factory.assert_not_called()
        self.assertTrue(session.journal.exists())

    def test_unfinished_cleanup_blocks_a_new_launch(self):
        session = runtime.NativeSession(self.prism, self.root/'new.pzc', 'ole', None)
        session.journal = self.root/'active.json'
        session.journal.write_text('{"owner_record":"previous-run"}', encoding='utf-8')
        with patch.object(runtime.subprocess, 'Popen') as launch, self.assertRaisesRegex(RuntimeError, 'unfinished cleanup'):
            session.start()
        launch.assert_not_called()
        self.assertTrue(session.journal.exists())


if __name__ == '__main__':
    unittest.main()
