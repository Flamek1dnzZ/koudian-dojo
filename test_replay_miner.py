import tempfile
import unittest
from pathlib import Path
import training
import replay_miner as miner
from dojo import FIELDS, Lesson


class ReplayMiner(unittest.TestCase):
    def test_observation_does_not_change_training(self):
        seen=[]
        one=training.run_batch(training.fresh(),4)
        two=training.run_batch(training.fresh(),4,observe=lambda *args: seen.append(args))
        self.assertEqual(one,two)
        self.assertGreater(len(seen),10)
        h,g,rows,ready,seat,wall,pick=seen[0]
        self.assertIn(pick,h)
        self.assertEqual(seat,0)
        self.assertEqual(len(h),14)

    def test_restart_and_checkpoint_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.sqlite3'
            target=training.run_batch(training.fresh(),6)
            mid=training.run_batch(training.fresh(),3)
            self.assertEqual(miner.replay(path,mid,target,2),(2,0))
            self.assertEqual(miner.replay(path,mid,target,2),(4,3))
            rows=list(miner.verified_rows(path))
            self.assertTrue(rows)
            for state,pick in rows:
                self.assertLessEqual(set(state),set(FIELDS))
                self.assertIn(pick,Lesson(state).hand)
            self.assertEqual(miner.replay(path,mid,target,6),(6,6))
            self.assertEqual(miner.replay(path,mid,target,1),(6,6))
            first=list(miner.indexed_rows(path,after=0,limit=2))
            later=list(miner.indexed_rows(path,after=first[-1][0],limit=100))
            self.assertEqual([(s,p) for _,s,p in first+later],list(miner.verified_rows(path)))
            self.assertFalse(set(i for i,_,_ in first)&set(i for i,_,_ in later))

    def test_false_checkpoint_never_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.sqlite3'
            target=training.run_batch(training.fresh(),3)
            mid=training.run_batch(training.fresh(),2)
            mid['wins']+=1
            with self.assertRaises(ValueError):
                miner.replay(path,mid,target,3)
            self.assertEqual(list(miner.verified_rows(path)),[])
