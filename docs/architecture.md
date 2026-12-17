# Архитектура проекта 1C Kubernetes Lab

## 1. Назначение

Проект `1c-k8s-lab` представляет собой учебную DevOps-лабораторию для изучения контейнеризации, оркестрации и мониторинга платформы 1С:Предприятие с использованием Kubernetes.

Основная задача — построить локальную инфраструктуру, в которой сервер 1С, сервер администрирования кластера RAS, средства сбора информации и мониторинга развёрнуты в контейнерах и управляются Kubernetes.

Проект предназначен для:

- практического изучения Kubernetes;
- контейнеризации компонентов 1С;
- изучения управления состоянием приложений;
- настройки постоянного хранения данных;
- применения принципов безопасности контейнеров;
- организации мониторинга инфраструктуры;
- разработки собственного механизма сбора метрик 1С.

**Статус:** лабораторная среда находится в разработке. Описанная архитектура соответствует текущей реализации проекта, за исключением явно обозначенных планируемых компонентов.

## 2. Общая архитектура

В качестве локальной Kubernetes-платформы используется kind (Kubernetes IN Docker).

Кластер состоит из одного узла с ролью `control-plane`. Kubernetes работает внутри Docker-контейнера, а прикладные и инфраструктурные компоненты развёртываются в виде Kubernetes-ресурсов.

### 2.1. Основные компоненты

| Компонент | Назначение | Namespace |
|---|---|---|
| 1C Server | Сервер 1С:Предприятие | `lab` |
| 1C RAS | Сервер администрирования кластера 1С | `lab` |
| RAS Monitor | Сбор информации о кластере 1С через RAC | `monitoring` |
| Prometheus | Сбор и хранение метрик | `monitoring` |
| Grafana | Визуализация метрик | `monitoring` |
| kube-state-metrics | Метрики состояния Kubernetes-ресурсов | `monitoring` |
| node-exporter | Метрики узла Kubernetes | `monitoring` |
| Metrics Server | Текущие показатели использования ресурсов Kubernetes | `kube-system` |

### 2.2. Логическая схема

```mermaid
flowchart TB
    subgraph HOST["Arch Linux — Host"]
        DOCKER["Docker Engine"]
        KIND["kind"]
    end

    subgraph K8S["Kubernetes Cluster: 1c-lab"]
        subgraph LAB["Namespace: lab"]
            ONEC["1C Server<br/>StatefulSet / onec-0"]
            RAS["1C RAS<br/>Deployment / ras"]
            ONEDATA[("PVC: onec-data")]
        end

        subgraph MON["Namespace: monitoring"]
            MONITOR["RAS Monitor<br/>Deployment"]
            JSONPVC[("PVC: ras-monitor-data")]
            PROM["Prometheus"]
            GRAFANA["Grafana"]
            KSM["kube-state-metrics"]
            NODE["node-exporter"]
        end
    end

    DOCKER --> KIND
    KIND --> K8S

    ONEC --- ONEDATA
    ONEC <-->|TCP 1540 / 1541| RAS
    MONITOR -->|RAC / RAS TCP 1545| RAS
    MONITOR -->|JSON| JSONPVC

    PROM -->|Scrape metrics| KSM
    PROM -->|Scrape metrics| NODE
    GRAFANA -->|PromQL| PROM
```

Схема показывает логическое взаимодействие компонентов. Фактические подключения Prometheus к другим компонентам определяются ServiceMonitor и настройками Prometheus Operator.

## 3. Kubernetes-инфраструктура

### 3.1. Кластер

Кластер создаётся с помощью kind.

Основные параметры:

| Параметр | Значение |
|---|---|
| Cluster name | `1c-lab` |
| Kubernetes distribution | kind |
| Node count | 1 |
| Node role | control-plane |
| Node container | `1c-lab-control-plane` |
| Node image | `kindest/node:v1.37.0` |
| Container runtime | containerd |

Конфигурация находится в:

```text
infra/kind/cluster.yaml
```

В текущей конфигурации используется один узел. Это упрощает эксплуатацию и позволяет изучать Kubernetes без затрат ресурсов на несколько виртуальных узлов.

### 3.2. Namespace

Прикладные компоненты и мониторинг разделены на пространства имён.

**Namespace `lab`:**

Содержит компоненты платформы 1С:

- StatefulSet `onec`;
- Service `onec`;
- Deployment `ras`;
- Service `ras`;
- ConfigMap `onec-config`;
- ConfigMap с настройками RAS.

**Namespace `monitoring`:**

Содержит компоненты мониторинга:

- Prometheus;
- Grafana;
- Alertmanager;
- kube-state-metrics;
- node-exporter;
- Metrics-ориентированные Kubernetes-ресурсы;
- Deployment `ras-monitor`;
- Service и ServiceMonitor при наличии соответствующей конфигурации;
- PVC для хранения результатов работы RAS Monitor.

Такое разделение упрощает управление ресурсами и разграничение конфигураций.

## 4. Архитектура компонентов 1С

### 4.1. 1C Server

Сервер 1С развёрнут в Kubernetes в виде StatefulSet.

Основные параметры:

| Параметр | Значение |
|---|---|
| Resource | StatefulSet |
| Name | `onec` |
| Namespace | `lab` |
| Replicas | 1 |
| Pod | `onec-0` |
| Image | `1c_docker-onec:latest` |
| User | `usr1cv8` |
| UID/GID | 999:999 |
| Data volume | PVC `onec-data-onec-0` |
| Storage | 5 GiB |

Для хранения данных используется PersistentVolumeClaim, создаваемый через `volumeClaimTemplates`.

Основные порты:

| Порт | Назначение |
|---|---|
| 1540/TCP | Агент сервера 1С (ragent) |
| 1541/TCP | Порт менеджера кластера |
| 1560–1591/TCP | Диапазон портов рабочих процессов |

Контейнер запускается от непривилегированного пользователя. Для управления конфигурацией используются переменные окружения, передаваемые через ConfigMap.

### 4.2. RAS

RAS (Remote Administration Server) используется для удалённого администрирования кластера 1С.

В Kubernetes развёрнут как отдельный Deployment.

Основные параметры:

| Параметр | Значение |
|---|---|
| Resource | Deployment |
| Name | `ras` |
| Namespace | `lab` |
| Replicas | 1 |
| Image | `1c_docker-ras:latest` |
| Ports | 1545, 1555 |

Для доступа к RAS создан Service `ras`.

Внутреннее DNS-имя:

```text
ras.lab.svc.cluster.local
```

RAS взаимодействует с агентом и менеджером кластера 1С.

### 4.3. RAS Monitor

RAS Monitor — отдельное приложение, предназначенное для получения информации о состоянии кластера 1С.

Приложение использует утилиту RAC для обращения к RAS.

Основные функции:

- получение информации о кластере;
- получение списка рабочих серверов;
- получение информации о рабочих процессах;
- сбор показателей соединений и использования памяти;
- формирование JSON-файла с результатами сбора.

RAS Monitor развёрнут в namespace `monitoring`.

Основные параметры:

| Параметр | Значение |
|---|---|
| Resource | Deployment |
| Name | `ras-monitor` |
| Namespace | `monitoring` |
| Image | `ras-monitor:8.3.27.2130` |
| Output | `/ras_monitor/output` |
| JSON file | `1c_data_1545.json` |
| Storage | PVC `ras-monitor-data` |
| PVC size | 128 MiB |

Для доступа к RAS используется адрес:

```text
ras.lab.svc.cluster.local:1545
```

Результат сбора сохраняется в JSON-файл:

```text
/ras_monitor/output/1c_data_1545.json
```

Для хранения результатов используется PersistentVolumeClaim.

Доступ к учётным данным организован через Kubernetes Secret, который монтируется в контейнер как отдельный том.

## 5. Архитектура мониторинга

### 5.1. Prometheus

Для мониторинга Kubernetes используется `kube-prometheus-stack`, установленный с помощью Helm.

В состав стека входят:

- Prometheus;
- Prometheus Operator;
- Alertmanager;
- Grafana;
- kube-state-metrics;
- node-exporter.

Prometheus собирает метрики с доступных endpoints через механизм scrape.

Для обнаружения целей используется Prometheus Operator и ресурсы ServiceMonitor.

### 5.2. Grafana

Grafana используется для визуализации метрик Prometheus.

Подключение к Prometheus осуществляется через настроенный datasource.

В Grafana доступны стандартные возможности визуализации:

- Stat;
- Time series;
- Gauge;
- Table.

Планируется создание отдельного Dashboard для отображения состояния компонентов 1С.

### 5.3. kube-state-metrics

kube-state-metrics предоставляет метрики о состоянии Kubernetes-объектов.

С его помощью можно получать информацию о:

- Pod;
- Deployment;
- StatefulSet;
- Namespace;
- PersistentVolumeClaim;
- Node;
- других Kubernetes-ресурсах.

### 5.4. node-exporter

node-exporter предоставляет системные метрики узла.

В текущей конфигурации kind метрики относятся к окружению узла Kubernetes внутри контейнера kind, а не непосредственно ко всей операционной системе Arch Linux.

### 5.5. Metrics Server

Metrics Server используется для получения текущих показателей использования CPU и памяти Kubernetes-ресурсами.

Он предоставляет данные для команд:

```bash
kubectl top nodes
kubectl top pods -A
```

Metrics Server не предназначен для долговременного хранения исторических метрик.

## 6. Потоки взаимодействия

### 6.1. Получение информации о кластере 1С

```mermaid
sequenceDiagram
    participant M as RAS Monitor
    participant R as RAS
    participant C as 1C Cluster
    participant P as PVC

    M->>R: RAC request
    R->>C: Cluster administration request
    C-->>R: Cluster information
    R-->>M: RAC response
    M->>P: Write JSON
```

RAS Monitor выполняет запросы через RAC к RAS, получает сведения о кластере и сохраняет результаты в JSON.

### 6.2. Сбор инфраструктурных метрик

```mermaid
flowchart LR
    KSM["kube-state-metrics"]
    NODE["node-exporter"]
    PROM["Prometheus"]
    GRAFANA["Grafana"]

    KSM -->|HTTP metrics| PROM
    NODE -->|HTTP metrics| PROM
    PROM -->|PromQL| GRAFANA
```

Prometheus периодически обращается к endpoints и сохраняет полученные значения.

Grafana выполняет запросы к Prometheus и отображает результаты.

## 7. Хранение данных

В проекте используется механизм Kubernetes PersistentVolume и PersistentVolumeClaim.

### 7.1. Данные сервера 1С

Для StatefulSet `onec` используется PVC, создаваемый через `volumeClaimTemplates`.

Основные параметры:

| Параметр | Значение |
|---|---|
| PVC | `onec-data-onec-0` |
| Capacity | 5 GiB |
| Access mode | ReadWriteOnce |
| StorageClass | standard |

Том монтируется в:

```text
/home/usr1cv8
```

Внутри этого каталога располагаются данные сервера 1С.

### 7.2. Данные RAS Monitor

Для RAS Monitor используется PVC:

```text
ras-monitor-data
```

Основные параметры:

| Параметр | Значение |
|---|---|
| Namespace | monitoring |
| Capacity | 128 MiB |
| Access mode | ReadWriteOnce |
| StorageClass | standard |

Том монтируется в контейнер RAS Monitor с правами на запись.

### 7.3. StorageClass

В текущем kind-кластере используется StorageClass:

```text
standard
```

Провайдер:

```text
rancher.io/local-path
```

Хранилище локальное и привязано к узлу Kubernetes.

Это решение подходит для учебного стенда, но не обеспечивает отказоустойчивость при потере узла.

## 8. Безопасность

При создании контейнеров и Kubernetes-манифестов применяются базовые практики hardening.

### 8.1. Пользователи контейнеров

Приложения запускаются от непривилегированных пользователей.

Для сервера 1С используется:

```yaml
runAsNonRoot: true
runAsUser: 999
runAsGroup: 999
```

### 8.2. Ограничение привилегий

Для контейнеров применяется:

```yaml
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop:
    - ALL
```

Это ограничивает возможности процесса внутри контейнера.

### 8.3. ServiceAccount

Для компонентов, которым не требуется взаимодействие с Kubernetes API, отключено автоматическое монтирование токена:

```yaml
automountServiceAccountToken: false
```

### 8.4. Kubernetes Secrets

Чувствительные данные, необходимые для взаимодействия с кластером 1С, хранятся в Kubernetes Secret.

Файлы с секретами исключаются из Git через `.gitignore`.

Важно учитывать, что стандартное представление данных Kubernetes Secret в Base64 не является шифрованием. Для production-среды необходимо дополнительно организовать защиту секретов, RBAC и шифрование данных etcd.

### 8.5. NetworkPolicy

В текущем кластере используется стандартный CNI kindnet.

В данной конфигурации сетевые политики NetworkPolicy не обеспечивают полноценную изоляцию трафика между Pod.

Изучение и практическое применение NetworkPolicy планируется на отдельном тестовом кластере с CNI, поддерживающим их enforcement.

## 9. Сетевое взаимодействие

Основные порты компонентов:

| Источник | Назначение | Порт |
|---|---|---|
| RAS Monitor | RAS | TCP 1545 |
| RAS | 1C Server | TCP 1540, 1541 |
| Kubernetes workloads | CoreDNS | UDP/TCP 53 |
| Prometheus | Scrape endpoints | По конфигурации ServiceMonitor |
| Администратор | Kubernetes API | TCP 6443 |

Сервисы Kubernetes используются для обнаружения компонентов внутри кластера.

Для сервера 1С применяется headless Service, связанный со StatefulSet.

Для RAS используется Service с внутренним DNS-именем.

Фактические доступные порты и endpoints можно проверить командами:

```bash
kubectl get services -A
kubectl get endpointslices -A
```

## 10. Ограничения текущей архитектуры

Текущая конфигурация имеет ряд ограничений, обусловленных назначением лаборатории.

1. Используется один Kubernetes-узел.
2. Отсутствует отказоустойчивость control-plane и прикладных компонентов.
3. Локальное хранилище привязано к узлу kind.
4. RWO PVC для RAS Monitor рассчитан на использование в рамках текущей одновузловой конфигурации.
5. NetworkPolicy не обеспечивается текущим CNI.
6. Подключение к внешнему PostgreSQL из Pod требует отдельной настройки сетевой маршрутизации.
7. Контейнеризация сервера 1С используется как экспериментальный сценарий и требует отдельной оценки перед применением в production.
8. Мониторинг непосредственно метрик 1С пока ограничен сбором данных через RAS Monitor и их сохранением в JSON.

## 11. Планируемое развитие

Следующие направления рассматриваются как развитие проекта:

- разработка собственного Prometheus Exporter для 1С;
- публикация метрик 1С непосредственно в Prometheus;
- создание специализированных Grafana Dashboard;
- расширение мониторинга рабочих процессов и сеансов;
- изучение NetworkPolicy на CNI с поддержкой сетевой изоляции;
- улучшение автоматизации развёртывания;
- расширение эксплуатационной документации.

## 12. Связанные документы

- [Главная документация проекта](../README.md)
- [Установка и развёртывание](installation.md)
- [Диагностика и устранение неисправностей](troubleshooting.md)
