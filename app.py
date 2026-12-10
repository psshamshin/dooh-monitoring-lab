"""
Имитация сервиса сборки видеокреативов для DOOH-экранов Wildberries.

Сервис берет задания из очереди (баннер товара + шаблон ролика), собирает
видеоролик под формат конкретного экрана и отдает его в систему показа.
DOOH (Digital Out-Of-Home) - цифровая наружная реклама: экраны в метро,
торговых центрах, на фасадах и в пунктах выдачи заказов.

Метрики сервиса отдаются в формате Prometheus на порту 8000 (/metrics).
"""

import random
import time

from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    start_http_server,
)

# Коэффициент сложности сборки. 1.0 - обычные креативы (статичный товар
# + анимация текста). В самостоятельном задании значение меняется,
# чтобы смоделировать запуск кампании с тяжелыми 3D-креативами.
RENDER_COMPLEXITY = 1.6

# Форматы экранов: базовое время сборки (с) и вероятность ошибки сборки.
SCREEN_FORMATS = {
    "1080x1920": {"base_duration": 8.0, "fail_rate": 0.02},   # вертикальные экраны в метро и ПВЗ
    "1920x1080": {"base_duration": 12.0, "fail_rate": 0.03},  # экраны в торговых центрах
    "3840x1080": {"base_duration": 25.0, "fail_rate": 0.06},  # широкие медиафасады
}
FORMAT_WEIGHTS = [0.55, 0.30, 0.15]

# Время "сжато": 1 секунда симуляции сборки = 0.01 секунды реальной работы,
# чтобы стенд выдавал данные быстро.
TIME_SCALE = 0.01

CREATIVES_RENDERED = Counter(
    "dooh_creatives_rendered_total",
    "Количество собранных видеокреативов для DOOH-экранов",
    ["format", "status"],
)

RENDER_QUEUE_SIZE = Gauge(
    "dooh_render_queue_size",
    "Количество креативов в очереди на сборку",
)

GPU_TEMPERATURE = Gauge(
    "dooh_render_gpu_temperature_celsius",
    "Температура GPU рендер-узла в градусах Цельсия",
)

FARM_LOAD = Gauge(
    "dooh_render_farm_load_percent",
    "Загрузка рендер-фермы в процентах",
)

RENDER_DURATION = Histogram(
    "dooh_render_duration_seconds",
    "Продолжительность сборки одного видеокреатива",
    ["format"],
    buckets=(5, 10, 15, 20, 30, 45, 60, 90, 120),
)


def init_series():
    # Заранее создаем все комбинации меток, чтобы ряды были видны
    # в Prometheus с нулевыми значениями до первого события.
    for screen_format in SCREEN_FORMATS:
        for status in ("success", "failed"):
            CREATIVES_RENDERED.labels(format=screen_format, status=status)
        RENDER_DURATION.labels(format=screen_format)


def render_creative(screen_format):
    """Имитирует сборку одного креатива и возвращает (длительность, статус)."""
    params = SCREEN_FORMATS[screen_format]
    duration = random.lognormvariate(0, 0.35) * params["base_duration"] * RENDER_COMPLEXITY
    time.sleep(duration * TIME_SCALE)
    status = "failed" if random.random() < params["fail_rate"] else "success"
    return duration, status


def main():
    # HTTP-сервер предоставляет метрики на порту 8000.
    start_http_server(8000)
    init_series()

    queue_size = 20
    temperature = 55.0

    while True:
        screen_format = random.choices(list(SCREEN_FORMATS), weights=FORMAT_WEIGHTS)[0]
        duration, status = render_creative(screen_format)

        RENDER_DURATION.labels(format=screen_format).observe(duration)
        CREATIVES_RENDERED.labels(format=screen_format, status=status).inc()
        # Очередь: новые задания от рекламных кампаний минус собранные.
        # Чем сложнее креативы, тем медленнее разбирается очередь.
        queue_target = 25 * RENDER_COMPLEXITY
        queue_size += random.randint(-3, 3) + round((queue_target - queue_size) * 0.1)
        queue_size = max(0, min(80, queue_size))
        RENDER_QUEUE_SIZE.set(queue_size)

        # Загрузка фермы зависит от длины очереди и сложности креативов.
        load = 15 + queue_size * 0.9 * RENDER_COMPLEXITY + random.uniform(-5, 5)
        load = max(0.0, min(100.0, load))
        FARM_LOAD.set(load)

        # Температура GPU плавно стремится к уровню, зависящему от загрузки.
        target_temperature = 42 + 0.4 * load
        temperature += (target_temperature - temperature) * 0.1 + random.uniform(-0.5, 0.5)
        temperature = max(40.0, min(90.0, temperature))
        GPU_TEMPERATURE.set(temperature)

        time.sleep(1)


if __name__ == "__main__":
    main()
