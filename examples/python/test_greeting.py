import unittest

from greeting import greet


class GreetingTests(unittest.TestCase):
    def test_greeting(self):
        self.assertEqual(greet("Sam"), "Hello, Sam!")
