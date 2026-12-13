# ChatGPT Connect / MCP — руководство (preview)

> При нескольких версиях Python установи зависимости командой `py -3.12 -m pip install -r requirements-connect.txt` и запускай студию через `py -3.12 studio.py`. Для MCP укажи тот же интерпретатор и фактическую папку проекта. [Установка](../README.md) · [Решение ошибок](TROUBLESHOOTING.md).

## Вход без API-ключа для ИИ-режиссёра

1. Запустите CONNECT_SETUP.bat (PyJWT, keyring и MCP SDK).
2. В Start Center или верхней панели откройте ChatGPT / MCP.
3. Continue with ChatGPT открывает официальный auth.openai.com. Войдите в подходящий аккаунт, разрешите использование плана. Выбор аккаунта и лимиты контролирует OpenAI.
4. После возврата в студию выберите модель из полученного списка, нажмите «Проверить», затем «Использовать в студии». В AI Studio и AI Director появится провайдер ChatGPT. Ключ в этом режиме не требуется. Анализ JPEG-кадров зависит от модели.
5. Если доступ к плану не предоставлен, используйте обычный API или Ollama. Оплата и лимиты плана/кредитов действуют отдельно от сторонних API. Это не доступ к истории чатов. Профили хранятся в системном хранилище паролей, при недоступности только в памяти. «Выйти локально» очищает локальные токены; для отзыва доступа к приложению откройте настройки ChatGPT.

Официальные документы:
https://developers.openai.com/siwc/token-sharing-open-source/sign-in
https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference
https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations

## MCP: управление из ChatGPT

Это отдельный способ подключения. Не публикуйте локальный порт в интернете. Используйте официальный Secure MCP Tunnel, доступность зависит от аккаунта и workspace. Туннель требует отдельного runtime API key с Tunnels Read + Use; он не является ключом для AI Director. Создайте туннель с правильной ассоциацией workspace в OpenAI Platform. Не присылайте ключи в чат. Установите официальный tunnel-client из https://github.com/openai/tunnel-client/releases/latest . Инструкция: https://developers.openai.com/api/docs/guides/secure-mcp-tunnels .

В студии включите MCP. Закройте окно настроек, чтобы запросы могли отображать локальное подтверждение. В CMD из фактической папки проекта (C:\VortexStudioPro ниже — пример, замени его своим путём), установив tunnel-client и настроив безопасную переменную окружения CONTROL_PLANE_API_KEY согласно официальной инструкции, выполните (замените TUNNEL_ID):

    tunnel-client init --sample sample_mcp_stdio_local --profile vortex-local --tunnel-id TUNNEL_ID --mcp-command "py -3.12 C:\VortexStudioPro\vortex_mcp.py"
    tunnel-client doctor --profile vortex-local --explain
    tunnel-client run --profile vortex-local

Если py отсутствует, используйте абсолютный путь к python.exe. Не вставляйте ключ в аргументы или файлы проекта. В ChatGPT Plugins нажмите плюс → Add custom MCP server → Connection: Tunnel → выберите созданный туннель → настройте доступ и установите плагин в свой workspace. Не публикуйте его в общий каталог. Начните новый чат и выберите плагин.

Инструменты: studio_status, list_media (имена и длительности), project_summary (таймлайн), propose_edit (предложение монтажа, затем локальное применение), request_export (локальный диалог), open_ai_studio. MCP не может выполнять произвольные команды, выбирать пути, читать произвольные файлы/логи, получать ключи, автоматически оплачивать запросы или экспортировать без участия пользователя. Все проектные запросы требуют локального разрешения. Выключите мост после работы.

Локальный stdio сервер использует временный loopback-порт и случайный токен, хранящийся в пользовательской папке, а не в репозитории. Дескриптор удаляется при штатном отключении; после аварии он бесполезен без работающего сервера. Не запускайте несколько экземпляров студии с MCP одновременно. Не открывайте порт наружу. Проверка MCP Inspector: npx @modelcontextprotocol/inspector@latest, выбрать STDIO, команда py, аргументы -3.12 и абсолютный путь к vortex_mcp.py.

Статус: код прототипа, сквозной OAuth и подключение туннеля требуют реального аккаунта и локальной проверки. Не подключено автоматически к текущему чату.

Локальные тесты (не требуют ключа): py -3.12 -m unittest discover -s tests -p test_chatgpt_connect.py. Проверяют обработку потока и отклонение неподдерживаемых/неодобренных действий.
