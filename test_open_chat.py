import unittest, os
from unittest.mock import patch
import assistant

class OpenChat(unittest.TestCase):
    def test_unseen_questions(self):
        facts={'soil':'Loam','other':'Limited facts','plan':'Inspect first','today':'0 mm'}
        d={'profile':{'mode':'Live'}}
        with patch.dict(os.environ,GEMINI_API_KEY='test'), patch.object(assistant,'facts',return_value=facts), patch.object(assistant,'generate_chat') as gen:
            for q,answer in [('Can I grow paddy in this soil?','Loam can support paddy if water retention is suitable.'),('What causes leaf curling?','Several causes are possible, including pests and heat.')]:
                gen.return_value={'answer':answer,'operational':False}
                self.assertEqual(assistant.explain(d,q)['text'],answer)
                self.assertIn(q,gen.call_args.args[0])
            gen.return_value={'answer':'Check the plan.','operational':True}
            self.assertIn('Inspect first',assistant.explain(d,'Should I water?')['text'])
            gen.side_effect=TimeoutError()
            self.assertIn('unavailable',assistant.explain(d,'Rain today?')['text'])

if __name__=='__main__': unittest.main()
