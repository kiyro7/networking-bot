# Запуск
`docker-compose up`

# Взаимодействие
- тг бот
- просмотр пользователей: `http://localhost:8000/users`
- просмотр тегов: `http://127.0.0.1:8000/tags`
- просмотр лайков: `http://127.0.0.1:8000/likes`
- просмотр взаимных лайков: `http://127.0.0.1:8000/mutual_likes`
- запуск тестов: `docker exec -it networking-bot-bot-1 env PYTHONPATH=/app pytest -v`
- ручной просмотр содержимого бд:
  - `docker exec -it networking-bot-mongo-1 mongosh`
  - `use tg_networking_bot`
  - `show collections`

# Выкат в прод:
- поменять интервал поиска метчей (`scheduler.add_job(check_and_save_mutual_likes, "interval", seconds=5)`) в `bot/main.py`
- поменять `REPEAT_INTERVAL_MINUTES` в `bot/matching_service.py`

# Launch
`docker-compose up`

# Interaction
- Telegram bot
- view users: `http://localhost:8000/users`
- view tags: `http://127.0.0.1:8000/tags`
- view likes: `http://127.0.0.1:8000/likes`
- view mutual likes: `http://127.0.0.1:8000/mutual_likes`
- run tests: `docker exec -it networking-bot-bot-1 env PYTHONPATH=/app pytest -v`
- manual view of the database contents:
  - `docker exec -it networking-bot-mongo-1 mongosh`
  - `use tg_networking_bot`
  - `show collections`
