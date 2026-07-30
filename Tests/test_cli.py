# -*- coding: utf-8 -*-
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "Scripts"))

import external_merge_tools


class CliTests(unittest.TestCase):
    def _assert_dispatch(self, argv):
        with mock.patch.object(external_merge_tools, "register_app"), mock.patch.object(external_merge_tools, "dispatch_merge", return_value=0) as dispatch:
            with self.assertRaises(SystemExit) as result:
                external_merge_tools.main(argv)
        self.assertEqual(0, result.exception.code)
        dispatch.assert_called_once()
        self.assertEqual(("local", "base", "remote", "merged"), dispatch.call_args.args[:4])

    def test_plain_four_arguments_are_fork_merge(self):
        self._assert_dispatch(["local", "base", "remote", "merged"])

    def test_comma_packed_arguments_are_fork_merge(self):
        self._assert_dispatch(['"local","base","remote","merged"'])


if __name__ == "__main__":
    unittest.main()
