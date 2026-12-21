FROM postgres:16-bookworm
COPY production/db/00[1-3]_*.sql /migrations/
COPY production/deploy/migrate.sh /usr/local/bin/angkasa-migrate
RUN chmod 555 /usr/local/bin/angkasa-migrate
USER postgres
ENTRYPOINT ["/usr/local/bin/angkasa-migrate"]
