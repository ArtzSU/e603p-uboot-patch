# e603p-uboot-patch

<img width="447" height="447" alt="image" src="img/E603P.png" />

Снимает лимит чтения 32 МиБ в вендорском U-Boot читалки **Topjoy E603P** (RK3326, Android 11, 5.76″ e-ink 920×680).
После этого в режиме Loader читается весь eMMC: полный бэкап и рут через Magisk делаются без вскрытия корпуса.

Модель на задней крышке: «Model: E603». Устройство встречается и под другими брендами.
Проверено на одном экземпляре 01.12.2026. Всё, что ниже, вы делаете на свой риск.

## Проблема

В режиме Loader (`adb reboot loader`) U-Boot отдаёт `0xCC` вместо данных для всего, что лежит дальше сектора 65536 (32 МиБ).
Поэтому `boot` (сектор 51200, 40 МиБ), `super` и всё остальное снимаются битыми.

Это не secure boot. Лимит задаёт одна инструкция в `rkusb_read_sector`, и её нужно заменить: `b.ls` → `b`.
Идея взята из [DorianRudolph/pinenotes](https://github.com/DorianRudolph/pinenotes): у PineNote тот же вендорский U-Boot.

## Подходит ли ваше устройство

    adb shell getprop ro.product.device       # E603P
    adb shell getprop ro.board.platform       # rk3326
    adb shell getprop ro.build.display.id     # проверено на WT576US20251023

## Файлы

| Файл | sha256 |
|---|---|
| `uboot_orig_E603.img` — стоковый U-Boot | `dae85ec2c6d7bcf92a08e48ddf5cfd52444a454554d29ec9f6487bb6afcce8a5` |
| `uboot_patched_E603.img` — с патчем | `792f60664c674ffa2849994a52b669b5a61835b3da3de349b28e8a30fd75a0be` |
| `patch_uboot.py` — делает патч из вашего собственного дампа | |

## Что нужно

- `adb`;
- [rkdeveloptool](https://github.com/rockchip-linux/rkdeveloptool). Собирается командой `./autogen.sh && ./configure && make && sudo make install`, нужны dev-пакеты libusb-1.0 и libudev.

## Применение

```bash
adb reboot loader
sudo rkdeveloptool ld                              # должна появиться строка с Loader
sudo rkdeveloptool ppt                             # uboot должен быть на 00004000 (16384)

sudo rkdeveloptool rl 16384 8192 uboot_mine.img    # ваш бэкап U-Boot (лежит ниже 32 МиБ, читается целиком)
sha256sum uboot_mine.img
```

**Хеш совпал с `dae85ec2…`:** у вас та же прошивка, можно шить готовый образ.
```bash
sudo rkdeveloptool wl 16384 uboot_patched_E603.img
sudo rkdeveloptool rl 16384 8192 check.img && cmp uboot_patched_E603.img check.img   # тишина = ок
sudo rkdeveloptool rd
```

**Хеш не совпал:** у вас другая сборка. Чужой U-Boot **не шейте**, патчите свой:
```bash
python3 patch_uboot.py uboot_mine.img uboot_mine_patched.img
```
Скрипт сам находит нужное место и пересчитывает CRC32 и SHA256 заголовка. Если место не найдено однозначно, он откажется работать.
Дальше всё как выше, только с `uboot_mine_patched.img`.

Если `cmp` что-то вывел, **не перезагружайтесь**. Сначала верните свой бэкап: `wl 16384 uboot_mine.img`.

## Дальше

Теперь в Loader читается всё: `sudo rkdeveloptool rl <LBA> <секторов> файл.img`, адреса берите из `ppt`.
Первым делом снимите полный бэкап и храните его. Стоковой прошивки E603P в открытом доступе нет.

Рут: снять `boot` (`rl 51200 81920 boot.img`) → пропатчить в Magisk → `wl 51200 magisk_patched-*.img`.

## Откат

В Loader: `sudo rkdeveloptool wl 16384 uboot_mine.img`.

## Лицензия

`patch_uboot.py` — MIT. Образы U-Boot — производные от U-Boot (GPL-2.0).
