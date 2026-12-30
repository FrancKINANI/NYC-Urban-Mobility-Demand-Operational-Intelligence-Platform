FROM apache/hadoop:3.5.0

USER root

RUN apt-get update \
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
