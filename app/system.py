"""Понятные ошибки, выбор аудиоустройств и язык."""
import pyaudio
import providers
import settings
import i18n

ERRORS = [("resource_exhausted", "Превышен лимит запросов. Подождите минуту и повторите."),
          ("permission_denied", "У ключа нет доступа. Проверьте права или создайте новый ключ."),
          ("certificate", "Не удалось проверить сертификат. Проверьте дату на компьютере, VPN и антивирус."),
          ("refused", "Сервер не принимает соединения. Если модель локальная, запустите её."),
          ("unavailable", "Сервис временно недоступен. Повторите позже."),
          ("invalid sample rate", "Устройство не поддерживает нужную частоту. Выберите другое."),
          ("quota", "Кончилась квота Gemini. Подождите или проверьте лимиты на ai.dev/rate-limit."),
          ("api key", "Ключ Gemini не принят. Вставьте новый в настройках."),
          ("getaddrinfo", "Нет интернета. Проверьте подключение."),
          ("timed out", "Сервер не отвечает. Попробуйте ещё раз."),
          ("duplicate function", "В jarvis.py один инструмент объявлен дважды."),
          ("invalid input device", "Микрофон не найден. Выберите другой в настройках."),
          ("unanticipated host", "Аудиоустройство занято или отключено.")]
LANGS = {"English": "английском", "Русский": "русском", "Українська": "украинском"}


def explain(error):
    if isinstance(error, providers.Problem):
        return str(error)[:400]
    low = str(error).lower()
    found = next((text for key, text in ERRORS if key in low), None)
    return i18n.tr(found) if found else f"{i18n.tr('Что-то пошло не так')}: {error}"[:300]


def devices(output):
    audio, found = pyaudio.PyAudio(), {}
    try:
        for i in range(audio.get_device_count()):
            info = audio.get_device_info_by_index(i)
            if info["hostApi"] == 0 and info["maxOutputChannels" if output else "maxInputChannels"]:
                found[info["name"]] = i
    finally:
        audio.terminate()
    return found


class Audio:
    def __init__(self, raw):
        self.raw = raw

    def open(self, **options):
        output = bool(options.get("output"))
        index = devices(output).get(settings.values.get("speaker" if output else "mic"))
        if index is not None:
            options["output_device_index" if output else "input_device_index"] = index
        return self.raw.open(**options)


def install(jarvis):
    mic, speaker = jarvis.open_microphone, jarvis.open_speaker
    jarvis.open_microphone = lambda audio, chunk: mic(Audio(audio), chunk)
    jarvis.open_speaker = lambda audio: speaker(Audio(audio))
    make_config = jarvis.make_live_config

    def with_language():
        config = make_config()
        language = LANGS.get(settings.values.get("lang"), "русском")
        config.system_instruction += f"\nОтвечай и пиши виджеты только на {language} языке."
        return config

    jarvis.make_live_config = with_language