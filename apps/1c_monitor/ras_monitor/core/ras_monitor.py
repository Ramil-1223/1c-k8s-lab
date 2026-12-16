from datetime import datetime
from pathlib import Path
from data.pattern import cluster_patterns, manager_patterns, session_patterns, infobase_patterns, workserver_patterns, workprocess_patterns
from data.config_srv_list import list_host, rac_path, data_file, ras_port
import subprocess
import re
import os
import logging
import time
import json
import signal

# Настройка сбора ошибок
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(filename=os.path.join(OUTPUT_DIR, "error.log"), level=logging.ERROR, format='%(asctime)s - %(levelname)s - %(message)s', encoding='utf-8')

# Чтение секрета
def read_secret(name: str) -> str:
    secret_file = Path(f"/ras_monitor/secrets/{name}")
    return secret_file.read_text(encoding="utf-8").strip()

rac_login = read_secret("login")
rac_password = read_secret("pwd")

running = True

def handle_sigterm(signum, frame):
    global running
    logging.info("Получен сигнал остановки (SIGTERM). Завершаем цикл...")
    running = False

signal.signal(signal.SIGTERM, handle_sigterm)
signal.signal(signal.SIGINT, handle_sigterm)

class racObject:
    def __init__(self, cluster, rac_cmd, search_patterns, object_type):   
        self.cluster = cluster # Определение кластера
        self.rac_cmd = rac_cmd # Команда для запроса в rac (например 'cluster list' для выведения списка кластеров)
        self.search_patterns = search_patterns # Regex-паттерны для парсинга требуемых свойств кластера
        self.object_type = object_type # Тип инициализируемого объекта (например 'cluster', 'manager', 'session'...)

    def rac_list(self): # Метод для выполнения запроса к RAS серверу. Вызывается в методе get_properties()
        exec_cmd = [rac_path, str(self.cluster)] + self.rac_cmd.split()
        try:
            return subprocess.check_output(exec_cmd, stderr=subprocess.STDOUT).decode('utf-8') # На вход подаются путь до утилиты rac, команда rac_cmd
        except subprocess.CalledProcessError as err:
            error_msg = "Не удалось получить данные от ras сервера: " + err.output.decode('utf-8').replace('\r\n',' ')
            logging.error(error_msg)
            print('ERROR: Произошла ошибка при выполнении скрипта. Смотрите подробности в файле "error.log"')
            raise RuntimeError(error_msg)

    def get_properties(self): # Функция для обработки и парсинга вывода команды rac
        property_list = racObject.rac_list(self) # Вызов метода rac_list()
        properties = {} # Словарь, содержащий упорядоченный и форматированный вывод команды rac. Форматирование осуществляется на основе регулярных выражений заданных в файле patterns.json
        properties_list= []
        for key, pattern in self.search_patterns.items(): # Цикл по всем регулярным выражениям для данного объекта
            property = re.findall(f"{pattern}", property_list, flags=re.MULTILINE) # Поиск regex в выводе rac
            for i in range(len(property)): # Совпадений regex может быть несколько. Подсчитываем их число и идентифицируем владельца совпадения (например, рабочий процесс, которому принадлежит данный найденный 'pid')
                property_owner = f"{self.object_type}_%d" %(i + 1)
                if property_owner not in properties:
                    properties[property_owner] = {}
                if property[i].isdigit():
                    property[i] = int(property[i])
                else: 
                    try: property[i] = float(property[i])
                    except: pass
                properties[property_owner][key] = property[i] # Записываем свойство в словарь
        for key in properties:
            properties_list.append(properties[key])
        return properties_list


def collect_data():
    clusters_data = []
    for i in list_host:
        get_clusters_data = racObject(i, 'cluster list', cluster_patterns, 'cluster').get_properties()
        clusters_data.extend(get_clusters_data)

    for i in range(len(clusters_data)):
        cluster_id = clusters_data[i]['id']
        cluster_host = list_host[i]
        cluster_port = ras_port[i] 
        cluster_auth = f"--cluster={cluster_id} --cluster-user={rac_login} --cluster-pwd={rac_password}"
        
        managers_data = racObject(f'{cluster_host}:{cluster_port}', f'manager list {cluster_auth}', manager_patterns, 'manager').get_properties()
        workservers_data = racObject(f'{cluster_host}:{cluster_port}', f'server list {cluster_auth}', workserver_patterns, 'workserver').get_properties()
        infobases_data = racObject(f'{cluster_host}:{cluster_port}', f'infobase summary list {cluster_auth}', infobase_patterns, 'infobase').get_properties()

        for k in range(len(workservers_data)):
            workserver_id = workservers_data[k]['id']
            workprocess_data = racObject(f'{cluster_host}:{cluster_port}', f'process list --server={workserver_id} {cluster_auth}', workprocess_patterns, 'workprocess').get_properties()
            workservers_data[k]['workprocesses'] = workprocess_data
            
        sessions_data = racObject(f'{cluster_host}:{cluster_port}', f'session list {cluster_auth}', session_patterns, 'session').get_properties()

        for j in range(len(infobases_data)):
            for k in range(len(sessions_data)):
                if sessions_data[k]["infobase"] == infobases_data[j]["infobase"]:
                    sessions_data[k]["infobase-name"] = infobases_data[j]["name"]
        
        clusters_data[i]['managers'] = managers_data
        clusters_data[i]['workservers'] = workservers_data
        clusters_data[i]['infobases'] = infobases_data
        clusters_data[i]['sessions'] = sessions_data

        clusters = {'clusters': [clusters_data[i]]}
        json_data = json.dumps(clusters, ensure_ascii=False, indent=2)

        output_file = OUTPUT_DIR / data_file[i]

        with open(output_file, 'w', encoding='utf8') as json_file:
            json_file.write(json_data)

if __name__ == "__main__":
    POLL_INTERVAL = 30  # Интервал опроса в секундах
    logging.info("Запуск службы мониторинга RAS...")
    
    while running:
        try:
            collect_data()
        except Exception as e:
            logging.error(f"Ошибка в цикле сбора данных: {e}")
        
        for _ in range(POLL_INTERVAL):
            if not running:
                break
            time.sleep(1)
