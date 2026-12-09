import multiprocessing as mp
from queue import Queue
from typing import Any
from unittest import TestCase, main
from unittest.mock import MagicMock, patch

from config.config import Status, Task
from core.workers.base_workers.abstract_worker import AbstractWorker

NAME_FUNC = 'test_register_task'


class TestAbstractWorker(AbstractWorker):
    def run(self) -> None:
        pass

    def send_result(self, result: Any, status: Status, progress: int | None = None, *,
                    text_error: str | None = None) -> None:
        pass

    def _distributor(self, item: Task) -> None:
        pass

    @AbstractWorker.register_task(NAME_FUNC)
    def func(self):
        pass


class AbstractWorkerTest(TestCase):
    def setUp(self):
        self.task_q = Queue()
        self.result_q = Queue()
        self.worker = TestAbstractWorker(self.task_q, self.result_q)

        self.worker.logger = MagicMock()

    def test_task_map(self):
        self.assertIn(NAME_FUNC, self.worker._task_map)

    def test_init(self):
        self.assertIsNone(self.worker.worker)
        self.assertIsNone(self.worker.item)
        self.assertIs(self.worker.task_q, self.worker.task_q)
        self.assertIs(self.worker.result_q, self.worker.result_q)
        self.assertIsInstance(self.worker.stop_event, type(mp.Event()))

    @patch('core.workers.base_workers.abstract_worker.mp')
    def test_start(self, mp_mock):
        self.worker.start()

        mp_mock.Process.assert_called_once_with(
            target=self.worker.run,
            daemon=True,
            name=f'{self.worker.__class__.__name__}_process'
        )
        self.worker.worker.start.assert_called_once()

    def test_stop(self):
        self.worker.stop_event = MagicMock()
        self.worker.worker = MagicMock()

        self.worker.stop()

        self.worker.stop_event.set.assert_called_once()
        self.worker.worker.join.assert_called_once()
        self.worker.logger.debug.assert_called_once_with('%s остановлен', 'TestAbstractWorker')

if __name__ == '__main__':
    main()
