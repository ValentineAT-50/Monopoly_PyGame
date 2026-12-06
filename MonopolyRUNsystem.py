import pygame
from pygame import *
init()

screen = display.set_mode((1535, 800))
display.set_caption('Monopoly')
clock = time.Clock()
FPS = 60

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (220, 50, 50)
BLUE = (50, 100, 220)
GREEN = (50, 200, 100)

background1 = image.load('monopoly-map.png')
background1 = pygame.transform.scale(background1, (1535, 800))

running = True
while running:
    clock.tick(FPS)  # обмеження кадрів за секунду

    for e in event.get():
        if e.type == QUIT:
            running = False

    screen.blit(background1, (0, 0))

    display.flip()

quit()