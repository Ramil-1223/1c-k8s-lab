import json
import os
import logging

# Проверка существования конфигурационного файла
if not os.path.exists("data/config.json"):
    logging.error("Файл конфигурации config.json не найден")
    print(
        "ERROR: Файл конфигурации config.json не найден. "
        "Смотрите подробности в output/error.log"
    )
    exit(1)


# Чтение файлов конфигурации
with open('data/config.json') as file:
    config = json.load(file)


data_file = [data["data_file"] for data in config["ras_server"]]
list_host = [srv["host"] for srv in config["ras_server"]]
ras_port = [port["ras_port"] for port in config["ras_server"]]
rac_path = config["rac_path"]
