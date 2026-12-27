"""文件可读性判定测试。"""

import unittest

from nodebyte.workspace.hints import (
    ARCHIVE,
    CONVERT,
    DIRECT,
    TOOL,
    VISION,
    annotate,
    classify,
    classify_with_content,
    manifest,
    prompt_block,
    unreadable,
)


class ClassifyTest(unittest.TestCase):
    def test_文本直读(self):
        for name in ('a.md', 'b.py', 'c.json', 'd.csv', 'e.yaml', 'f.sh', 'g.svg'):
            self.assertTrue(classify(name).readable_directly, name)

    def test_办公文档要转换(self):
        self.assertEqual(classify('报告.PDF').mode, CONVERT)
        self.assertEqual(classify('表格.xlsx').reader, 'sheet')
        self.assertEqual(classify('幻灯片.pptx').reader, 'ppt')

    def test_图片走视觉(self):
        self.assertEqual(classify('shot.png').mode, VISION)
        self.assertEqual(classify('shot.JPG').mode, VISION)

    def test_压缩包先解(self):
        for name in ('a.zip', 'b.tar', 'c.gz', 'app.apk'):
            self.assertEqual(classify(name).mode, ARCHIVE, name)

    def test_二进制要工具(self):
        self.assertEqual(classify('x.db').reader, 'sqlite')
        self.assertEqual(classify('lib.so').reader, 'hexdump')
        self.assertEqual(classify('font.woff2').reader, 'fonttools')

    def test_未知类型不假装能读(self):
        hint = classify('weird.qqq')
        self.assertFalse(hint.readable_directly)
        self.assertEqual(hint.reader, 'file')

    def test_扩展名骗人靠魔数兜底(self):
        self.assertTrue(classify('fake.txt').readable_directly)
        self.assertFalse(classify_with_content('fake.txt', b'%PDF-1.7').readable_directly)

    def test_没有扩展名(self):
        self.assertFalse(classify('Makefile2').readable_directly)


class ManifestTest(unittest.TestCase):
    def test_清单统计(self):
        data = manifest(['a.md', 'b.png', 'c.zip', 'd.py'])
        self.assertEqual(data['total'], 4)
        self.assertEqual(data['direct'], 2)
        self.assertEqual(data['blocked'], 2)

    def test_只列禁读项(self):
        items = unreadable(['a.md', 'b.pdf'])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['path'], 'b.pdf')

    def test_提示词块给出工具名(self):
        block = prompt_block(annotate(['报告.pdf', '图.png', '代码.py']))
        self.assertIn('报告.pdf', block)
        self.assertIn('pdf', block)
        self.assertIn('vision', block)
        self.assertNotIn('代码.py', block)
        self.assertIn('不要据此编造原文', block)

    def test_全部可读时块为空(self):
        self.assertEqual(prompt_block(annotate(['a.md', 'b.json'])), '')

    def test_超量截断(self):
        many = [f'f{i}.png' for i in range(60)]
        block = prompt_block(annotate(many), limit=10)
        self.assertIn('另有 50 个', block)

    def test_带大小(self):
        data = manifest(['a.png'], {'a.png': 1234})
        self.assertEqual(data['items'][0]['size'], 1234)


if __name__ == '__main__':
    unittest.main()
