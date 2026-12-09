import queue
import time
from abc import ABC
from typing import Any

from config.config import Status, Task, Result
from core.workers.base_workers.abstract_worker import AbstractWorker


class BaseWorker(AbstractWorker, ABC):
    """
    Класс-воркер. В наследнике реализуются методы с CPU-GPU-IO нагрузкой.
    Использование (можно несколько процессов с уточнением типа в Task):
    worker = Worker(task_q, result_q)
    worker.start()
    ...
    worker.stop()
    """

    def run(self) -> None:
        """
        Основной цикл worker-процесса. Забирает задачи проверяя их тип.
        При неподходящем типе возвращает задачи в очередь.
        """
        while not self.stop_event.is_set():
            try:
                self.item: Task = self.task_q.get(timeout=1)  # таймаут в секундах
            except queue.Empty:
                continue

            if not self._can_handle(self.item):
                self.task_q.put(self.item)
                time.sleep(0.01)
                continue

            self.logger.debug('Получена задача: %s', self.item)

            self._distributor(self.item)

    def send_result(self, result: Any, status: Status, progress: int | None = None,
                    *, text_error: str | None = None) -> None:
        """
        Отправляет дополненный Result в очередь.
        :param result: Результат вычислений окончательный/промежуточный.
        :param status: Статус выполнения.
        :param progress: (1-100).
        :param text_error: Указывается только при status==error.
        """
        self.result_q.put(
            Result(result=result,
                   status=status,
                   progress=progress,
                   text_error=text_error,
                   progress_handler=self.item.progress_handler,
                   done_handler=self.item.done_handler,
                   finally_handler=self.item.finally_handler)
        )

    def _distributor(self, item: Task) -> None:
        """
        Автоматически вызывает метод по имени в классе наследнике,
        если он был добавлен через register_task('имя задачи').
        Кидает при ошибке и нормальном выполнении метода результат с Status.FINALLY
        :param item: Задача от которой берем task_name.
        """
        handler = self._task_map.get(item.task_name)
        if not handler:
            self.send_result((), Status.FINALLY)
            self.logger.error('Неизвестная задача: %s', item.task_name)
            return

        try:
            res = handler(self)
            if res is not None:
                self.send_result(result=res, status=Status.DONE, progress=100)
        except Exception as e:
            self.send_result((), Status.ERROR, text_error='Ошибка при выполнении задачи')
            self.logger.exception('Ошибка при выполнении задачи %s, %s', item.task_name, e)
        finally:
            self.send_result((), Status.FINALLY)
