"""Диалог с текстовой моделью: микрофон -> TinyASR -> LLM с инструментами -> голос Windows."""
import asyncio, base64, re, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import fish
import providers
import settings
import stt

CHUNK = 1600                 # 100 мс звука
PAUSE_LIMIT = 1.6            # TinyASR не уверен, что фраза закончена: ждём столько и отправляем
MAX_STEPS = 25               # шагов с инструментами на один запрос
HISTORY_TTL = 600            # через 10 минут тишины начинаем разговор заново
MAX_MESSAGES = 40
VOICE_LANGS = {"Русский": "419", "English": "409", "Українська": "422"}
memory = {"messages": [], "used": 0.0, "model": None}
blind = set()                # (адрес, модель), не принимающие картинки
BLIND_NOTE = ("\nТЫ НЕ ВИДИШЬ ЭКРАН: выбранная модель не принимает картинки. Всё, что сказано про кадры, "
              "не выполняй. Управляй через open_on_desktop, горячие клавиши, type_text и find_elements: "
              "кликай только по найденным им элементам (move_mouse, click_here). Результат проверяй "
              "через look и find_elements. Если проверить нельзя, честно скажи об этом.")


def trim(messages):
    """Режем только по репликам пользователя, чтобы не разорвать вызов инструмента и ответ."""
    while len(messages) > MAX_MESSAGES:
        cut = next((i for i in range(1, len(messages)) if messages[i]["role"] == "user"), None)
        if cut is None:
            break
        del messages[:cut]


def plain(text):
    """Убираем разметку и рассуждения: ответ читается вслух."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"[*_`#]+", "", text).strip()


class Voice:
    """Голос Windows (SAPI)."""
    def __init__(self):
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        self.sapi = win32com.client.Dispatch("SAPI.SpVoice")
        wanted = VOICE_LANGS.get(settings.values.get("lang"), "419")
        for token in self.sapi.GetVoices():
            if wanted in token.GetAttribute("Language").split(";"):
                self.sapi.Voice = token
                break
        chosen = settings.values.get("win_voice")      # выбран в каталоге голосов
        for token in self.sapi.GetVoices():
            if token.Id == chosen:
                self.sapi.Voice = token
        speaker = settings.values.get("speaker", "")
        for output in self.sapi.GetAudioOutputs():     # pyaudio обрезает длинные имена
            if output.GetDescription().startswith(speaker):
                self.sapi.AudioOutput = output
                break

    def say(self, text, stopped):
        self.sapi.Speak(text, 1)                       # асинхронно
        while not self.sapi.WaitUntilDone(100):
            if stopped():
                self.sapi.Speak("", 3)                 # оборвать
                break


class Frames:
    """Притворяется Live-сессией, чтобы hands.feed отдавал нам кадры экрана."""
    image = None

    async def send_realtime_input(self, video=None, **_):
        if video:
            self.image = video.data


class Chat:
    def __init__(self, jarvis, host):
        """host: emit, inbox, stop, ui, feed (кадры экрана), speaker (открыть динамик)."""
        self.jarvis, self.host = jarvis, host
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.frames = Frames()
        self.voice = None
        self.shown = None

    def show(self, state):
        if self.host.ui.get("text_only") and state == "listen":
            state = "idle"
        if state != self.shown:
            self.shown = state
            self.host.emit("state", state)

    def wait(self, function, *args, cancellable=True):
        """Долгую работу делаем в стороне и не перестаём слать кадры. None: нажали стоп."""
        future = self.pool.submit(function, *args)
        while not future.done():
            asyncio.run(self.host.feed(self.frames))
            if cancellable and self.host.stop.is_set():
                return None
            time.sleep(0.05)
        return future.result()

    def ask(self, messages, tools):
        name, url, key, model = providers.current()
        sees_not = (url, model) in blind
        image = None if sees_not else self.frames.image
        if sees_not and self.frames.image:           # режим ПК включён, а смотреть нечем
            messages = [{**messages[0], "content": messages[0]["content"] + BLIND_NOTE}, *messages[1:]]
        if not image:
            return self.wait(providers.chat, url, key, model, messages, tools)
        data = base64.b64encode(image).decode()
        sent = messages + [{"role": "user", "content": [
            {"type": "text", "text": "Текущий кадр экрана (это не слова пользователя)."},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}}]}]
        try:
            return self.wait(providers.chat, url, key, model, sent, tools)
        except providers.Problem as error:
            if error.status not in (400, 404, 415, 422):
                raise
            noted = [{**messages[0], "content": messages[0]["content"] + BLIND_NOTE}, *messages[1:]]
            reply = self.wait(providers.chat, url, key, model, noted, tools)
            blind.add((url, model))                  # без картинки прошло: дело было в ней
            self.host.emit("card", ("МОДЕЛЬ", "Модель не принимает картинки: экран она не видит. "
                                    "Режим ПК будет работать ограниченно."))
            return reply

    def turn(self, text):
        jarvis = self.jarvis
        jarvis.state.user_turn += 1
        config = jarvis.make_live_config()          # тот же промпт и те же инструменты, что и в Live
        tools = providers.tool_list([f for t in config.tools for f in (t.function_declarations or [])])
        system = (config.system_instruction + "\nТвой ответ читается вслух: говори кратко, "
                  "простым текстом без разметки. Реплики пользователя могут быть распознаны с ошибками."
                  + f"\nСейчас {time.strftime('%d.%m.%Y %H:%M')}.")
        history = memory["messages"]
        start = len(history)
        history.append({"role": "user", "content": text})
        self.frames.image = None
        weather = False
        try:
            for _ in range(MAX_STEPS):
                self.show("think")
                message = self.ask([{"role": "system", "content": system}, *history], tools)
                if message is None:
                    break
                calls = message.get("tool_calls") or []
                reply = {"role": "assistant", "content": message.get("content") or ""}
                if calls:
                    for number, call in enumerate(calls):
                        call.setdefault("id", f"call_{len(history)}_{number}")
                        call.setdefault("type", "function")
                    reply["tool_calls"] = calls      # как есть: у Gemini внутри подпись мыслей
                history.append(reply)
                if not calls:
                    self.answer(plain(reply["content"]))
                    return
                for call in calls:
                    history.append({"role": "tool", "tool_call_id": call["id"],
                                    "content": str(self.run_tool(call, weather))})
                    weather = weather or call["function"]["name"] == "get_weather"
                if self.host.stop.is_set():
                    break
            else:
                self.answer("Слишком много шагов подряд, останавливаюсь.")
        except Exception:
            del history[start:]                      # сорванный запрос не ломает следующие
            raise

    def run_tool(self, call, weather):
        import json
        name = call["function"]["name"]
        if self.host.stop.is_set():
            return "Отменено пользователем."
        if name == "show_widget" and weather:
            return "Карточка погоды уже показана; второй виджет не нужен."
        try:
            args = json.loads(call["function"].get("arguments") or "{}")
        except ValueError:
            return "Аргументы не являются корректным JSON."
        print(f"\n[TOOL] {name} {args}")
        result = self.wait(self.jarvis.execute_tool, name, args, cancellable=False)
        print(f"[TOOL] Result: {result}")
        return result

    def answer(self, text):
        if not text:
            return
        print("JARVIS:", text)
        self.host.emit("say", ("ДЖАРВИС", text))
        self.host.emit("turn", None)
        self.host.ui["speak"] = ""
        engine = settings.values.get("tts_engine", "windows")
        if engine == "off":
            return
        self.show("speak")
        if engine == "fish":
            try:
                speaker = self.host.speaker()
                try:
                    fish.say(speaker, text, self.host.stop.is_set)
                finally:
                    speaker.raw.close()
                return
            except Exception as error:             # ответ всё равно прозвучит голосом Windows
                print(f"[FISH] {error}")
                self.host.emit("card", ("ОЗВУЧКА", str(error)))
        try:
            self.voice = self.voice or Voice()
            self.voice.say(text, self.host.stop.is_set)
        except Exception as error:
            print(f"[ГОЛОС] {error}")

    def listen(self, mic, vad):
        """Ждёт одну реплику: (текст, напечатана ли она) или None, если пора закончить."""
        ui, jarvis = self.host.ui, self.jarvis
        utterance, speech_at, shown = None, 0.0, ""
        quiet_since = time.monotonic()
        self.show("listen")
        mic.raw.start_stream()
        try:
            while not self.host.stop.is_set():
                if not self.host.inbox.empty():
                    return self.host.inbox.get(), True
                data = mic.read(CHUNK, exception_on_overflow=False)
                asyncio.run(self.host.feed(self.frames))
                now = time.monotonic()
                if ui.get("typing"):
                    quiet_since = now
                if not ui.get("text_only"):
                    if utterance is None:
                        utterance = self.new_utterance()
                        if utterance is None:        # распознавания нет, остаётся печатать
                            ui["text_only"] = True
                            continue
                    utterance.push(data)
                    if vad.predict(np.frombuffer(data, dtype=np.int16)[:1440]) >= jarvis.VAD_THRESHOLD:
                        speech_at = quiet_since = now
                    words = utterance.text()
                    if words != shown:
                        shown = words
                        speech_at = quiet_since = now
                        self.host.emit("partial", words)
                    pause = now - speech_at
                    if words and ((utterance.ended and pause > 0.6) or pause > PAUSE_LIMIT):
                        final = utterance.finish()
                        utterance = None
                        if final:
                            return final, False
                limit = jarvis.SILENCE_TIMEOUT
                if jarvis.state.pending and jarvis.state.pending[1] == jarvis.state.user_turn:
                    limit = max(limit, jarvis.CONFIRM_TIMEOUT)
                if not shown and now - quiet_since >= limit:
                    return None
            return None
        finally:
            if utterance:
                utterance.close()
            mic.raw.stop_stream()                   # пока отвечаем, не слушаем сами себя

    def new_utterance(self):
        interface = {"Русский": "ru", "English": "en", "Українська": "uk"}
        language = settings.values.get("stt_lang") or interface.get(settings.values.get("lang"), "ru")
        try:
            stt.engine(lambda text: self.host.emit("partial", text))
            return stt.Utterance(language)
        except Exception as error:
            self.host.emit("card", ("РАСПОЗНАВАНИЕ", str(error)))
            return None

    def run(self, mic, vad):
        problem = providers.missing()
        if problem:
            raise providers.Problem(problem)
        jarvis = self.jarvis
        jarvis.state.end_requested = False
        jarvis.state.pending = None
        name, url, _, model = providers.current()
        if memory["model"] != (name, url, model) or time.time() - memory["used"] > HISTORY_TTL:
            memory.update(messages=[], model=(name, url, model))
        vad.reset_states()
        if self.host.inbox.empty():
            ready = self.new_utterance()            # модель грузим до сигнала «говорите»
            if ready:
                ready.close()
            jarvis.winsound.Beep(880, 120)
            jarvis.winsound.Beep(1320, 180)
        try:
            while not self.host.stop.is_set() and not jarvis.state.end_requested:
                heard = self.listen(mic, vad)
                if heard is None:
                    break
                text, typed = heard
                if not typed:
                    print("\nYOU:", text)
                    self.host.ui["answer"] = text      # нужно для подтверждения опасных действий
                    self.host.emit("say", ("ВЫ", text))
                    self.host.emit("turn", None)
                self.turn(text)
                trim(memory["messages"])
                memory["used"] = time.time()
        finally:
            self.pool.shutdown(wait=False)
            jarvis.winsound.Beep(660, 150)
