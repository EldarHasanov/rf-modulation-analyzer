# RF Modulation Analyzer (RFMA)
Навчальний проєкт з дисципліни «Стан і перспективи сервіс-орієнтованих обчислювань». Гасанов Ельдар, ТР-51ф.

Тема дисертації: «Методи штучного інтелекту для розпізнавання типу модуляції високочастотних сигналів в умовах дії дестабілізуючих факторів».

## Запуск
Потрібен Docker Desktop (Compose v2):
```bash
docker compose up --build -d
docker compose ps
```
Веб-інтерфейс: **http://localhost:8080**. У ньому задаються модуляція, SNR, кількість відліків і seed, показується результат класифікації, є пошук за UUID та історія запусків.

![Web UI](diagrams/ui-result.png)

Перевірка з терміналу (Python 3.10+, без сторонніх бібліотек):
```bash
python tests/smoke.py      # 13 перевірок через gateway
python demo.py QPSK 15     # один аналіз з консолі
```
Зупинка: `docker compose down` (дані лишаються у volume), `docker compose down -v` видаляє й дані.

Без Docker: `python tests/local.py` запускає чотири сервіси окремими процесами, проганяє 19 перевірок (разом з відмовою і відновленням) і зупиняє їх. Журнали прогонів: `test-results.txt` (локально) і `test-results-docker.txt` (Docker Compose).

## Архітектура
| Сервіс | Модуль | Відповідальність |
|---|---|---|
| gateway | `rfma/gateway.py` | публічний API, оркестрація, Circuit Breaker, веб-інтерфейс |
| signal | `rfma/generator.py` | генерація I/Q (BPSK/QPSK/8PSK/16QAM, AWGN, фазовий зсув) |
| classifier | `rfma/classifier.py` | ознаки та найближчі центроїди, отримує лише I/Q |
| results | `rfma/results.py` | збереження результатів у власній SQLite |

Спільний код: `rfma/common.py` (HTTP-сервер, маршрутизація, валідація) і `rfma/modulation.py` (модель сигналу). Сервіси не імпортують код один одного, кожен запускається в окремому контейнері (`command` у `compose.yaml`).

Усередині Compose сервіси знаходять один одного за DNS-іменами: `http://signal:8000`, `http://classifier:8000`, `http://results:8000`. Назовні відкритий лише порт gateway. Між сервісами HTTP/JSON, запити корелюються заголовком X-Request-ID. Специфікація API в `openapi.yaml`, діаграми в `diagrams/`.

## API
- `POST /v1/analyses` з тілом `{"modulation":"QPSK","snr_db":15,"count":512,"seed":42}` повертає 201 з полями `id`, `created_at`, `parameters`, `prediction`, `separation`, `features`, `model`, `correct`.
- `GET /v1/analyses/{id}` повертає збережений запис.
- `GET /health` перевіряє, що процес живий.
- `GET /` віддає веб-інтерфейс.

Помилки мають вигляд `{"error":"..."}`. `separation` показує відносну відстань між двома найближчими класами і не є ймовірністю.

## Демонстрація відмови
```bash
docker compose stop classifier
python demo.py QPSK 25     # 3 рази: 503 classifier unavailable
python demo.py QPSK 25     # 4-й: 503 classifier circuit open
docker compose start classifier
python demo.py QPSK 25     # через 5 с знову працює
```
Gateway дає ланцюжку викликів бюджет 8 с (до 3 с на один виклик). Circuit Breaker відкривається після 3 помилок поспіль на 5 с. POST автоматично не повторюється, щоб не створити дублікат запису.

![Circuit breaker в UI](diagrams/ui-circuit-open.png)

## Обмеження
Сигнали синтетичні (основна смуга, без синхронізації, фільтрації і багатопроменевого каналу), класифікатор простий, без нейромережі. Тести перевіряють інтеграцію, а не точність класифікації. Автентифікації, TLS і резервування БД немає.
