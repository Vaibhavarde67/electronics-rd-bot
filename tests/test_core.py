import tempfile
import unittest
from pathlib import Path
from bot.core import choose_candidate,generate_post,render_image

class CoreTests(unittest.TestCase):
    def test_duplicate_filter(self):
        import hashlib
        url='https://example.com/a'
        story_id=hashlib.sha256(url.encode()).hexdigest()[:16]
        self.assertIsNone(choose_candidate([{'url':url,'category':'electronics_and_embedded','published':'today'}],
            [{'story_id':story_id,'status':'published'}]))
    def test_offline_render(self):
        post=generate_post({},offline=True)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'post.jpg'
            render_image(post,path)
            self.assertTrue(path.exists())
            from PIL import Image
            self.assertEqual(Image.open(path).size,(1080,1350))

if __name__ == '__main__': unittest.main()
