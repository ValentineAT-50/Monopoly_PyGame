import pygame
from pygame import *
from random import *

pygame.init()
screen = pygame.display.set_mode((800, 600))
pygame.display.set_caption("Monopoly Pygame")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Arial", 20)
smallfont = pygame.font.SysFont("Arial", 20)

board_x = 800
board_y = 600
board_size = 600
corner = 75
cell = 50

pawn_pos = 0
steps_left = 0
step_timer = 0
STEP_DELAY = 200
pawn_color = (255, 0, 0)
dice = (0, 0)

def kubiki ():
    kubik1 = randint((1,6))
    kubik2 = randint((1,6))
    return kubik1, kubik2, kubik1 + kubik2, kubik1 == kubik2

