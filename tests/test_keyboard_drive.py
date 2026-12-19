import unittest

from isaac.keyboard_drive import command_from_keys


class KeyboardDriveMappingTests(unittest.TestCase):
    def test_wasd_and_space_acceleration(self):
        self.assertEqual(command_from_keys({"W", "A"}), (0.15, 0.35))
        self.assertEqual(command_from_keys({"S", "D", "SPACE"}), (-0.3, -0.35))

    def test_opposing_keys_and_space_alone_stop(self):
        self.assertEqual(command_from_keys({"W", "S", "A", "D", "SPACE"}), (0.0, 0.0))
        self.assertEqual(command_from_keys({"SPACE"}), (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
