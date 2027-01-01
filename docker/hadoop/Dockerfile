FROM apache/hadoop:3.5.0

USER root

RUN apt-get update \
    && apt-get -y upgrade \
    && apt-get install -y --no-install-recommends openssh-server sudo curl jq \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /run/sshd \
    && ssh-keygen -A \
    && mkdir -p /home/ubuntu/.ssh \
    && ssh-keygen -t ed25519 -N "" -f /home/ubuntu/.ssh/id_ed25519 \
    && cp /home/ubuntu/.ssh/id_ed25519.pub /home/ubuntu/.ssh/authorized_keys \
    && printf 'Host localhost\n  StrictHostKeyChecking no\n  UserKnownHostsFile /dev/null\n' > /home/ubuntu/.ssh/config \
    && chmod 700 /home/ubuntu/.ssh \
    && chmod 600 /home/ubuntu/.ssh/authorized_keys /home/ubuntu/.ssh/id_ed25519 /home/ubuntu/.ssh/config \
    && chown -R ubuntu:ubuntu /home/ubuntu/.ssh \
    && printf 'ubuntu ALL=(ALL) NOPASSWD:ALL\n' > /etc/sudoers.d/ubuntu \
    && chmod 440 /etc/sudoers.d/ubuntu \
    && mkdir -p /home/ubuntu/.data/hadoop/tmp \
                /home/ubuntu/.data/hadoop/namenode \
                /home/ubuntu/.data/hadoop/datanode \
                /home/ubuntu/.data/hadoop/yarn/local \
                /home/ubuntu/.data/hadoop/yarn/log \
                /home/ubuntu/.data/hadoop/logs \
                /home/ubuntu/.data/hadoop/pids \
    && chown -R ubuntu:ubuntu /home/ubuntu/.data

# Remplace snappy-java 1.1.10.4 embarqué par apache/hadoop:3.5.0 (CVE-2025-67721,
# CVE-2026-93451/93452/108106/116590) par la version corrigée utilisée par les poms,
# y compris le jar imbriqué dans hadoop-yarn-applications-catalog-webapp-3.5.0.war.
ARG SNAPPY_JAVA_VERSION=1.1.10.9
ARG SNAPPY_JAVA_SHA256=35228628442e4b9797681c7cbd3b26594f6da3379159dbd0cb07094ed3aece0d
RUN set -eux; \
    rm -f /opt/hadoop/share/hadoop/common/lib/snappy-java-*.jar \
          /opt/hadoop/share/hadoop/hdfs/lib/snappy-java-*.jar; \
    curl -fsSL --retry 3 -o /opt/hadoop/share/hadoop/common/lib/snappy-java-${SNAPPY_JAVA_VERSION}.jar \
      "https://repo1.maven.org/maven2/org/xerial/snappy/snappy-java/${SNAPPY_JAVA_VERSION}/snappy-java-${SNAPPY_JAVA_VERSION}.jar"; \
    echo "${SNAPPY_JAVA_SHA256}  /opt/hadoop/share/hadoop/common/lib/snappy-java-${SNAPPY_JAVA_VERSION}.jar" | sha256sum -c -; \
    chmod 0644 /opt/hadoop/share/hadoop/common/lib/snappy-java-${SNAPPY_JAVA_VERSION}.jar; \
    WAR=/opt/hadoop/share/hadoop/yarn/hadoop-yarn-applications-catalog-webapp-3.5.0.war; \
    if [ -f "$WAR" ]; then \
      TMP=$(mktemp -d); \
      (cd "$TMP" && jar xf "$WAR" && rm -f WEB-INF/lib/snappy-java-*.jar && cp /opt/hadoop/share/hadoop/common/lib/snappy-java-${SNAPPY_JAVA_VERSION}.jar WEB-INF/lib/ && jar cfm "$WAR" META-INF/MANIFEST.MF .); \
      rm -rf "$TMP"; \
      jar tf "$WAR" | grep -q "WEB-INF/lib/snappy-java-${SNAPPY_JAVA_VERSION}.jar"; \
      ! jar tf "$WAR" | grep -q "snappy-java-1.1.10.4.jar"; \
    fi

# Remplacement des jars vulnérables (versions corrigées Maven Central, SHA-256 vérifié),
# reconstruction du WAR YARN et retrait des composants optionnels vulnérables/non utilisés.
COPY harden-jars.sh /usr/local/bin/harden-jars.sh
RUN chmod 0755 /usr/local/bin/harden-jars.sh && /usr/local/bin/harden-jars.sh

COPY conf/core-site.xml conf/hdfs-site.xml conf/yarn-site.xml conf/mapred-site.xml conf/hadoop-env.sh conf/workers /opt/hadoop/etc/hadoop/
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh

ENV HADOOP_HOME=/opt/hadoop \
    HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop \
    HADOOP_COMMON_HOME=/opt/hadoop \
    HADOOP_HDFS_HOME=/opt/hadoop \
    HADOOP_YARN_HOME=/opt/hadoop \
    HADOOP_MAPRED_HOME=/opt/hadoop \
    HADOOP_LOG_DIR=/home/ubuntu/.data/hadoop/logs \
    HADOOP_PID_DIR=/home/ubuntu/.data/hadoop/pids \
    PATH=/opt/hadoop/bin:/opt/hadoop/sbin:/opt/java/openjdk/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

WORKDIR /home/ubuntu
USER ubuntu

EXPOSE 8042 8088 9864 9870

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["sleep", "infinity"]
