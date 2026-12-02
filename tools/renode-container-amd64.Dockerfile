FROM debian:bookworm-slim@sha256:734a72b3d6142a71993b4bc580ca01d8ca687f77a2c422d96a961d3376b179bc
RUN apt-get update && apt-get install -y --no-install-recommends libicu72 libstdc++6 zlib1g ca-certificates && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f https://github.com/renode/renode/releases/download/v1.17.0/renode-1.17.0.linux-portable.tar.gz /tmp/renode.tar.gz
RUN echo "4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f  /tmp/renode.tar.gz" | sha256sum --check -
RUN mkdir /opt/renode && tar -xzf /tmp/renode.tar.gz -C /opt/renode --strip-components=1 && rm /tmp/renode.tar.gz
WORKDIR /opt/renode
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1
ENTRYPOINT ["/opt/renode/renode"]
