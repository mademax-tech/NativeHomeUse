"""Озвучка Fish Audio: звук играет по мере поступления."""
import json, urllib.error, urllib.request

import keys
import settings

URL = "https://api.fish.audio/v1/tts"
MODELS = ["s2.1-pro-free", "s2.1-pro", "s2-pro"]
RATE = 24000                 # совпадает с частотой динамика Джарвиса


def say(speaker, text, stopped):
    key = keys.get("fish")
    if not key:
        raise RuntimeError("Добавьте ключ Fish Audio в настройках.")
    body = {"text": text, "format": "pcm", "sample_rate": RATE, "latency": "balanced"}
    voice = settings.values.get("fish_voice", "")
    if voice:
        body["reference_id"] = voice
    request = urllib.request.Request(URL, json.dumps(body).encode(), {
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
        "model": settings.values.get("fish_model", MODELS[0]), "User-Agent": "NativeHomeUse"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            rest = b""
            while not stopped():
                chunk = response.read1(4800)             # 0,1 с звука
                if not chunk:
                    break
                data = rest + chunk
                even = len(data) // 2 * 2                # не разрываем 16-битный отсчёт
                rest = data[even:]
                if even:
                    speaker.write(data[:even])
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:200]
        hint = {401: "Ключ не принят.", 402: "Не хватает баланса.", 429: "Слишком много запросов."}
        raise RuntimeError(f"Fish Audio: {hint.get(error.code, 'ошибка')} ({error.code}) {detail}") from None
    except OSError as error:
        raise RuntimeError(f"Fish Audio: нет связи. {error}") from None
