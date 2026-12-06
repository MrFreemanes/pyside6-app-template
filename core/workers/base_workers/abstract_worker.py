import multiprocessing as mp
import logging
from logging import config
from abc import ABC, abstractmethod
from typing import Callable, Any

from config.config import Status, Task, Result
from logs.logger_cfg import cfg


class AbstractWorker(ABC):
    """
    Абстрактный класс предназначенный для создания типов воркеров таких, как: async, base и др.
    Наследник требует реализации 3-х методов: run, send_result, _distributor
    и при необходимости создания новых атрибутов класса - setup.
    """

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._task_map: dict[str, Callable] = {}  # {"название задачи": выполняемая функция}

        # Собрать все методы, помеченные декоратором
        for attr_name, attr in cls.__dict__.items():
            if hasattr(attr, "__task_name__"):
                cls._task_map[attr.__task_name__] = attr

    def __init__(self, task_q: mp.Queue, result_q: mp.Queue):
        """
        :param task_q: Очередь с задачами.
        :param result_q: Очередь с результатами.
        :item: Задача отправленная из MainWindow.
        """
        self.worker = None
        logging.config.dictConfig(cfg)
        self.logger = logging.getLogger(f'log_worker_{self.__class__.__name__}')
        self.logger.debug('%s инициализирован', self.__class__.__name__)

        self.task_q: mp.Queue = task_q
        self.result_q: mp.Queue = result_q
        self.item: Task | None = None
        self.stop_event = mp.Event()

        self.setup()

    @abstractmethod
    def run(self) -> None:
        """Создание через: while not self.stop_event.is_set() или подобное."""
        pass

    @abstractmethod
    def send_result(self, result: Any, status: Status, progress: int | None = None,
                    *, text_error: str | None = None) -> None:
        """Должен отправлять результат в очередь self.result_q."""
        pass

    @abstractmethod
    def _distributor(self, item: Task) -> None:
        """
        Должен автоматически вызывать метод по имени в классе наследнике,
        если он был добавлен через register_task('имя задачи')
        """
        pass

    def setup(self) -> None:
        """Метод для обозначения новых атрибутов класса."""
        pass

    @classmethod
    def register_task(cls, name: str):
        """
        Добавляет методу атрибут __task_name__ для создания __task_map для конкретной реализации класса.
        Применение: оборачивать метод, который будет вызываться
        через run_task(Task(task_name=name, ...)).
        :param name: Task.task_name - имя по которому будет выполняться задача.
        :return: Возвращает тот же метод, добавив ему атрибут __task_name__
        """

        def wrapper(method: Callable):
            method.__task_name__ = name
            return method

        return wrapper

    def start(self, daemon=True):
        """Создает процесс (run) и запускает его."""
        self.worker = mp.Process(target=self.run, daemon=daemon, name=f'{self.__class__.__name__}_process')
        self.worker.start()

    def stop(self) -> None:
        """Останавливает процесс."""
        self.stop_event.set()
        self.worker.join()
        self.logger.debug('%s остановлен', self.__class__.__name__)

    def _can_handle(self, item) -> bool:
        """Проверка типа задачи."""
        return item.task_type.value == self.__class__.__name__
