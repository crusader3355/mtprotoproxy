# Async MTProto Proxy #

> **Этот форк** ([изменения относительно апстрима](CHANGELOG.md)):
> корректная работа через **upstream SOCKS5** без глобального monkey-patch
> `socket.socket` (не ломает asyncio на Windows, совместимо с uvloop на Linux),
> нет утечки fd при ошибках SOCKS-connect, выделенный пул потоков для
> блокирующих connect(), circuit breaker на upstream (5 ошибок → пауза 60 c),
> весь вспомогательный трафик (маскировка bad-клиентов, обновление сертификата
> MASK_HOST, DNS) тоже идёт через SOCKS5, стартовая самопроверка SOCKS5
> (`SOCKS5 upstream check OK/FAILED`), пропуск определения внешнего IP в SOCKS-режиме,
> фикс Python 3.14 (`limit=None` в `asyncio.open_connection`).
> Быстрый старт с SOCKS5: заполните `SOCKS5_*` в *config.py*.
>
> **Автономная служба** (`--supervise`): тот же файл в режиме супервизора —
> запускает прокси дочерним процессом, следит за ним (fake-TLS проба каждые
> `WATCHDOG_INTERVAL` секунд) и перезапускает при отказах или падении.
> Установка службой на Windows: [scripts/install_service.bat](scripts/install_service.bat)
> (NSSM), на Linux — [scripts/mtprotoproxy.service](scripts/mtprotoproxy.service) (systemd).

Fast and simple to setup MTProto proxy written in Python.

## Starting Up ##
    
1. `git clone -b stable https://github.com/alexbers/mtprotoproxy.git; cd mtprotoproxy`
2. *(optional, recommended)* edit *config.py*, set **PORT**, **USERS** and **AD_TAG**
3. `docker-compose up -d` (or just `python3 mtprotoproxy.py` if you don't like Docker)
4. *(optional, get a link to share the proxy)* `docker-compose logs`

![Demo](https://alexbers.com/mtprotoproxy/install_demo_v2.gif)

## Channel Advertising ##

To advertise a channel get a tag from **@MTProxybot** and put it to *config.py*.

## Performance ##

The proxy performance should be enough to comfortably serve about 4 000 simultaneous users on
the VDS instance with 1 CPU core and 1024MB RAM.

## More Instructions ##

- [Running without Docker](https://github.com/alexbers/mtprotoproxy/wiki/Running-Without-Docker)
- [Optimization and fine tuning](https://github.com/alexbers/mtprotoproxy/wiki/Optimization-and-Fine-Tuning)

## Advanced Usage ##

The proxy can be launched:
- with a custom config: `python3 mtprotoproxy.py [configfile]`
- several times, clients will be automaticaly balanced between instances
- with uvloop module to get an extra speed boost
- with runtime statistics exported to [Prometheus](https://prometheus.io/)
