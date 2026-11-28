"""거북이의 별빛 배달 / Starlight Courier.
실행: python game.py (Python 3 + Tk 필요, 외부 패키지 불필요)
수업의 Turtle, 함수, 조건문, 반복문을 활용한 수집/회피 게임.
"""
import math
import random
import time
import turtle

# 숫자를 바꾸며 난이도를 조정할 수 있는 설정값
WIDTH, HEIGHT = 960, 720
LEFT, RIGHT, BOTTOM, TOP = -430, 430, -245, 230
HOME = (0, -192)
HOME_RADIUS = 49
TARGET, CAPACITY, TIME_LIMIT = 12, 3, 75.0
PLAYER_SPEED, DASH_SPEED = 220, 540
DASH_DURATION, DASH_COOLDOWN = 0.22, 3.0
BG, FIELD, MINT = '#101d32', '#172b43', '#74efc5'
GOLD, CORAL, WHITE = '#ffd36b', '#ff7e91', '#edf4ff'
FONT = 'Arial'

screen = None
keys = set()
state = 'title'
player = hud = overlay = notice = None
stars, enemies, particles = [], [], []
score = cargo = 0
lives = 3
remaining = TIME_LIMIT
cooldown = dash_left = invincible = 0.0
notice_left = 0.0
last_time = 0.0
last_hud = None
facing = (0, 1)
best = 0  # 현재 실행 중의 최고 기록, 파일에 저장하지 않음


def make_pen():
    pen = turtle.Turtle(visible=False)
    pen.speed(0)
    pen.penup()
    return pen


def write(pen, x, y, text, size=16, color=WHITE, align='center', bold=False):
    pen.goto(x, y)
    pen.color(color)
    pen.write(text, align=align, font=(FONT, size, 'bold' if bold else 'normal'))


def rectangle(pen, x, y, w, h, color):
    pen.goto(x, y)
    pen.color(color)
    pen.begin_fill()
    pen.pendown()
    for length in (w, h, w, h):
        pen.forward(length)
        pen.left(90)
    pen.end_fill()
    pen.penup()


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def level():
    return min(3, 1 + score // 4)


def delivery_points(count):
    """별의 개수만 누적. 만재 보너스 때문에 승리 조건이 흐려지지 않게 함."""
    return count


def random_star_position():
    # 기지/플레이어/다른 별과 겹치는 위치를 피한다.
    for _ in range(200):
        point = (random.randint(-392, 392), random.randint(-125, 200))
        others = [s.position() for s in stars if s.isvisible()]
        if distance(point, HOME) > 115 and distance(point, player.position()) > 70:
            if all(distance(point, p) > 60 for p in others):
                return point
    return (random.randint(-390, 390), 190)


def build_scene():
    pen = make_pen()
    rectangle(pen, -456, -266, 912, 518, '#24425a')
    rectangle(pen, -452, -262, 904, 510, FIELD)
    rng = random.Random(42)  # 장식만 고정. 게임 속 별은 매번 새로 배치.
    for _ in range(55):
        pen.goto(rng.randint(-420, 420), rng.randint(-235, 225))
        pen.dot(rng.choice([2, 3]), '#34516a')
    pen.goto(*HOME)
    pen.dot(106, '#294c58')
    pen.dot(92, '#31695f')
    pen.dot(71, '#244e4d')
    write(pen, 0, -200, 'HOME', 15, MINT, bold=True)
    write(pen, -447, 305, 'STARLIGHT COURIER', 23, WHITE, 'left', True)
    write(pen, 444, 310, 'TURTLE GRAPHICS', 11, MINT, 'right')
    write(pen, 0, -301, 'MOVE  Arrow keys / WASD       DASH  Space       PAUSE  P', 13, '#b1c5d8')
    write(pen, 0, -331, 'Collect stars, return HOME. Deliver 12 before time runs out.', 12, '#7e9ab6')


def register_shapes():
    vertices = []
    for i in range(10):
        angle = math.radians(90 + i * 36)
        radius = 13 if i % 2 == 0 else 6
        vertices.append((math.cos(angle) * radius, math.sin(angle) * radius))
    screen.register_shape('star', tuple(vertices))
    screen.register_shape('hunter', ((0, 18), (15, 7), (12, -12), (0, -18), (-12, -12), (-15, 7)))


def hide_objects():
    for obj in stars + enemies:
        obj.hideturtle()
    for obj, _ in particles:
        obj.clear()
    particles.clear()


def show_message(message, color=MINT):
    global notice_left
    notice.clear()
    write(notice, 0, -282, message, 13, color, bold=True)
    notice_left = 1.7


def show_overlay(title, lines, footer):
    overlay.clear()
    rectangle(overlay, -322, -137, 644, 304, BG)
    write(overlay, 0, 102, title, 30, MINT, bold=True)
    for i, line in enumerate(lines):
        write(overlay, 0, 48 - i * 35, line, 16)
    write(overlay, 0, -105, footer, 15, GOLD, bold=True)


def draw_hud(force=False):
    global last_hud
    display = (score, cargo, lives, math.ceil(remaining), math.ceil(cooldown), level(), state)
    if not force and display == last_hud:
        return
    last_hud = display
    hud.clear()
    write(hud, -444, 266, f'DELIVERED  {score:02d}/{TARGET}', 15, GOLD, 'left', True)
    write(hud, -190, 266, f'BAG  {cargo}/{CAPACITY}', 15, MINT, 'left', True)
    write(hud, -30, 266, f'LIFE  {lives}', 15, CORAL, 'left', True)
    write(hud, 110, 266, f'TIME  {math.ceil(remaining):02d}', 15, WHITE, 'left', True)
    write(hud, 444, 266, f'LV {level()}  DASH ' + ('READY' if cooldown <= 0 else str(math.ceil(cooldown))), 13, '#b1c5d8', 'right')


def start_game():
    global state, score, cargo, lives, remaining, cooldown, dash_left, invincible, facing, notice_left
    if state not in ('title', 'won', 'lost'):
        return
    hide_objects()
    keys.clear()
    overlay.clear()
    notice.clear()
    state, score, cargo, lives = 'playing', 0, 0, 3
    remaining, cooldown, dash_left, invincible = TIME_LIMIT, 0, 0, 1.2
    facing, notice_left = (0, 1), 0
    player.goto(*HOME)
    player.setheading(90)
    player.showturtle()
    for star in stars:
        star.goto(*random_star_position())
        star.showturtle()
    for enemy, pos in zip(enemies, [(-360, 180), (360, 180), (-370, -40), (370, -40)]):
        enemy.goto(*pos)
    enemies[0].showturtle()
    enemies[1].showturtle()
    draw_hud(True)
    show_message('Collect up to 3 stars, then return HOME.')


def set_key(key, down):
    if down:
        keys.add(key)
    else:
        keys.discard(key)


def dash():
    global cooldown, dash_left
    if state == 'playing' and cooldown <= 0:
        cooldown, dash_left = DASH_COOLDOWN, DASH_DURATION
        show_message('DASH! You are safe while dashing.')


def pause():
    global state
    if state == 'playing':
        state = 'paused'
        keys.clear()
        hide_objects()
        player.hideturtle()
        show_overlay('PAUSED', ['Take a breath.', 'The timer is stopped.'], 'Press P to resume')
    elif state == 'paused':
        state = 'playing'
        overlay.clear()
        keys.clear()
        player.showturtle()
        for star in stars:
            star.showturtle()
        for enemy in enemies[:level() + 1]:
            enemy.showturtle()


def focus_lost(event):
    keys.clear()
    if state == 'playing':
        pause()


def finish(won):
    global state, best
    state = 'won' if won else 'lost'
    keys.clear()
    hide_objects()
    player.hideturtle()
    notice.clear()
    best = max(best, score)
    reason = 'All 12 stars are home!' if won else ('No lives left.' if lives <= 0 else 'Time is up.')
    show_overlay('DELIVERY COMPLETE!' if won else 'TRY AGAIN',
                 [reason, f'Delivered  {score}/{TARGET}     Best this session  {best}',
                  f'Time left  {math.ceil(remaining)}s'], 'Enter / R  Play again      Esc  Quit')
    draw_hud(True)


def burst(position, color):
    # 작은 원을 잠깐 보여 주고 없애는 피드백. 외부 이미지 없이 Turtle만 사용.
    dot = make_pen()
    dot.goto(position)
    dot.dot(43, color)
    particles.append([dot, 0.12])


def update(dt):
    global score, cargo, lives, remaining, cooldown, dash_left, invincible, facing, notice_left
    if state != 'playing':
        return
    remaining = max(0, remaining - dt)
    cooldown = max(0, cooldown - dt)
    dash_left = max(0, dash_left - dt)
    invincible = max(0, invincible - dt)
    notice_left = max(0, notice_left - dt)
    if notice_left == 0:
        notice.clear()
    for item in particles[:]:
        item[1] -= dt
        if item[1] <= 0:
            item[0].clear()
            particles.remove(item)
    dx = int(bool(keys & {'Right', 'd', 'D'})) - int(bool(keys & {'Left', 'a', 'A'}))
    dy = int(bool(keys & {'Up', 'w', 'W'})) - int(bool(keys & {'Down', 's', 'S'}))
    if dx or dy:
        length = math.hypot(dx, dy)
        facing = (dx / length, dy / length)  # 대각선 속도를 일정하게 보정
    if dx or dy or dash_left > 0:
        speed = DASH_SPEED if dash_left > 0 else PLAYER_SPEED
        x = min(RIGHT, max(LEFT, player.xcor() + facing[0] * speed * dt))
        y = min(TOP, max(BOTTOM, player.ycor() + facing[1] * speed * dt))
        player.goto(x, y)
        player.setheading(math.degrees(math.atan2(facing[1], facing[0])))
    player.color('#d2fff2' if dash_left > 0 else MINT)
    if invincible > 0 and int(invincible * 12) % 2:
        player.hideturtle()
    else:
        player.showturtle()

    for star in stars:
        if cargo < CAPACITY and player.distance(star) < 27:
            cargo += 1
            star.hideturtle()
            star.goto(*random_star_position())
            star.showturtle()
            show_message('BAG FULL! Return HOME.' if cargo == CAPACITY else f'Star collected! Bag {cargo}/{CAPACITY}', GOLD)
    if cargo > 0 and player.distance(HOME) < HOME_RADIUS:
        score = min(TARGET, score + delivery_points(cargo))
        cargo = 0
        burst(HOME, '#a5f4cf')
        show_message(f'Delivery saved! {score}/{TARGET}', MINT)
        if score >= TARGET:
            finish(True)
            return

    for i, enemy in enumerate(enemies):
        if i >= level() + 1:
            continue
        enemy.showturtle()
        ex, ey = enemy.position()
        px, py = player.position()
        # 기지 내부에는 들어오지 못하므로 잠깐 숨을 돌릴 수 있다.
        gap = max(1, distance((ex, ey), (px, py)))
        speed = 72 + level() * 13 + i * 6
        nx, ny = ex + (px - ex) / gap * speed * dt, ey + (py - ey) / gap * speed * dt
        if distance((nx, ny), HOME) >= 83:
            enemy.goto(nx, ny)
        enemy.setheading(enemy.towards(player))
        if player.distance(enemy) < 29 and invincible <= 0 and dash_left <= 0:
            lives -= 1
            cargo = 0
            player.goto(*HOME)
            invincible = 1.5
            show_message('Ouch! Bag lost. Delivered stars are safe.', CORAL)
            if lives <= 0:
                finish(False)
                return
            break  # 한 프레임에서 여러 번 피해를 받지 않게 함
    if remaining <= 0:
        finish(False)
    draw_hud()


def tick():
    global last_time
    now = time.perf_counter()
    dt = min(now - last_time, 0.05)  # 창이 멈춘 뒤 위치가 갑자기 튀는 현상 방지
    last_time = now
    try:
        update(dt)
        screen.update()
        screen.ontimer(tick, 16)
    except turtle.Terminator:
        pass


def main():
    global screen, player, hud, overlay, notice, last_time
    screen = turtle.Screen()
    screen.setup(WIDTH, HEIGHT)
    screen.title('Starlight Courier - Turtle Graphics')
    screen.bgcolor(BG)
    screen.tracer(0)
    register_shapes()
    build_scene()
    player = turtle.Turtle('turtle')
    player.penup()
    player.shapesize(1.35)
    player.color(MINT)
    player.goto(*HOME)
    player.setheading(90)
    for _ in range(6):
        star = turtle.Turtle('star', visible=False)
        star.penup()
        star.color(GOLD)
        stars.append(star)
    for _ in range(4):
        enemy = turtle.Turtle('hunter', visible=False)
        enemy.penup()
        enemy.color(CORAL)
        enemies.append(enemy)
    hud, notice, overlay = make_pen(), make_pen(), make_pen()
    draw_hud(True)
    show_overlay('STARLIGHT COURIER',
                 ['Collect stars. Deliver them HOME.', 'Carry 3 at once. Deliver 12 in 75 seconds.',
                  'Avoid hunters. Use Space to dash!'], 'Press ENTER to start')
    for key in ['Left', 'Right', 'Up', 'Down', 'w', 'a', 's', 'd', 'W', 'A', 'S', 'D']:
        screen.onkeypress(lambda k=key: set_key(k, True), key)
        screen.onkeyrelease(lambda k=key: set_key(k, False), key)
    screen.onkeypress(start_game, 'Return')
    screen.onkeypress(start_game, 'r')
    screen.onkeypress(start_game, 'R')
    screen.onkeypress(dash, 'space')
    screen.onkeypress(pause, 'p')
    screen.onkeypress(pause, 'P')
    screen.onkeypress(screen.bye, 'Escape')
    screen.getcanvas().winfo_toplevel().bind('<FocusOut>', focus_lost)
    screen.listen()
    last_time = time.perf_counter()
    tick()
    screen.mainloop()


if __name__ == '__main__':
    main()
