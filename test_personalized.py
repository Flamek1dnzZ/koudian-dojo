import json
import unittest
from collections import Counter
from unittest.mock import patch

import curriculum
from dojo import Book


class PersonalizedPractice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pools={}
        for row in curriculum.catalog():
            pool=cls.pools.setdefault(row['topic'],[])
            if len(pool)<80:
                pool.append(row)

    def setUp(self):
        self.book=Book(':memory:')
        self.addCleanup(self.book.close)

    def record(self,row,ok):
        key=json.dumps(curriculum.position(row),sort_keys=True,separators=(',',':'))
        pick=row['best'] if ok else row['alternative']
        with self.book.db:
            self.book.db.execute('INSERT INTO attempts(position,pick,passed,source) VALUES(?,?,?,?)',
                                 (key,pick,int(ok),'分级题库'))

    def test_smaller_topic_with_higher_error_rate_gets_more_turns(self):
        a,b=self.pools['进张比较'],self.pools['攻防取舍']
        for i,row in enumerate(a[:50]):
            self.record(row,i>=5)
        for i,row in enumerate(b[:5]):
            self.record(row,i>=4)
        rows=a+b
        result=curriculum.select(rows,self.book,mode='针对弱项')
        self.assertEqual(result[0]['topic'],'攻防取舍')
        self.assertEqual(Counter(r['topic'] for r in result[:10]),{'进张比较':2,'攻防取舍':8})
        self.assertCountEqual([r['hand'] for r in result],[r['hand'] for r in a[50:]+b[5:]])

    def test_low_sample_and_successful_retry(self):
        a,b=self.pools['进张比较'],self.pools['二步牌效']
        self.record(a[0],False)
        for i,row in enumerate(b[:8]):
            self.record(row,i>=4)
        picks=curriculum.select(a+b,self.book,mode='针对弱项')
        self.assertEqual(picks[0]['topic'],'二步牌效')
        self.assertIn(a[1]['topic'],{r['topic'] for r in picks[:10]})
        self.record(a[0],True)
        picks=curriculum.select(a+b,self.book,mode='针对弱项')
        self.assertTrue(all(r['topic']=='二步牌效' for r in picks[:10]))
        self.assertNotIn(a[0],picks)

    def test_exhaustion_does_not_repeat_and_filters_still_apply(self):
        a,b=self.pools['进张比较'][:3],self.pools['攻防取舍'][:12]
        self.record(a[0],False)
        self.record(b[0],False)
        note={}
        picks=curriculum.select(a+b,self.book,mode='针对弱项',summary=note)
        self.assertEqual(Counter(r['topic'] for r in picks[:10]),{'进张比较':2,'攻防取舍':8})
        self.assertEqual(note['攻防取舍'],(1,1,8))
        self.assertIn('攻防取舍',curriculum.recommendation_note(note))
        filtered=curriculum.select(a+b,self.book,mode='针对弱项',topic='进张比较')
        self.assertCountEqual(filtered,a[1:])
        for row in a[1:]:
            self.record(row,True)
        self.assertFalse(curriculum.select(a+b,self.book,mode='针对弱项',topic='进张比较'))

    def test_no_wrong_attempts_and_same_hand_different_context(self):
        row=self.pools['攻防取舍'][0]
        other=dict(row,state=dict(row['state'],wall=row['state']['wall']-1))
        self.record(row,True)
        note={}
        self.assertEqual(curriculum.select([row,other],self.book,mode='针对弱项',summary=note),[other])
        self.assertFalse(note)
        self.assertIn('随机',curriculum.recommendation_note(note))

    def test_sparse_history_avoids_serializing_all_unseen_positions(self):
        rows=self.pools['进张比较']
        self.record(rows[0],False)
        with patch.object(curriculum.json,'dumps',wraps=json.dumps) as dump:
            result=curriculum.select(rows,self.book,mode='未做题')
        self.assertEqual(len(result),len(rows)-1)
        self.assertLessEqual(dump.call_count,1)
