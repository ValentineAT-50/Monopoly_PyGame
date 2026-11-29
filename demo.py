from pygame import *
import sys

# ==================== 1. ІНІЦІАЛІЗАЦІЯ ТА ВІКНО ====================
init()
WIDTH, HEIGHT = 800, 600
screen = display.set_mode((WIDTH, HEIGHT))
display.set_caption("Демо Pygame")
clock = time.Clock()
FPS = 60

# ==================== 2. КОЛЬОРИ (RGB) ====================
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (220, 50, 50)
BLUE = (50, 100, 220)
GREEN = (50, 200, 100)

# ==================== 3. ШРИФТ І ВИВІД ТЕКСТУ ====================
font.init()
my_font = font.SysFont("Arial", 22)

def draw_text(text, x, y, color=BLACK):
    surface = my_font.render(text, True, color)
    screen.blit(surface, (x, y))

# ==================== 4. ПРОСТІ ФІГУРИ ====================
def draw_shapes():
    draw.rect(screen, BLUE, Rect(50, 400, 60, 60))       # прямокутник
    draw.circle(screen, GREEN, (200, 430), 30)           # коло
    draw.line(screen, BLACK, (300, 400), (360, 460), 4)  # лінія
    draw.polygon(screen, RED, [(420, 460), (450, 400), (480, 460)])  # трикутник

# ==================== 5. ГРАВЕЦЬ, ЩО РУХАЄТЬСЯ КЛАВІАТУРОЮ ====================
player = Rect(100, 100, 50, 50)
player_speed = 5

def move_player(keys):
    if keys[K_LEFT] or keys[K_a]:
        player.x -= player_speed
    if keys[K_RIGHT] or keys[K_d]:
        player.x += player_speed
    if keys[K_UP] or keys[K_w]:
        player.y -= player_speed
    if keys[K_DOWN] or keys[K_s]:
        player.y += player_speed

# ==================== 6. ОБ'ЄКТ, ЩО СЛІДУЄ ЗА МИШКОЮ ====================
circle_pos = [400, 200]
circle_radius = 20
# ==================== 7. ПЕРЕВІРКА ЗІТКНЕННЯ (COLLISION) ====================
target = Rect(600, 100, 60, 60)

def check_collision():
    return player.colliderect(target)
# ==================== 8. ГОЛОВНИЙ ЦИКЛ ГРИ ====================
running = True
while running:
    clock.tick(FPS)  # обмеження кадрів за секунду

    for e in event.get():
        if e.type == QUIT:
            running = False
        if e.type == MOUSEMOTION:
            circle_pos = list(e.pos)
        if e.type == KEYDOWN and e.key == K_ESCAPE:
            running = False

    keys = key.get_pressed()
    move_player(keys)

    screen.fill(WHITE)

    draw_shapes()
    draw.rect(screen, BLUE, player)
    draw.rect(screen, RED if check_collision() else GREEN, target)
    draw.circle(screen, BLACK, circle_pos, circle_radius)

    draw_text("Стрілки / WASD — рух блоком", 10, 10)
    draw_text("Мишка — кружечок слідує за курсором", 10, 35)
    draw_text("Зіткнення!" if check_collision() else "", 10, 60, RED)

    display.flip()  # оновлення екрану

quit()
sys.exit()