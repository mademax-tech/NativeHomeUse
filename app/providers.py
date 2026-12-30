"""Текстовые модели: любой провайдер с OpenAI-совместимым API. Без сторонних библиотек."""
import json, urllib.error, urllib.request

import keys
import settings
from i18n import tr

# id: (название, адрес API, нужен ли ключ)
PROVIDERS = {
    "gemini": ("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", True),
    "openai": ("OpenAI", "https://api.openai.com/v1", True),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1", True),
    "groq": ("Groq", "https://api.groq.com/openai/v1", True),
    "deepseek": ("DeepSeek", "https://api.deepseek.com/v1", True),
    "ollama": ("Ollama", "http://localhost:11434/v1", False),
    "lmstudio": ("LM Studio", "http://localhost:1234/v1", False),
    "custom": ("OpenAI-compatible", "", False),
}


class Problem(RuntimeError):
    """Ошибка с готовым понятным текстом для пользователя."""
    status = 0


def current():
    """(провайдер, адрес, ключ, модель) из настроек."""
    name = settings.values.get("provider", "gemini")
    if name not in PROVIDERS:
        name = "gemini"
    url = settings.values.get("base_urls", {}).get(name) or PROVIDERS[name][1]
    return name, url.rstrip("/"), keys.get(name), settings.values.get("text_models", {}).get(name, "")


def missing():
    """Чего не хватает для работы; пустая строка, если всё настроено."""
    if settings.values.get("engine", "live") == "live":
        return "" if keys.get("gemini") else tr("Добавьте ключ Gemini в настройках или выберите текстовую модель.")
    name, url, key, model = current()
    if not url:
        return tr("Укажите адрес API в настройках.")
    if PROVIDERS[name][2] and not key:
        return f"Добавьте ключ {PROVIDERS[name][0]} в настройках."
    if not model:
        return tr("Выберите модель в настройках.")
    return ""


def request(url, key, body=None, timeout=90, extra=None):
    headers = {"Content-Type": "application/json", "User-Agent": "NativeHomeUse"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    headers.update(extra or {})
    data = None if body is None else json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        try:                                   # показываем текст ошибки, а не весь JSON
            body_json = json.loads(detail)
            body_json = body_json[0] if isinstance(body_json, list) else body_json
            detail = str(body_json["error"]["message"])
        except (ValueError, KeyError, IndexError, TypeError):
            pass
        detail = detail[:200]
        hint = {401: "Ключ не принят.", 403: "Нет доступа с этим ключом.",
                404: "Не найдена модель или адрес API.", 429: "Кончилась квота или слишком частые запросы."}
        problem = Problem(f"{tr(hint.get(error.code, 'Провайдер вернул ошибку.'))} ({error.code}) {detail}")
        problem.status = error.code
        raise problem from None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise Problem(f"Нет связи с {url}. Проверьте интернет или запущен ли локальный сервер. ({error})") from None
    except ValueError:
        raise Problem(f"{url} ответил не в формате JSON. Проверьте адрес API.") from None


def list_models(url, key):
    data = request(url.rstrip("/") + "/models", key, timeout=15)
    return sorted(item["id"].removeprefix("models/") for item in data.get("data", []))


def chat(url, key, model, messages, tools):
    body = {"model": model, "messages": messages}
    if tools:
        body["tools"] = tools
    data = request(url + "/chat/completions", key, body)
    try:
        return data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        raise Problem(f"Неожиданный ответ провайдера: {str(data)[:300]}") from None


def schema(item):
    """types.Schema из google-genai превращаем в обычную JSON Schema."""
    result = {"type": str(getattr(item.type, "value", item.type)).lower()}
    if item.description:
        result["description"] = item.description
    if item.enum:
        result["enum"] = list(item.enum)
    if item.items:
        result["items"] = schema(item.items)
    if result["type"] == "object":
        result["properties"] = {k: schema(v) for k, v in (item.properties or {}).items()}
        if item.required:
            result["required"] = list(item.required)
    return result


def tool_list(declarations):
    unique = {f.name: f for f in declarations}
    tools = []
    for f in unique.values():
        function = {"name": f.name, "description": f.description or ""}
        function["parameters"] = (schema(f.parameters) if f.parameters
                                  else {"type": "object", "properties": {}})
        tools.append({"type": "function", "function": function})
    return tools