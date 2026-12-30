import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from integrations.browser_boot import queue


class BootTests(unittest.TestCase):
    def exercise(self, side_effect, expected_calls, expected_error=None):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = {'skill_id':queue.ux.UX,'trial':1}
            model = Mock(inference_started=0, calls=[])
            with patch.object(queue.transport,'record_browser',side_effect=side_effect(model,root,f)) as rec:
                if expected_error:
                    with self.assertRaises(RuntimeError):
                        queue.boot_record(root,{},'muse',f,{},model,None)
                else:
                    self.assertEqual(queue.boot_record(root,{},'muse',f,{},model,None),{'status':'pass'})
                self.assertEqual(rec.call_count,expected_calls)

    def test_pre_ready_only(self):
        self.exercise(lambda *_:[RuntimeError('Premature VM shutdown during DISTIL_READY'),{'status':'pass'}],2)

    def test_second_boot_failure_stops(self):
        self.exercise(lambda *_:[RuntimeError('Premature VM shutdown during DISTIL_READY')]*2,2,True)

    def test_query_not_retried(self):
        self.exercise(lambda *_:[RuntimeError('Premature VM shutdown during DISTIL_QUERY')],1,True)

    def test_started_inference_not_retried(self):
        def factory(model,root,f):
            def fail(*args,**kw):
                model.inference_started+=1
                raise RuntimeError('Premature VM shutdown during DISTIL_READY')
            return fail
        self.exercise(factory,1,True)

    def test_partial_not_retried(self):
        def factory(model,root,f):
            def fail(*args,**kw):
                (root/'muse'/'.work-partial').mkdir(parents=True)
                raise RuntimeError('Premature VM shutdown during DISTIL_READY')
            return fail
        self.exercise(factory,1,True)

    def test_report_overlap(self):
        from integrations.browser_boot.report import combine
        with self.assertRaises(ValueError):
            combine(*(['same']*16))
