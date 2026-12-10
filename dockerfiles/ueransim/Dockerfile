FROM gcc:11-bullseye AS builder

LABEL maintainer="Niloy Saha <niloysaha.ns@gmail.com>"
LABEL description="UERANSIM v3.2.6"

ENV DEBIAN_FRONTEND=noninteractive

# Install dependencies
RUN apt-get update \
    && apt-get install libsctp-dev lksctp-tools iproute2  -y \
    && wget https://github.com/Kitware/CMake/releases/download/v3.22.1/cmake-3.22.1-linux-x86_64.sh -O cmake_installer.sh \
    && chmod +x cmake_installer.sh \
    && ./cmake_installer.sh --skip-license --prefix=/usr/local \
    && git clone -b v3.2.6 https://github.com/aligungr/UERANSIM \
    && cd ./UERANSIM \
    && make -j"$(nproc)"

FROM gcc:11-bullseye

ENV DEBIAN_FRONTEND=noninteractive

# Install runtime dependencies + debug tools
RUN apt-get update \
    && apt-get install libsctp-dev lksctp-tools iproute2 iputils-ping curl git hping3 -y \
    && apt-get install vim iperf3 net-tools tcpdump jq nano -y \
    && apt-get clean

WORKDIR /ueransim
RUN apt-get update \
    && git clone https://github.com/fatemeshafiee/traffic.git
RUN mkdir -p config/ binder/

COPY /app/* ./
RUN chmod +x init.sh

COPY --from=builder /UERANSIM/build/nr-gnb .
COPY --from=builder /UERANSIM/build/nr-ue .
COPY --from=builder /UERANSIM/build/nr-cli .
COPY --from=builder /UERANSIM/build/nr-binder binder/
COPY --from=builder /UERANSIM/build/libdevbnd.so binder/

VOLUME [ "/ueransim/config" ]