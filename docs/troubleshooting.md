# Troubleshooting

Руководство по диагностике и устранению типовых проблем в проекте `1c-k8s-lab`.

Все команды `kubectl` предполагают, что контекст Kubernetes настроен на кластер `1c-lab`.

## 1. Общая диагностика Kubernetes

### Проверка состояния кластера

```bash
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespaces
```

Убедитесь, что узел `1c-lab-control-plane` находится в состоянии `Ready`.

### Проверка Pod

Посмотреть Pod во всех пространствах имён:

```bash
kubectl get pods -A -o wide
```

Посмотреть ресурсы приложения:

```bash
kubectl get all -n lab
```

Посмотреть ресурсы мониторинга:

```bash
kubectl get all -n monitoring
```

### Получение подробной информации о Pod

```bash
kubectl describe pod <pod-name> -n <namespace>
```

Особое внимание уделяйте разделу `Events` в конце вывода. В нём Kubernetes обычно указывает причину ошибки запуска или работы Pod.

### Просмотр логов

```bash
kubectl logs <pod-name> -n <namespace>
```

Если в Pod несколько контейнеров:

```bash
kubectl logs <pod-name> -n <namespace> -c <container-name>
```

Просмотр логов предыдущего контейнера после перезапуска:

```bash
kubectl logs <pod-name> -n <namespace> --previous
```

## 2. Pod не запускается

### ImagePullBackOff или ErrImagePull

**Возможная причина:** Kubernetes не может найти или загрузить Docker-образ.

В данном проекте образы собираются локально и загружаются непосредственно в кластер kind.

Проверьте наличие образа на хосте:

```bash
docker images
```

Проверьте образы внутри узла kind:

```bash
sudo docker exec -it 1c-lab-control-plane crictl images
```

Если образ отсутствует, загрузите его в кластер:

```bash
sudo kind load docker-image <image-name>:<tag> --name 1c-lab
```

Проверьте настройки образа в Deployment или StatefulSet:

```bash
kubectl get pod <pod-name> -n <namespace> -o yaml
```

Обратите внимание на `image` и `imagePullPolicy`.

Для локальных образов, загруженных в kind, обычно используется:

```yaml
imagePullPolicy: IfNotPresent
```

### CrashLoopBackOff

**Возможная причина:** контейнер запускается, завершается с ошибкой и перезапускается Kubernetes.

Порядок диагностики:

1. Посмотреть состояние Pod:

   ```bash
   kubectl get pods -n <namespace>
   ```

2. Посмотреть описание Pod и события:

   ```bash
   kubectl describe pod <pod-name> -n <namespace>
   ```

3. Посмотреть логи предыдущего запуска:

   ```bash
   kubectl logs <pod-name> -n <namespace> --previous
   ```

4. Проверить конфигурацию, переменные окружения, подключённые ConfigMap, Secret и тома.

Не следует сразу удалять Pod или увеличивать лимиты ресурсов. Сначала нужно определить причину завершения контейнера.

### Pending

**Возможная причина:** Kubernetes не может разместить Pod на узле или подключить необходимое хранилище.

Проверьте:

```bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes
kubectl get pvc -A
kubectl get storageclass
```

Возможные причины:

- недостаточно доступных CPU или памяти;
- PVC не перешёл в состояние `Bound`;
- отсутствует подходящий StorageClass;
- ограничения узла или требования Pod не позволяют выполнить размещение.

## 3. Проблемы с 1C Server

### Pod onec-0 не становится Ready

Проверьте состояние StatefulSet и Pod:

```bash
kubectl get statefulset -n lab
kubectl get pods -n lab -o wide
kubectl describe pod onec-0 -n lab
```

Посмотрите логи:

```bash
kubectl logs onec-0 -n lab
```

Проверьте ConfigMap:

```bash
kubectl get configmap onec-config -n lab -o yaml
```

Проверьте основные параметры:

- путь к исполняемому файлу `ragent`;
- порт сервера 1540;
- регистрационный порт 1541;
- диапазон динамических портов 1560–1591;
- путь к каталогу данных `srvinfo_1540`.

### Проверка доступности порта 1540

Проверьте Service:

```bash
kubectl get service onec -n lab
kubectl describe service onec -n lab
```

Проверьте EndpointSlice:

```bash
kubectl get endpointslice -n lab
```

Убедитесь, что Service связан с Pod `onec-0`.

Для проверки TCP-подключения можно запустить временный диагностический Pod с утилитой `nc`:

```bash
kubectl run network-test \
  -n lab \
  --rm -it \
  --restart=Never \
  --image=busybox:1.36 \
  -- sh
```

Внутри диагностического контейнера:

```sh
nc -vz onec.lab.svc.cluster.local 1540
```

Если утилита `nc` отсутствует в используемом образе, выберите диагностический образ, в котором она установлена.

### Проверка PersistentVolumeClaim

```bash
kubectl get pvc -n lab
kubectl describe pvc onec-data-onec-0 -n lab
kubectl get pv
```

Ожидаемое состояние PVC — `Bound`.

Важно: в текущей конфигурации используется локальное хранилище kind. Оно подходит для лабораторного стенда, но не обеспечивает отказоустойчивость данных при потере узла кластера.

## 4. Проблемы с RAS

### RAS Pod не запускается

Проверьте:

```bash
kubectl get pods -n lab
kubectl describe pod <ras-pod-name> -n lab
kubectl logs <ras-pod-name> -n lab
```

Проверьте ConfigMap и параметры запуска RAS:

```bash
kubectl get configmap -n lab
kubectl get deployment ras -n lab -o yaml
```

Убедитесь, что используется ожидаемый образ RAS и что версия платформы соответствует версии 1C Server.

### RAS недоступен из другого Pod

Проверьте Service:

```bash
kubectl get service ras -n lab
kubectl get endpointslice -n lab
```

Проверьте DNS из диагностического Pod:

```sh
nslookup ras.lab.svc.cluster.local
```

Проверьте TCP-порт:

```sh
nc -vz ras.lab.svc.cluster.local 1545
```

Если DNS работает, но TCP-подключение не устанавливается, проверьте состояние RAS Pod, порт Service и соответствие `targetPort` порту контейнера.

## 5. Проблемы с RAS Monitor

### JSON-файл не создаётся

Проверьте состояние Pod:

```bash
kubectl get pods -n monitoring
kubectl describe pod <ras-monitor-pod-name> -n monitoring
kubectl logs <ras-monitor-pod-name> -n monitoring
```

Проверьте ConfigMap:

```bash
kubectl get configmap ras-monitor -n monitoring -o yaml
```

Убедитесь, что в конфигурации указан правильный адрес RAS:

```text
ras.lab.svc.cluster.local:1545
```

Проверьте, что Secret подключён к Pod и содержит необходимые учётные данные. Не выводите содержимое Secret в общие логи или публичные отчёты.

### Проверка выходного файла

В текущей конфигурации данные сохраняются в:

```text
/ras_monitor/output/1c_data_1545.json
```

Проверить наличие файла:

```bash
kubectl exec -n monitoring <ras-monitor-pod-name> -- \
  ls -lah /ras_monitor/output/
```

Проверить содержимое JSON:

```bash
kubectl exec -n monitoring <ras-monitor-pod-name> -- \
  cat /ras_monitor/output/1c_data_1545.json
```

Если файл отсутствует, проверьте логи приложения, доступность RAS и права на каталог `/ras_monitor/output`.

### Проверка PVC RAS Monitor

```bash
kubectl get pvc ras-monitor-data -n monitoring
kubectl describe pvc ras-monitor-data -n monitoring
```

Ожидаемое состояние — `Bound`.

В этом проекте для выходных данных RAS Monitor используется PVC размером 128 MiB.

## 6. Проблемы с Prometheus и Grafana

### Prometheus не видит target

Проверьте состояние компонентов мониторинга:

```bash
kubectl get pods -n monitoring
kubectl get servicemonitor -n monitoring
kubectl get prometheus -n monitoring
```

Проверьте, что ServiceMonitor имеет правильные labels и соответствует настройкам селекторов Prometheus.

Для текущего Helm-релиза используется label:

```yaml
release: kube-prometheus-stack
```

Проверьте Service, который должен обнаруживаться Prometheus:

```bash
kubectl get services -n monitoring
kubectl get endpointslice -n monitoring
```

### Grafana не открывается

Проверьте Pod:

```bash
kubectl get pods -n monitoring
kubectl describe pod <grafana-pod-name> -n monitoring
kubectl logs <grafana-pod-name> -n monitoring
```

Для временного доступа через локальный компьютер используйте port-forward:

```bash
kubectl port-forward -n monitoring \
  svc/monitoring-grafana 3000:80
```

После этого Grafana доступна по адресу:

```text
http://localhost:3000
```

### Prometheus показывает недоступные targets

Не все targets в kind обязательно должны быть доступны.

В частности, отдельные компоненты control-plane могут слушать только `127.0.0.1` внутри узла. В таком случае Prometheus не сможет обратиться к ним по адресу Pod или Node.

Для лабораторного стенда это известное ограничение текущей конфигурации kind. Перед изменением параметров control-plane следует оценить необходимость такого изменения и его влияние на безопасность.

## 7. Проблемы с хранилищем

### PVC остаётся в Pending

Проверьте StorageClass:

```bash
kubectl get storageclass
kubectl describe storageclass standard
```

Проверьте события PVC:

```bash
kubectl describe pvc <pvc-name> -n <namespace>
```

В текущем стенде используется StorageClass `standard` с provisioner `rancher.io/local-path`.

Проверьте состояние узла kind и доступность provisioner.

### Данные исчезли после пересоздания кластера

PVC в kind использует локальное хранилище узла. Если сам контейнер узла или кластер был удалён, данные могут быть потеряны.

Для сохранения важных данных необходимо организовать отдельное резервное копирование за пределы kind.

PVC не следует считать заменой резервной копии.

## 8. Сбор диагностической информации

Перед разбором сложной проблемы полезно собрать базовую информацию.

```bash
kubectl get nodes -o wide

kubectl get pods -A -o wide

kubectl get services -A

kubectl get pvc -A

kubectl get events -A \
  --sort-by=.metadata.creationTimestamp
```

Для конкретного Pod:

```bash
kubectl describe pod <pod-name> -n <namespace>

kubectl logs <pod-name> -n <namespace>
```

При обращении за помощью приложите:

- команду, после которой возникла ошибка;
- вывод `kubectl get pods -A -o wide`;
- вывод `kubectl describe` проблемного Pod;
- логи контейнера;
- события соответствующего namespace.

Перед публикацией диагностических данных удалите пароли, токены, содержимое Secret, приватные адреса и другие чувствительные сведения.

## 9. Известные ограничения стенда

Текущая конфигурация проекта имеет следующие ограничения:

- используется однокомпонентный кластер kind с одним control-plane узлом;
- локальное хранилище kind не обеспечивает отказоустойчивость;
- стандартный kindnet не обеспечивает применение Kubernetes NetworkPolicy;
- часть метрик control-plane может быть недоступна Prometheus из-за настроек адресов прослушивания;
- доступ Pod к удалённому PostgreSQL требует отдельной сетевой настройки;
- контейнеризация 1C используется как учебный эксперимент, а не как готовая production-архитектура.

При диагностике важно учитывать эти ограничения и отличать ожидаемое поведение лабораторной среды от реальной неисправности.
