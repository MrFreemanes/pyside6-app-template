import queue
import asyncio
from typing import Any
from contextvars import ContextVar

from config.config import Status, Task, Result
from core.workers.base_workers.abstract_worker import AbstractWorker

current_item: ContextVar[Task] = ContextVar('current_item')  # item для каждой корутины


class BaseAsyncWorker(AbstractWorker):
    """
    Класс асинхронного-воркера предназначенный для задач, ограниченных операциями ввода-вывода (IO).
    Методы, которые будут обернуты в @register_task('имя задачи')
    в классе наследнике должны создаваться через async def method.
    """

    def setup(self) -> None:
        self._send_tasks = set()
        self._active_tasks = set()

    def run(self) -> None:
        asyncio.run(self._run())

    async def _run(self) -> None:
        """
        Основной цикл асинхронного worker-процесса. Забирает задачи без блокировки цикла событий проверяя их тип.
        При неподходящем типе возвращает задачи в очередь.
        """
        while not self.stop_event.is_set():
            try:
                item = await asyncio.to_thread(
                    self.task_q.get,
                    True,
                    1
                )
            except queue.Empty:
                continue

            if not self._can_handle(item):
                await asyncio.to_thread(self.task_q.put, item)
                await asyncio.sleep(0.01)
                continue

            task = asyncio.create_task(self._distributor(item))
            self._active_tasks.add(task)
            task.add_done_callback(self._active_tasks.discard)

        # корректное завершение всех задач.
        if self._active_tasks:
            await asyncio.gather(*self._active_tasks, return_exceptions=True)
        if self._send_tasks:
            await asyncio.gather(*self._send_tasks, return_exceptions=True)

    async def _distributor(self, item: Task) -> None:
        """
        Метод для вызова корутины и обозначения ее собственного контекста в виде "token"
        для того чтобы новые self.item не переобозначали item в старой корутине.
        """
        token = current_item.set(item)
        try:
            handler = self._task_map.get(item.task_name)
            if handler is None:
                self.logger.error('Неизвестная задача: %s', item.task_name)
                self.send_result((), Status.ERROR, text_error='Неизвестная задача')
                return

            res = await handler(self, item)
            if res is not None:
                self.send_result(result=res, status=Status.DONE, progress=100)
        except Exception as e:
            self.send_result((), Status.ERROR, text_error='Ошибка при выполнении задачи')
            self.logger.exception('Ошибка при выполнении задачи %s, > %s', item.task_name, e)
        finally:
            self.send_result((), Status.FINALLY)
            current_item.reset(token)

    def send_result(self, result: Any, status: Status, progress: int | None = None, *,
                    text_error: str | None = None) -> None:
        """
        Обертка метода _send_result для упрощенного вызова без await или тп.
        Добавляет новые корутины для отправки результата в self._send_tasks
        и удаляет их после завершения через callback.
        """
        task = asyncio.create_task(self._send_result(result, status, progress, text_error=text_error))
        self._send_tasks.add(task)
        task.add_done_callback(self._send_tasks.discard)

    async def _send_result(self, result: Any, status: Status, progress: int | None = None, *,
                           text_error: str | None = None) -> None:
        """Отправляет результат в self.result_q без блокировки цикла событий."""
        item = current_item.get()
        await asyncio.to_thread(
            self.result_q.put,
            Result(result=result,
                   status=status,
                   progress=progress,
                   text_error=text_error,
                   progress_handler=item.progress_handler,
                   done_handler=item.done_handler,
                   finally_handler=item.finally_handler)
        )
