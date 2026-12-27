"""Worker OCR local dùng tuần tự, tự đóng sau thời gian không hoạt động."""
import atexit
import json
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading

from ocr.rapid_reader import runtime_python


class RapidWorker:
    def __init__(self, idle_seconds=300, uppercase_dir=None):
        self.uppercase_dir = uppercase_dir
        self.process = None
        self.lock = threading.RLock()
        self.timer = None
        self.idle_seconds = idle_seconds
        self.last_pid = None
        self.generation = 0
        atexit.register(self.close)

    def _start(self):
        if self.process is not None and self.process.poll() is None:
            return
        if self.process is not None:
            self.close()
        env = dict(os.environ, OMP_NUM_THREADS='1', OMP_THREAD_LIMIT='1')
        if self.uppercase_dir:
            env.setdefault("OCR_VIE_UPPERCASE_DIR", str(self.uppercase_dir))
        self.process = subprocess.Popen(
            [str(runtime_python()), '-X', 'utf8', str(Path(__file__).with_name('rapid_reader.py')), '--serve'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', bufsize=1,
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        self.responses = queue.Queue()
        process, responses = self.process, self.responses

        def receive():
            try:
                for line in process.stdout:
                    responses.put(json.loads(line))
            except Exception as error:
                responses.put({'ok': False, 'error': str(error)})
            finally:
                responses.put({'ok': False, 'error': 'Worker OCR đã dừng.'})

        threading.Thread(target=receive, daemon=True).start()

    def recognize(self, image_path, use_cls=True, language='eng', vie_model_dir=None):
        with self.lock:
            self.generation += 1
            if self.timer is not None:
                self.timer.cancel()
            self._start()
            try:
                with tempfile.TemporaryDirectory(prefix='rapid_ui_') as temporary:
                    output = Path(temporary)/'result.json'
                    request = dict(image_path=str(Path(image_path).resolve()), output=str(output),
                                   use_cls=use_cls, language=language,
                                   vie_model_dir=str(Path(vie_model_dir).resolve()) if vie_model_dir else None)
                    self.process.stdin.write(json.dumps(request)+'\n')
                    self.process.stdin.flush()
                    response = self.responses.get(timeout=240 if language == 'vie' else 120)
                    if not response['ok']:
                        raise RuntimeError(response['error'])
                    self.last_pid = response['pid']
                    return json.loads(output.read_text(encoding='utf-8'))
            except queue.Empty as error:
                self.close()
                raise TimeoutError('OCR quá thời gian; hãy thử lại với một trang nhỏ hơn.') from error
            except (OSError, ValueError):
                self.close()
                raise
            finally:
                self.timer = threading.Timer(self.idle_seconds, self._close_idle, args=(self.generation,))
                self.timer.daemon = True
                self.timer.start()

    def _close_idle(self, generation):
        with self.lock:
            if generation == self.generation:
                self.close()

    def close(self):
        with self.lock:
            if self.timer is not None:
                self.timer.cancel()
                self.timer = None
            if self.process is not None:
                process, self.process = self.process, None
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
                process.stdin.close()
                process.stdout.close()
