# Запуск
`docker-compose up`

# Взаимодействие
- тг бот

## Просмотр БД
- пользователи: `http://localhost:8000/users`
- теги: `http://127.0.0.1:8000/tags`
- лайки: `http://127.0.0.1:8000/likes`

### Просмотр статистики
- статистика тегов: `http://localhost:8000/tags_stat`
- количество анкет пользователей: `http://localhost:8000/users_count`
- количество ежедневных пользователей: `http://localhost:8000/users_daily`
- статистика по лайкам/метчам пользователей: `http://localhost:8000/users_stat`

### Ручной просмотр содержимого БД:
  - `docker exec -it networking-bot-mongo-1 mongosh`
  - `use tg_networking_bot`
  - `show collections`

(- запуск тестов: `docker exec -it networking-bot-bot-1 env PYTHONPATH=/app pytest -v`)

# ~~Выкат в прод:~~ (сделано)
- увеличить `REPEAT_INTERVAL_MINUTES` в `bot/matching_service.py`

# Launch
`docker-compose up`

# Interaction
- Telegram bot

## Database Viewing
- Users: `http://localhost:8000/users`
- Tags: `http://127.0.0.1:8000/tags`
- Likes: `http://127.0.0.1:8000/likes`

### Statistics Viewing
- Tag statistics: `http://localhost:8000/tags_stat`
- Number of user profiles: `http://localhost:8000/users_count`
- Number of daily users: `http://localhost:8000/users_daily`
- User likes/matches statistics: `http://localhost:8000/users_stat`

### Manual database content viewing:
  - `docker exec -it networking-bot-mongo-1 mongosh`
  - `use tg_networking_bot`
  - `show collections`

(- Run tests: `docker exec -it networking-bot-bot-1 env PYTHONPATH=/app pytest -v`)
