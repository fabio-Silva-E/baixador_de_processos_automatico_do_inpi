import os
import sys
import time


def _env_float(name, default):

    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return float(default)


HEADLESS = False
CHROME_BINARY = None


WAIT_FACTOR = _env_float("INPI_FATOR_ESPERA", 0.3)

DELAY_SCREEN = _env_float(
    "INPI_DELAY_TELA", 1.0
)
DELAY_ACTION = _env_float("INPI_DELAY_ACAO", 1.0)
DELAY_POPUP = _env_float(
    "INPI_DELAY_POPUP", 1.5
)
DELAY_CAPTCHA = _env_float(
    "INPI_DELAY_CAPTCHA", 1.5
)
DELAY_BETWEEN_PROCESSES = _env_float(
    "INPI_DELAY_ENTRE_PROCESSOS", 1.0
)
DELAY_RETRY = _env_float(
    "INPI_DELAY_RETRY", 1.0
)


def pause(seconds):

    seconds = float(seconds) * WAIT_FACTOR
    if seconds > 0:
        time.sleep(seconds)


def ms(seconds):

    return int(max(0.0, float(seconds)) * WAIT_FACTOR * 1000)


_BASE_WAITS = {"WAIT_SHORT": 5, "WAIT_MEDIUM": 3, "WAIT_LONG": 30, "WAIT_POPUP": 20}

WAIT_SHORT = _BASE_WAITS["WAIT_SHORT"] * WAIT_FACTOR
WAIT_MEDIUM = _BASE_WAITS["WAIT_MEDIUM"] * WAIT_FACTOR
WAIT_LONG = _BASE_WAITS["WAIT_LONG"] * WAIT_FACTOR
WAIT_POPUP = (
    _BASE_WAITS["WAIT_POPUP"] * WAIT_FACTOR
)


def set_wait_factor(value):

    global WAIT_FACTOR, WAIT_SHORT, WAIT_MEDIUM, WAIT_LONG, WAIT_POPUP

    value = float(value)
    if not (0.05 <= value <= 10.0):
        raise ValueError(f"wait factor outside the 0.05-10 range: {value}")

    WAIT_FACTOR = value
    WAIT_SHORT = _BASE_WAITS["WAIT_SHORT"] * value
    WAIT_MEDIUM = _BASE_WAITS["WAIT_MEDIUM"] * value
    WAIT_LONG = _BASE_WAITS["WAIT_LONG"] * value
    WAIT_POPUP = _BASE_WAITS["WAIT_POPUP"] * value

    new_values = {
        "WAIT_FACTOR": WAIT_FACTOR,
        "WAIT_SHORT": WAIT_SHORT,
        "WAIT_MEDIUM": WAIT_MEDIUM,
        "WAIT_LONG": WAIT_LONG,
        "WAIT_POPUP": WAIT_POPUP,
    }

    for name, module in list(sys.modules.items()):
        if module is None or not name.startswith(("core.", "ui.", "utils.")):
            continue
        dictionary = getattr(module, "__dict__", None)
        if not dictionary:
            continue
        for key, new_value in new_values.items():
            if key in dictionary:
                dictionary[key] = new_value


URL_INPI = "https://busca.inpi.gov.br/pePI/"
TARGET_URL = "https://busca.inpi.gov.br/pePI/jsp/marcas/Pesquisa_num_processo.jsp"
