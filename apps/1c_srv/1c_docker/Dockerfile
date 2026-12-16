FROM debian:bookworm-slim AS builder

COPY /platform1c /platform1c

RUN /platform1c/installAsRoot --enable-components server --mode unattended \
    --disable-components client_full,client_thin,client_thin_fib,v8_install_deps,desktop_icons,ws,server_admin,az,ar,hy,bg,hu,el,vi,ka,kk,zh,it,es,lv,lt,de,pl,pt_BR,ro,tr,tk,fr,uk,config_storage_server,additional_admin_functions,liberica_jre,integrity_monitoring \
    && rm -rf /platform1c


FROM debian:bookworm-slim AS final

COPY onec-entrypoint.sh /usr/local/bin/onec-entrypoint.sh
RUN groupadd -r grp1cv8 && useradd -r -g grp1cv8 -m -d /home/usr1cv8 usr1cv8
COPY --from=builder --chown=usr1cv8:grp1cv8 /opt/1cv8 /opt/1cv8
RUN chmod +x /usr/local/bin/onec-entrypoint.sh

USER usr1cv8

EXPOSE 1540 1541 1560-1591

ENTRYPOINT ["/usr/local/bin/onec-entrypoint.sh"]
