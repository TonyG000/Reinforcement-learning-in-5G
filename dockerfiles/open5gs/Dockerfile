FROM ubuntu:22.04 AS builder
ENV DEBIAN_FRONTEND=noninteractive
ENV LD_LIBRARY_PATH=/open5gs/install/lib/x86_64-linux-gnu
WORKDIR /microhttpd-build
RUN apt-get update && apt-get install -y wget
RUN apt-get install binutils binutils-common -y
RUN apt-get install make build-essential -y
RUN wget https://ftp.gnu.org/gnu/libmicrohttpd/libmicrohttpd-1.0.1.tar.gz
RUN tar -xzvf libmicrohttpd-1.0.1.tar.gz
RUN (cd libmicrohttpd-1.0.1 && ./configure && make install)

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
    python3-pip python3-setuptools python3-wheel \
    ninja-build build-essential flex bison git cmake \
    libsctp-dev libgnutls28-dev libgcrypt-dev libssl-dev \
    libidn11-dev libmongoc-dev libbson-dev libyaml-dev \
    libnghttp2-dev libmicrohttpd-dev libcurl4-gnutls-dev libzmq5-dev libzmq5 \
    libtins-dev libtalloc-dev meson pkg-config
     
RUN apt-get update && \
    apt-get install -y make nginx libjansson-dev gdb libcurl4-openssl-dev libcurl4-openssl-dev
WORKDIR /open5gs

# Pull source from the build context (must point at the open5gs-pcf worktree),
# not from GitHub. Build it like:
#   docker build -f dockerfiles/open5gs/Dockerfile \
#                -t ghcr.io/fatemeshafiee/open5gs:pcf_policy_rl_v1 \
#                ../open5gs-pcf
COPY . /open5gs

# RUN meson build --prefix=/open5gs/install -DfreeDiameter:werror=false -Dprometheus-client-c:werror=false \
#     && CFLAGS="-Wno-error" CXXFLAGS="-Wno-error" ninja -C build \
#     && CFLAGS="-Wno-error" CXXFLAGS="-Wno-error" ninja -C build install
ENV CFLAGS="-Wno-error"
ENV CXXFLAGS="-Wno-error"
RUN meson setup build \
      --prefix=/open5gs/install \
      --buildtype=release \
      -Db_sanitize=none \
      -Db_lto=true \
      -Dstrip=true \
      -Dwarning_level=1 -Dwerror=false \
      -DfreeDiameter:werror=false \
      -Dprometheus-client-c:werror=false \
      -Dc_args="-DNDEBUG -fno-omit-frame-pointer" \
      -Dcpp_args="-DNDEBUG -fno-omit-frame-pointer" \
    && ninja -C build \
    && ninja -C build install

FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive
ENV LD_LIBRARY_PATH=/open5gs/install/lib/x86_64-linux-gnu

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
    libsctp-dev libgnutls28-dev libgcrypt-dev libssl-dev \
    libidn11-dev libmongoc-dev libbson-dev libyaml-dev \
    libnghttp2-dev libmicrohttpd-dev libcurl4-gnutls-dev \
    libtins-dev libtalloc-dev ca-certificates libzmq5-dev libzmq5 pkg-config\
    vim tcpdump iputils-ping iproute2 iptables gdb\
    && apt-get autoremove -y && apt-get autoclean

RUN apt-get install binutils binutils-common -y
RUN apt-get install make build-essential -y
RUN apt-get install wget -y
RUN apt-get install -y valgrind gdb libc6-dbg && rm -rf /var/lib/apt/lists/*


WORKDIR /microhttpd-build
RUN wget https://ftp.gnu.org/gnu/libmicrohttpd/libmicrohttpd-1.0.1.tar.gz
RUN tar -xzvf libmicrohttpd-1.0.1.tar.gz
RUN (cd libmicrohttpd-1.0.1 && ./configure && make install)

RUN apt-get update && apt-get install -y libjansson-dev
RUN apt-get install libcurl4-openssl-dev libcurl4-openssl-dev libzmq5-dev libzmq5 pkg-config -y
# RUN apt-get install -y --no-install-recommends libzmq5
# docker build --no-cache -t ghcr.io/fatemeshafiee/open5gs-pcf:log .

RUN mkdir -p /open5gs/install
RUN update-ca-certificates

WORKDIR /open5gs/install/bin

COPY --from=builder /open5gs/install /open5gs/install
COPY --from=builder /open5gs/install/etc /etc/open5gs/