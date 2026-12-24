import os
import re
import shutil
import subprocess
import threading
from collections import deque
from datetime import datetime, timezone

POOL_PATTERN = re.compile(r'^stratum\+(tcp|ssl|tcps)://[A-Za-z0-9.-]+:\d{1,5}$')
WALLET_PATTERN = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:-]{5,127}$')
RATE_PATTERN = re.compile(r'([\d.]+)\s*([kMG]?)(?:hash|H)/s', re.IGNORECASE)
KILOHASHES = {'': 0.001, 'k': 1, 'm': 1000, 'g': 1_000_000}
# cpuminer-multi installs "cpuminer"; the original cpuminer installs "minerd".
MINER_NAMES = ('cpuminer', 'minerd')


def _error(message):
    return {'status': 'error', 'message': message}


class MiningManager:
    """Runs one cpuminer process and tracks what it reports."""

    def __init__(self, default_pool='', default_threads=2, miner_path=''):
        self.default_pool = default_pool
        self.default_threads = default_threads
        self.miner_path = miner_path
        self._lock = threading.RLock()
        self._process = None
        self._reset()

    def _reset(self, pool='', wallet='', threads=0):
        self._started_at = None
        self._hashrate = 0.0
        self._shares = 0
        self._pool, self._wallet, self._threads = pool, wallet, threads
        self._last_error = ''
        self._log = deque(maxlen=20)

    def _find_miner(self):
        names = (self.miner_path,) if self.miner_path else MINER_NAMES
        return next((path for path in map(shutil.which, names) if path), None)

    def _is_running(self):
        return self._process is not None and self._process.poll() is None

    def start_mining(self, config):
        if not isinstance(config, dict):
            return _error('Expected a JSON object')
        pool = str(config.get('pool_url') or self.default_pool).strip()
        wallet = str(config.get('wallet_address') or '').strip()
        try:
            threads = int(config.get('threads', self.default_threads))
        except (TypeError, ValueError):
            return _error('Threads must be a number')

        if not wallet:
            return _error('Wallet address is required')
        if not WALLET_PATTERN.match(wallet):
            return _error('Wallet address is not valid')
        if not POOL_PATTERN.match(pool):
            return _error('Pool URL must look like stratum+tcp://host:port')
        cores = os.cpu_count() or 1
        if not 1 <= threads <= cores:
            return _error(f'Threads must be between 1 and {cores}')

        with self._lock:
            if self._is_running():
                return _error('Mining is already running')
            miner = self._find_miner()
            if not miner:
                return _error('Mining software not found. Install cpuminer or set MINER_PATH.')
            self._reset(pool, wallet, threads)
            try:
                process = subprocess.Popen(
                    [miner, '-a', 'scrypt', '-o', pool, '-u', wallet, '-p', 'x', f'--threads={threads}'],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    errors='replace',
                )
            except OSError as error:
                return _error(f'Failed to start mining: {error}')
            self._process = process
            self._started_at = datetime.now(timezone.utc)
        threading.Thread(target=self._read_output, args=(process,), daemon=True).start()
        return {'status': 'success', 'message': 'Mining started'}

    def _read_output(self, process):
        for line in process.stdout:
            self._parse_line(line.strip())
        code = process.wait()
        with self._lock:
            # stop_mining clears _process first, so this only sees unexpected exits.
            if self._process is process:
                last_line = self._log[-1] if self._log else 'no output'
                self._last_error = f'Miner exited with code {code}: {last_line}'
                self._process = None

    def _parse_line(self, line):
        if not line:
            return
        with self._lock:
            self._log.append(line)
            lowered = line.lower()
            accepted = 'accepted' in lowered
            if accepted:
                self._shares += 1
            # Other lines report one thread only, so they would understate the rate.
            if accepted or 'total' in lowered:
                match = RATE_PATTERN.search(line)
                if match:
                    self._hashrate = float(match[1]) * KILOHASHES[match[2].lower()]

    def stop_mining(self):
        with self._lock:
            process, running = self._process, self._is_running()
            self._process = None
            self._hashrate = 0.0
        if not running:
            return _error('Mining is not running')
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        return {'status': 'success', 'message': 'Mining stopped'}

    def get_status(self):
        with self._lock:
            running = self._is_running()
            uptime = (datetime.now(timezone.utc) - self._started_at).total_seconds() if running else 0
            return {
                'is_mining': running,
                'uptime': int(uptime),
                'hashrate_khs': round(self._hashrate, 2) if running else 0,
                'shares_found': self._shares,
                'pool': self._pool,
                'wallet': self._wallet,
                'threads': self._threads,
                'error': self._last_error,
                'coin': 'DOGE',
            }
