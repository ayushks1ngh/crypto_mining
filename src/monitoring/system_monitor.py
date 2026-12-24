import time

import psutil

# Raspberry Pi reports cpu_thermal; PCs usually report one of the others.
SENSORS = ('cpu_thermal', 'coretemp', 'k10temp')


class SystemMonitor:
    def get_stats(self):
        return {
            'cpu_usage': psutil.cpu_percent(),
            'memory_usage': psutil.virtual_memory().percent,
            'temperature': self._get_temperature(),
            'uptime': int(time.time() - psutil.boot_time()),
        }

    def _get_temperature(self):
        """CPU temperature in Celsius, or None where there is no sensor."""
        read = getattr(psutil, 'sensors_temperatures', None)
        if read is None:
            return None
        try:
            sensors = read()
        except OSError:
            return None
        for name in SENSORS:
            if sensors.get(name):
                return round(sensors[name][0].current, 1)
        return None
