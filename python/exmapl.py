
'''
Controls:
  <name|number> + Enter  - Log current batch as that item type.
  ? | help | list        - Show available items.
  Ctrl+C                 - Stop.
'''

from gdx import gdx
from playsound3 import playsound
import threading
import queue

#init 
gdx = gdx.gdx()

# Keys: item name. Values: weight of ONE unit, in the SAME unit
# the sensor reports Newtons
#TODO TUNE NUMBAS
ITEMS = {
    'nail':      0.005,   # 
    'screw':     0.030,   # 
    'washer':    0.010,   # 
    'paperclip': 0.010,   #
    'coin':      0.025,   # 
}

TIME_BETWEEN_READINGS_S = 0.5
NUMBER_OF_READINGS      = 300
DIGITS_OF_PRECISION     = 3
DEVICE                  = 'GDX-HD 156000U7'
SOUND_FILE              = 'audio/freesound_community-store-scanner-beep-90395.mp3'

offset = -1.00

# Data storage
sensor_times = []
raw_readings = []
net_readings = []
item_log     = []   # list of (name, weight, quantity)

#for smooth execution
input_queue = queue.Queue()
_items_list = list(ITEMS.keys())

def _print_menu():
    print('  Available items:')
    for idx, name in enumerate(_items_list, 1):
        print(f'    {idx}. {name}  (unit weight: {ITEMS[name]})')

def _read_stdin():
    while True:
        try:
            line = input().strip().lower()
        except EOFError:
            return
        if not line:
            continue
        if line in ('?', 'help', 'list'):
            _print_menu()
            continue
        # Number selector (1-based)
        if line.isdigit():
            idx = int(line) - 1
            if 0 <= idx < len(_items_list):
                input_queue.put(_items_list[idx])
            else:
                print(f"  [!] No item #{line}. Type '?' for options.")
            continue
        # Exact name
        if line in ITEMS:
            input_queue.put(line)
            continue
        # Unique prefix (e.g. 'na' → 'nail')
        matches = [n for n in _items_list if n.startswith(line)]
        if len(matches) == 1:
            input_queue.put(matches[0])
        elif len(matches) > 1:
            print(f"  [!] Ambiguous '{line}': {', '.join(matches)}")
        else:
            print(f"  [!] Unknown '{line}'. Type '?' for options.")

#threading for concurrency
threading.Thread(target=_read_stdin, daemon=True).start()

gdx.open(connection='usb', device_to_open=DEVICE)
gdx.select_sensors([1])

#get data before run
column_headers = gdx.enabled_sensor_info()
sensor_label   = column_headers[0]
unit           = str('Pounds')

gdx.start(TIME_BETWEEN_READINGS_S * 1000)

collection_complete = False
t        = 0.0
i        = 0
baseline = 0.0

print('\n Weigh Station')
playsound('audio/47313572-soft-startup-sound-269291.mp3')
print(f'Sensor : {sensor_label}')
_print_menu()
print('\nType item name or number + Enter. Ctrl+C to stop.\n')
print(f'{"Time":<8} {"Item":<12} {"Weight":>10} {"Unit Wt":>10} {"Qty":>6} {"Unit":>4}')
print('-' * 57)

while not collection_complete:
    try:
        for i in range(NUMBER_OF_READINGS):
            measurements = gdx.read()
            if measurements is None:
                break
            raw_value = measurements[0]

            # Did the user submit an item this tick?
            try:
                item_name = input_queue.get_nowait()
            except queue.Empty:
                item_name = None

            if item_name is not None:
                # Sound plays before the capture
                playsound(SOUND_FILE)

                # freshest reading after the sound finishes
                fresh = gdx.read()
                if fresh is not None:
                    raw_value = fresh[0]

                # convert to pounds
                weight      = (raw_value - offset - baseline)/4.448
                unit_weight = ITEMS[item_name]
                quantity    = round(weight / unit_weight) if unit_weight > 0 else 0
                baseline   += weight

                sensor_times.append(round(t, 2))
                raw_readings.append(raw_value)
                net_readings.append(weight)
                item_log.append((item_name, weight, quantity))


                print(f'{t:<8.2f} {item_name:<12} '
                      f'{weight:>10.{DIGITS_OF_PRECISION}f} '
                      f'{unit_weight:>10.{DIGITS_OF_PRECISION}f} '
                      f'{quantity:>6d}  {unit}')

            t += TIME_BETWEEN_READINGS_S

        collection_complete = True
        gdx.stop()
        gdx.close()
        print(f'\nComplete  Items: {len(item_log)} | Duration: {t:.1f} s')

    except KeyboardInterrupt:
        collection_complete = True
        gdx.stop()
        gdx.close()
        print(f'\nStopped Items: {len(item_log)} | Duration: {t:.1f} s')

        