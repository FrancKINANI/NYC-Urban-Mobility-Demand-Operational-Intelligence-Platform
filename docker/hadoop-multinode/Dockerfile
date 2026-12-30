FROM apache/hadoop:3.5.0

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl jq \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /home/ubuntu/.data/hadoop/tmp \
             /home/ubuntu/.data/hadoop/namenode \
             /home/ubuntu/.data/hadoop/datanode \
             /home/ubuntu/.data/hadoop/yarn/local \
             /home/ubuntu/.data/hadoop/yarn/log \
             /home/ubuntu/.data/hadoop/logs \
             /home/ubuntu/.data/hadoop/pids \
    && chown -R ubuntu:ubuntu /home/ubuntu/.data

COPY conf/core-site.xml \
     conf/hdfs-site.xml \
     conf/yarn-site.xml \
     conf/mapred-site.xml \
     conf/capacity-scheduler.xml \
     conf/hadoop-env.sh \
     /opt/hadoop/etc/hadoop/
COPY entrypoint.sh /usr/local/bin/lab-entrypoint.sh
RUN chmod 0755 /usr/local/bin/lab-entrypoint.sh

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

ENTRYPOINT ["/usr/local/bin/lab-entrypoint.sh"]
CMD ["sleep", "infinity"]
