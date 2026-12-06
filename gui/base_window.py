import logging
from logging import config
from abc import abstractmethod
from typing import Any, Callable, Iterable

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QMainWindow, QApplication, QWidget

from gui.widgets.dialogs.error_dialog import ErrorDialog
from core.bridges.bridge import Bridge
from logs.logger_cfg import cfg
from config.config import Result, Status, TaskType


class BaseWindow(QMainWindow):
    """
    Базовый класс окна приложения.
    Обеспечивает:
      - автоматическое подключение логгера
      - автоматический вызов методов для обратной связи отправленных через self.run_task(...)
      - базовую обработку ошибок через диалог
      - связку с мостом (bridges)
      - шаблон для настройки интерфейса и сигналов
    """

    def __init__(self, bridge: Bridge):
        super().__init__()

        logging.config.dictConfig(cfg)
        self.logger = logging.getLogger('log_gui')
        self.bridge = bridge

        self.setup_ui()
        self.connect_widget()

        self.bridge.error_signal.connect(self._dialog_error)
        self.bridge.result_signal.connect(self._result_came)

    @abstractmethod
    def setup_ui(self) -> None:
        """Создание и настройка UI."""
        pass

    @abstractmethod
    def connect_widget(self) -> None:
        """Подключение сигналов UI."""
        pass

    def run_task(self, task_name: str, params: Any, *,
                 task_type: TaskType = None,
                 widgets_block: QWidget | Iterable[QWidget] = None,
                 done_handler: Callable = None,
                 progress_handler: Callable = None,
                 finally_handler: Callable = None) -> None:
        """
        Проверяет и отправляет параметры для создания задачи в Bridge. Отключает переданные виджеты,
        при ошибке возвращает их исходное состояние.
        :param task_name: Имя метода в наследнике BaseWorker.
        :param params: Данные необходимые для работы в методе.
        :param task_type: Имя worker.
        :param widgets_block: Виджет/Виджеты для отключения, должны иметь метод ".setEnabled".
        :param done_handler: Метод для выполнения действия при возврате результата со статусом Status.DONE.
        :param progress_handler: Метод для выполнения промежуточного действия
                                 при возврате результата со статусом Status.RUN.
        :param finally_handler: Метод для выполнения в любом случае.
                                Используется например при отключении кнопок
                                для их включения после завершения работы в worker.
        """
        widget_states = []
        if widgets_block is not None:
            if isinstance(widgets_block, QWidget):
                widgets = [widgets_block]
            elif isinstance(widgets_block, Iterable) and not isinstance(widgets_block, (str, bytes, dict)):
                widgets = list(widgets_block)
                if not all(isinstance(w, QWidget) for w in widgets):
                    raise ValueError(
                        f"Все элементы widgets_block должны быть QWidget, получено: {[type(w) for w in widgets]}"
                    )
            else:
                raise ValueError(
                    f"Неверный тип widgets_block: {type(widgets_block)}, должен быть QWidget или Iterable[QWidget]"
                )

            for w in widgets:
                widget_states.append((w, w.isEnabled()))
                w.setEnabled(False)

        try:
            self.logger.debug('Параметры в bridge отправлены')
            ok = self.bridge.send_task(
                task_name=task_name,
                params=params,
                task_type=task_type,
                done_handler=done_handler,
                progress_handler=progress_handler,
                finally_handler=finally_handler,
            )
        except Exception:
            # Откатываем состояние UI при любой ошибке
            for w, state in widget_states:
                w.setEnabled(state)
            raise

        if not ok:
            for w, state in widget_states:
                w.setEnabled(state)
            return

    @Slot(Result)
    def _result_came(self, result: Result) -> None:
        """
        Автоматически вызывает метод переданный и реализованный в классе наследнике
        при получении результата в Bridge.
        Передает Result в случаях когда статус DONE или RUN.
        В случае FINALLY метод вызывается без передачи в него каких либо параметров.
        :param result: Результат промежуточных/окончательных вычислений.
        """
        method_name = {
            Status.DONE: result.done_handler,
            Status.RUN: result.progress_handler,
            Status.FINALLY: result.finally_handler
        }.get(result.status)

        if not method_name:
            return

        try:
            callback = getattr(self, method_name)
        except AttributeError:
            self.logger.error("Нет метода %s", method_name)
            return

        try:
            if result.status == Status.FINALLY:
                callback()
            else:
                callback(result)
        except Exception:
            self.logger.exception("Ошибка при вызове callback с именем %s", method_name)

    def _dialog_error(self, message: str) -> None:
        """
        Подключается к сигналу который уведомляет об ошибках.
        :param message: Сообщение, которое будет показано пользователю.
        """
        QApplication.beep()
        self.logger.error('Получен сигнал об ошибке: %s', message)
        dialog = ErrorDialog(message)
        dialog.exec()  # модальное окно
