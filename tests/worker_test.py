from queue import Queue
from unittest import TestCase, main
from unittest.mock import MagicMock

from config.config import Result, Status, Task
from core.workers.worker import Worker


class WorkerTest(TestCase):
    def setUp(self):
        self.task_q = Queue()
        self.result_q = Queue()
        self.worker = Worker(self.task_q, self.result_q)

        self.worker.logger = MagicMock()

    def test_calc(self):
        self.task_q.put(
            Task(
                'calc',
                {'num': 3},
                done_handler='done_handler',
                progress_handler='progress_handler',
                finally_handler='finally_handler'
            )
        )
        self.worker.stop_event.is_set = MagicMock(side_effect=[False, True])
        self.worker.run()

        self.assertEqual(self.result_q.get(),
                         Result(
                             result=(3, 2),
                             status=Status.RUN,
                             progress=100,
                             done_handler='done_handler',
                             progress_handler='progress_handler',
                             finally_handler='finally_handler'
                         )
                         )

        self.assertEqual(self.result_q.get(),
                         Result(
                             result=(3, 2),
                             status=Status.DONE,
                             progress=100,
                             done_handler='done_handler',
                             progress_handler='progress_handler',
                             finally_handler='finally_handler'
                         )
                         )

        self.assertEqual(self.result_q.get(),
                         Result(
                             result=(),
                             status=Status.FINALLY,
                             done_handler='done_handler',
                             progress_handler='progress_handler',
                             finally_handler='finally_handler'
                         )
                         )

        self.assertTrue(self.result_q.empty())


if __name__ == '__main__':
    main()
