"""
Manual Screen - same as Testing Screen but state buttons force memory bits ON/OFF
"""
from screens.testing_screen import TestingScreen


class ManualScreen(TestingScreen):
    manual_mode = True
