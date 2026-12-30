import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from integrations.browser_resume import queue

class ResumeTests(unittest.TestCase):
    def test_exclusion_only_specific_slot(self):
        block=queue.ux.UX
        f=[{'skill_id':block,'trial':i} for i in (1,2,3)]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'qwen'/f'{block}-3').mkdir(parents=True)
            self.assertEqual([x['trial'] for x in queue.unstarted(f,'qwen',block,{('qwen',f'{block}-1')},p)],[2])
            self.assertEqual([x['trial'] for x in queue.unstarted(f,'venus',block,{('qwen',f'{block}-1')},p)],[1,2,3])
    def test_partial_slot_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'muse'/'.work-interrupted').mkdir(parents=True)
            with self.assertRaises(ValueError): queue.unstarted([], 'muse',queue.ux.UX,set(),p)
    def test_invalid_exclusion_refused(self):
        with self.assertRaises(ValueError): queue.parse_exclusions(['muse:other-1'])
        valid=f'muse:{queue.ux.UX}-1'
        self.assertEqual(queue.parse_exclusions([valid]),{('muse',f'{queue.ux.UX}-1')})
        with self.assertRaises(ValueError): queue.parse_exclusions([valid,valid])
    def test_original_root_must_be_unused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);block=queue.ux.UX
            self.assertIsNone(queue.assert_unused(p,{}, {},ux_root=True))
            (p/block/'muse'/'partial').mkdir(parents=True)
            with patch.object(queue.ux,'plan',return_value=([],{},{})),patch.object(queue.c,'manifest',return_value={'models':{}}),patch.object(queue.c,'compare',return_value={'models':{'muse':{'verified_records':0}}}):
                with self.assertRaises(ValueError): queue.assert_unused(p,{'models':{}},{},ux_root=True)
    def test_report_refuses_overlapping_roots(self):
        from integrations.browser_resume.report import combine
        with self.assertRaises(ValueError): combine(*(['same']*14))
