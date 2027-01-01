#!/usr/bin/env bash
# Hardening des jars Hadoop des images dev et Lab B.
# Remplace les jars vulnérables par des versions corrigées (Maven Central, SHA-256 vérifié),
# reconstruit le WAR YARN application catalog et retire des composants optionnels non utilisés
# par la plateforme (client Hadoop client-only, connecteurs cloud GCP/TOS, HBase TimelineService).
set -euo pipefail

JAR_CACHE=/tmp/hadoop-jars
mkdir -p "$JAR_CACHE"

fetch() {
  local name="$1" sha="$2" url="$3" dest="$JAR_CACHE/$1"
  if [ ! -f "$dest" ] || ! echo "$sha  $dest" | sha256sum -c - >/dev/null 2>&1; then
    curl -fsSL --retry 4 --retry-delay 2 -o "$dest" "$url"
  fi
  echo "$sha  $dest" | sha256sum -c -
  chmod 0644 "$dest"
}

fetch "bcpkix-jdk18on-1.85.jar" "c9f82b2d4e99c4bbdfccf684e52cc06ea06a0b567bfd0d08f9c5a3f417055996" "https://repo1.maven.org/maven2/org/bouncycastle/bcpkix-jdk18on/1.85/bcpkix-jdk18on-1.85.jar"
fetch "bcprov-jdk18on-1.85.jar" "20af26bf6060bb8005cc2389916812c1e0e998dc48d2ced7131b89461b54cff7" "https://repo1.maven.org/maven2/org/bouncycastle/bcprov-jdk18on/1.85/bcprov-jdk18on-1.85.jar"
fetch "bcutil-jdk18on-1.85.jar" "590f55ed5d68529239898a4a5c4f730b6e37f45d1cfa3fbe51f8485abe32c42d" "https://repo1.maven.org/maven2/org/bouncycastle/bcutil-jdk18on/1.85/bcutil-jdk18on-1.85.jar"
fetch "commons-beanutils-1.11.0.jar" "9e44ba68ec9a3f21286fa2a8bbb003b735c0f69101bb43144b79f4f8aaa74709" "https://repo1.maven.org/maven2/commons-beanutils/commons-beanutils/1.11.0/commons-beanutils-1.11.0.jar"
fetch "commons-configuration2-2.15.1.jar" "61ba5eaab8a17087042fe3d6811573bb85ccbdd6bd9d21ad464e6e20559dd1e8" "https://repo1.maven.org/maven2/org/apache/commons/commons-configuration2/2.15.1/commons-configuration2-2.15.1.jar"
fetch "commons-io-2.22.0.jar" "2b9a7b1f726fb86216dbd2c8321eabe0221dbd5b1be81c18e1cb53811b104758" "https://repo1.maven.org/maven2/commons-io/commons-io/2.22.0/commons-io-2.22.0.jar"
fetch "commons-lang3-3.20.0.jar" "69e5c9fa35da7a51a5fd2099dfe56a2d8d32cf233e2f6d770e796146440263f4" "https://repo1.maven.org/maven2/org/apache/commons/commons-lang3/3.20.0/commons-lang3-3.20.0.jar"
fetch "commons-text-1.15.0.jar" "58d2da30f058512a1e7f914e39241deca4dff5c27a085b4ed2faa9e7208067f6" "https://repo1.maven.org/maven2/org/apache/commons/commons-text/1.15.0/commons-text-1.15.0.jar"
fetch "guava-33.8.0-jre.jar" "97b79ec3f2c0a6313a0c2df51ce1abdf8907e6531803467b81efcaaf99b35161" "https://repo1.maven.org/maven2/com/google/guava/guava/33.8.0-jre/guava-33.8.0-jre.jar"
fetch "jackson-annotations-2.18.13.jar" "1b074c3c1fce65e33fe9adad65a26eb7f81ecdf6b1460c83575ef45b70a11f6f" "https://repo1.maven.org/maven2/com/fasterxml/jackson/core/jackson-annotations/2.18.13/jackson-annotations-2.18.13.jar"
fetch "jackson-core-2.18.13.jar" "7bc8383608fcda9869e139d920470dd7cbf486dfb76221f7421a409e2e30d2ec" "https://repo1.maven.org/maven2/com/fasterxml/jackson/core/jackson-core/2.18.13/jackson-core-2.18.13.jar"
fetch "jackson-databind-2.18.13.jar" "86711e5ca22a07118ef281b0766232017965a6588b0eec1280fbcab9e9401219" "https://repo1.maven.org/maven2/com/fasterxml/jackson/core/jackson-databind/2.18.13/jackson-databind-2.18.13.jar"
fetch "jackson-jaxrs-base-2.18.13.jar" "66eb2feb52e252a2afc78a03f16234c29c04d70af1b960bfd033ee96d62f0010" "https://repo1.maven.org/maven2/com/fasterxml/jackson/jaxrs/jackson-jaxrs-base/2.18.13/jackson-jaxrs-base-2.18.13.jar"
fetch "jackson-jaxrs-json-provider-2.18.13.jar" "e5a6e7ee91f2c0e3d495d8b96406a660118e9348a35221ee1742a4e662df57cb" "https://repo1.maven.org/maven2/com/fasterxml/jackson/jaxrs/jackson-jaxrs-json-provider/2.18.13/jackson-jaxrs-json-provider-2.18.13.jar"
fetch "jackson-module-jaxb-annotations-2.18.13.jar" "2060695938ae43dcfbb6308ec21f91c958f8454cf51ed08fe0c7ad6054ceecf8" "https://repo1.maven.org/maven2/com/fasterxml/jackson/module/jackson-module-jaxb-annotations/2.18.13/jackson-module-jaxb-annotations-2.18.13.jar"
fetch "jline-3.30.17.jar" "32ca18a3b5c742bc8a7b42af61ad9b3320dab525361b793ea9e3cb361e292c1d" "https://repo1.maven.org/maven2/org/jline/jline/3.30.17/jline-3.30.17.jar"
fetch "kafka-clients-4.2.2.jar" "109b6c65c134fd65a424563c8377510f4d42e278e9fef0961d0450173e65496a" "https://repo1.maven.org/maven2/org/apache/kafka/kafka-clients/4.2.2/kafka-clients-4.2.2.jar"
fetch "kerb-core-2.1.2.jar" "7eca4bad352f15e9e0cb28636138ed41a917c640c25dfe178c5bbb3e9114ef9a" "https://repo1.maven.org/maven2/org/apache/kerby/kerb-core/2.1.2/kerb-core-2.1.2.jar"
fetch "kerb-crypto-2.1.2.jar" "1acbbf33346c644535e19db9b1f0fd8fa043aab6ee1b73eeb0ad25b5c95dc6c8" "https://repo1.maven.org/maven2/org/apache/kerby/kerb-crypto/2.1.2/kerb-crypto-2.1.2.jar"
fetch "kerb-util-2.1.2.jar" "b8c4ed7f1bac6aadadf0307b49f41e05dca5c61dbe2b1772df37e7225d9f08fe" "https://repo1.maven.org/maven2/org/apache/kerby/kerb-util/2.1.2/kerb-util-2.1.2.jar"
fetch "kerby-asn1-2.1.2.jar" "aece8c08d4decff1bcf7cd06c9d43f30ec3bfc01ad8d57428443e9f037e06896" "https://repo1.maven.org/maven2/org/apache/kerby/kerby-asn1/2.1.2/kerby-asn1-2.1.2.jar"
fetch "kerby-config-2.1.2.jar" "c46c030b082aa13d2e7ba3c837caf24d015e4fad675bb163c00d72672a5822da" "https://repo1.maven.org/maven2/org/apache/kerby/kerby-config/2.1.2/kerby-config-2.1.2.jar"
fetch "kerby-pkix-2.1.2.jar" "cd165285f84a1baef1dca4a21a27ffe88b5ff35d86f83c81e06d45d752ecb844" "https://repo1.maven.org/maven2/org/apache/kerby/kerby-pkix/2.1.2/kerby-pkix-2.1.2.jar"
fetch "kerby-util-2.1.2.jar" "05ff4b1c6864b2660e9451a22dd58010c2a29dd1b296c41d0c3a82078db9c4b9" "https://repo1.maven.org/maven2/org/apache/kerby/kerby-util/2.1.2/kerby-util-2.1.2.jar"
fetch "lz4-java-1.11.4.jar" "58c8e0b813960d2a248e050c353baea73139b48a2ffc55382d42c69707e17325" "https://repo1.maven.org/maven2/at/yawk/lz4/lz4-java/1.11.4/lz4-java-1.11.4.jar"
fetch "netty-all-4.1.142.Final.jar" "d4e324e2a9bc0cf20176e1e5974838070fcc7a124376f41c7e83e91cf53482cf" "https://repo1.maven.org/maven2/io/netty/netty-all/4.1.142.Final/netty-all-4.1.142.Final.jar"
fetch "netty-buffer-4.1.142.Final.jar" "f7752cc28b39be7191cc01bcb29f9cf681fb302543850764bd0f75b7df88ad20" "https://repo1.maven.org/maven2/io/netty/netty-buffer/4.1.142.Final/netty-buffer-4.1.142.Final.jar"
fetch "netty-codec-4.1.142.Final.jar" "c413f5210867100933c659817b1dd053fd46de9d323d8f543dad1d1aeef75f67" "https://repo1.maven.org/maven2/io/netty/netty-codec/4.1.142.Final/netty-codec-4.1.142.Final.jar"
fetch "netty-codec-dns-4.1.142.Final.jar" "39981791d8f6e7ff570c30dde8dd221d269c6c2042d988c0c10179f16ef8ac0b" "https://repo1.maven.org/maven2/io/netty/netty-codec-dns/4.1.142.Final/netty-codec-dns-4.1.142.Final.jar"
fetch "netty-codec-haproxy-4.1.142.Final.jar" "0ed69270ee32c034bbc4a2ec403b39797a55a7b8caea33a5b92599d853c74967" "https://repo1.maven.org/maven2/io/netty/netty-codec-haproxy/4.1.142.Final/netty-codec-haproxy-4.1.142.Final.jar"
fetch "netty-codec-http-4.1.142.Final.jar" "0fb53d01b974433ca8d3eede6ac29380c701b86092c645f2a528d4be7c941eef" "https://repo1.maven.org/maven2/io/netty/netty-codec-http/4.1.142.Final/netty-codec-http-4.1.142.Final.jar"
fetch "netty-codec-http2-4.1.142.Final.jar" "b8993d70e6cdb0202cc843527cb26bbdef83051a9ede0377ee6d43f3ad0b8b3d" "https://repo1.maven.org/maven2/io/netty/netty-codec-http2/4.1.142.Final/netty-codec-http2-4.1.142.Final.jar"
fetch "netty-codec-memcache-4.1.142.Final.jar" "9e20513ded333d8ee8b597ca472ed1f6e208af4f46f551ff90874729252fc4ff" "https://repo1.maven.org/maven2/io/netty/netty-codec-memcache/4.1.142.Final/netty-codec-memcache-4.1.142.Final.jar"
fetch "netty-codec-mqtt-4.1.142.Final.jar" "62a2c4ffd82bc13dff544bd7d08a36eda4a736ca715976448337177e95ba8e33" "https://repo1.maven.org/maven2/io/netty/netty-codec-mqtt/4.1.142.Final/netty-codec-mqtt-4.1.142.Final.jar"
fetch "netty-codec-redis-4.1.142.Final.jar" "762f6cc16f6a542b2b481ebd90e1aa17270ef0cac5501c091dc77bc3a4abaa8f" "https://repo1.maven.org/maven2/io/netty/netty-codec-redis/4.1.142.Final/netty-codec-redis-4.1.142.Final.jar"
fetch "netty-codec-smtp-4.1.142.Final.jar" "7d300fa31d0a4fbfa98b0ade8db50259b7a4385ba25ad805781e898f80f32943" "https://repo1.maven.org/maven2/io/netty/netty-codec-smtp/4.1.142.Final/netty-codec-smtp-4.1.142.Final.jar"
fetch "netty-codec-socks-4.1.142.Final.jar" "1be27e0234113f7707fd374931089fd9291ee321eeedd203f54d19522232daef" "https://repo1.maven.org/maven2/io/netty/netty-codec-socks/4.1.142.Final/netty-codec-socks-4.1.142.Final.jar"
fetch "netty-codec-stomp-4.1.142.Final.jar" "2177835e1ad3ef943cacc5ff4f3f4cc9c0204e570c4391622889e0708fb173d8" "https://repo1.maven.org/maven2/io/netty/netty-codec-stomp/4.1.142.Final/netty-codec-stomp-4.1.142.Final.jar"
fetch "netty-codec-xml-4.1.142.Final.jar" "5eddac86da02017e9432b021641779dcb485f585e18b60749a0120ee0405789e" "https://repo1.maven.org/maven2/io/netty/netty-codec-xml/4.1.142.Final/netty-codec-xml-4.1.142.Final.jar"
fetch "netty-common-4.1.142.Final.jar" "1779a6861449e82bdd3e3604b7e6ff48f1164d9ca0029ba07ff010fc3eb5343f" "https://repo1.maven.org/maven2/io/netty/netty-common/4.1.142.Final/netty-common-4.1.142.Final.jar"
fetch "netty-handler-4.1.142.Final.jar" "cce24349b11cab046b52cc3cf448197cb87e977ecf2283cd2c936e885db7d50b" "https://repo1.maven.org/maven2/io/netty/netty-handler/4.1.142.Final/netty-handler-4.1.142.Final.jar"
fetch "netty-handler-proxy-4.1.142.Final.jar" "07a90ed5a0d076045872c515d0461f765afa63c80ab2f58c1f0501ca14673bd3" "https://repo1.maven.org/maven2/io/netty/netty-handler-proxy/4.1.142.Final/netty-handler-proxy-4.1.142.Final.jar"
fetch "netty-handler-ssl-ocsp-4.1.142.Final.jar" "0570628ce84ed92f034f2616efc1807ce179ddc2807cd94f8816796ec5b8d48e" "https://repo1.maven.org/maven2/io/netty/netty-handler-ssl-ocsp/4.1.142.Final/netty-handler-ssl-ocsp-4.1.142.Final.jar"
fetch "netty-resolver-4.1.142.Final.jar" "99370e6f227acc1a2cdbc9d25b1527c2aa73732b42eb744a7bc0af2c27971d6d" "https://repo1.maven.org/maven2/io/netty/netty-resolver/4.1.142.Final/netty-resolver-4.1.142.Final.jar"
fetch "netty-resolver-dns-4.1.142.Final.jar" "83584c96631a4829e706135ae705c3df840941eff9786e274d14842ef7a2e9a1" "https://repo1.maven.org/maven2/io/netty/netty-resolver-dns/4.1.142.Final/netty-resolver-dns-4.1.142.Final.jar"
fetch "netty-resolver-dns-classes-macos-4.1.142.Final.jar" "731de9c583f529dd1125a0fd9b79d407ffce253052d90fbae3e667b6ea3aa4a7" "https://repo1.maven.org/maven2/io/netty/netty-resolver-dns-classes-macos/4.1.142.Final/netty-resolver-dns-classes-macos-4.1.142.Final.jar"
fetch "netty-resolver-dns-native-macos-4.1.142.Final-osx-aarch_64.jar" "808711a4b99d87aef01b971a1aabaffbd94340517ca681b3cee87f3bd4290ee5" "https://repo1.maven.org/maven2/io/netty/netty-resolver-dns-native-macos/4.1.142.Final/netty-resolver-dns-native-macos-4.1.142.Final-osx-aarch_64.jar"
fetch "netty-resolver-dns-native-macos-4.1.142.Final-osx-x86_64.jar" "d89046d36c1c63c1bcf4d4e3874c8030d04f133ae405ab279241a62061dce85b" "https://repo1.maven.org/maven2/io/netty/netty-resolver-dns-native-macos/4.1.142.Final/netty-resolver-dns-native-macos-4.1.142.Final-osx-x86_64.jar"
fetch "netty-transport-4.1.142.Final.jar" "ff4c784a8dad33f5cb39b2b6e316e421f9b52aad64c6e55e452f9f889d89db08" "https://repo1.maven.org/maven2/io/netty/netty-transport/4.1.142.Final/netty-transport-4.1.142.Final.jar"
fetch "netty-transport-classes-epoll-4.1.142.Final.jar" "66d6c9018cbe370e99bb0db3e65a82b45a5295f33528f0cf43425ff1978a99ea" "https://repo1.maven.org/maven2/io/netty/netty-transport-classes-epoll/4.1.142.Final/netty-transport-classes-epoll-4.1.142.Final.jar"
fetch "netty-transport-classes-kqueue-4.1.142.Final.jar" "561749c43066c79c5dcaa7f1fa67c575c9f295e4077dec56833b4b4a234dcfae" "https://repo1.maven.org/maven2/io/netty/netty-transport-classes-kqueue/4.1.142.Final/netty-transport-classes-kqueue-4.1.142.Final.jar"
fetch "netty-transport-native-epoll-4.1.142.Final-linux-aarch_64.jar" "7a24c8c650c1f3ec4ae0009f3a5b9f55bc744a38f6aa172bfa4a80b1ff4f84b6" "https://repo1.maven.org/maven2/io/netty/netty-transport-native-epoll/4.1.142.Final/netty-transport-native-epoll-4.1.142.Final-linux-aarch_64.jar"
fetch "netty-transport-native-epoll-4.1.142.Final-linux-riscv64.jar" "c89ac783936f32ea9edc4e79a34bcbf449f2ae77bd1e87d94f09d3948ad2c05b" "https://repo1.maven.org/maven2/io/netty/netty-transport-native-epoll/4.1.142.Final/netty-transport-native-epoll-4.1.142.Final-linux-riscv64.jar"
fetch "netty-transport-native-epoll-4.1.142.Final-linux-x86_64.jar" "0c39cd65ebf0c4177b8a5ee1df6cac7d32b5813f64a0060caca69185b870709b" "https://repo1.maven.org/maven2/io/netty/netty-transport-native-epoll/4.1.142.Final/netty-transport-native-epoll-4.1.142.Final-linux-x86_64.jar"
fetch "netty-transport-native-epoll-4.1.142.Final.jar" "bf121d276d502b2f0b11bd6833207905a411a1d6ef92183bd8d86d8531009c90" "https://repo1.maven.org/maven2/io/netty/netty-transport-native-epoll/4.1.142.Final/netty-transport-native-epoll-4.1.142.Final.jar"
fetch "netty-transport-native-kqueue-4.1.142.Final-osx-aarch_64.jar" "de818ab920bfa78b42ba4d43951eaa81ed8b3e547895235b094daf3ba9886c4c" "https://repo1.maven.org/maven2/io/netty/netty-transport-native-kqueue/4.1.142.Final/netty-transport-native-kqueue-4.1.142.Final-osx-aarch_64.jar"
fetch "netty-transport-native-kqueue-4.1.142.Final-osx-x86_64.jar" "6238279c5c1042022a19965e61a29440d680dfa27cdbd5de802b18295e35613a" "https://repo1.maven.org/maven2/io/netty/netty-transport-native-kqueue/4.1.142.Final/netty-transport-native-kqueue-4.1.142.Final-osx-x86_64.jar"
fetch "netty-transport-native-unix-common-4.1.142.Final.jar" "6274938315c791f5f1343cc8c5b3682987e7300bf44cbc137b1b33be9fdd0002" "https://repo1.maven.org/maven2/io/netty/netty-transport-native-unix-common/4.1.142.Final/netty-transport-native-unix-common-4.1.142.Final.jar"
fetch "netty-transport-rxtx-4.1.142.Final.jar" "c20e490387673d6c7d5b07b4e4d698ba30f60b4dc908e838458febc13639d636" "https://repo1.maven.org/maven2/io/netty/netty-transport-rxtx/4.1.142.Final/netty-transport-rxtx-4.1.142.Final.jar"
fetch "netty-transport-sctp-4.1.142.Final.jar" "e37e1433ab7c8f9ed02b32ede7111937eba6aef291af2f00e084908070751c0d" "https://repo1.maven.org/maven2/io/netty/netty-transport-sctp/4.1.142.Final/netty-transport-sctp-4.1.142.Final.jar"
fetch "netty-transport-udt-4.1.142.Final.jar" "c262fca442729e8eb128d1cc77a383b4d0d592ff0490357122ab4cbb03cd1ef8" "https://repo1.maven.org/maven2/io/netty/netty-transport-udt/4.1.142.Final/netty-transport-udt-4.1.142.Final.jar"
fetch "opentelemetry-api-1.67.0.jar" "538d1dff2f9a37aecbc0ef98fd17273a3affb058e734e6763a3a07a38a5fdc59" "https://repo1.maven.org/maven2/io/opentelemetry/opentelemetry-api/1.67.0/opentelemetry-api-1.67.0.jar"
fetch "solr-solrj-8.11.3.jar" "25e5d740ec5626575934dacc95e49b34aff53cb32f947ca2a0e6363c0f5836dd" "https://repo1.maven.org/maven2/org/apache/solr/solr-solrj/8.11.3/solr-solrj-8.11.3.jar"

# Outillage pipx/robotframework de l'image de base non utilisé par la plateforme (et pip 26.0.1
# vulnérable + dépendances vendues vulnérables) : retiré pour réduire la surface d'attaque.
rm -rf /root/.local/share/pipx /root/.local/bin/robot /root/.local/bin/rebot /root/.local/bin/libdoc

map_jar() {
  local b="$1"
  case "$b" in
    netty-*-4.1.130.Final*.jar) echo "${b/4.1.130.Final/4.1.142.Final}" ;;
    jackson-*-2.18.6.jar) echo "${b/2.18.6/2.18.13}" ;;
    bcprov-jdk18on-1.82.jar|bcpkix-jdk18on-1.82.jar|bcutil-jdk18on-1.82.jar) echo "${b/1.82/1.85}" ;;
    guava-33.4.8-jre.jar) echo "guava-33.8.0-jre.jar" ;;
    commons-beanutils-1.9.2.jar) echo "commons-beanutils-1.11.0.jar" ;;
    commons-configuration2-2.10.1.jar) echo "commons-configuration2-2.15.1.jar" ;;
    commons-io-2.16.1.jar) echo "commons-io-2.22.0.jar" ;;
    commons-lang3-3.18.0.jar) echo "commons-lang3-3.20.0.jar" ;;
    commons-text-1.14.0.jar) echo "commons-text-1.15.0.jar" ;;
    jline-3.9.0.jar) echo "jline-3.30.17.jar" ;;
    lz4-java-1.10.4.jar) echo "lz4-java-1.11.4.jar" ;;
    kafka-clients-3.9.2.jar) echo "kafka-clients-4.2.2.jar" ;;
    kerb-core-2.0.3.jar|kerb-crypto-2.0.3.jar|kerb-util-2.0.3.jar|kerby-asn1-2.0.3.jar|kerby-config-2.0.3.jar|kerby-pkix-2.0.3.jar|kerby-util-2.0.3.jar) echo "${b/2.0.3/2.1.2}" ;;
    opentelemetry-api-1.49.0.jar) echo "opentelemetry-api-1.67.0.jar" ;;
    solr-solrj-8.11.2.jar) echo "solr-solrj-8.11.3.jar" ;;
    *) return 1 ;;
  esac
}

replace_in_dir() {
  local dir="$1" old new
  [ -d "$dir" ] || return 0
  for old in "$dir"/*.jar; do
    [ -e "$old" ] || continue
    if new=$(map_jar "$(basename "$old")"); then
      if [ ! -f "$JAR_CACHE/$new" ]; then
        echo "ERREUR: jar de remplacement absent: $new (pour $(basename "$old"))" >&2
        exit 1
      fi
      rm -f "$old"
      cp "$JAR_CACHE/$new" "$dir/$new"
      chmod 0644 "$dir/$new"
    fi
  done
}

for d in \
  /opt/hadoop/share/hadoop/common/lib \
  /opt/hadoop/share/hadoop/hdfs/lib \
  /opt/hadoop/share/hadoop/yarn/lib \
  /opt/hadoop/share/hadoop/tools/lib \
  /opt/hadoop/share/hadoop/yarn/timelineservice/lib; do
  replace_in_dir "$d"
done

# Composants optionnels non utilisés par la plateforme, retirés pour réduire la surface d'attaque :
# - hadoop-client-runtime / hadoop-client-minicluster : jars client-only (share/hadoop/client, hors classpath serveur) ;
# - hadoop-tos / hadoop-gcp : connecteurs stockage cloud Tencent/GCP (non utilisés en local) ;
# - hbase-shaded-client : client HBase du YARN TimelineService v2 (service non activé).
rm -f \
  /opt/hadoop/share/hadoop/client/hadoop-client-runtime-3.5.0.jar \
  /opt/hadoop/share/hadoop/client/hadoop-client-minicluster-3.5.0.jar \
  /opt/hadoop/share/hadoop/common/lib/hadoop-tos-3.5.0.jar \
  /opt/hadoop/share/hadoop/common/lib/hadoop-gcp-3.5.0.jar \
  /opt/hadoop/share/hadoop/yarn/timelineservice/lib/hbase-shaded-client-byo-hadoop-2.6.3-hadoop3.jar

# Reconstruction du WAR YARN application catalog avec les jars corrigés (snappy-java 1.1.10.9 inclus).
WAR=/opt/hadoop/share/hadoop/yarn/hadoop-yarn-applications-catalog-webapp-3.5.0.war
if [ -f "$WAR" ]; then
  TMP=$(mktemp -d)
  WAR_NEW=$(mktemp "${WAR}.XXXXXX")
  (cd "$TMP" && jar xf "$WAR")
  for old in "$TMP"/WEB-INF/lib/*.jar; do
    [ -e "$old" ] || continue
    if new=$(map_jar "$(basename "$old")"); then
      if [ ! -f "$JAR_CACHE/$new" ]; then
        echo "ERREUR: jar de remplacement absent pour WAR: $new" >&2
        exit 1
      fi
      rm -f "$old"
      cp "$JAR_CACHE/$new" "$TMP/WEB-INF/lib/$new"
      chmod 0644 "$TMP/WEB-INF/lib/$new"
    fi
  done
  (cd "$TMP" && jar cfm "$WAR_NEW" META-INF/MANIFEST.MF .)
  mv "$WAR_NEW" "$WAR"
  rm -rf "$TMP"
  jar tf "$WAR" | grep -q "WEB-INF/lib/snappy-java-1.1.10.9.jar"
  ! jar tf "$WAR" | grep -q "snappy-java-1.1.10.4.jar"
  ! jar tf "$WAR" | grep -Eq "WEB-INF/lib/(netty-.*-4\.1\.130\.Final|jackson-.*-2\.18\.6|guava-33\.4\.8-jre|commons-configuration2-2\.10\.1|commons-io-2\.16\.1|commons-lang3-3\.18\.0|commons-text-1\.14\.0|jline-3\.9\.0|solr-solrj-8\.11\.2|bcprov-jdk18on-1\.82).*\.jar"
fi

# Contrôles post-remplacement : plus aucun jar des versions vulnérables remplacées.
LEFT=$(find /opt/hadoop/share/hadoop -type f \( \
  -name "netty-*-4.1.130.Final*.jar" -o \
  -name "jackson-*-2.18.6.jar" -o \
  -name "bcprov-jdk18on-1.82.jar" -o \
  -name "bcpkix-jdk18on-1.82.jar" -o \
  -name "bcutil-jdk18on-1.82.jar" -o \
  -name "guava-33.4.8-jre.jar" -o \
  -name "commons-beanutils-1.9.2.jar" -o \
  -name "commons-configuration2-2.10.1.jar" -o \
  -name "commons-io-2.16.1.jar" -o \
  -name "commons-lang3-3.18.0.jar" -o \
  -name "commons-text-1.14.0.jar" -o \
  -name "jline-3.9.0.jar" -o \
  -name "lz4-java-1.10.4.jar" -o \
  -name "kafka-clients-3.9.2.jar" -o \
  -name "kerb*-2.0.3.jar" -o \
  -name "opentelemetry-api-1.49.0.jar" -o \
  -name "solr-solrj-8.11.2.jar" \
\) | sort)
if [ -n "$LEFT" ]; then
  echo "ERREUR: jars vulnérables restants:" >&2
  echo "$LEFT" >&2
  exit 1
fi

rm -rf "$JAR_CACHE"
echo "harden-jars: OK"
