"""Visual identity: colors, fonts and layout of the interface."""
import pygame

# Surfaces
BG = (11, 16, 24)
MAP_BG = (15, 23, 33)
GRID = (23, 33, 46)
PANEL = (20, 29, 42)
CARD = (28, 40, 56)
CARD_HOVER = (38, 54, 74)
BORDER = (50, 68, 90)

# Text
TEXT = (232, 238, 246)
MUTED = (142, 160, 182)

# Meaning (each color is used for one idea only)
ACCENT = (78, 201, 176)      # defenders / confirm
GOLD = (245, 196, 94)        # selection / money / base
RED = (240, 98, 92)          # enemy / danger
BLUE = (104, 168, 255)       # towers
PURPLE = (178, 140, 255)     # heliport
MST = (104, 220, 120)
BRIDGE = (196, 154, 108)
PATH = (126, 142, 164)
ROAD = (48, 60, 76)
ROAD_EDGE = (74, 89, 108)
ROUTE = (255, 138, 76)

SOLDIER = {"infantry": (96, 220, 150), "sniper": (120, 170, 255), "artillery": (255, 160, 90)}
SOLDIER_NAME = {"infantry": "Infantería", "sniper": "Francotirador", "artillery": "Artillería"}
SOLDIER_LETTER = {"infantry": "I", "sniper": "F", "artillery": "A"}
MACHINE_NAME = {"tank": "Tanque", "truck": "Camión", "robot": "Robot"}

# Layout (logical 1280 x 720; pygame.SCALED resizes it to the window)
HUD = pygame.Rect(0, 0, 1280, 72)
MAP = pygame.Rect(16, 88, 900, 496)
LOG = pygame.Rect(16, 596, 900, 108)
SIDE = pygame.Rect(928, 88, 336, 616)

_cache = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _cache:
        _cache[key] = pygame.font.SysFont("segoeui,dejavusans,arial", size, bold=bold)
    return _cache[key]
