## 0.14 — Windows desktop controls

- Единые клавиши и контекстные меню текста, русская раскладка.
- Защита от перехвата Ctrl+V медиатекой в полях ввода.
- Контекстное меню медиа и системное меню Файл/Окно.
- Опциональный нативный drag-and-drop через tkinterdnd2.

## 0.13.1 — Source relevance

- Консервативный фильтр соответствия названий запросу.
- Подтверждение списка материалов до скачивания.
- Режим собственных видео для известных фан-эдитов и игровых заданий.

## 0.13 — Media dependency hotfix

- Separate Faster Whisper from optional media requirements to avoid blocking all installs on unavailable ONNX Runtime wheels.
- Per-package retry and pip check for other media libraries.
- Isolated Python 3.12 x64 Whisper setup with import checks.

## 0.13 — Discovery Engine

- Discovery Hub: новые открытые каталоги, ссылки и импорт CC0.
- Параллельный поиск стоков, дедупликация, ранжирование, диагностика.
- Опциональные HTTPX/Tenacity/Cachetools/RapidFuzz и отдельный набор медиабиблиотек.

## 0.12.1 — Media recovery

- Повторные запросы Commons и диагностика отказов фильтрации.
- Монтаж локальных исходников при недоступности стоков; пропуск неудачных скачиваний.
- Разделение больших профилей авторизации на небольшие записи OS keyring.

## 0.12 — Mini Studio & Player

- Отдельное компактное окно AI-производства, быстрые действия и статус.
- Тёмные выпадающие списки и улучшенные поля ввода.
- Системный / пользовательский видеоплеер, автозапуск после экспорта, просмотр после применения AI-плана.
- Восстановление авторизованного ChatGPT при запуске.

## 0.11 — ChatGPT Connect & Private MCP

- Official browser OAuth with PKCE, ID-token verification, model discovery and streamed Responses.
- Optional OS credential storage and refresh.
- Private stdio MCP bridge with local consent and scoped tools.
- CONNECT_SETUP.bat and configuration guide.

## 0.10.1 — Fish Audio Free

- S3 Pro Free по умолчанию, выбор платных моделей только вручную.
- Кнопка Sarah и проверка API коротким MP3.
- Никакого автоматического перехода на платную модель.

## 0.10 — Start Center

- Отдельное стартовое окно с шестью рабочими режимами и крупными иконками.
- Большая панель рабочих инструментов, графические иконки монтажа и экспорта.
- Открытие проекта прямо из стартового окна.

## 0.9 — Universal API Engine

- Независимая структура файлов в ветке vortex-studio-pro.
- Connection Center: Pexels, Pixabay, Freesound, YouTube, Spotify, Fish Audio.
- Дополнительные стоки в AI Studio и ручной синтез диктора.

## 0.8 — Diagnostics

- Папка logs, общий и тематические журналы с ротацией.
- Диагностика API, медиа, FFmpeg и ошибок интерфейса.
- Кнопка «Логи», маскирование ключей, исключение журналов из Git.

## 0.7 — AI Studio / Media Hunter

- Отдельная кнопка ◈ AI STUDIO в панели.
- Поиск видео, аудио и изображений Wikimedia Commons без ключа, ИИ-запросы, загрузка, импорт, журнал лицензий.
- Автопроизводство с проверкой API и подтверждением монтажного плана.

## 0.6 — Clipboard & API Hub

- Импорт видео из буфера, включая CF_HDROP на Windows.
- Вставка API-ключа, маскирование, статус проверки и запуск монтажа одной кнопкой.
- Тестовый запрос с уменьшенным лимитом ответа; повторная проверка после изменения настроек.

# История версий

## 0.5 — Cyberpunk Pro
- Вкладки монтажа, цвета, анимации, аудио и плагинов.
- Цветовые пресеты, ключевые кадры масштаба и примеры плагинов.

## 0.4 — Designer UI
- Новая тёмная компоновка интерфейса.

## 0.3 — OpenRouter
- OpenRouter как дополнительный AI-провайдер.

## 0.2 — AI Director
- OpenAI и Ollama, монтажные планы.

## 0.1
- Базовый монтаж, автомонтаж и экспорт MP4.
