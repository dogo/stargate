import unittest

from slug import slugify


class SlugTest(unittest.TestCase):
    def test_single_space_becomes_hyphen(self):
        self.assertEqual(slugify("Hello World"), "hello-world")


if __name__ == "__main__":
    unittest.main()
