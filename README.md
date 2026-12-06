# PySide6 App Template

Универсальный шаблон для быстрого создания приложений на **PySide6**
с поддержкой многопроцессности, логирования, графиков и расширяемой архитектуры.

---

### Технологии:

- pyside6
- matplotlib

### Требования:

Python версии 3.13

### Установка зависимостей

1. Клонируйте репозиторий:
   `git clone https://github.com/MrFreemanes/pyside6-app-template.git`
   и зайдите в созданную папку.
2. Создайте виртуальное окружение Python командой:
   `python -m venv .venv`
   или в IDE.
3. Активируйте окружение:
   `venv\Scripts\activate`
4. Установите зависимости: `pip install -r requirements.txt`

---

## Возможности

- Многопроцессность через `multiprocessing.Queue`.
- Связка Qt $\leftrightarrow$ Worker№1 Worker№2 и т.д. через "Bridge" (мост) и 2 очереди.
- Логгер с авто-созданием папки в `AppData\Roaming`.
- Поддержка от 1 до n количества процессов.
- AsyncWorker асинхронный процесс для I/O нагрузок.
- Базовые классы для быстрого наследования (`BaseBridge`, `BaseWindow`, `BaseWorker`, `BaseGraph`, `BaseAsyncWorker`).
- Простое создание приложения по шаблону, достаточно реализовать метод с "вычислениями" в `Worker` и
  взаимодействовать с ним в
  `MainWindow` через `self.run_task(...)`.

---

## Как создать свое приложение по шаблону

1. Скопируйте шаблон.
2. Используйте стандартный воркер `Worker` если нужен 1 Worker-процесс или создайте свой наследуя `BaseWorker` или
   `BaseAsyncWorker`.
3. Создайте свое окно, наследуя `BaseWindow`, перед этим сохранив .ui файл в формате .py в gui/ui/ из QtDesigner.
4. Если нужно, создайте свой график, наследуя `BaseGraph`, и подключите его к интерфейсу.
5. Настройте callback для отправки задачи и выполнения действий после/во время ее выполнения:
    - Создайте метод в `MainWindow` для отображения конечных расчетов (и если надо промежуточных).
    - Просто отправляйте задачу через

```python
    self.run_task(
    name_task='Имя метода в воркере',
    params='Любые параметры, необходимые для работы метода,'
           'кроме тех которые не могут подвергнуты pickle.',
    widgets_block=self.ui.widget | [self.ui.widget_1, self.ui.widget_2, ...],
    progress_handler=self.name_method,
    done_handler=self.name_done_method,
    finally_handler=self.name_finally_method
)
"""
run_task — это метод из BaseWindow, позволяющий вызвать метод в воркере по имени (name_task) 
и передать в него параметры (param) для использования их в методе воркера.
В него можно передать виджеты, имеющие метод setEnabled для их отключения,
и finally_handler, который будет вызываться при какой-либо ошибке так и при корректным 
завершении работы процесса воркера. В finally_handler можно реализовать включение виджетов или 
любой другой функционал, не требующий результата из воркера. 
done_handler и progress_handler — методы, вызываемые в зависимости от переданного в 
Result(... status=) статуса в воркере, для промежуточных и конечных действий.
Передача методов для обратной связи не обязательна, можно передать как один, например 
done_handler, так и несколько.
"""
```

---

## Использование:

### 1. Чтобы отправить задачу в стандартный воркер:

В `MainWindow` создаем методы для отображения конечного и промежуточного результата (если надо).
Создаем задачу для стандартного воркера (Worker):

```python
# Код работает при использовании стандартного класса Worker (по умолчанию).
from gui.base_window import BaseWindow
from gui.untitled.ui_untitled import Ui_MainWindow
from gui.widgets.graphs.graph import Graph
from config.config import Result


class MainWindow(BaseWindow):
    def setup_ui(self) -> None:
        """Обозначение главных переменных."""
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowTitle('Расчет чисел Фибоначчи')
        self.graph = Graph(self.ui.group_box_T1, title='Числа Фибоначчи')

    def connect_widget(self) -> None:
        self.ui.btn_calc_T1.clicked.connect(self._run)

    def _click_btn_1(self):
        self.run_task('calc',
                      {'num': 100},
                      widgets_block=[self.ui.btn_calc_T1],
                      done_handler=self._done_graph,
                      progress_handler=self._show_process_graph,
                      finally_handler=self._finally_run)

    def _done_graph(self, result: Result):
        self.graph.plot_final(*result.result)
        self.ui.progress_bar_T1.setValue(100)

    def _show_process_graph(self, result: Result):
        self.ui.progress_bar_T1.setValue(result.progress)
        self.graph.plot_realtime(*result.result)

    def _finally_run(self) -> None:
        self.ui.btn_calc.setEnabled(True)


"""
В этом коде, Worker будет выполнять метод "calc" и если он возвращает промежуточные значения 
(т.е. возврат результата со статусом RUN), то будет выполняться self._show_process_graph(result). 
При получении конечных данных (Статус DONE) выполниться метод self._done_graph(result).
Передавать статус нужно в методе Worker посредством: send_result(..., status=Status.RUN).
При завершении работы метода 'calc' будет вызван self._finally_run(), в данном случае для включения кнопки. 
Так же этот метод будет вызван при ошибке в воркере или после успешного завершения, позволяя включить кнопку
или произвести какие либо действия необходимые для нормального продолжения работы приложения.
"""
```

### 2. Если у нужно 2 и более процессов:

1. Добавляем в класс `TaskType` в `config\config.py` их название:
    - ```python
      class TaskType(Enum):
        WORKER = 'Worker'
        WRITER = 'Writer'
        # ВАЖНО: имена обязательно должны совпадать
        # с названием класса вашего воркера.
      ```
2. Добавляем его в `logs\logger_cfg.py` в виде `'log_worker_{NAME_WORKER}''`, если нужны логи.
3. Чтобы отправить задачу определенному воркеру надо:
    - Уточнить его название с помощью `TaskType` при отправке задачи:
      ```python
      from config.config import TaskType
      from gui.base_window import BaseWindow 
      
      class MainWindow(BaseWindow):
        ...
        def _run(self):
          self.run_task(
            'Имя метода', 100, 
            task_type=TaskType.NAME_WORKER # По умолчанию = TaskType.WORKER
          )
      ```
    - Если нужны callback методы, то передаем их название как в первом примере.

### 3. Как создать еще один воркер-процесс:

1. Создаем класс-наследник от `BaseWorker`.
2. Создаем метод нагрузки и подключаем его через `@BaseWorker.register_task('calc')`
   (можно несколько методов, но с разными именами в аргументе register_task(...)).
3. Пример метода:
```python
class Worker(BaseWorker):
    @BaseWorker.register_task('calc')
    def calc(self) -> None:
        """
        Пример метода с CPU нагрузкой.
        :self.item: Task из config/config.py
        """
        number = self.item.params['num']
        check_list = {1, 2}
    
        @lru_cache(maxsize=32)
        def calc(num):
            if num in (1, 2):
                return 1
            res = calc(num - 1) + calc(num - 2)
            if num not in check_list:
                self.send_result(result=(num, res), status=Status.RUN, progress=int(num / number * 100))
                check_list.add(num)
                time.sleep(0.05)  # видимость нагрузки
            return res
    
        result = calc(number)
    
        self.logger.debug('result: %s', result)
        self.send_result(result=(number, result), status=Status.DONE, progress=100)
```
4. Обращаемся к `self.run_task(name_task='calc')` в MainWindow по переданному в `register_task('...')` имени для вызова
   задачи.

### 4. Создание Bridge:

1. Наследуемся от `BaseBridge` и реализуем `_handle_result()`.
2. Распределение сигналов происходит по статусу (Satus из конфига), так же вызов методов переданных для callback
   происходит по статусу и реализован в BaseWindow в методе _result_came(result). result передается в
   signal.emit(result)
3. Пример реализации:

```python
class Bridge(BaseBridge):
    def handle_result(self, result: Result) -> None:
        match result.status:
            case Status.RUN:
                self.result_signal.emit(result)
            case Status.DONE:
                self.result_signal.emit(result)
                self.logger.debug('Получены последние данные')
            case Status.FINALLY:
                self.result_signal.emit(result)
                self.logger.debug('Получен сигнал об окончании работы метода в worker')
            case Status.ERROR:
                self.error_signal.emit(result.text_error)
                self.logger.debug('Получена ошибка: %s', result.text_error)
            case _:
                self.error_signal.emit(f'Статус не определен: {result.status}')
                self.logger.warning('Статус не определен: %s', result.status)
```

4. В `main.py` при создании `MainWindow` передаем созданный Bridge.

### 5. Как создать график:

1. Реализуем класс наследник от `BaseGraph` и реализуем 2 метода для отрисовки во время/после выполнения расчетов.
2. Создаем объект графика в `MainWindow` и передаем в него widget на котором будет строиться график
   (если на нем есть layout он будет использован, если нет то будет создан новый)
3. В методах callback, которые принимают результат выполнения задачи, можно использовать методы класса-графика для
   своевременной отрисовки.
4. Пример реализации:
   ```python
   from PySide6.QtWidgets import QWidget

   from gui.widgets.graphs.base_graph import BaseGraph
   from gui.helpers.widget_overrides import attach_context_menu

   
   class Graph(BaseGraph):
    def __init__(self, target_widget: QWidget, *, title: str = 'График'):
        super().__init__(target_widget, title)

        self.x = []
        self.y = []

        (self.line,) = self.ax.plot([], [], color='blue')

        self.show_grid()
        
        # Создание контекстного меню (правой кнопкой мыши по графику).
        attach_context_menu(self.canvas, {'Сохранить график': self.save_graph})

    def plot_realtime(self, new_x: int, new_y: int) -> None:
        """Отрисовка графика при получении промежуточных данных"""
        self.x.append(new_x)
        self.y.append(new_y)

        if len(self.x) % 2 == 0:
            self.ax.relim()
            self.ax.autoscale()

        self.line.set_data(self.x, self.y)
        self.canvas.draw_idle()

    def plot_final(self, x: int, y: int) -> None:
        """Отрисовка финального графика"""
        self.x.append(x)
        self.y.append(y)

        self.line.set_data(self.x, self.y)
        self.autoscale()

        self.x.clear()
        self.y.clear()
   ```

### 6. Config.py

```python
NAME_APP = "MyApp"  # Название папки в которой будут логи


class Status(Enum):
    """
    Используется в BaseWindow, Bridge и в worker для установки статуса выполнения и callback.
    FINALLY - служебный статус, не предназначен для использования в пользовательской логике.
    """
    RUN = 'run'  # Расчет выполняется.
    DONE = 'done'  # Расчет выполнен.
    ERROR = 'error'  # Произошла ошибка.
    FINALLY = 'finally'  # Работа метода завершена


class TaskType(Enum):
    """
    Содержит в себе имена дочерних классов от BaseWorker в workers/.
    Используется для направления задачи в нужный "Worker".
    ВАЖНО: имена должны совпадать с названиями классов-наследников BaseWorker.
    """
    WORKER = 'Worker'
    WRITER = 'Writer'


@dataclass(frozen=True)
class Task:
    """
    Датакласс для передачи задач в worker.
    :task_name: Имя метода 
    :params: Любые параметры, необходимые для работы метода, кроме тех которые не могут подвергнуты pickle.
    :task_type: TaskType, определяет в какой процесс пойдет задача.
    :progress_handler: Название метода для вызова в момент выполнения задачи.
    :done_handler: Название метода для конечного вызова.
    :finally_handler: Название метода, который выполняется при
                      ошибочном/нормальном завершении задачи. Не принимает результат.
    """
    task_name: str
    params: Any

    task_type: TaskType = TaskType.WORKER
    # название методов для вызова в GUI
    progress_handler: str | None = None
    done_handler: str | None = None
    finally_handler: str | None = None

    def __post_init__(self):
        # Валидация данных
        ...


@dataclass(frozen=True)
class Result:
    """
    Датакласс для передачи результата вычислений включая ошибки.
    :result: Любые данные полученные в ходе работы метода, кроме тех которые не могут подвергнуты pickle.
    :status: Статус выполнения задачи. От него зависит какой метод будет использован.
    :progress: % выполнения. Можно не использовать.
    :text_error: Текст ошибки который выводится в QDialog. Обязателен при Status.ERROR.
    """
    result: Any
    status: Status
    progress: int | None = None

    text_error: str | None = None
    # название методов для вызова в GUI
    progress_handler: str | None = None
    done_handler: str | None = None
    finally_handler: str | None = None

    def __post_init__(self):
        # Валидация данных
        ...

```

### 7. Как работает получение и отправка задач

1. Отправка: `MainWindow (self.run_task(...))` $\to$
   `Bridge` $\to$ `Queue` $\to$
   `Worker (если название класса и task_type совпадают)`. При попадании задачи в воркер с неподходящим именем воркер
   кидает задачу обратно в очередь и останавливается на некоторое время чтобы другой воркер ее забрал.
2. Получение: `Worker (self.send_result(...))` $\to$ `Queue` $\to$
   `Bridge` $\to$ `MainWindow (выполняются методы если их имена были переданы в Task)`

### 8. Асинхронный воркер

1. Все методы созданные для вызова через @BaseAsyncWorker.register_task('Имя задачи') должны быть созданы через async.
2. Использование данного класса было сделано похожим на стандартный класс воркера. Исключением является передача item в
   аргументах метода, а не через self.item.
3. демонстрационный код асинхронного воркера:
```python
class Parser(BaseAsyncWorker):
    @BaseAsyncWorker.register_task('parser_1')
    async def pars_1(self, item: Task) -> None:
        await asyncio.sleep(4)
        self.send_result((item.params), Status.DONE)
```
4. Будущее улучшение: возможность задавать количество асинхронно работающих корутин.
5. Класс родитель асинхронного воркера:
```python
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

```

---

## Будущие улучшения

- [ ] Возможность передавать данные из воркера-А в воркер-В
