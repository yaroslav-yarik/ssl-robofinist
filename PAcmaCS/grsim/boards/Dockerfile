# Runtime and upstream source are pinned; divC geometry patch is GPL-3.0.
FROM robocupssl/grsim@sha256:6e366017049ff822d98ce0cbeff04612cd2f95fc08a1185ae8d247eeda808389 AS build
USER root
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends git build-essential cmake pkg-config qtbase5-dev libqt5opengl5-dev libgl1-mesa-dev libglu1-mesa-dev libprotobuf-dev protobuf-compiler libode-dev libboost-dev ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/RoboCup-SSL/grSim.git /src && cd /src && git checkout fe2bd2915a46f9f11ea6cb48dc426b8047952073
COPY on-lines.patch /on-lines.patch
RUN cd /src && git apply /on-lines.patch && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local && cmake --build build -j2 && cmake --install build
FROM robocupssl/grsim@sha256:6e366017049ff822d98ce0cbeff04612cd2f95fc08a1185ae8d247eeda808389
COPY --from=build /usr/local/bin/grSim /usr/local/bin/grSim
