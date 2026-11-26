# syntax=docker/dockerfile:1
# Patched Picsou app image: the published upstream image, plus
#   - the backend jar rebuilt from the SAME upstream commit with newer dependencies
#     (app-backend-pom.patch), and
#   - the Ubuntu packages that have a security fix.
# Frontend, nginx config, entrypoint and JRE are the upstream ones, untouched.
# Build with ./build.sh (see README.md).

ARG BASE
ARG UPSTREAM_REVISION

FROM maven:3.9-eclipse-temurin-21@sha256:99e61abcff91a9b1333463bd8451fb18495d6eba9250ac66a338b518f8278320 AS jar
ARG UPSTREAM_REVISION
ADD --keep-git-dir=true https://github.com/Cloeille/picsou-finance.git#${UPSTREAM_REVISION} /src
COPY app-backend-pom.patch /app-backend-pom.patch
WORKDIR /src
RUN git apply --verbose /app-backend-pom.patch
WORKDIR /src/backend
# Tests need a Docker daemon (Testcontainers): run them outside the image build (README.md).
RUN mvn -B -q package -DskipTests && cp target/*.jar /app.jar

FROM ${BASE}
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --only-upgrade --no-install-recommends \
        -o Dpkg::Options::=--force-confold \
        apt libapt-pkg6.0 nginx nginx-common nginx-core \
        libnginx-mod-http-geoip2 libnginx-mod-http-image-filter libnginx-mod-http-xslt-filter \
        libnginx-mod-mail libnginx-mod-stream libnginx-mod-stream-geoip2 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && test ! -e /etc/nginx/sites-enabled/default \
    && nginx -t
COPY --from=jar /app.jar /app/app.jar
