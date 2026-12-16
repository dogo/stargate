import unittest

from wordcount import count_words


class CountTest(unittest.TestCase):
    def test_counts_words(self):
        self.assertEqual(count_words("a b a")["a"], 2)


if __name__ == "__main__":
    unittest.main()
