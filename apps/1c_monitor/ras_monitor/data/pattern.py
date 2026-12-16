import json
import os
import logging

if not os.path.exists("data/patterns.json"):
    logging.error("Файл конфигурации patterns.json не найден")
    print('ERROR: Файл конфигурации patterns.json не найден. Смотрите подробности в output/error.log')
    exit(1)

with open("data/patterns.json") as file:
    general_patterns = json.load(file)

# Задаем regex-паттерны из файла patterns.json
cluster_patterns = general_patterns[r"cluster_patterns"]
manager_patterns = general_patterns[r"manager_patterns"]
workserver_patterns = general_patterns[r"workserver_patterns"]
workprocess_patterns = general_patterns[r"workprocess_patterns"]
infobase_patterns = general_patterns[r"infobase_patterns"]
#connection_patterns = general_patterns[r"connection_patterns"]
session_patterns = general_patterns[r"session_patterns"]
