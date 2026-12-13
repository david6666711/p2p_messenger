# VORTEX STUDIO 0.11 — Universal API Engine

Самостоятельная видеостудия: Python, Tkinter, FFmpeg, Cyberpunk UI, монтаж, анимация масштаба, плагины, AI Director, Media Hunter и логи. В этой ветке нет файлов мессенджера.

## Windows
Требуется Git, Python 3.11+ и FFmpeg. В CMD:
```cmd
git clone --depth 1 -b vortex-studio-pro --single-branch https://github.com/david6666711/p2p_messenger.git VortexStudioPro && cd VortexStudioPro && INSTALL.bat
```
Следующие запуски: START.bat. Перед редактором открывается Start Center: новый монтаж, AI Studio, открытие проекта, внешние API, плагины и диагностика. Большие кнопки и собственные графические иконки не требуют дополнительных библиотек. Обновление: git pull --ff-only origin vortex-studio-pro.

## Внешние API
Кнопка **API +** открывает Connection Center. Ключи хранятся в памяти; вставка из буфера и проверка соединения. Для Spotify нужны Client ID и Client Secret, для Fish Audio — API key и ID разрешённого голоса. Ключи можно задать переменными окружения PEXELS_API_KEY, PIXABAY_API_KEY, FREESOUND_API_KEY, YOUTUBE_API_KEY, SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, FISH_API_KEY.

- OpenRouter, OpenAI, Ollama: монтажный план и анализ кадров (с vision-моделью).
- Wikimedia Commons: видео, картинки, аудио без ключа, ограничение лицензий.
- Pexels / Pixabay: поиск и импорт видео/фото из разрешённых CDN, с атрибуцией.
- Freesound: поиск и импорт MP3-превью CC0/CC BY, только при подтверждении условий API (некоммерческое использование или коммерческая лицензия).
- YouTube Data API: поиск и открытие источника, без скачивания видео.
- Spotify Web API: поиск треков и ссылки, без скачивания и синхронизации музыки.
- Fish Audio: озвучка введённого текста с разрешённым voice ID; подтверждение возможной оплаты, импорт на дорожку диктора. Модель s3-pro-free по умолчанию (лимиты Fish Audio); платные s3-pro и drama-3 выбираются вручную. Проверка Fish Audio создаёт короткий тестовый MP3 после подтверждения. Voice ID Sarah можно подставить кнопкой.

AI STUDIO автоматически ищет по Commons и подключённым Pexels, Pixabay, Freesound. YouTube и Spotify используются только в ручном центре поиска. Сгенерированный текст диктора переносится в Connection Center. Никаких ключей в Git. Проверяйте условия сервисов, лицензии и права третьих лиц; атрибуция сохраняется в CREDITS.txt. Услуги могут иметь квоты и ограничения регистрации. Не отправляйте конфиденциальные медиа в облачные API.

## Документация
[Руководство](docs/GUIDE.md) · [Плагины](plugins/README.txt) · [История](CHANGELOG.md).
Логи: кнопка «Логи», папка logs. Тесты: python -m unittest discover -s tests.
Проект — прототип, не полный аналог Adobe Premiere/After Effects. OpenCV tracking, Whisper, Blender, ElevenLabs и многослойный композитинг пока не интегрированы. Живые запросы внешних сервисов и Windows требуют проверки.

## ChatGPT Connect / MCP (0.11 preview)
Запустите CONNECT_SETUP.bat для дополнительных зависимостей. Вход через официальный Sign in with ChatGPT, выбор моделей, использование плана при наличии разрешения. Отдельный приватный MCP-мост с локальными подтверждениями; настройка Secure MCP Tunnel требует своего workspace и ограниченного ключа туннеля. [Пошаговое руководство](docs/CHATGPT_MCP.md).
