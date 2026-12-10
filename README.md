# LumenShot

Современное, лёгкое Windows-приложение для скриншотов, аннотаций и экранных инструментов (0% CPU в простое в трее).

## Скачать для Windows
👉 **[Скачать LumenShot_Setup.exe (v1.0.1)](https://github.com/SeregaSHTOPOR/LumenShot/releases/latest/download/LumenShot_Setup.exe)**

*(Полноценный установщик: выбор языка, стиля, автозапуска, видео-инструкция и чистое удаление через «Параметры Windows → Приложения»)*

## Основные возможности
- **Быстрый захват**: гарантированный перехват `PrintScreen` у «Ножниц» Windows, умное автовыделение окон, повтор последней области (`Ctrl+Shift+R`), копирование `#HEX` (`C`).
- **Редактор**: Карандаш, Линия, Стрелка (инверсия направления нажатием колёсика СКМ!), **20 геометрических фигур** (контур/заливка `F`, `Shift` — ровно), **280+ стикеров** (штампы, комиксы, эмодзи, поиск, масштаб колёсиком), встроенная **HSV / HEX палитра**, Маркер, Текст и Текст на плашке, Размытие, Нумерация шагов `①②③`, Прожектор (`S`), выбор/перемещение/удаление (`V`, `Delete`).
- **Умные действия**: Закрепить поверх окон (`Ctrl+T`), Офлайн OCR (`Ctrl+O`), Сканер QR (`Ctrl+Q`), **Запись области в MP4 / GIF / WebP / APNG / AVI** с выбором формата и FPS в настройках (`Ctrl+R`), Скриншот с прокруткой (`Ctrl+L`), Студийное оформление Beautify (`B`), Водяной знак, Drag & Drop мини-превью и История последних 30 снимков.
- **Экранные инструменты поверх всех окон**: Линейка (`Ctrl+Alt+R`), Лупа 2×–16× (`Ctrl+Alt+M`), Транспортир (`Ctrl+Alt+G`), Пипетка (`Ctrl+Alt+C`).
- **5 полностью перерисованных стилей + 20 акцентных цветов + 20 языков**: *Modern Dark*, *Liquid Glass (macOS/iOS)*, *Скевоморфизм*, *Cyberpunk*, *Стимпанк (Steampunk)*.

## Сборка из исходников
```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
build_installer.bat
```
Готовый установщик появится в `dist\LumenShot_Setup.exe`.

## Примечание про Windows SmartScreen

LumenShot — бесплатное приложение с полностью открытым исходным кодом и прозрачной автоматической сборкой в GitHub Actions. Поскольку установщик пока не имеет платной цифровой подписи (Code Signing), при первом запуске Windows SmartScreen может показать окно *«Система Windows защитила ваш компьютер»*. Чтобы установить программу, нажмите **«Подробнее» → «Выполнить в любом случае»**.

> **Note:** LumenShot is open-source and built transparently via GitHub Actions. Because the installer is currently unsigned, Windows SmartScreen may show an *"Unrecognized app"* prompt on first run — click **More info → Run anyway** to proceed.

## Privacy Policy

LumenShot is an offline-first desktop application. This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

## License

Released under the [MIT License](LICENSE).
