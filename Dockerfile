# syntax=docker/dockerfile:1
# Self-contained image of the artifact: Java 21 + Python 3 (+ matplotlib) + MTSA jar,
# benchmark cases, configurations, scripts and the paper's raw results.
# Only results/ is mounted from the host (see artifact.sh).
#
# Built for linux/amd64 and linux/arm64 by build_image.sh.
# TODO(author): pin the base image by digest once built:
#   FROM eclipse-temurin:21-jre-noble@sha256:<digest printed by build_image.sh>
FROM eclipse-temurin:21-jre-noble

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-matplotlib \
    && rm -rf /var/lib/apt/lists/*

COPY artifact/ /artifact/
RUN chmod -R a+rX /artifact \
    && mkdir -p /artifact/results && chmod 1777 /artifact/results

# The container runs with the host user's uid (artifact.sh), which has no home here.
ENV HOME=/tmp \
    MPLCONFIGDIR=/tmp/matplotlib \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ARTIFACT_IMAGE=tacas27-gr1:1.0

WORKDIR /artifact
ENTRYPOINT ["python3", "artifact.py"]
CMD ["--help"]
