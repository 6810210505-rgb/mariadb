ARG MARIADB_VERSION=11.4
FROM mariadb:${MARIADB_VERSION}

# Copy MariaDB configuration
COPY conf.d/ /etc/mysql/conf.d/

# Copy initialization scripts
COPY init/ /docker-entrypoint-initdb.d/

# Prepare permissions
RUN mkdir -p /var/log/mysql \
    && chown -R mysql:mysql /var/log/mysql \
    && chmod 750 /var/log/mysql \
    && chmod 644 /etc/mysql/conf.d/*.cnf \
    && chmod 644 /docker-entrypoint-initdb.d/*.sql \
    && chmod 755 /docker-entrypoint-initdb.d/*.sh

EXPOSE 3306
