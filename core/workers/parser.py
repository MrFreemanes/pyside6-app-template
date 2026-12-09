import asyncio

from config.config import Status
from config.config import Task
from core.workers.base_workers.base_async_worker import BaseAsyncWorker


class Parser(BaseAsyncWorker):
    """
    Пример реализации класса BaseAsyncWorker.
    Все методы обернутые в @BaseAsyncWorker.register_task('имя задачи') должны быть async def method.
    """

    @BaseAsyncWorker.register_task('parser_1')
    async def pars_1(self, item: Task) -> None:
        await asyncio.sleep(4)
        print(item.params)
        self.send_result((1, 1), Status.DONE)

    @BaseAsyncWorker.register_task('parser_2')
    async def pars_2(self, item: Task) -> None:
        await asyncio.sleep(2)
        print(item.params)

    @BaseAsyncWorker.register_task('parser_3')
    async def pars_3(self, item: Task) -> None:
        await asyncio.sleep(1)
        print(item.params)
