from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import random
import time

app = FastAPI()

BOARD_SIZE = 20
INITIAL_SNAKE_LENGTH = 3
TICK_INTERVAL_MS = 150 # Milliseconds for server-side game tick speed

class GameState(BaseModel):
    board_size: int
    snake: list[tuple[int, int]]
    food: tuple[int, int]
    direction: str # UP, DOWN, LEFT, RIGHT
    score: int
    game_over: bool
    last_updated: float # Timestamp of last state change

class Game:
    def __init__(self, board_size=BOARD_SIZE):
        self.board_size = board_size
        self.reset()

    def reset(self):
        # Snake starts near center, moving up. Head is at index 0 (topmost segment).
        self.snake = []
        head_x = self.board_size // 2
        # Head starts lower so it moves up into the visible board
        head_y = self.board_size // 2 + INITIAL_SNAKE_LENGTH - 1
        for i in range(INITIAL_SNAKE_LENGTH):
            self.snake.append((head_x, head_y - i)) # Builds snake upwards, head at (head_x, head_y) and tail extending downwards
            
        self.direction = 'UP'
        self.score = 0
        self.game_over = False
        self.food = self._generate_food()
        self.last_move_time = time.time()

    def _generate_food(self):
        while True:
            food_x = random.randint(0, self.board_size - 1)
            food_y = random.randint(0, self.board_size - 1)
            if (food_x, food_y) not in self.snake:
                return (food_x, food_y)

    def _get_next_head_position(self):
        head_x, head_y = self.snake[0]
        if self.direction == 'UP':
            return (head_x, head_y - 1)
        elif self.direction == 'DOWN':
            return (head_x, head_y + 1)
        elif self.direction == 'LEFT':
            return (head_x - 1, head_y)
        elif self.direction == 'RIGHT':
            return (head_x + 1, head_y)
        return head_x, head_y # Should not be reached

    def move(self):
        if self.game_over:
            return False

        new_head = self._get_next_head_position()
        head_x, head_y = new_head

        # Check for wall collision
        if not (0 <= head_x < self.board_size and 0 <= head_y < self.board_size):
            self.game_over = True
            return False

        # Check for self-collision (excluding the last segment which will move)
        # Note: if snake is just 1 segment, snake[:-1] is empty, so it won't collide with itself
        if len(self.snake) > 1 and new_head in self.snake[:-1]:
            self.game_over = True
            return False

        self.snake.insert(0, new_head) # Add new head

        # Check for food
        if new_head == self.food:
            self.score += 1
            self.food = self._generate_food()
            # Snake grows, so don't pop tail
        else:
            self.snake.pop() # Remove tail

        self.last_move_time = time.time()
        return True

    def get_state(self):
        return GameState(
            board_size=self.board_size,
            snake=self.snake,
            food=self.food,
            direction=self.direction,
            score=self.score,
            game_over=self.game_over,
            last_updated=self.last_move_time
        )

# Global game instance for a single-player game
current_game = Game()

@app.post("/new_game")
async def new_game():
    current_game.reset()
    return current_game.get_state()

@app.get("/game_state")
async def get_game_state():
    # Server-side game tick: if enough time has passed, move the snake
    if not current_game.game_over and (time.time() - current_game.last_move_time) * 1000 >= TICK_INTERVAL_MS:
        current_game.move()
    return current_game.get_state()

class MoveRequest(BaseModel):
    direction: str # UP, DOWN, LEFT, RIGHT

@app.post("/move")
async def move_snake(request: MoveRequest):
    # Update the intended direction, actual snake movement happens on next server tick
    if not current_game.game_over:
        # Validate direction to prevent immediate reversals
        current_dir = current_game.direction
        new_dir = request.direction
        valid_move = True
        if (current_dir == 'UP' and new_dir == 'DOWN') or \
           (current_dir == 'DOWN' and new_dir == 'UP') or \
           (current_dir == 'LEFT' and new_dir == 'RIGHT') or \
           (current_dir == 'RIGHT' and new_dir == 'LEFT'):
            valid_move = False

        if valid_move:
            current_game.direction = new_dir
            # Resetting the last_move_time ensures a quick response after a key press,
            # but the actual move still respects TICK_INTERVAL_MS for subsequent moves.
            current_game.last_move_time = time.time()
    return current_game.get_state()

# Serve index.html from the root path
@app.get("/", response_class=HTMLResponse)
async def read_root():
    # Ensure index.html is in the same directory as main.py
    try:
        with open("index.html", "r") as f:
            html_content = f.read()
        return html_content
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="index.html not found")

from fastapi.responses import HTMLResponse

@app.get("/", response_class=HTMLResponse)
def home():
    return open("index.html").read()
