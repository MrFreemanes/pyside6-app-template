import asyncio
from contextvars import ContextVar
from enum import Enum
from queue import Queue
from unittest import main, IsolatedAsyncioTestCase
from unittest.mock import MagicMock, AsyncMock, patch, call

from config.config import Result, Status, Task
from core.workers.base_workers.base_async_worker import BaseAsyncWorker

NAME_FUNC = 'put_back'
current_item: ContextVar[Task] = ContextVar('current_item')


class TestWorker(BaseAsyncWorker):
    @BaseAsyncWorker.register_task(NAME_FUNC)
    async def put_back(self, item):
        self.send_result(item.params, Status.DONE, 100)

    @BaseAsyncWorker.register_task('task_a')
    async def task_a(self, item):
        await asyncio.sleep(0.1)
        self.send_result('A', Status.DONE)

    @BaseAsyncWorker.register_task('task_b')
    async def task_b(self, item):
        self.send_result('B', Status.DONE)


class TestTask(Task):
    def __post_init__(self):
        pass


class TaskType(Enum):
    TEST_WORKER = 'TestWorker'


class BaseAsyncWorkerTest(IsolatedAsyncioTestCase):
    def setUp(self):
        self.task_q = Queue()
        self.result_q = Queue()
        self.worker = TestWorker(self.task_q, self.result_q)

        self.worker.logger = MagicMock()

    def test_run(self):
        self.task_q.put(
            TestTask(task_name=NAME_FUNC,
                     params=10,
                     done_handler='done_handler',
                     progress_handler='progress_handler',
                     task_type=TaskType.TEST_WORKER)
        )

        self.worker.stop_event.is_set = MagicMock(side_effect=[False, True])
        self.worker.run()

        self.assertEqual(
            self.result_q.get(),
            Result(result=10,
                   status=Status.DONE,
                   progress=100,
                   text_error=None,
                   progress_handler='progress_handler',
                   done_handler='done_handler')
        )
        self.assertEqual(
            self.result_q.get(),
            Result(result=(),
                   status=Status.FINALLY,
                   text_error=None,
                   progress_handler='progress_handler',
                   done_handler='done_handler')
        )

    @patch('core.workers.base_workers.base_async_worker.asyncio.gather', new_callable=AsyncMock)
    def test_end(self, gather_mock):
        self.worker.stop_event.is_set = MagicMock(side_effect=[True])
        self.worker._active_tasks = {1, 2}
        self.worker._send_tasks = {3, 4}

        self.worker.run()

        self.assertEqual(
            gather_mock.await_args_list,
            [
                call(*self.worker._active_tasks, return_exceptions=True),
                call(*self.worker._send_tasks, return_exceptions=True),
            ],
        )

    def test_setup(self):
        self.assertIsInstance(self.worker._send_tasks, set)
        self.assertIsInstance(self.worker._active_tasks, set)

    async def test_distributor(self):
        distributor = BaseAsyncWorker._distributor
        self_mock = MagicMock()

        async_func = AsyncMock()
        self_mock.put_back = async_func
        self_mock._task_map = {NAME_FUNC: async_func}
        item = MagicMock()
        item.task_name = NAME_FUNC

        await distributor(self_mock, item)

        async_func.assert_awaited_once_with(self_mock, item)
        self_mock.send_result.assert_called_once_with((), Status.FINALLY)

    async def test_distributor_for_an_undefined_name(self):
        distributor = BaseAsyncWorker._distributor
        self_mock = MagicMock()

        self_mock._task_map = {}
        item = MagicMock()
        item.task_name = NAME_FUNC

        await distributor(self_mock, item)

        self.assertEqual(
            self_mock.logger.error.call_args_list[0],
            call('Неизвестная задача: %s', NAME_FUNC)
        )
        self.assertEqual(
            self_mock.send_result.call_args_list,
            [
                call((), Status.ERROR, text_error='Неизвестная задача'),
                call((), Status.FINALLY)
            ]
        )

    async def test_distributor_error(self):
        distributor = BaseAsyncWorker._distributor
        self_mock = MagicMock()

        err = ZeroDivisionError('1/0')
        async_func = AsyncMock(side_effect=err)
        self_mock.put_back = async_func
        self_mock._task_map = {NAME_FUNC: async_func}
        item = MagicMock()
        item.task_name = NAME_FUNC

        await distributor(self_mock, item)

        self_mock.logger.exception.assert_called_once_with(
            'Ошибка при выполнении задачи %s, > %s',
            item.task_name,
            err
        )
        self.assertEqual(
            self_mock.send_result.call_args_list,
            [
                call((), Status.ERROR, text_error='Ошибка при выполнении задачи'),
                call((), Status.FINALLY)
            ]
        )

    @patch('core.workers.base_workers.base_async_worker.asyncio')
    def test_send_result(self, asyncio_mock):
        send_result = BaseAsyncWorker.send_result
        self_mock = MagicMock()
        task = MagicMock()
        asyncio_mock.create_task.return_value = task
        self_mock._send_tasks.discard = 12
        self_mock._send_result.return_value = 'func'

        send_result(
            self=self_mock,
            result=1,
            status=Status.DONE,
            progress=100
        )

        asyncio_mock.create_task.assert_called_once_with('func')
        self_mock._send_tasks.add.assert_called_once_with(task)
        task.add_done_callback.assert_called_once_with(12)

    @patch('core.workers.base_workers.base_async_worker.current_item')
    @patch('core.workers.base_workers.base_async_worker.asyncio.to_thread', new_callable=AsyncMock)
    async def test_real_send_result(self, to_thread_mock, current_item_mock):
        send_result = BaseAsyncWorker._send_result
        self_mock = MagicMock()

        item = MagicMock()
        current_item_mock.get.return_value = item
        item.progress_handler = 'progress_handler'
        item.done_handler = 'done_handler'
        item.finally_handler = 'finally_handler'

        await send_result(
            self=self_mock,
            result=1,
            status=Status.DONE,
            progress=100
        )

        to_thread_mock.assert_awaited_once_with(
            self_mock.result_q.put,
            Result(
                result=1,
                status=Status.DONE,
                progress=100,
                text_error=None,
                progress_handler=item.progress_handler,
                done_handler=item.done_handler,
                finally_handler=item.finally_handler
            )
        )

    async def test_context_isolation(self):
        self.task_q.put(TestTask(
            task_name='task_a',
            params={},
            task_type=TaskType.TEST_WORKER,
            done_handler='callback_a',
        ))

        self.task_q.put(TestTask(
            task_name='task_b',
            params={},
            task_type=TaskType.TEST_WORKER,
            done_handler='callback_b',
        ))

        self.worker.stop_event.is_set = MagicMock(side_effect=[False, False, True])

        await self.worker._run()

        results = [self.result_q.get(timeout=2) for _ in range(4)]
        done_results = [r for r in results if r.status == Status.DONE]
        handlers = {r.result: r.done_handler for r in done_results}

        self.assertEqual(handlers, {
            'A': 'callback_a',
            'B': 'callback_b',
        })


if __name__ == '__main__':
    main()
