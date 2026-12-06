import queue
import asyncio
from typing import Any
from contextvars import ContextVar

from config.config import Status, Task, Result
from core.workers.base_workers.abstract_worker import AbstractWorker

current_item: ContextVar[Task] = ContextVar('current_item')


class BaseAsyncWorker(AbstractWorker):
    def setup(self) -> None:
        self._send_tasks = set()
        self._active_tasks = set()

    def run(self) -> None:
        asyncio.run(self._run())

    async def _run(self) -> None:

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

        if self._active_tasks:
            await asyncio.gather(*self._active_tasks, return_exceptions=True)
        if self._send_tasks:
            await asyncio.gather(*self._send_tasks, return_exceptions=True)

    async def _distributor(self, item: Task) -> None:
        token = current_item.set(item)
        handler = self._task_map.get(item.task_name)
        if handler is None:
            self.logger.error('Неизвестная задача: %s', item.task_name)
            self.send_result((), Status.FINALLY)
            current_item.reset(token)
            return

        try:
            await handler(self, item)
        except Exception as e:
            self.send_result((), Status.ERROR, text_error='Ошибка при выполнении задачи')
            self.logger.exception('Ошибка при выполнении задачи %s, > %s', item.task_name, e)
        finally:
            self.send_result((), Status.FINALLY)
            current_item.reset(token)

    def send_result(self, result: Any, status: Status, progress: int | None = None, *,
                    text_error: str | None = None) -> None:
        task = asyncio.create_task(self._send_result(result, status, progress, text_error=text_error))
        self._send_tasks.add(task)
        task.add_done_callback(self._send_tasks.discard)

    async def _send_result(self, result: Any, status: Status, progress: int | None = None, *,
                           text_error: str | None = None) -> None:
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
