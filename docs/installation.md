# Установка и развёртывание 1C Kubernetes Lab

## 1. Назначение

Документ описывает подготовку окружения и развёртывание лабораторной инфраструктуры `1c-k8s-lab`.

В качестве платформы контейнеризации используется Docker, а для оркестрации — Kubernetes-кластер, созданный с помощью kind.

Инструкция ориентирована на Arch Linux и текущую конфигурацию проекта.

> Все команды необходимо выполнять из корневого каталога репозитория, если не указано иное.

## 2. Требования

### 2.1. Аппаратные требования

Требования зависят от состава развёрнутых компонентов.

Для текущего учебного стенда рекомендуется:

| Ресурс | Рекомендуемое значение |
|---|---:|
| CPU | 8 потоков |
| RAM | 16 GiB |
| Storage | 50 GiB свободного места |
| Architecture | x86_64 |

Это ориентиры для лабораторного стенда, а не минимальные требования производителя 1С.

### 2.2. Программные требования

Необходимы:

- Arch Linux;
- Docker Engine;
- kind;
- kubectl;
- Helm;
- Git.

Также требуется доступ к дистрибутиву 1С:Предприятие соответствующей версии.

## 3. Подготовка операционной системы

### 3.1. Установка необходимых инструментов

На Arch Linux инструменты можно установить через pacman:

```bash
sudo pacman -Syu
sudo pacman -S docker kubectl helm git
```

Установку kind необходимо выполнять способом, предусмотренным для используемой версии Arch Linux.

Проверить наличие инструментов:

```bash
docker --version
kubectl version --client
helm version
git --version
kind version
```

### 3.2. Запуск Docker

Включить и запустить Docker:

```bash
sudo systemctl enable --now docker
```

Проверить состояние:

```bash
sudo systemctl status docker
```

Проверить доступность Docker Engine:

```bash
sudo docker info
```

Для работы без `sudo` можно добавить пользователя в группу docker:

```bash
sudo usermod -aG docker "$USER"
```

После этого необходимо перелогиниться.

**Важно:** членство в группе `docker` фактически предоставляет привилегии уровня root. Добавляй пользователя в эту группу только если осознаёшь последствия.

## 4. Получение проекта

Клонировать репозиторий:

```bash
git clone https://github.com/Ramil-1223/1c-k8s-lab.git
```

Перейти в каталог:

```bash
cd 1c-k8s-lab
```

Проверить структуру:

```bash
ls -la
```

## 5. Подготовка дистрибутива 1С

Дистрибутив 1С:Предприятие не хранится в Git-репозитории.

Необходимо самостоятельно получить установочные файлы с соблюдением лицензионных условий.

В текущей структуре проекта Dockerfile использует каталог `platform1c`:

```text
apps/
├── 1c_srv/
│   └── 1c_docker/
│       └── platform1c/
└── 1c_ras/
    └── 1c_docker/
        └── platform1c/
```

Для сборки образов необходимо подготовить соответствующие дистрибутивы в каталогах, ожидаемых Dockerfile.

Перед сборкой проверить содержимое Dockerfile и пути COPY.

Версия платформы, используемая в текущей лаборатории:

```text
8.3.27.2130
```

## 6. Создание Kubernetes-кластера

### 6.1. Конфигурация kind

Файл конфигурации:

```text
infra/kind/cluster.yaml
```

Текущая конфигурация предусматривает один узел с ролью control-plane.

### 6.2. Создание кластера

Создать кластер:

```bash
sudo kind create cluster \
  --name 1c-lab \
  --config infra/kind/cluster.yaml \
  --wait 5m
```

Проверить список кластеров:

```bash
sudo kind get clusters
```

Проверить Kubernetes-узлы:

```bash
kubectl get nodes -o wide
```

Ожидается один узел в состоянии `Ready`.

### 6.3. Проверка системных компонентов

```bash
kubectl get pods -n kube-system
```

Основные компоненты Kubernetes должны находиться в рабочем состоянии.

## 7. Создание пространств имён

Создать namespace для прикладных компонентов:

```bash
kubectl create namespace lab
```

Создать namespace для мониторинга:

```bash
kubectl create namespace monitoring
```

Проверить:

```bash
kubectl get namespaces
```

Если namespace уже существует, повторное создание не требуется.

## 8. Сборка Docker-образов

### 8.1. Образ 1C Server

Перейти в каталог сборки:

```bash
cd apps/1c_srv/1c_docker
```

Собрать образ:

```bash
sudo docker build \
  -t 1c_docker-onec:latest \
  .
```

### 8.2. Образ RAS

Перейти в каталог сборки RAS:

```bash
cd ../../1c_ras/1c_docker
```

Собрать образ:

```bash
sudo docker build \
  -t 1c_docker-ras:latest \
  .
```

### 8.3. Загрузка образов в kind

Вернуться в корень проекта:

```bash
cd ../../..
```

Загрузить образы:

```bash
sudo kind load docker-image \
  1c_docker-onec:latest \
  --name 1c-lab

sudo kind load docker-image \
  1c_docker-ras:latest \
  --name 1c-lab
```

Проверить наличие образов внутри узла:

```bash
sudo docker exec 1c-lab-control-plane \
  crictl images
```

> Локальные образы должны совпадать с именами и тегами, указанными в Kubernetes-манифестах. Для локальных образов используется соответствующая политика `imagePullPolicy`.

## 9. Развёртывание 1C Server

### 9.1. Применение ConfigMap

```bash
kubectl apply -f apps/1c_srv/k8s/configmap.yaml
```

ConfigMap содержит параметры запуска сервера 1С.

### 9.2. Развёртывание StatefulSet

```bash
kubectl apply -f apps/1c_srv/k8s/statefulset.yaml
```

Проверить создание Pod:

```bash
kubectl get pods -n lab -o wide
```

Дождаться готовности:

```bash
kubectl rollout status statefulset/onec -n lab
```

### 9.3. Проверка Service

```bash
kubectl apply -f apps/1c_srv/k8s/service.yaml
```

Проверить Service и EndpointSlice:

```bash
kubectl get svc -n lab
kubectl get endpointslices -n lab
```

### 9.4. Проверка контейнера

Проверить пользователя:

```bash
kubectl exec -n lab onec-0 -- id
```

Проверить состояние:

```bash
kubectl describe pod onec-0 -n lab
```

Проверить доступность основного порта:

```bash
kubectl exec -n lab onec-0 -- \
  sh -c 'cat /dev/null > /dev/tcp/127.0.0.1/1540'
```

Если используемый shell не поддерживает `/dev/tcp`, проверку следует выполнить из отдельного диагностического Pod с установленным `nc`.

## 10. Развёртывание RAS

Применить конфигурацию:

```bash
kubectl apply -f apps/1c_ras/k8s/configmap.yaml
```

Развернуть Deployment:

```bash
kubectl apply -f apps/1c_ras/k8s/deployment.yaml
```

Создать Service:

```bash
kubectl apply -f apps/1c_ras/k8s/service.yaml
```

Проверить состояние:

```bash
kubectl get pods -n lab
kubectl get svc -n lab
kubectl get endpointslices -n lab
```

Проверить доступность RAS из Kubernetes:

```bash
kubectl run ras-test \
  -n lab \
  --rm -it \
  --restart=Never \
  --image=busybox:1.36 \
  -- nc -vz ras.lab.svc.cluster.local 1545
```

## 11. Развёртывание RAS Monitor

### 11.1. Подготовка Secret

Перед развёртыванием необходимо подготовить Kubernetes Secret с учётными данными администратора кластера 1С.

Файл с действующими секретами не должен попадать в Git.

Пример создания Secret через командную строку:

```bash
kubectl create secret generic ras-secret \
  -n monitoring \
  --from-literal=username='<USERNAME>' \
  --from-literal=password='<PASSWORD>'
```

Имена ключей должны соответствовать тем, которые ожидает приложение RAS Monitor.

Не передавай реальные пароли в командную строку на общедоступных или совместно используемых системах: аргументы процессов могут быть доступны другим пользователям.

### 11.2. Сборка образа

Перед сборкой проверить Dockerfile и подготовить дистрибутив 1С, если он необходим для работы RAC.

Собрать образ:

```bash
sudo docker build \
  -t ras-monitor:8.3.27.2130 \
  apps/1c_monitor/ras_monitor
```

Загрузить образ в kind:

```bash
sudo kind load docker-image \
  ras-monitor:8.3.27.2130 \
  --name 1c-lab
```

### 11.3. Создание ConfigMap и PVC

```bash
kubectl apply -f apps/1c_monitor/k8s/configmap.yaml
kubectl apply -f apps/1c_monitor/k8s/pvc.yaml
```

### 11.4. Развёртывание Deployment и Service

```bash
kubectl apply -f apps/1c_monitor/k8s/deployment.yaml
kubectl apply -f apps/1c_monitor/k8s/service.yaml
```

Проверить:

```bash
kubectl get pods,pvc,svc -n monitoring
```

Дождаться готовности:

```bash
kubectl rollout status deployment/ras-monitor -n monitoring
```

Проверить наличие JSON:

```bash
kubectl exec -n monitoring deployment/ras-monitor -- \
  ls -lh /ras_monitor/output/
```

## 12. Установка мониторинга

### 12.1. Добавление Helm-репозитория

```bash
helm repo add prometheus-community \
  https://prometheus-community.github.io/helm-charts

helm repo update
```

### 12.2. Установка kube-prometheus-stack

В лаборатории используется Helm chart `kube-prometheus-stack`.

Установка должна выполняться с учётом подготовленных значений и ресурсных ограничений.

Пример команды установки:

```bash
helm upgrade --install monitoring \
  prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --version 94.3.0
```

Если для установки используется собственный файл values, необходимо добавить:

```bash
-f <PATH_TO_VALUES.yaml>
```

Перед повторной установкой проверь текущую конфигурацию Helm release, чтобы не перезаписать настроенные параметры.

### 12.3. Проверка компонентов

```bash
kubectl get pods -n monitoring
kubectl get svc -n monitoring
kubectl get pvc -n monitoring
```

Все основные компоненты должны находиться в состоянии `Running`, а необходимые PVC — в состоянии `Bound`.

### 12.4. Доступ к Grafana

Создать временный port-forward:

```bash
kubectl port-forward \
  -n monitoring \
  svc/kube-prometheus-stack-grafana \
  3000:80
```

Открыть в браузере:

```text
http://127.0.0.1:3000
```

Получить пароль администратора:

```bash
kubectl get secret kube-prometheus-stack-grafana \
  -n monitoring \
  -o jsonpath='{.data.admin-password}' | base64 -d
```

Стандартное имя пользователя:

```text
admin
```

## 13. Проверка работоспособности

После развёртывания выполнить общую проверку:

```bash
kubectl get nodes -o wide
kubectl get pods -A
kubectl get svc -A
kubectl get pvc -A
```

Проверить ресурсы:

```bash
kubectl top nodes
kubectl top pods -A
```

Проверить состояние Helm:

```bash
helm list -A
```

Проверить наличие Prometheus:

```bash
kubectl get prometheus -n monitoring
```

Проверить наличие ServiceMonitor:

```bash
kubectl get servicemonitors -A
```

## 14. Удаление лабораторного окружения

Для удаления отдельных приложений использовать соответствующие манифесты:

```bash
kubectl delete -f apps/1c_monitor/k8s/
kubectl delete -f apps/1c_ras/k8s/
kubectl delete -f apps/1c_srv/k8s/
```

Перед удалением PVC необходимо учитывать, что данные могут быть удалены в соответствии с политикой PV reclaimPolicy.

Для полного удаления kind-кластера:

```bash
sudo kind delete cluster --name 1c-lab
```

Удаление кластера приводит к удалению его контейнеров и локальных данных, находящихся внутри узла kind. Перед удалением необходимо выполнить резервное копирование важных данных.

## 15. Примечания

- Команды и имена ресурсов необходимо сверять с актуальными Kubernetes-манифестами проекта.
- Docker-образы с локальными тегами должны быть загружены в kind перед созданием Pod.
- Секреты и дистрибутивы 1С не должны попадать в Git.
- Локальное хранилище kind не является заменой полноценному отказоустойчивому хранилищу.
- Проект предназначен для обучения и тестирования, а не для непосредственного использования в production.
- Собственный Prometheus Exporter для 1С пока не входит в текущую реализацию.

## 16. Связанные документы

- [Главная документация](../README.md)
- [Архитектура проекта](architecture.md)
- [Диагностика и устранение неисправностей](troubleshooting.md)
