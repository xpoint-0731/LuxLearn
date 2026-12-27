"""练习回归测试：用内存模拟整库读写，不读取业务数据，不连接模型。"""
import json
from copy import deepcopy
from contextlib import nullcontext
from unittest import TestCase
from unittest.mock import patch

from backend import app, storage


POINT = "导数定义：导数是函数在某点的瞬时变化率。"
EXAMPLE = "例：已知 f(x)=x²，求 f′(1)。解：f′(1)=2"
AD = "这份是我整理的期末冲刺笔记，重点清晰，附有例题，适合考前一周复习。"
MODEL_REPLY = f"""【题1】
题型：选择题
题干：导数的含义是哪一项？
选项：A. 瞬时变化率 B. 面积 C. 平均值 D. 最大值
答案：A
知识点：导数
依据：{POINT}
解析：根据导数定义，导数表示瞬时变化率。
【题2】
题型：简答题
题干：请说明导数的含义。
答案：导数是函数在某点的瞬时变化率。
知识点：导数
依据：{POINT}
解析：导数描述了瞬时变化率。"""


class Practice(TestCase):
    def setUp(self):
        self.db = storage._seed()
        self.enterContext(patch.object(app, 'load_db', side_effect=lambda: deepcopy(self.db)))
        self.enterContext(patch.object(app, 'save_db', side_effect=lambda db: setattr(self, 'db', deepcopy(db))))
        # The v0.6 checkout reads and writes on the same transaction. Keep it in this fixture too.
        self.enterContext(patch.object(storage, 'sql', side_effect=lambda *_: nullcontext()))
        self.enterContext(patch.object(storage, 'read', side_effect=lambda _: app.load_db()))
        self.enterContext(patch.object(storage, 'write', side_effect=lambda _, db: app.save_db(db)))
        self.model = self.enterContext(patch.object(app, '_ai_call_model', side_effect=TimeoutError))

    def purchase(self, material=EXAMPLE, intro=AD):
        note = app.create_note(dict(uid='seller', title='期末复习', price=2, subject='高数',
                                    content=intro, practiceText=material))['note']
        self.note_id = note['id']
        tx = app.buy_note(self.note_id, {'uid': 'student'})
        self.assertTrue(app.pay_transaction(tx['tid'], {'uid': 'student'})['ok'])
        return note

    def generate(self):
        return app.quiz_generate({'uid': 'student', 'noteId': self.note_id})

    def grade(self, quiz, *answers):
        return app.quiz_grade(dict(uid='student', quizId=quiz['quizId'],
                                   answers={q['id']: a for q, a in zip(quiz['questions'], answers)}))

    def test_numbers(self):
        for ref, answer, verdict in [("f'(1)=2", '2', True), ("f'(1)=2", "f'(1)=20", False),
                                     ('2', '2.0', True), ('2', '−2', False), ('0', '0', True),
                                     ('-1/2', '-0.5', True), ('x=1/2', '1', False), ('1', '1/0', None),
                                     ('x=1或x=2', '2', None), ('2x+3', '3', None), ('2', '1+1', None)]:
            with self.subTest(ref=ref, answer=answer):
                self.assertIs(app._ai_grade_detail(dict(grade='calc', answer=ref), answer)['correct'], verdict)

    def test_grade_choice(self):
        for answer in ['A', 'a.', '（A）']:
            self.assertEqual(app._ai_norm_choice(answer), 'A')
        for answer in ['A或B', 'AB', 'bad', '']:
            self.assertEqual(app._ai_norm_choice(answer), '')

    def test_ad_is_not_a_question(self):
        self.purchase('', POINT)
        self.assertEqual(self.generate()['reason'], 'no_material')
        self.db['notes'][0].pop('hasPractice')
        self.db['notes'][0]['content'] = AD
        self.assertEqual(self.generate()['reason'], 'no_material')
        self.model.assert_not_called()
        self.assertFalse(self.db['quizzes'])

    def test_legacy_structured_text(self):
        self.purchase('', AD + '\n' + POINT + '\n例：已知 x=3，求平方。')
        self.db['notes'][0].pop('hasPractice')
        result = self.generate()
        self.assertEqual(len(result['questions']), 1)
        self.assertNotIn(AD, str(self.model.call_args))
        self.assertNotIn('x=3', str(self.model.call_args))
        self.assertIn(POINT, str(self.model.call_args))

    def test_sale_grade_and_redo(self):
        note = self.purchase()
        self.assertTrue(note['hasPractice'])
        self.assertNotIn('f′(1)', json.dumps(app.list_notes(), ensure_ascii=False))
        self.assertNotIn('practiceText', note)
        result = self.generate()
        self.model.assert_called_once()
        self.assertEqual(result['source'], 'note')
        self.assertIn('model_unavailable', result['quality']['reasons'])
        self.assertNotIn('answer', result['questions'][0])
        self.assertNotIn('解：', result['questions'][0]['stem'])
        self.assertFalse(self.grade(result, 'f′(1)=20')['results'][0]['correct'])
        self.assertEqual(len(self.db['wrongbook']['student']), 1)
        for _ in range(2):
            redo = app.quiz_redo({'uid': 'student'})
            self.assertEqual(redo['source'], 'redo')
            self.assertNotIn('answer', redo['questions'][0])
            self.assertEqual(redo['questions'][0]['grade'], 'calc')
            self.assertTrue(self.grade(redo, '2')['results'][0]['correct'])
        self.assertFalse(self.db['wrongbook']['student'])
        self.assertEqual(len(self.db['users']['student']['quizStudyDays']), 1)

    def test_manual_review(self):
        self.purchase('例：已知 f(x)=x²，求 f′(x)。解：f′(x)=2x')
        grade = self.grade(self.generate(), 'x+x')
        self.assertIsNone(grade['results'][0]['correct'])
        self.assertEqual(grade['coinReward'], 0)
        self.assertEqual(grade['weakPoints'], [])
        self.assertEqual(self.db['wrongbook']['student'], [])

    def test_evidence_is_required_for_every_question(self):
        self.purchase(POINT)
        self.model.side_effect = None
        self.model.return_value = MODEL_REPLY.replace(POINT, '颜色取决于光的波长。', 1)
        result = self.generate()
        self.assertEqual(result['source'], 'note')
        self.assertIn('off_note', result['quality']['reasons'])
        self.assertEqual(result['quality']['trace'], .5)

    def test_no_trace_does_not_pass_on_format_alone(self):
        questions = [dict(type='choice', stem=f'下列哪种颜色是选项{i}？', answer='A', kp='颜色',
                          explanation='蓝色是正确答案', options=['A. 蓝', 'B. 红', 'C. 黑', 'D. 白']) for i in range(4)]
        quality = app._ai_quiz_quality(questions, {'content': POINT})
        self.assertEqual(quality['score'], 70)
        self.assertIn('off_note', quality['reasons'])
        self.assertFalse(quality['pass'])

    def test_model_success(self):
        self.purchase(POINT)
        self.model.side_effect = None
        self.model.return_value = MODEL_REPLY
        result = self.generate()
        self.assertEqual(result['source'], 'ai', result['quality'])
        self.assertNotIn('evidence', result['questions'][0])
        grade = self.grade(result, 'A', '导数是函数在某点的瞬时变化率。')
        self.assertEqual(grade['correctCount'], 2)
        self.assertEqual(grade['results'][0]['evidence'], POINT)

    def test_invalid_material(self):
        for material in [AD, '例：已知 x=3，求平方。', 'a'*8001]:
            response = app.create_note(dict(uid='seller', title='高数', price=2, content=AD, practiceText=material))
            self.assertEqual(response.status_code, 400)
        self.assertFalse(self.db['notes'])

    def test_same_slot_different_questions(self):
        self.purchase()
        self.grade(self.generate(), '20')
        self.db['practiceTexts'][self.note_id] = '例：已知 f(x)=x²，求 f′(3)。解：f′(3)=6'
        self.grade(self.generate(), '20')
        self.assertEqual(len(self.db['wrongbook']['student']), 2)

    def test_read_only_and_ready_notes(self):
        self.purchase('')
        self.purchase(EXAMPLE)
        owned = app.get_me('student')['ownedNotes']
        self.assertEqual([n['hasPractice'] for n in owned], [True, False])
        self.assertNotIn(EXAMPLE, str(owned))

    def test_no_credit_for_length(self):
        result = app._ai_grade_detail({'grade': 'recite', 'answer': '产品生命周期'}, '这是一段无关的回答。' * 4)
        self.assertFalse(result['correct'])

    def test_rule_choices(self):
        self.purchase('\n'.join([POINT, '极限定义：当自变量趋近目标时函数值趋近的值。',
                                  '方差定义：随机变量与其均值之差的平方的期望。',
                                  '矩阵定义：由若干数按行与列排成的矩形数表。']))
        result = self.generate()
        self.assertEqual(result['questions'][0]['type'], 'choice')
        self.assertEqual(len(result['questions'][0]['options']), 4)
        self.assertIn('导数', result['questions'][0]['stem'])
