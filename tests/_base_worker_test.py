from enum import Enum
from queue import Queue
from unittest import TestCase, main
from unittest.mock import MagicMock, Mock

from config.config import Result, Status, Task
from core.workers.base_workers.base_worker import BaseWorker

NAME_FUNC = 'put_back'


class TestWorker(BaseWorker):
    @BaseWorker.register_task(NAME_FUNC)
    def put_back(self):
        self.send_result(self.item.params, Status.DONE, 100)


class TestTask(Task):
    def __post_init__(self):
        pass


class TaskType(Enum):
    TEST_WORKER = 'TestWorker'


class BaseWorkerTest(TestCase):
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

    def test_distributor(self):
        distributor = TestWorker._distributor
        self_mock = Mock()
        handler_func_mock = MagicMock()
        self_mock._task_map = {NAME_FUNC: handler_func_mock}
        item_mock = Mock()
        item_mock.task_name = NAME_FUNC

        distributor(self_mock, item_mock)

        handler_func_mock.assert_called_once()
        self_mock.send_result.assert_called_once_with((), Status.FINALLY)

    def test_distributor_for_an_undefined_name(self):
        distributor = TestWorker._distributor
        self_mock = Mock()
        self_mock.result_q = Mock()
        self_mock.logger = Mock()
        self_mock._task_map = {}
        item_mock = Mock()
        item_mock.task_name = NAME_FUNC

        distributor(self_mock, item_mock)

        self.assertEqual(
            self_mock.logger.error.call_args[0],
            ('Неизвестная задача: %s', NAME_FUNC)
        )
        self_mock.send_result.assert_called_once_with((), Status.FINALLY)

    def test_send_result(self):
        send_result = BaseWorker.send_result
        self_mock = Mock()

        result = ()
        status = Status.ERROR
        progress = 100
        text_error = 'Error'
        self_mock.item.progress_handler = 'progress_handler'
        self_mock.item.done_handler = 'done_handler'
        self_mock.item.finally_handler = 'finally_handler'

        send_result(self_mock, result, status, progress, text_error=text_error)

        self_mock.result_q.put.assert_called_once_with(
            Result(result=result,
                   status=status,
                   progress=progress,
                   text_error=text_error,
                   progress_handler=self_mock.item.progress_handler,
                   done_handler=self_mock.item.done_handler,
                   finally_handler=self_mock.item.finally_handler)
        )


if __name__ == '__main__':
    main()
