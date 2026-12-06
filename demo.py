import sys
import pygame


def show_menu(screen):
    W, H = screen.get_size()
    clock = pygame.time.Clock()

    # Шрифти
    title_font = pygame.font.SysFont("arial", 64, bold=True)
    btn_font = pygame.font.SysFont("arial", 32, bold=True)

    # Прямокутники кнопок по центру екрана
    play_btn = pygame.Rect(W // 2 - 120, H // 2 - 20, 240, 55)
    exit_btn = pygame.Rect(W // 2 - 120, H // 2 + 55, 240, 55)

    while True:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if play_btn.collidepoint(mouse_pos):
                    return  # Вихід із меню -> старт гри
                if exit_btn.collidepoint(mouse_pos):
                    pygame.quit()
                    sys.exit()

        # Фон
        screen.fill((0, 0, 0))

        # Заголовок
        title_surf = title_font.render("MONOPYGAME", True, (255, 251, 0))
        screen.blit(title_surf, title_surf.get_rect(center=(W // 2, H // 3)))

        # Малювання кнопок з підсвіткою при наведенні
        for rect, text, base_col, hover_col in [
            (play_btn, "ГРАТИ", (87, 173, 0), (255, 251, 0)),
            (exit_btn, "ВИЙТИ", (87, 173, 0), (255, 0, 0)),
        ]:
            color = hover_col if rect.collidepoint(mouse_pos) else base_col
            pygame.draw.rect(screen, color, rect, border_radius=12)
            txt_surf = btn_font.render(text, True, (0, 0, 0))
            screen.blit(txt_surf, txt_surf.get_rect(center=rect.center))

        pygame.display.flip()
        clock.tick(60)

if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((800, 600))
    pygame.display.set_caption("Монополія")

    show_menu(screen)

    print("Гра почалася!")