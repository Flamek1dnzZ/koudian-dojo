import tempfile
import unittest
from unittest.mock import patch
import threading
from pathlib import Path
from training import *

class Training(unittest.TestCase):
    def test_independent(self):
        from evaluate_policy import held_out
        with patch('evaluate_policy.game',wraps=game) as calls:
            metrics=held_out(BASE,2)
        self.assertEqual(metrics['delta'],0)
        self.assertEqual(metrics['wins'],metrics['base_wins'])
        self.assertEqual(metrics['deal_ins'],metrics['base_deal_ins'])
        self.assertEqual([x.args[0] for x in calls.call_args_list],[-200001]*5+[-200002]*5)
    def test_paired_controls(self):
        with patch('training.game',wraps=game) as calls:
            metrics=evaluate(BASE,9)
        self.assertEqual(metrics['wins'],metrics['base_wins'])
        self.assertEqual(metrics['deal_ins'],metrics['base_deal_ins'])
        self.assertEqual(metrics['delta'],0)
        self.assertEqual(calls.call_count,9+3)

    def test_safe_recovery(self):
        import training
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            status=root/'training_status.json'
            model=root/'policy.json'
            stop=root/'pause.flag'
            with patch.multiple(training,ROOT=root,STATUS=status,MODEL=model,STOP=stop), patch('sys.argv',['training.py','--recover','--games','1']):
                state=run_batch(fresh(),2)
                save(model,state)
                save(status,dict(mode='检查失败',games=2))
                stop.touch()
                main()
                self.assertTrue(stop.exists())
                self.assertEqual(restore(model),state)
                stop.unlink()
                save(status,dict(mode='已停止',games=2))
                main()
                self.assertEqual(restore(model),state)
                save(status,dict(mode='检查失败',games=2))
                main()
                self.assertEqual(restore(model),run_batch(state,1))
                self.assertEqual(json.loads(status.read_text(encoding='utf8'))['mode'],'已停止')

    @unittest.skipUnless(os.name=='nt','Windows 文件共享行为')
    def test_reader_releases_status(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'training_status.json'
            save(p,dict(games=8))
            with p.open('rb') as reader:
                timer=threading.Timer(.08,reader.close)
                timer.start()
                try:
                    save(p,dict(games=16))
                finally:
                    timer.join()
            self.assertEqual(json.loads(p.read_text())['games'],16)

    def test_locked_state_is_not_a_failed_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            model=Path(d)/'policy.json'
            save(model,fresh())
            with patch('training.os.replace',side_effect=PermissionError('busy')),patch('training.time.sleep'):
                with self.assertRaises(PermissionError):
                    save(model,dict(games=99))
                self.assertEqual(restore(model),fresh())
                with patch('builtins.print') as notice:
                    self.assertFalse(publish_status(dict(games=8),Path(d)/'status.json'))
                    notice.assert_called_once()
            self.assertTrue(publish_status(dict(games=16),Path(d)/'status.json'))

    def test_repeat(self):
        for seed in range(4):
            a=game(seed,BASE,True)
            self.assertEqual(a,game(seed,BASE,True))
            self.assertEqual(sum(a[0]),0)
            self.assertTrue(a[1])
    def test_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'policy.json'
            state=fresh()
            run_batch(state,6)
            save(f,state)
            self.assertEqual(state,restore(f))
            self.assertNotEqual(state['weights'],BASE)
            run_batch(state,1)
            other=fresh()
            run_batch(other,7)
            self.assertEqual(state,other)
    def test_safety(self):
        self.assertEqual(features([0,5],0,[[],[],[]],[True]*3)[-1],0)
        self.assertGreater(features([0,5],5,[[],[],[]],[True]*3)[-1],0)
