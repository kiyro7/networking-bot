# Описание
Данный проект реализует функционал для знакомства пользователей бота между собой с целью создания новых полезных связей  
В боте реализованы:
- регистрация и удаления профиля
- поиск людей по интересам
- просмотр совпадений
- еженедельные напоминания
- просмотр статистики использования бота

# Технологии
- FastAPI
- python-telegram-bot
- MongoDB

# Запуск
`docker-compose up`

# Взаимодействие
- тг бот

## Просмотр БД
- пользователи: `http://localhost:8000/users`
- теги: `http://127.0.0.1:8000/tags`
- лайки: `http://127.0.0.1:8000/likes`
- пользователи, отключившие напоминание: `http://localhost:8000/user_reminder_of`

### Просмотр статистики
- статистика тегов: `http://localhost:8000/tags_stat`
- количество анкет пользователей: `http://localhost:8000/users_count`
- количество ежедневных пользователей: `http://localhost:8000/users_daily`
- статистика по лайкам/метчам пользователей: `http://localhost:8000/users_stat`

### Другие эндпоинты
- рассылка сообщения выбраным пользователям: `http://localhost:8000/broadcast`
- удаление пользователя по id: `http://localhost:8000/del_user/<user_id>`

### Ручной просмотр содержимого БД:
  - `docker exec -it networking-bot-mongo-1 mongosh`
  - `use tg_networking_bot`
  - `show collections`

(- запуск тестов: `docker exec -it networking-bot-bot-1 env PYTHONPATH=/app pytest -v`)


# Description
This project implements functionality for the bot users to meet each other in order to create new valuable connections  
The bot provides:
- Registration and profile deletion
- Searching for people based on interests
- Viewing matches
- Weekly reminders
- Viewing bot usage statistics

# Technologies
- FastAPI
- python-telegram-bot
- MongoDB

# Launch
`docker-compose up`

# Interaction
- Telegram bot

## Database Viewing
- Users: `http://localhost:8000/users`
- Tags: `http://127.0.0.1:8000/tags`
- Likes: `http://127.0.0.1:8000/likes`
- Users who turned off weekly notification: `http://localhost:8000/user_reminder_of`

### Statistics Viewing
- Tag statistics: `http://localhost:8000/tags_stat`
- Number of user profiles: `http://localhost:8000/users_count`
- Number of daily users: `http://localhost:8000/users_daily`
- User likes/matches statistics: `http://localhost:8000/users_stat`

### Other endpoints
- Broadcast message to selected users: `http://localhost:8000/broadcast`
- Delete user by id: `http://localhost:8000/del_user/<user_id>`

### Manual database content viewing:
  - `docker exec -it networking-bot-mongo-1 mongosh`
  - `use tg_networking_bot`
  - `show collections`

(- Run tests: `docker exec -it networking-bot-bot-1 env PYTHONPATH=/app pytest -v`)
