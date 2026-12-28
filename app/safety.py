"""Подтверждение опасных действий и защита от зависших инструментов."""
import re, threading, time

import comtypes

YES = {"да", "подтверждаю", "конечно", "yes"}
ALLOWED = YES | {"давай", "выключай", "перезагружай", "удаляй", "выключи", "перезагрузи",
                 "удали", "пожалуйста", "джарвис", "точно", "хорошо", "заметки", "компьютер"}


def install(jarvis, ui):
    def confirmed_by_user(action):
        state = jarvis.state
        words = re.findall(r"\w+", ui.get("answer", "").lower())
        pending = state.pending
        if (pending and pending[0] == action and state.user_turn > pending[1]
                and time.monotonic() - ui.get("asked", 0) < 30
                and words and set(words) <= ALLOWED and set(words) & YES):
            state.pending = None
            return True
        state.pending = (action, state.user_turn)     # спрашиваем заново
        ui["asked"], ui["answer"] = time.monotonic(), ""
        return False

    execute = jarvis.execute_tool
    hung = {}

    def execute_with_limit(name, args):
        if name in hung and hung[name].is_alive():
            return "Прошлый вызов этого инструмента всё ещё не завершился. Не повторяй."
        result = []

        def work():
            comtypes.CoInitialize()
            try:
                result.append(execute(name, args))
            finally:
                comtypes.CoUninitialize()
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        thread.join(60)
        if thread.is_alive():
            hung[name] = thread
            return "Инструмент не ответил за 60 секунд. Неизвестно, выполнено ли действие."
        return result[0] if result else "Инструмент завершился с ошибкой."

    jarvis.confirmed_by_user = confirmed_by_user
    jarvis.execute_tool = execute_with_limit