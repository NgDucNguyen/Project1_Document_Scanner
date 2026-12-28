"""Kiểm tra nhãn/tách mẫu và bảo toàn lỗi khi chấm pilot tiếng Việt."""
from pathlib import Path
import random
import json
import tempfile
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/document_scanner'))
from tools.training import finetune_vietnamese as training


class VietnameseFinetuneTests(unittest.TestCase):
    def test_compacted_dataset_cannot_silently_train_with_missing_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'manifest.json').write_text(json.dumps({'complete':True,'compacted':True}),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'run-name'):
                training.train(folder,200,.0001)

    def test_compacted_dataset_keeps_saved_scores_and_requires_new_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'manifest.json').write_text(json.dumps({'complete':True,'compacted':True}),encoding='utf-8')
            (folder/'evaluation.json').write_text('saved evidence',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'rút gọn'):
                training.evaluate(folder)
            self.assertEqual((folder/'evaluation.json').read_text(encoding='utf-8'),'saved evidence')

    def test_validation_has_different_phrases_and_exact_mixing_ratio(self):
        a=training.sample_texts('train',288,random.Random(1))
        b=training.sample_texts('validation',72,random.Random(2))
        self.assertEqual(sum(r['category']=='focus' for r in a),48)
        self.assertEqual(sum(r['category']=='focus' for r in b),12)
        self.assertFalse({r['text'].casefold() for r in a}&{r['text'].casefold() for r in b})
        self.assertFalse(any('báo cáo thử việc' in r['text'].casefold() for r in a))

    def test_box_nfc_preserves_marks_in_training_label(self):
        label=training.box_text('thu\u031b\u0309',80,30)
        self.assertIn('ử 0 0 80 30 0\n',label)
        self.assertTrue(label.endswith('\t 0 0 80 30 0\n'))

    def test_score_counts_wrong_tone_instead_of_correcting_it(self):
        score=training.text_score('thử việc','thứ việc')
        self.assertEqual(score['char_errors'],1)
        self.assertEqual(score['word_errors'],1)
        self.assertEqual(training.aggregate([score])['cer'],1/8)


if __name__=='__main__':
    unittest.main()
