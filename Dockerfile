FROM ubuntu:latest
LABEL authors="pkeshatwar"

ENTRYPOINT ["top", "-b"]