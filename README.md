# LumenShot

Современное, лёгкое Windows-приложение для скриншотов, аннотаций и экранных инструментов (0% CPU в простое в трее).

## Скачать для Windows
👉 **[Скачать LumenShot_Setup.exe (v1.0.0)](https://github.com/SeregaSHTOPOR/LumenShot/releases/latest/download/LumenShot_Setup.exe)**

*(Полноценный установщик: выбор языка, стиля, автозапуска, видео-инструкция и чистое удаление через «Параметры Windows → Приложения»)*

## Основные возможности
- **Быстрый захват**: гарантированный перехват `PrintScreen` у «Ножниц» Windows, умное автовыделение окон, повтор последней области (`Ctrl+Shift+R`), копирование `#HEX` (`C`).
- **Редактор**: Карандаш, Линия, Стрелка (инверсия направления нажатием колёсика СКМ!), Прямоугольник/Эллипс (контур и заливка `F`), Маркер, Текст и Текст на плашке, Размытие, Нумерация шагов `①②③`, Прожектор (`S`), выбор/перемещение/удаление фигур (`V`, `Delete`).
- **Умные действия**: Закрепить поверх окон (`Ctrl+T`), Офлайн OCR (`Ctrl+O`), Сканер QR (`Ctrl+Q`), Запись области в GIF/MP4 (`Ctrl+R`), Скриншот с прокруткой (`Ctrl+L`), Студийное оформление Beautify (`B`), Водяной знак, Drag & Drop мини-превью и История последних 30 снимков.
- **Экранные инструменты поверх всех окон**: Линейка (`Ctrl+Alt+R`), Лупа 2×–16× (`Ctrl+Alt+M`), Транспортир (`Ctrl+Alt+G`), Пипетка (`Ctrl+Alt+C`).
- **5 полностью перерисованных стилей + 20 акцентных цветов + 20 языков**: *Modern Dark*, *Liquid Glass (macOS/iOS)*, *Скевоморфизм*, *Cyberpunk*, *Стимпанк (Steampunk)*.

## Сборка из исходников
```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
build_installer.bat
```
Готовый установщик появится в `dist\LumenShot_Setup.exe`.

## Code Signing Policy

Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

- **Committers and Reviewers:** [SeregaSHTOPOR](https://github.com/SeregaSHTOPOR)
- **Approvers:** [SeregaSHTOPOR](https://github.com/SeregaSHTOPOR)
- **Build & Distribution:** Official Windows installers (`LumenShot_Setup.exe`) are built via GitHub Actions from this repository and distributed through GitHub Releases.

## Privacy Policy

LumenShot is an offline-first desktop application. This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

## License

Released under the [MIT License](LICENSE).
